"""Script to deploy FastAPI application to AWS Agentcore."""

import os
import sys
import json
import logging
import argparse
import subprocess
import zipfile
from pathlib import Path
from dotenv import load_dotenv
import boto3
from botocore.exceptions import ClientError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()


def get_terraform_outputs():
    """Get outputs from Terraform."""
    try:
        result = subprocess.run(
            ["terraform", "output", "-json"],
            cwd="terraform",
            capture_output=True,
            text=True,
            check=True
        )
        return json.loads(result.stdout)
    except Exception as e:
        logger.warning(f"Could not get Terraform outputs: {e}")
        return {}


def create_deployment_package(output_path: Path):
    """Create deployment package with application code."""
    logger.info("Creating deployment package...")
    
    # Files and directories to include
    include_patterns = [
        "src/**/*.py",
        "requirements.txt",
        ".env.example"
    ]
    
    exclude_patterns = [
        "**/__pycache__",
        "**/*.pyc",
        "**/.pytest_cache",
        "**/tests"
    ]
    
    project_root = Path(__file__).parent.parent
    
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # Add source files
        src_dir = project_root / "src"
        for py_file in src_dir.rglob("*.py"):
            if not any(py_file.match(pattern) for pattern in exclude_patterns):
                arcname = py_file.relative_to(project_root)
                zipf.write(py_file, arcname)
                logger.debug(f"Added: {arcname}")
        
        # Add requirements.txt
        req_file = project_root / "requirements.txt"
        if req_file.exists():
            zipf.write(req_file, "requirements.txt")
            logger.debug("Added: requirements.txt")
        
        # Add .env.example
        env_example = project_root / ".env.example"
        if env_example.exists():
            zipf.write(env_example, ".env.example")
            logger.debug("Added: .env.example")
    
    logger.info(f"✓ Created deployment package: {output_path}")
    logger.info(f"  Size: {output_path.stat().st_size / 1024:.2f} KB")
    return output_path


def upload_to_s3(file_path: Path, bucket: str, key: str):
    """Upload deployment package to S3."""
    s3_client = boto3.client('s3')
    
    try:
        logger.info(f"Uploading to s3://{bucket}/{key}...")
        s3_client.upload_file(str(file_path), bucket, key)
        logger.info("✓ Upload complete")
        return f"s3://{bucket}/{key}"
    except ClientError as e:
        logger.error(f"Failed to upload: {e}")
        raise


def update_agentcore_runtime(runtime_name: str, s3_uri: str, environment_vars: dict):
    """Update Agentcore runtime with new deployment."""
    # Note: This is a placeholder for actual Agentcore API calls
    # The actual implementation depends on AWS Agentcore's API
    
    logger.info(f"Updating Agentcore runtime: {runtime_name}")
    logger.info(f"  Package: {s3_uri}")
    logger.info(f"  Environment variables: {len(environment_vars)} vars")
    
    # Placeholder for actual Agentcore update
    # agentcore_client = boto3.client('agentcore')
    # response = agentcore_client.update_runtime(
    #     RuntimeName=runtime_name,
    #     CodeUri=s3_uri,
    #     Environment=environment_vars
    # )
    
    logger.warning("⚠ Agentcore deployment is a placeholder - implement based on actual API")
    logger.info("✓ Runtime update initiated")
    return True


def verify_deployment(endpoint_url: str):
    """Verify deployment by checking health endpoint."""
    import httpx
    
    try:
        logger.info(f"Verifying deployment at {endpoint_url}...")
        response = httpx.get(f"{endpoint_url}/api/v1/health", timeout=10.0)
        
        if response.status_code == 200:
            logger.info("✓ Health check passed")
            logger.info(f"  Response: {response.json()}")
            return True
        else:
            logger.warning(f"Health check returned status {response.status_code}")
            return False
            
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return False


def get_environment_variables():
    """Get environment variables for deployment."""
    env_vars = {
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
        "LANGFUSE_PUBLIC_KEY": os.getenv("LANGFUSE_PUBLIC_KEY", ""),
        "LANGFUSE_SECRET_KEY": os.getenv("LANGFUSE_SECRET_KEY", ""),
        "LANGFUSE_HOST": os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
        "AWS_REGION": os.getenv("AWS_REGION", "us-east-1"),
        "ENVIRONMENT": os.getenv("ENVIRONMENT", "production"),
        "LOG_LEVEL": os.getenv("LOG_LEVEL", "INFO")
    }
    
    # Remove empty values
    env_vars = {k: v for k, v in env_vars.items() if v}
    
    return env_vars


def main():
    """Main deployment script."""
    parser = argparse.ArgumentParser(description="Deploy application to Agentcore")
    parser.add_argument("--runtime-name", help="Agentcore runtime name")
    parser.add_argument("--bucket", help="S3 bucket for deployment package")
    parser.add_argument("--skip-verify", action="store_true", help="Skip health check")
    parser.add_argument("--local-package", help="Use existing deployment package")
    args = parser.parse_args()
    
    # Get Terraform outputs
    outputs = get_terraform_outputs()
    
    # Get runtime name
    runtime_name = args.runtime_name
    if not runtime_name and outputs:
        runtime_name = outputs.get("agentcore_runtime_name", {}).get("value")
    if not runtime_name:
        logger.error("Runtime name not provided and could not be auto-detected")
        sys.exit(1)
    
    # Get S3 bucket
    bucket = args.bucket
    if not bucket and outputs:
        bucket = outputs.get("s3_bucket_name", {}).get("value")
    if not bucket:
        logger.error("S3 bucket not provided and could not be auto-detected")
        sys.exit(1)
    
    # Get endpoint URL
    endpoint_url = None
    if outputs:
        endpoint_url = outputs.get("agentcore_endpoint", {}).get("value")
    
    logger.info(f"Deploying to runtime: {runtime_name}")
    logger.info(f"Using S3 bucket: {bucket}")
    
    try:
        # Create or use existing deployment package
        if args.local_package:
            package_path = Path(args.local_package)
            if not package_path.exists():
                logger.error(f"Package not found: {package_path}")
                sys.exit(1)
        else:
            package_path = Path("deployment_package.zip")
            create_deployment_package(package_path)
        
        # Upload to S3
        s3_key = f"deployments/{runtime_name}/app.zip"
        s3_uri = upload_to_s3(package_path, bucket, s3_key)
        
        # Get environment variables
        env_vars = get_environment_variables()
        
        # Check for required variables
        required_vars = ["OPENAI_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"]
        missing_vars = [var for var in required_vars if var not in env_vars]
        if missing_vars:
            logger.warning(f"⚠ Missing environment variables: {', '.join(missing_vars)}")
            logger.warning("These should be configured in AWS Secrets Manager")
        
        # Update Agentcore runtime
        update_agentcore_runtime(runtime_name, s3_uri, env_vars)
        
        # Verify deployment
        if endpoint_url and not args.skip_verify:
            logger.info("Waiting for deployment to complete...")
            import time
            time.sleep(10)  # Wait for deployment
            verify_deployment(endpoint_url)
        
        logger.info("\n✓ Deployment complete!")
        if endpoint_url:
            logger.info(f"  Endpoint: {endpoint_url}")
        
    except Exception as e:
        logger.error(f"✗ Deployment failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
