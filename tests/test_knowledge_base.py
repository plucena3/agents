"""Unit tests for knowledge base functionality."""

import pytest
from unittest.mock import Mock, patch, MagicMock, mock_open
from pathlib import Path
from src.knowledge_base.document_processor import DocumentProcessor
from src.knowledge_base.vector_store import VectorStore


class TestDocumentProcessor:
    """Test cases for DocumentProcessor class."""
    
    @pytest.fixture
    def processor(self):
        """Create a DocumentProcessor instance for testing."""
        return DocumentProcessor(
            openai_api_key="test-api-key",
            chunk_size=100,
            chunk_overlap=20
        )
    
    def test_initialization(self, processor):
        """Test DocumentProcessor initialization."""
        assert processor.chunk_size == 100
        assert processor.chunk_overlap == 20
        assert processor.embedding_model == "text-embedding-3-small"
        assert processor.tokenizer is not None
    
    @patch('src.knowledge_base.document_processor.urlretrieve')
    def test_download_pdf(self, mock_urlretrieve, processor, tmp_path):
        """Test PDF download functionality."""
        url = "https://example.com/document.pdf"
        output_path = tmp_path / "test.pdf"
        
        result = processor.download_pdf(url, output_path)
        
        mock_urlretrieve.assert_called_once_with(url, output_path)
        assert result == output_path
        assert output_path.parent.exists()
    
    @patch('src.knowledge_base.document_processor.PyPDF2.PdfReader')
    @patch('builtins.open', new_callable=mock_open, read_data=b'pdf content')
    def test_extract_text_from_pdf(self, mock_file, mock_pdf_reader, processor, tmp_path):
        """Test text extraction from PDF."""
        # Create mock pages
        mock_page1 = Mock()
        mock_page1.extract_text.return_value = "This is page 1 content"
        
        mock_page2 = Mock()
        mock_page2.extract_text.return_value = "This is page 2 content"
        
        mock_page3 = Mock()
        mock_page3.extract_text.return_value = "   "  # Empty page
        
        mock_reader = Mock()
        mock_reader.pages = [mock_page1, mock_page2, mock_page3]
        mock_pdf_reader.return_value = mock_reader
        
        pdf_path = tmp_path / "test.pdf"
        pdf_path.touch()
        
        result = processor.extract_text_from_pdf(pdf_path)
        
        assert len(result) == 2  # Empty page should be filtered out
        assert result[0]['page'] == 1
        assert result[0]['text'] == "This is page 1 content"
        assert result[1]['page'] == 2
        assert result[1]['text'] == "This is page 2 content"
    
    def test_chunk_text_basic(self, processor):
        """Test basic text chunking functionality."""
        # Create sample pages with text that will be tokenized
        pages = [
            {'page': 1, 'text': 'This is a test document. ' * 50},
            {'page': 2, 'text': 'Another page with content. ' * 50}
        ]
        
        result = processor.chunk_text(pages, "test_doc")
        
        assert len(result) > 0
        for chunk in result:
            assert 'chunk_id' in chunk
            assert chunk['chunk_id'].startswith('test_doc_')
            assert 'text' in chunk
            assert 'source' in chunk
            assert chunk['source'] == 'test_doc'
            assert 'page' in chunk
            assert 'token_count' in chunk
            assert chunk['token_count'] <= processor.chunk_size
    
    def test_chunk_text_overlap(self, processor):
        """Test that chunks have proper overlap."""
        # Create a page with enough text to generate multiple chunks
        long_text = ' '.join([f'word{i}' for i in range(200)])
        pages = [{'page': 1, 'text': long_text}]
        
        result = processor.chunk_text(pages, "test_doc")
        
        # Should create multiple chunks due to chunk_size=100
        assert len(result) > 1
        
        # Verify chunk IDs are sequential
        for i, chunk in enumerate(result):
            assert chunk['chunk_id'] == f"test_doc_{i}"
    
    def test_chunk_text_preserves_page_numbers(self, processor):
        """Test that page numbers are preserved in chunks."""
        pages = [
            {'page': 1, 'text': 'Content on page one. ' * 30},
            {'page': 2, 'text': 'Content on page two. ' * 30},
            {'page': 3, 'text': 'Content on page three. ' * 30}
        ]
        
        result = processor.chunk_text(pages, "test_doc")
        
        # Verify that chunks maintain their page numbers
        page_1_chunks = [c for c in result if c['page'] == 1]
        page_2_chunks = [c for c in result if c['page'] == 2]
        page_3_chunks = [c for c in result if c['page'] == 3]
        
        assert len(page_1_chunks) > 0
        assert len(page_2_chunks) > 0
        assert len(page_3_chunks) > 0
    
    def test_chunk_text_empty_pages(self, processor):
        """Test chunking with empty pages."""
        pages = []
        
        result = processor.chunk_text(pages, "test_doc")
        
        assert result == []
    
    @patch.object(DocumentProcessor, 'client')
    def test_generate_embeddings(self, mock_client, processor):
        """Test embedding generation for chunks."""
        # Create mock chunks
        chunks = [
            {'chunk_id': 'test_0', 'text': 'First chunk', 'source': 'test', 'page': 1, 'token_count': 10},
            {'chunk_id': 'test_1', 'text': 'Second chunk', 'source': 'test', 'page': 1, 'token_count': 10},
            {'chunk_id': 'test_2', 'text': 'Third chunk', 'source': 'test', 'page': 2, 'token_count': 10}
        ]
        
        # Mock OpenAI embeddings response
        mock_embedding_1 = Mock()
        mock_embedding_1.embedding = [0.1, 0.2, 0.3]
        
        mock_embedding_2 = Mock()
        mock_embedding_2.embedding = [0.4, 0.5, 0.6]
        
        mock_embedding_3 = Mock()
        mock_embedding_3.embedding = [0.7, 0.8, 0.9]
        
        mock_response = Mock()
        mock_response.data = [mock_embedding_1, mock_embedding_2, mock_embedding_3]
        
        mock_client.embeddings.create.return_value = mock_response
        
        result = processor.generate_embeddings(chunks)
        
        assert len(result) == 3
        assert result[0]['embedding'] == [0.1, 0.2, 0.3]
        assert result[1]['embedding'] == [0.4, 0.5, 0.6]
        assert result[2]['embedding'] == [0.7, 0.8, 0.9]
        
        # Verify API was called correctly
        mock_client.embeddings.create.assert_called_once()
        call_args = mock_client.embeddings.create.call_args
        assert call_args.kwargs['input'] == ['First chunk', 'Second chunk', 'Third chunk']
        assert call_args.kwargs['model'] == 'text-embedding-3-small'
    
    @patch.object(DocumentProcessor, 'client')
    def test_generate_embeddings_batch_processing(self, mock_client, processor):
        """Test that embeddings are processed in batches."""
        # Create more than 100 chunks to test batching
        chunks = [
            {'chunk_id': f'test_{i}', 'text': f'Chunk {i}', 'source': 'test', 'page': 1, 'token_count': 10}
            for i in range(150)
        ]
        
        # Mock embeddings
        mock_embeddings = []
        for i in range(150):
            mock_emb = Mock()
            mock_emb.embedding = [float(i)] * 3
            mock_embeddings.append(mock_emb)
        
        # First batch (100 items)
        mock_response_1 = Mock()
        mock_response_1.data = mock_embeddings[:100]
        
        # Second batch (50 items)
        mock_response_2 = Mock()
        mock_response_2.data = mock_embeddings[100:]
        
        mock_client.embeddings.create.side_effect = [mock_response_1, mock_response_2]
        
        result = processor.generate_embeddings(chunks)
        
        assert len(result) == 150
        assert mock_client.embeddings.create.call_count == 2
        
        # Verify all chunks have embeddings
        for chunk in result:
            assert 'embedding' in chunk
            assert len(chunk['embedding']) == 3
    
    @patch.object(DocumentProcessor, 'download_pdf')
    @patch.object(DocumentProcessor, 'extract_text_from_pdf')
    @patch.object(DocumentProcessor, 'chunk_text')
    @patch.object(DocumentProcessor, 'generate_embeddings')
    def test_process_document_full_pipeline(
        self,
        mock_generate_embeddings,
        mock_chunk_text,
        mock_extract_text,
        mock_download_pdf,
        processor,
        tmp_path
    ):
        """Test the complete document processing pipeline."""
        pdf_path = tmp_path / "test_doc.pdf"
        mock_download_pdf.return_value = pdf_path
        
        mock_pages = [{'page': 1, 'text': 'Test content'}]
        mock_extract_text.return_value = mock_pages
        
        mock_chunks = [{'chunk_id': 'test_0', 'text': 'Test', 'source': 'test_doc', 'page': 1}]
        mock_chunk_text.return_value = mock_chunks
        
        mock_chunks_with_embeddings = [
            {'chunk_id': 'test_0', 'text': 'Test', 'source': 'test_doc', 'page': 1, 'embedding': [0.1, 0.2]}
        ]
        mock_generate_embeddings.return_value = mock_chunks_with_embeddings
        
        result = processor.process_document(
            "https://example.com/doc.pdf",
            "test_doc",
            tmp_path
        )
        
        assert result == mock_chunks_with_embeddings
        mock_download_pdf.assert_called_once()
        mock_extract_text.assert_called_once_with(pdf_path)
        mock_chunk_text.assert_called_once_with(mock_pages, "test_doc")
        mock_generate_embeddings.assert_called_once_with(mock_chunks)
    
    @patch.object(DocumentProcessor, 'extract_text_from_pdf')
    @patch.object(DocumentProcessor, 'chunk_text')
    @patch.object(DocumentProcessor, 'generate_embeddings')
    def test_process_document_existing_pdf(
        self,
        mock_generate_embeddings,
        mock_chunk_text,
        mock_extract_text,
        processor,
        tmp_path
    ):
        """Test processing when PDF already exists locally."""
        # Create an existing PDF file
        pdf_path = tmp_path / "test_doc.pdf"
        pdf_path.touch()
        
        mock_pages = [{'page': 1, 'text': 'Test content'}]
        mock_extract_text.return_value = mock_pages
        
        mock_chunks = [{'chunk_id': 'test_0', 'text': 'Test', 'source': 'test_doc', 'page': 1}]
        mock_chunk_text.return_value = mock_chunks
        
        mock_chunks_with_embeddings = [
            {'chunk_id': 'test_0', 'text': 'Test', 'source': 'test_doc', 'page': 1, 'embedding': [0.1, 0.2]}
        ]
        mock_generate_embeddings.return_value = mock_chunks_with_embeddings
        
        result = processor.process_document(
            "https://example.com/doc.pdf",
            "test_doc",
            tmp_path
        )
        
        assert result == mock_chunks_with_embeddings
        # Should not download since file exists
        mock_extract_text.assert_called_once()


