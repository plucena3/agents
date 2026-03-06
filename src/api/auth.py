"""Authentication middleware for Cognito JWT verification."""

import os
import logging
import time
from typing import Optional, Dict, Any
from functools import lru_cache

import requests
from jose import jwt, JWTError
from fastapi import Request, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

logger = logging.getLogger(__name__)

# Security scheme
security = HTTPBearer()


class CognitoJWTVerifier:
    """
    Verifies JWT tokens from AWS Cognito User Pool.
    
    Caches Cognito public keys for efficient token validation.
    """
    
    def __init__(self):
        """Initialize the verifier with Cognito configuration."""
        self.region = os.getenv("AWS_REGION", "us-east-1")
        self.user_pool_id = os.getenv("COGNITO_USER_POOL_ID")
        self.client_id = os.getenv("COGNITO_CLIENT_ID")
        
        if not self.user_pool_id:
            logger.warning("COGNITO_USER_POOL_ID not set - authentication will be disabled")
        
        self._keys_cache = None
        self._keys_cache_time = 0
        self._cache_ttl = 3600  # Cache keys for 1 hour
    
    @property
    def jwks_url(self) -> str:
        """Get the JWKS URL for the Cognito User Pool."""
        return (
            f"https://cognito-idp.{self.region}.amazonaws.com/"
            f"{self.user_pool_id}/.well-known/jwks.json"
        )
    
    def _get_public_keys(self) -> Dict[str, Any]:
        """
        Fetch and cache Cognito public keys.
        
        Returns:
            Dictionary of public keys indexed by kid
        """
        current_time = time.time()
        
        # Return cached keys if still valid
        if self._keys_cache and (current_time - self._keys_cache_time) < self._cache_ttl:
            return self._keys_cache
        
        try:
            # Fetch keys from Cognito
            response = requests.get(self.jwks_url, timeout=10)
            response.raise_for_status()
            
            keys_data = response.json()
            
            # Index keys by kid
            keys = {}
            for key in keys_data.get("keys", []):
                kid = key.get("kid")
                if kid:
                    keys[kid] = key
            
            # Update cache
            self._keys_cache = keys
            self._keys_cache_time = current_time
            
            logger.info(f"Fetched {len(keys)} public keys from Cognito")
            return keys
            
        except Exception as e:
            logger.error(f"Failed to fetch Cognito public keys: {e}")
            # Return cached keys if available, even if expired
            if self._keys_cache:
                logger.warning("Using expired cached keys")
                return self._keys_cache
            raise
    
    def verify_token(self, token: str) -> Dict[str, Any]:
        """
        Verify and decode a Cognito JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            Decoded token claims
            
        Raises:
            HTTPException: If token is invalid or expired
        """
        if not self.user_pool_id:
            # Authentication disabled - return mock claims
            logger.warning("Authentication disabled - returning mock user")
            return {
                "sub": "test-user-id",
                "cognito:username": "test-user",
                "email": "test@example.com"
            }
        
        try:
            # Get token header to find the key ID
            headers = jwt.get_unverified_headers(token)
            kid = headers.get("kid")
            
            if not kid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token missing key ID"
                )
            
            # Get public keys
            keys = self._get_public_keys()
            
            # Find the matching key
            key = keys.get(kid)
            if not key:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Public key not found for token"
                )
            
            # Verify and decode token
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                audience=self.client_id,
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_aud": True
                }
            )
            
            logger.info(f"Token verified for user: {claims.get('sub')}")
            return claims
            
        except JWTError as e:
            logger.warning(f"JWT verification failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid or expired token: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Token verification error: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token verification failed"
            )


# Global verifier instance
_verifier = None


def get_verifier() -> CognitoJWTVerifier:
    """Get or create the global JWT verifier instance."""
    global _verifier
    if _verifier is None:
        _verifier = CognitoJWTVerifier()
    return _verifier


async def verify_token_dependency(
    credentials: HTTPAuthorizationCredentials = None,
    request: Request = None
) -> Dict[str, Any]:
    """
    FastAPI dependency for token verification.
    
    Extracts and verifies the JWT token from the Authorization header.
    
    Args:
        credentials: HTTP authorization credentials
        request: FastAPI request object
        
    Returns:
        Decoded token claims
        
    Raises:
        HTTPException: If token is missing or invalid
    """
    # Check if authentication is required
    verifier = get_verifier()
    
    if not verifier.user_pool_id:
        # Authentication disabled
        return {
            "sub": "test-user-id",
            "cognito:username": "test-user"
        }
    
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization header",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    # Verify token
    claims = verifier.verify_token(credentials.credentials)
    
    # Store user_id in request state for logging
    if request:
        request.state.user_id = claims.get("sub", "unknown")
    
    return claims


async def auth_middleware(request: Request, call_next):
    """
    Middleware to extract and verify JWT tokens.
    
    This middleware runs for all requests and verifies authentication
    for protected endpoints.
    
    Args:
        request: FastAPI request
        call_next: Next middleware/handler in chain
        
    Returns:
        Response from next handler
    """
    # Skip authentication for health check
    if request.url.path == "/api/v1/health":
        return await call_next(request)
    
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        
        try:
            verifier = get_verifier()
            claims = verifier.verify_token(token)
            
            # Store user info in request state
            request.state.user_id = claims.get("sub", "unknown")
            request.state.username = claims.get("cognito:username", "unknown")
            request.state.claims = claims
            
        except HTTPException:
            # Let the exception propagate
            raise
        except Exception as e:
            logger.error(f"Authentication middleware error: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication failed"
            )
    else:
        # Check if authentication is required
        verifier = get_verifier()
        if verifier.user_pool_id:
            # Authentication required but not provided
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing authorization header",
                headers={"WWW-Authenticate": "Bearer"}
            )
        else:
            # Authentication disabled - set default user
            request.state.user_id = "test-user-id"
            request.state.username = "test-user"
    
    # Continue to next handler
    response = await call_next(request)
    return response
