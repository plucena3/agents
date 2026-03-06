"""Streaming response handler for Server-Sent Events."""

import logging
import asyncio
from typing import AsyncGenerator, Dict, Any
from datetime import datetime

from .models import StreamEvent
from ..agent.agent import stream_agent

logger = logging.getLogger(__name__)


async def create_sse_stream(
    query: str,
    session_id: str,
    user_id: str,
    request_id: str
) -> AsyncGenerator[str, None]:
    """
    Create a Server-Sent Events stream from agent responses.
    
    This function converts LangGraph astream() events into SSE format,
    filtering by event type and handling client disconnection gracefully.
    
    Args:
        query: User query
        session_id: Session identifier
        user_id: User identifier from authentication
        request_id: Request identifier for tracking
        
    Yields:
        SSE formatted strings (data: {json}\n\n)
    """
    logger.info(f"Starting SSE stream - request_id: {request_id}")
    
    try:
        # Track if we've sent any content
        has_content = False
        last_content = ""
        
        # Stream agent responses
        async for event in stream_agent(
            query=query,
            session_id=session_id,
            user_id=user_id
        ):
            event_type = event.get("type", "unknown")
            
            # Filter and process events by type
            if event_type == "tool_call":
                # Tool invocation event
                stream_event = StreamEvent(
                    type="tool_call",
                    content=f"Calling tool: {event.get('tool', 'unknown')}",
                    data={
                        "tool": event.get("tool"),
                        "args": event.get("args", {})
                    },
                    timestamp=datetime.utcnow()
                )
                
                sse_data = f"data: {stream_event.model_dump_json()}\n\n"
                logger.debug(f"Sending tool_call event: {event.get('tool')}")
                yield sse_data
                
            elif event_type == "tool_result":
                # Tool result event
                stream_event = StreamEvent(
                    type="tool_result",
                    content=f"Tool result received",
                    data={
                        "tool": event.get("tool"),
                        "result": event.get("result")
                    },
                    timestamp=datetime.utcnow()
                )
                
                sse_data = f"data: {stream_event.model_dump_json()}\n\n"
                logger.debug(f"Sending tool_result event: {event.get('tool')}")
                yield sse_data
                
            elif event_type == "content":
                # Content event (LLM generation or final response)
                content = event.get("content", "")
                
                if content and content != last_content:
                    # Send token event for streaming content
                    stream_event = StreamEvent(
                        type="token",
                        content=content,
                        timestamp=datetime.utcnow()
                    )
                    
                    sse_data = f"data: {stream_event.model_dump_json()}\n\n"
                    logger.debug(f"Sending token event: {len(content)} chars")
                    yield sse_data
                    
                    has_content = True
                    last_content = content
                    
            elif event_type == "token":
                # Individual token from LLM streaming
                stream_event = StreamEvent(
                    type="token",
                    content=event.get("content", ""),
                    timestamp=datetime.utcnow()
                )
                
                sse_data = f"data: {stream_event.model_dump_json()}\n\n"
                yield sse_data
                has_content = True
        
        # Send final event with complete response
        if has_content:
            final_event = StreamEvent(
                type="final",
                content=last_content,
                data={"request_id": request_id},
                timestamp=datetime.utcnow()
            )
            yield f"data: {final_event.model_dump_json()}\n\n"
        
        # Send done event
        done_event = StreamEvent(
            type="done",
            content="Stream complete",
            data={"request_id": request_id},
            timestamp=datetime.utcnow()
        )
        yield f"data: {done_event.model_dump_json()}\n\n"
        
        logger.info(f"SSE stream completed - request_id: {request_id}")
        
    except asyncio.CancelledError:
        # Client disconnected
        logger.info(f"SSE stream cancelled (client disconnected) - request_id: {request_id}")
        
        # Send cancellation event
        cancel_event = StreamEvent(
            type="cancelled",
            content="Stream cancelled by client",
            data={"request_id": request_id},
            timestamp=datetime.utcnow()
        )
        yield f"data: {cancel_event.model_dump_json()}\n\n"
        
    except Exception as e:
        # Error during streaming
        logger.exception(f"Error in SSE stream - request_id: {request_id}")
        
        # Send error event
        error_event = StreamEvent(
            type="error",
            content=str(e),
            data={
                "request_id": request_id,
                "error_type": type(e).__name__
            },
            timestamp=datetime.utcnow()
        )
        yield f"data: {error_event.model_dump_json()}\n\n"


async def handle_streaming_response(
    query: str,
    session_id: str,
    user_id: str,
    request_id: str
) -> AsyncGenerator[str, None]:
    """
    Handle streaming response with proper error handling and cleanup.
    
    This is a wrapper around create_sse_stream that ensures proper
    resource cleanup and error handling.
    
    Args:
        query: User query
        session_id: Session identifier
        user_id: User identifier
        request_id: Request identifier
        
    Yields:
        SSE formatted strings
    """
    try:
        async for event in create_sse_stream(query, session_id, user_id, request_id):
            yield event
    finally:
        # Cleanup resources
        logger.debug(f"Cleaning up streaming resources - request_id: {request_id}")