class TestVectorStore:
    """Test cases for VectorStore class."""
    
    @pytest.fixture
    def vector_store(self, tmp_path):
        """Create a VectorStore instance for testing."""
        return VectorStore(persist_directory=str(tmp_path / "test_chroma"))
    
    def test_initialization(self, vector_store, tmp_path):
        """Test VectorStore initialization."""
        assert vector_store.persist_directory.exists()
        assert vector_store.client is not None
        assert vector_store.collection is not None
        assert vector_store.collection.name == "financial_documents"
    
    def test_add_documents(self, vector_store):
        """Test adding documents to vector store."""
        chunks = [
            {
                'chunk_id': 'doc1_0',
                'text': 'Amazon reported strong Q4 earnings',
                'source': 'amazon_2024_annual',
                'page': 5,
                'token_count': 10,
                'embedding': [0.1, 0.2, 0.3, 0.4, 0.5]
            },
            {
                'chunk_id': 'doc1_1',
                'text': 'Revenue increased by 15% year over year',
                'source': 'amazon_2024_annual',
                'page': 5,
                'token_count': 12,
                'embedding': [0.2, 0.3, 0.4, 0.5, 0.6]
            }
        ]
        
        vector_store.add_documents(chunks)
        
        # Verify documents were added
        stats = vector_store.get_collection_stats()
        assert stats['total_chunks'] == 2
        assert stats['collection_name'] == 'financial_documents'
    
    def test_add_documents_empty_list(self, vector_store):
        """Test adding empty list of documents."""
        vector_store.add_documents([])
        
        stats = vector_store.get_collection_stats()
        assert stats['total_chunks'] == 0
    
    def test_search(self, vector_store):
        """Test searching for similar documents."""
        # Add some test documents
        chunks = [
            {
                'chunk_id': 'doc1_0',
                'text': 'Amazon stock price increased significantly',
                'source': 'amazon_2024_annual',
                'page': 10,
                'token_count': 10,
                'embedding': [0.1, 0.2, 0.3, 0.4, 0.5]
            },
            {
                'chunk_id': 'doc1_1',
                'text': 'AWS revenue grew by 20% in Q4',
                'source': 'amazon_q4_earnings',
                'page': 3,
                'token_count': 12,
                'embedding': [0.2, 0.3, 0.4, 0.5, 0.6]
            },
            {
                'chunk_id': 'doc1_2',
                'text': 'Office space expansion in North America',
                'source': 'amazon_2024_annual',
                'page': 25,
                'token_count': 8,
                'embedding': [0.8, 0.7, 0.6, 0.5, 0.4]
            }
        ]
        
        vector_store.add_documents(chunks)
        
        # Search with a query embedding similar to the first document
        query_embedding = [0.11, 0.21, 0.31, 0.41, 0.51]
        results = vector_store.search(query_embedding, top_k=2)
        
        assert len(results) == 2
        assert all('content' in r for r in results)
        assert all('source' in r for r in results)
        assert all('page' in r for r in results)
        assert all('relevance_score' in r for r in results)
        
        # First result should be most similar
        assert results[0]['content'] == 'Amazon stock price increased significantly'
        assert results[0]['source'] == 'amazon_2024_annual'
        assert results[0]['page'] == 10
    
    def test_search_with_top_k(self, vector_store):
        """Test search with different top_k values."""
        chunks = [
            {
                'chunk_id': f'doc_{i}',
                'text': f'Document content {i}',
                'source': 'test_doc',
                'page': i,
                'token_count': 10,
                'embedding': [float(i) * 0.1] * 5
            }
            for i in range(10)
        ]
        
        vector_store.add_documents(chunks)
        
        # Test with top_k=3
        query_embedding = [0.0] * 5
        results = vector_store.search(query_embedding, top_k=3)
        assert len(results) == 3
        
        # Test with top_k=5
        results = vector_store.search(query_embedding, top_k=5)
        assert len(results) == 5
    
    def test_search_empty_collection(self, vector_store):
        """Test searching in an empty collection."""
        query_embedding = [0.1, 0.2, 0.3, 0.4, 0.5]
        results = vector_store.search(query_embedding, top_k=3)
        
        assert results == []
    
    def test_get_collection_stats(self, vector_store):
        """Test getting collection statistics."""
        # Initially empty
        stats = vector_store.get_collection_stats()
        assert stats['total_chunks'] == 0
        assert stats['collection_name'] == 'financial_documents'
        
        # Add documents
        chunks = [
            {
                'chunk_id': f'doc_{i}',
                'text': f'Content {i}',
                'source': 'test',
                'page': 1,
                'token_count': 5,
                'embedding': [0.1] * 5
            }
            for i in range(5)
        ]
        vector_store.add_documents(chunks)
        
        stats = vector_store.get_collection_stats()
        assert stats['total_chunks'] == 5
    
    def test_clear(self, vector_store):
        """Test clearing all documents from collection."""
        # Add documents
        chunks = [
            {
                'chunk_id': 'doc_0',
                'text': 'Test content',
                'source': 'test',
                'page': 1,
                'token_count': 5,
                'embedding': [0.1] * 5
            }
        ]
        vector_store.add_documents(chunks)
        
        # Verify documents exist
        stats = vector_store.get_collection_stats()
        assert stats['total_chunks'] == 1
        
        # Clear collection
        vector_store.clear()
        
        # Verify collection is empty
        stats = vector_store.get_collection_stats()
        assert stats['total_chunks'] == 0
    
    def test_relevance_score_calculation(self, vector_store):
        """Test that relevance scores are calculated correctly."""
        chunks = [
            {
                'chunk_id': 'doc_0',
                'text': 'Exact match content',
                'source': 'test',
                'page': 1,
                'token_count': 5,
                'embedding': [1.0, 0.0, 0.0, 0.0, 0.0]
            },
            {
                'chunk_id': 'doc_1',
                'text': 'Different content',
                'source': 'test',
                'page': 2,
                'token_count': 5,
                'embedding': [0.0, 1.0, 0.0, 0.0, 0.0]
            }
        ]
        
        vector_store.add_documents(chunks)
        
        # Query with embedding identical to first document
        query_embedding = [1.0, 0.0, 0.0, 0.0, 0.0]
        results = vector_store.search(query_embedding, top_k=2)
        
        # First result should have higher relevance score
        assert results[0]['relevance_score'] > results[1]['relevance_score']
        
        # Relevance scores should be between 0 and 1
        for result in results:
            assert 0 <= result['relevance_score'] <= 1
