# Knowledge Base Module

This module provides document processing and retrieval capabilities for the Stock Agent System.

## Components

### DocumentProcessor
Handles PDF download, text extraction, chunking, and embedding generation.

**Features:**
- Downloads PDFs from URLs
- Extracts text with page numbers using PyPDF2
- Chunks text into 500-1000 token segments with overlap
- Generates embeddings using OpenAI's text-embedding-3-small model

### VectorStore
Manages document storage and similarity search using ChromaDB.

**Features:**
- Persistent local storage
- Vector similarity search
- Metadata tracking (source, page numbers)
- Collection statistics

### KnowledgeBaseTools
Provides the search_knowledge_base tool for agent use.

**Features:**
- Query embedding generation
- Top-k similarity search
- Source attribution with page numbers
- Relevance scoring

## Usage

### Ingesting Documents

1. Set up environment variables:
```bash
export OPENAI_API_KEY=your-api-key
```

2. Update document URLs in `scripts/ingest_documents.py`

3. Run the ingestion script:
```bash
python scripts/ingest_documents.py
```

### Using the Search Tool

```python
from tools.knowledge_base_tools import search_knowledge_base

# Search for information
results = search_knowledge_base(
    query="What is Amazon's AI business strategy?",
    top_k=3
)

# Results include:
# - content: The text chunk
# - source: Document name
# - page: Page number
# - relevance_score: Similarity score (0-1)
```

## Data Storage

- **Documents**: `./data/documents/` - Downloaded PDFs
- **Vector Store**: `./data/chroma/` - ChromaDB persistent storage

## Configuration

- **Chunk Size**: 750 tokens (configurable)
- **Chunk Overlap**: 100 tokens (configurable)
- **Embedding Model**: text-embedding-3-small
- **Top-K Results**: 3 (default, configurable per query)
