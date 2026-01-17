"""Centralized error handling."""
import uuid
from typing import Optional
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.core.logging import get_logger, generate_correlation_id
from app.models.schemas.error import ErrorResponse, ErrorDetail

logger = get_logger(__name__)


def create_error_response(
    code: str,
    message: str,
    status_code: int,
    details: Optional[dict] = None,
    correlation_id: Optional[str] = None
) -> JSONResponse:
    """Create standardized error response."""
    if not correlation_id:
        correlation_id = generate_correlation_id()
    
    error_detail = ErrorDetail(
        code=code,
        message=message,
        details=details,
        correlation_id=correlation_id
    )
    
    error_response = ErrorResponse(error=error_detail)
    
    return JSONResponse(
        status_code=status_code,
        content=error_response.dict()
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
) -> JSONResponse:
    """Handle request validation errors."""
    correlation_id = generate_correlation_id()
    
    logger.warning(
        "Validation error",
        extra_fields={
            "correlation_id": correlation_id,
            "errors": exc.errors()
        }
    )
    
    return create_error_response(
        code="VALIDATION_ERROR",
        message="Invalid request data",
        status_code=status.HTTP_400_BAD_REQUEST,
        details={"validation_errors": exc.errors()},
        correlation_id=correlation_id
    )


async def database_exception_handler(
    request: Request,
    exc: SQLAlchemyError
) -> JSONResponse:
    """Handle database errors."""
    correlation_id = generate_correlation_id()
    
    logger.error(
        "Database error",
        extra_fields={"correlation_id": correlation_id},
        exc_info=exc
    )
    
    return create_error_response(
        code="DATABASE_ERROR",
        message="Database operation failed",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        correlation_id=correlation_id
    )


async def service_unavailable_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """Handle service unavailable errors."""
    from app.exceptions.service import ServiceUnavailableError
    
    if not isinstance(exc, ServiceUnavailableError):
        raise TypeError(f"Expected ServiceUnavailableError, got {type(exc)}")
    
    correlation_id = generate_correlation_id()
    
    logger.error(
        f"Service unavailable: {exc.service_name}",
        extra_fields={
            "correlation_id": correlation_id,
            "service_name": exc.service_name,
            "reason": exc.reason
        }
    )
    
    return create_error_response(
        code="SERVICE_UNAVAILABLE",
        message=str(exc),
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        details={
            "service_name": exc.service_name,
            "reason": exc.reason
        },
        correlation_id=correlation_id
    )


async def generic_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """Handle unexpected exceptions."""
    correlation_id = generate_correlation_id()
    
    logger.error(
        "Unexpected error",
        extra_fields={"correlation_id": correlation_id},
        exc_info=exc
    )
    
    return create_error_response(
        code="INTERNAL_ERROR",
        message="An unexpected error occurred",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        correlation_id=correlation_id
    )

