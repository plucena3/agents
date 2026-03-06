"""Script to process documents and upload to S3 for production deployment."""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from dotenv import load_dotenv
import boto3
from botocore.exceptions import ClientError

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

# Document URLs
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


def get_s3_bucket_name():
    """Get S3 bucket name from Terraform outputs."""
    try:
        import subprocess
        result = subprocess.run(
            ["terraform", "output", "-json"],
            cwd="terraform",
            capture_output=True,
            text=True,
            check=True
        )
        outputs = json.loads(result.stdout)
        return outputs.get("s3_bucket_name", {}).get("value")
    except Exception as e:
        logger.warning(f"Could not get bucket from Terraform: {e}")
        return os.getenv("S3_BUCKET_NAME")


def upload_to_s3(local_path: Path, s3_bucket: str, s3_key: str):
    """Upload file to S3."""
    s3_client = boto3.client('s3')
    try:
        s3_client.upload_file(str(local_path), s3_bucket, s3_key)
        logger.info(f"Uploaded {local_path.name} to s3://{s3_bucket}/{s3_key}")
        return True
    except ClientError as e:
        logger.error(f"Failed to upload {local_path.name}: {e}")
        return False


def upload_vector_store(vector_store_dir: Path, s3_bucket: str):
    """Upload vector store files to S3."""
    s3_client = boto3.client('s3')
    uploaded_count = 0
    
    for file_path in vector_store_dir.rglob("*"):
        if file_path.is_file():
            relative_path = file_path.relative_to(vector_store_dir)
            s3_key = f"vector_store/{relative_path}"
            try:
                s3_client.upload_file(str(file_path), s3_bucket, s3_key)
                uploaded_count += 1
            except ClientError as e:
                logger.error(f"Failed to upload {file_path}: {e}")
    
    logger.info(f"Uploaded {uploaded_count} vector store files")
    return uploaded_count > 0


def main():
    """Main deployment pipeline."""
    parser = argparse.ArgumentParser(description="Process and upload documents to S3")
    parser.add_argument("--bucket", help="S3 bucket name (overrides auto-detection)")
    parser.add_argument("--force", action="store_true", help="Force reprocessing")
    parser.add_argument("--local-only", action="store_true", help="Process locally without S3 upload")
    args = parser.parse_args()
    
    # Get OpenAI API key
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        logger.error("OPENAI_API_KEY not found in environment variables")
        sys.exit(1)
    
    # Get S3 bucket
    s3_bucket = args.bucket or get_s3_bucket_name()
    if not s3_bucket and not args.local_only:
        logger.error("S3 bucket name not provided and could not be auto-detected")
        logger.error("Use --bucket flag or set S3_BUCKET_NAME environment variable")
        sys.exit(1)
    
    # Initialize components
    download_dir = Path("./data/documents")
    download_dir.mkdir(parents=True, exist_ok=True)
    
    vector_store_dir = Path("./data/chroma")
    
    processor = DocumentProcessor(openai_api_key=openai_api_key)
    vector_store = VectorStore(persist_directory=str(vector_store_dir))
    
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
            
            # Upload PDF to S3 if not local-only
            if not args.local_only:
                pdf_path = download_dir / f"{doc['name']}.pdf"
                if pdf_path.exists():
                    upload_to_s3(pdf_path, s3_bucket, f"documents/{doc['name']}.pdf")
        
        except Exception as e:
            logger.error(f"Failed to process {doc['name']}: {e}")
            continue
    
    # Add all chunks to vector store
    if all_chunks:
        vector_store.add_documents(all_chunks)
        stats = vector_store.get_collection_stats()
        logger.info(f"Processed {stats['total_chunks']} total chunks")
        
        # Upload vector store to S3
        if not args.local_only:
            logger.info("Uploading vector store to S3...")
            if upload_vector_store(vector_store_dir, s3_bucket):
                logger.info("✓ Document deployment complete")
            else:
                logger.error("✗ Failed to upload vector store")
                sys.exit(1)
        else:
            logger.info("✓ Local processing complete (skipped S3 upload)")
    else:
        logger.warning("No chunks were processed")
        sys.exit(1)


if __name__ == "__main__":
    main()
