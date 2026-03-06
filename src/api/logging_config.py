"""Structured logging configuration for CloudWatch compatibility."""

import logging
import json
import sys
from datetime import datetime
from typing import Any, Dict


class CloudWatchFormatter(logging.Formatter):
    """
    Custom formatter for CloudWatch-compatible structured logging.
    
    Outputs logs in JSON format with standard fields for CloudWatch ingestion.
    """
    
    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record as JSON.
        
        Args:
            record: Log record to format
            
        Returns:
            JSON formatted log string
        """
        # Base log structure
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add request_id if available
        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id
        
        # Add user_id if available
        if hasattr(record, "user_id"):
            log_data["user_id"] = record.user_id
        
        # Add session_id if available
        if hasattr(record, "session_id"):
            log_data["session_id"] = record.session_id
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, "extra_fields"):
            log_data.update(record.extra_fields)
        
        # Add source location
        log_data["source"] = {
            "file": record.pathname,
            "line": record.lineno,
            "function": record.funcName
        }
        
        return json.dumps(log_data)


def setup_logging(level: str = "INFO") -> None:
    """
    Configure structured logging for the application.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    # Get root logger
    root_logger = logging.getLogger()
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Set level
    log_level = getattr(logging, level.upper(), logging.INFO)
    root_logger.setLevel(log_level)
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    
    # Use CloudWatch formatter
    formatter = CloudWatchFormatter()
    console_handler.setFormatter(formatter)
    
    # Add handler to root logger
    root_logger.addHandler(console_handler)
    
    # Set levels for noisy libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


class LoggerAdapter(logging.LoggerAdapter):
    """
    Logger adapter that adds context fields to all log messages.
    
    Useful for adding request_id, user_id, etc. to logs within a request context.
    """
    
    def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple:
        """
        Process log message and add extra fields.
        
        Args:
            msg: Log message
            kwargs: Keyword arguments
            
        Returns:
            Tuple of (message, kwargs)
        """
        # Add extra fields from adapter
        if "extra" not in kwargs:
            kwargs["extra"] = {}
        
        kwargs["extra"].update(self.extra)
        
        return msg, kwargs


def get_logger_with_context(
    name: str,
    request_id: str = None,
    user_id: str = None,
    session_id: str = None
) -> LoggerAdapter:
    """
    Get a logger with context fields.
    
    Args:
        name: Logger name
        request_id: Request identifier
        user_id: User identifier
        session_id: Session identifier
        
    Returns:
        LoggerAdapter with context
    """
    logger = logging.getLogger(name)
    
    context = {}
    if request_id:
        context["request_id"] = request_id
    if user_id:
        context["user_id"] = user_id
    if session_id:
        context["session_id"] = session_id
    
    return LoggerAdapter(logger, context)
