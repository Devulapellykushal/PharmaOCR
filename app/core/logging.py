"""Structured logging configuration."""
import json
import logging
import sys
from typing import Any, Dict, Optional
from uuid import uuid4


class JSONEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles NumPy types and other non-serializable objects."""
    
    def default(self, obj):
        """Convert non-serializable objects to JSON-serializable types."""
        # Handle NumPy types
        if hasattr(obj, 'dtype'):
            # NumPy scalar types
            if hasattr(obj, 'item'):
                return obj.item()
            # NumPy arrays
            return obj.tolist()
        
        # Handle NumPy bool_ directly (fallback)
        type_name = type(obj).__name__
        if type_name == 'bool_':
            return bool(obj)
        if type_name in ('int_', 'intc', 'intp', 'int8', 'int16', 'int32', 'int64'):
            return int(obj)
        if type_name in ('float_', 'float16', 'float32', 'float64'):
            return float(obj)
        
        # Handle other non-serializable types
        return super().default(obj)


class LoggerAdapter(logging.LoggerAdapter):
    """Custom logger adapter that handles extra_fields parameter."""
    
    def process(self, msg, kwargs):
        """Process log message and convert extra_fields to extra."""
        if "extra_fields" in kwargs:
            extra_fields = kwargs.pop("extra_fields")
            # Use extra parameter to pass extra_fields to LogRecord
            kwargs.setdefault("extra", {})["extra_fields"] = extra_fields
        return msg, kwargs
    
    def info(self, msg: str, *args, **kwargs):
        """Override info to handle extra_fields."""
        msg, kwargs = self.process(msg, kwargs)
        self.logger.info(msg, *args, **kwargs)
    
    def debug(self, msg: str, *args, **kwargs):
        """Override debug to handle extra_fields."""
        msg, kwargs = self.process(msg, kwargs)
        self.logger.debug(msg, *args, **kwargs)
    
    def warning(self, msg: str, *args, **kwargs):
        """Override warning to handle extra_fields."""
        msg, kwargs = self.process(msg, kwargs)
        self.logger.warning(msg, *args, **kwargs)
    
    def error(self, msg: str, *args, **kwargs):
        """Override error to handle extra_fields."""
        msg, kwargs = self.process(msg, kwargs)
        self.logger.error(msg, *args, **kwargs)
    
    def exception(self, msg: str, *args, exc_info=True, **kwargs):
        """Override exception to handle extra_fields."""
        msg, kwargs = self.process(msg, kwargs)
        self.logger.exception(msg, *args, exc_info=exc_info, **kwargs)
    
    def critical(self, msg: str, *args, **kwargs):
        """Override critical to handle extra_fields."""
        msg, kwargs = self.process(msg, kwargs)
        self.logger.critical(msg, *args, **kwargs)


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data: Dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add correlation ID if present
        if hasattr(record, "correlation_id"):
            log_data["correlation_id"] = record.correlation_id
        
        # Add job/document IDs if present
        if hasattr(record, "job_id"):
            log_data["job_id"] = record.job_id
        if hasattr(record, "document_id"):
            log_data["document_id"] = record.document_id
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, "extra_fields"):
            log_data.update(record.extra_fields)
        
        # Use custom encoder to handle NumPy types and other non-serializable objects
        return json.dumps(log_data, cls=JSONEncoder, default=str)


def setup_logging(log_level: str = "INFO") -> None:
    """Configure application logging."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    root_logger.addHandler(handler)
    
    # Suppress noisy loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_logger(name: str) -> LoggerAdapter:
    """Get a logger instance with extra_fields support."""
    logger = logging.getLogger(name)
    return LoggerAdapter(logger, {})


def generate_correlation_id() -> str:
    """Generate a new correlation ID."""
    return str(uuid4())

