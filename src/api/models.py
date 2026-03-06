"""Pydantic models for API requests and responses."""

from typing import Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Request model for query endpoint."""
    
    query: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="User query for the agent"
    )
    session_id: Optional[str] = Field(
        None,
        description="Optional session identifier for tracking"
    )


class HealthResponse(BaseModel):
    """Response model for health check endpoint."""
    
    status: str = Field(..., description="Health status")
    timestamp: datetime = Field(..., description="Current timestamp")
    version: str = Field(..., description="API version")


class StreamEvent(BaseModel):
    """Model for streaming events."""
    
    type: str = Field(..., description="Event type: token, tool_call, tool_result, content, final, error")
    content: Optional[str] = Field(None, description="Event content")
    data: Optional[Dict[str, Any]] = Field(None, description="Additional event data")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")


class ErrorResponse(BaseModel):
    """Response model for errors."""
    
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    request_id: Optional[str] = Field(None, description="Request identifier for tracking")
