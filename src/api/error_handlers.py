"""Global error handlers for FastAPI application."""

import logging
from typing import Union

from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from .models import ErrorResponse

logger = logging.getLogger(__name__)


async def validation_exception_handler(
    request: Request,
    exc: Union[RequestValidationError, ValidationError]
) -> JSONResponse:
    """
    Handle validation errors with 400 Bad Request.
    
    Args:
        request: FastAPI request
        exc: Validation exception
        
    Returns:
        JSON response with error details
    """
    request_id = getattr(request.state, "request_id", "unknown")
    
    # Extract validation errors
    errors = []
    if hasattr(exc, "errors"):
        for error in exc.errors():
            errors.append({
                "field": ".".join(str(loc) for loc in error.get("loc", [])),
                "message": error.get("msg", "Validation error"),
                "type": error.get("type", "unknown")
            })
    
    logger.warning(
        f"Validation error - request_id: {request_id}, errors: {errors}",
        extra={"request_id": request_id, "validation_errors": errors}
    )
    
    error_response = ErrorResponse(
        error="Validation error",
        detail=f"Invalid request: {len(errors)} validation error(s)",
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_response.model_dump()
    )


async def global_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """
    Handle all unhandled exceptions with 500 Internal Server Error.
    
    Args:
        request: FastAPI request
        exc: Exception
        
    Returns:
        JSON response with error message
    """
    request_id = getattr(request.state, "request_id", "unknown")
    user_id = getattr(request.state, "user_id", "unknown")
    
    logger.exception(
        f"Unhandled exception - request_id: {request_id}, user_id: {user_id}",
        extra={
            "request_id": request_id,
            "user_id": user_id,
            "exception_type": type(exc).__name__
        }
    )
    
    error_response = ErrorResponse(
        error="Internal server error",
        detail="An unexpected error occurred. Please try again later.",
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.model_dump()
    )


async def http_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """
    Handle HTTP exceptions (401, 403, 404, etc.).
    
    Args:
        request: FastAPI request
        exc: HTTP exception
        
    Returns:
        JSON response with error message
    """
    request_id = getattr(request.state, "request_id", "unknown")
    
    # Get status code and detail from exception
    status_code = getattr(exc, "status_code", status.HTTP_500_INTERNAL_SERVER_ERROR)
    detail = getattr(exc, "detail", str(exc))
    
    logger.warning(
        f"HTTP exception - request_id: {request_id}, status: {status_code}, detail: {detail}",
        extra={
            "request_id": request_id,
            "status_code": status_code
        }
    )
    
    error_response = ErrorResponse(
        error=f"HTTP {status_code}",
        detail=detail,
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status_code,
        content=error_response.model_dump()
    )
