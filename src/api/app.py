"""FastAPI application with core endpoints."""

import logging
import uuid
import os
from datetime import datetime
from typing import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError

from .models import QueryRequest, HealthResponse, StreamEvent
from .auth import auth_middleware
from .streaming import handle_streaming_response
from .logging_config import setup_logging
from .error_handlers import (
    validation_exception_handler,
    global_exception_handler,
    http_exception_handler
)
from ..agent.agent import stream_agent

# Setup structured logging
log_level = os.getenv("LOG_LEVEL", "INFO")
setup_logging(log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events."""
    logger.info("Starting FastAPI application")
    yield
    logger.info("Shutting down FastAPI application")


# Create FastAPI application
app = FastAPI(
    title="AWS Stock Agent API",
    description="AI agent for stock price information and financial document retrieval",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add authentication middleware
app.middleware("http")(auth_middleware)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """
    Middleware to add request_id to all requests.
    
    Args:
        request: FastAPI request
        call_next: Next middleware/handler
        
    Returns:
        Response with X-Request-ID header
    """
    # Generate or extract request ID
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    
    # Process request
    response = await call_next(request)
    
    # Add request ID to response headers
    response.headers["X-Request-ID"] = request_id
    
    return response


# Add exception handlers
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, global_exception_handler)


@app.get("/api/v1/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.
    
    Returns the current status of the API service.
    """
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow(),
        version="1.0.0"
    )


@app.post("/api/v1/query")
async def query_agent(
    request: QueryRequest,
    http_request: Request
):
    """
    Query endpoint with streaming response.
    
    Accepts a user query and streams the agent's response using Server-Sent Events.
    
    Args:
        request: Query request with user query and optional session_id
        http_request: FastAPI request object for accessing headers and state
        
    Returns:
        StreamingResponse with Server-Sent Events
    """
    # Get request ID from state (set by middleware)
    request_id = getattr(http_request.state, "request_id", str(uuid.uuid4()))
    
    # Get user_id from request state (set by auth middleware)
    user_id = getattr(http_request.state, "user_id", "anonymous")
    
    # Use provided session_id or generate one
    session_id = request.session_id or str(uuid.uuid4())
    
    logger.info(
        f"Query request - request_id: {request_id}, user_id: {user_id}, "
        f"session_id: {session_id}, query: {request.query}",
        extra={
            "request_id": request_id,
            "user_id": user_id,
            "session_id": session_id
        }
    )
    
    return StreamingResponse(
        handle_streaming_response(
            query=request.query,
            session_id=session_id,
            user_id=user_id,
            request_id=request_id
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Request-ID": request_id
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
