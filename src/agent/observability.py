"""Langfuse observability integration for agent tracing."""

import os
import logging
from typing import Optional
from langfuse.callback import CallbackHandler

logger = logging.getLogger(__name__)

# Global Langfuse handler instance
_langfuse_handler: Optional[CallbackHandler] = None


def get_langfuse_handler() -> Optional[CallbackHandler]:
    """
    Get or create the Langfuse callback handler.
    
    This handler captures LLM calls, tool invocations, and other agent events
    and sends them to Langfuse cloud for observability.
    
    Returns:
        CallbackHandler instance if configured, None otherwise
    """
    global _langfuse_handler
    
    if _langfuse_handler is None:
        # Get Langfuse credentials from environment
        public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
        secret_key = os.getenv("LANGFUSE_SECRET_KEY")
        host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
        
        if not public_key or not secret_key:
            logger.warning(
                "Langfuse credentials not found. "
                "Set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY to enable observability."
            )
            return None
        
        try:
            _langfuse_handler = CallbackHandler(
                public_key=public_key,
                secret_key=secret_key,
                host=host
            )
            logger.info("Initialized Langfuse callback handler")
        except Exception as e:
            logger.error(f"Failed to initialize Langfuse handler: {e}")
            return None
    
    return _langfuse_handler


def create_langfuse_config(
    session_id: str,
    user_id: str,
    metadata: Optional[dict] = None
) -> dict:
    """
    Create LangChain config with Langfuse callback handler.
    
    This config should be passed to agent execution methods to enable tracing.
    
    Args:
        session_id: Session identifier for grouping traces
        user_id: User identifier from authentication
        metadata: Additional metadata to include in traces
        
    Returns:
        Configuration dictionary for LangChain
    """
    handler = get_langfuse_handler()
    
    if handler is None:
        # Return empty config if Langfuse is not configured
        return {}
    
    # Prepare metadata
    trace_metadata = {
        "session_id": session_id,
        "user_id": user_id
    }
    if metadata:
        trace_metadata.update(metadata)
    
    # Create config with callback handler
    config = {
        "callbacks": [handler],
        "metadata": trace_metadata,
        "tags": ["stock-agent", f"user:{user_id}"]
    }
    
    return config


def flush_langfuse():
    """
    Flush any pending Langfuse traces.
    
    Call this before application shutdown to ensure all traces are sent.
    """
    global _langfuse_handler
    
    if _langfuse_handler is not None:
        try:
            _langfuse_handler.flush()
            logger.info("Flushed Langfuse traces")
        except Exception as e:
            logger.error(f"Error flushing Langfuse traces: {e}")
