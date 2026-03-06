"""Script to download, process, and ingest financial documents into vector store."""

import os
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from knowledge_base.document_processor import DocumentProcessor
from knowledge_base.vector_store import VectorStore

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Document URLs (placeholder - user should provide actual URLs)
DOCUMENTS = [
    {
        "name": "amazon_2024_annual_report",
        "url": "https://example.com/amazon-2024-annual-report.pdf",
        "description": "Amazon 2024 Annual Report"
    },
    {
        "name": "amazon_q3_2025_earnings",
        "url": "https://example.com/amazon-q3-2025-earnings.pdf",
        "description": "Amazon Q3 2025 Earnings Release"
    },
    {
        "name": "amazon_q2_2025_earnings",
        "url": "https://example.com/amazon-q2-2025-earnings.pdf",
        "description": "Amazon Q2 2025 Earnings Release"
    }
]


def main():
    """Main ingestion pipeline."""
    # Get OpenAI API key
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        logger.error("OPENAI_API_KEY not found in environment variables")
        sys.exit(1)
    
    # Initialize components
    download_dir = Path("./data/documents")
    download_dir.mkdir(parents=True, exist_ok=True)
    
    processor = DocumentProcessor(openai_api_key=openai_api_key)
    vector_store = VectorStore(persist_directory="./data/chroma")
    
    # Process each document
    all_chunks = []
    for doc in DOCUMENTS:
        logger.info(f"Processing: {doc['description']}")
        try:
            chunks = processor.process_document(
                pdf_url=doc['url'],
                document_name=doc['name'],
                download_dir=download_dir
            )
            all_chunks.extend(chunks)
            logger.info(f"Processed {len(chunks)} chunks from {doc['name']}")
        except Exception as e:
            logger.error(f"Failed to process {doc['name']}: {e}")
            continue
    
    # Add all chunks to vector store
    if all_chunks:
        vector_store.add_documents(all_chunks)
        stats = vector_store.get_collection_stats()
        logger.info(f"Ingestion complete. Total chunks in store: {stats['total_chunks']}")
    else:
        logger.warning("No chunks were processed")


if __name__ == "__main__":
    main()
