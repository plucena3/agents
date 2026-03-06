"""Document processing pipeline for PDF ingestion and embedding generation."""

import os
import logging
from pathlib import Path
from typing import List, Dict, Any
from urllib.request import urlretrieve

import PyPDF2
import tiktoken
from openai import OpenAI

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Processes PDF documents into chunks with embeddings."""
    
    def __init__(
        self,
        openai_api_key: str,
        chunk_size: int = 750,
        chunk_overlap: int = 100,
        embedding_model: str = "text-embedding-3-small"
    ):
        """
        Initialize document processor.
        
        Args:
            openai_api_key: OpenAI API key for embeddings
            chunk_size: Target tokens per chunk (500-1000)
            chunk_overlap: Overlap tokens between chunks
            embedding_model: OpenAI embedding model to use
        """
        self.client = OpenAI(api_key=openai_api_key)
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embedding_model = embedding_model
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
        
    def download_pdf(self, url: str, output_path: Path) -> Path:
        """
        Download PDF from URL.
        
        Args:
            url: URL to download from
            output_path: Path to save PDF
            
        Returns:
            Path to downloaded file
        """
        logger.info(f"Downloading PDF from {url}")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        urlretrieve(url, output_path)
        logger.info(f"Downloaded to {output_path}")
        return output_path
    
    def extract_text_from_pdf(self, pdf_path: Path) -> List[Dict[str, Any]]:
        """
        Extract text from PDF with page numbers.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            List of dicts with 'page' and 'text' keys
        """
        logger.info(f"Extracting text from {pdf_path}")
        pages = []
        
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page_num, page in enumerate(pdf_reader.pages, start=1):
                text = page.extract_text()
                if text.strip():
                    pages.append({
                        'page': page_num,
                        'text': text
                    })
        
        logger.info(f"Extracted {len(pages)} pages from {pdf_path.name}")
        return pages
    
    def chunk_text(
        self,
        pages: List[Dict[str, Any]],
        source: str
    ) -> List[Dict[str, Any]]:
        """
        Chunk text into semantic segments.
        
        Args:
            pages: List of page dicts with 'page' and 'text'
            source: Source document name
            
        Returns:
            List of chunk dicts with metadata
        """
        logger.info(f"Chunking text from {source}")
        chunks = []
        chunk_id = 0
        
        for page_data in pages:
            page_num = page_data['page']
            text = page_data['text']
            
            # Tokenize the page text
            tokens = self.tokenizer.encode(text)
            
            # Create overlapping chunks
            start = 0
            while start < len(tokens):
                end = start + self.chunk_size
                chunk_tokens = tokens[start:end]
                chunk_text = self.tokenizer.decode(chunk_tokens)
                
                chunks.append({
                    'chunk_id': f"{source}_{chunk_id}",
                    'text': chunk_text,
                    'source': source,
                    'page': page_num,
                    'token_count': len(chunk_tokens)
                })
                
                chunk_id += 1
                start = end - self.chunk_overlap
                
                # Break if we've processed all tokens
                if end >= len(tokens):
                    break
        
        logger.info(f"Created {len(chunks)} chunks from {source}")
        return chunks
    
    def generate_embeddings(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate embeddings for chunks.
        
        Args:
            chunks: List of chunk dicts
            
        Returns:
            Chunks with 'embedding' field added
        """
        logger.info(f"Generating embeddings for {len(chunks)} chunks")
        
        # Extract texts for batch processing
        texts = [chunk['text'] for chunk in chunks]
        
        # Generate embeddings in batches
        batch_size = 100
        all_embeddings = []
        
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            response = self.client.embeddings.create(
                input=batch,
                model=self.embedding_model
            )
            embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(embeddings)
        
        # Add embeddings to chunks
        for chunk, embedding in zip(chunks, all_embeddings):
            chunk['embedding'] = embedding
        
        logger.info(f"Generated {len(all_embeddings)} embeddings")
        return chunks
    
    def process_document(
        self,
        pdf_url: str,
        document_name: str,
        download_dir: Path
    ) -> List[Dict[str, Any]]:
        """
        Complete pipeline: download, extract, chunk, and embed.
        
        Args:
            pdf_url: URL to download PDF from
            document_name: Name for the document
            download_dir: Directory to save downloaded PDFs
            
        Returns:
            List of chunks with embeddings and metadata
        """
        # Download PDF
        pdf_path = download_dir / f"{document_name}.pdf"
        if not pdf_path.exists():
            self.download_pdf(pdf_url, pdf_path)
        else:
            logger.info(f"Using existing PDF at {pdf_path}")
        
        # Extract text
        pages = self.extract_text_from_pdf(pdf_path)
        
        # Chunk text
        chunks = self.chunk_text(pages, document_name)
        
        # Generate embeddings
        chunks_with_embeddings = self.generate_embeddings(chunks)
        
        return chunks_with_embeddings
