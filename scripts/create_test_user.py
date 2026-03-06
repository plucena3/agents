"""Script to create a test user in Cognito User Pool."""

import os
import sys
import argparse
import logging
import json
from pathlib import Path
import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()


def get_user_pool_id():
    """Get User Pool ID from Terraform outputs."""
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
        return outputs.get("cognito_user_pool_id", {}).get("value")
    except Exception as e:
        logger.warning(f"Could not get User Pool ID from Terraform: {e}")
        return None


def create_user(user_pool_id: str, username: str, email: str, password: str, auto_confirm: bool = True):
    """Create a user in Cognito User Pool."""
    client = boto3.client('cognito-idp')
    
    try:
        # Create user
        response = client.admin_create_user(
            UserPoolId=user_pool_id,
            Username=username,
            UserAttributes=[
                {'Name': 'email', 'Value': email},
                {'Name': 'email_verified', 'Value': 'true'}
            ],
            TemporaryPassword=password,
            MessageAction='SUPPRESS'  # Don't send email
        )
        logger.info(f"✓ Created user: {username}")
        
        # Set permanent password
        client.admin_set_user_password(
            UserPoolId=user_pool_id,
            Username=username,
            Password=password,
            Permanent=True
        )
        logger.info(f"✓ Set permanent password for: {username}")
        
        # Confirm user if requested
        if auto_confirm:
            client.admin_confirm_sign_up(
                UserPoolId=user_pool_id,
                Username=username
            )
            logger.info(f"✓ Confirmed user: {username}")
        
        return True
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'UsernameExistsException':
            logger.warning(f"User {username} already exists")
            
            # Try to update password
            try:
                client.admin_set_user_password(
                    UserPoolId=user_pool_id,
                    Username=username,
                    Password=password,
                    Permanent=True
                )
                logger.info(f"✓ Updated password for existing user: {username}")
                return True
            except ClientError as update_error:
                logger.error(f"Failed to update password: {update_error}")
                return False
        else:
            logger.error(f"Failed to create user: {e}")
            return False


def test_authentication(user_pool_id: str, client_id: str, username: str, password: str):
    """Test user authentication."""
    client = boto3.client('cognito-idp')
    
    try:
        response = client.admin_initiate_auth(
            UserPoolId=user_pool_id,
            ClientId=client_id,
            AuthFlow='ADMIN_NO_SRP_AUTH',
            AuthParameters={
                'USERNAME': username,
                'PASSWORD': password
            }
        )
        
        if 'AuthenticationResult' in response:
            token = response['AuthenticationResult']['IdToken']
            logger.info(f"✓ Authentication successful")
            logger.info(f"Token (first 50 chars): {token[:50]}...")
            return True
        else:
            logger.warning("Authentication returned unexpected response")
            return False
            
    except ClientError as e:
        logger.error(f"Authentication failed: {e}")
        return False


def get_client_id(user_pool_id: str):
    """Get the first app client ID for the user pool."""
    client = boto3.client('cognito-idp')
    
    try:
        response = client.list_user_pool_clients(
            UserPoolId=user_pool_id,
            MaxResults=1
        )
        
        if response['UserPoolClients']:
            return response['UserPoolClients'][0]['ClientId']
        else:
            logger.warning("No app clients found for user pool")
            return None
            
    except ClientError as e:
        logger.error(f"Failed to get client ID: {e}")
        return None


def main():
    """Main script."""
    parser = argparse.ArgumentParser(description="Create test user in Cognito")
    parser.add_argument("--user-pool-id", help="Cognito User Pool ID")
    parser.add_argument("--username", default="testuser", help="Username (default: testuser)")
    parser.add_argument("--email", default="test@example.com", help="Email (default: test@example.com)")
    parser.add_argument("--password", default="TestPassword123!", help="Password (default: TestPassword123!)")
    parser.add_argument("--no-confirm", action="store_true", help="Don't auto-confirm user")
    parser.add_argument("--test-auth", action="store_true", help="Test authentication after creation")
    args = parser.parse_args()
    
    # Get User Pool ID
    user_pool_id = args.user_pool_id or get_user_pool_id()
    if not user_pool_id:
        logger.error("User Pool ID not provided and could not be auto-detected")
        logger.error("Use --user-pool-id flag or run from project with Terraform outputs")
        sys.exit(1)
    
    logger.info(f"Using User Pool ID: {user_pool_id}")
    
    # Create user
    success = create_user(
        user_pool_id=user_pool_id,
        username=args.username,
        email=args.email,
        password=args.password,
        auto_confirm=not args.no_confirm
    )
    
    if not success:
        sys.exit(1)
    
    # Test authentication if requested
    if args.test_auth:
        logger.info("Testing authentication...")
        client_id = get_client_id(user_pool_id)
        if client_id:
            test_authentication(user_pool_id, client_id, args.username, args.password)
        else:
            logger.warning("Could not test authentication (no client ID)")
    
    logger.info("✓ User creation complete")
    logger.info(f"  Username: {args.username}")
    logger.info(f"  Password: {args.password}")


if __name__ == "__main__":
    main()
