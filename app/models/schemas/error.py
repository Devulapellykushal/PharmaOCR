"""Error response schemas."""
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Error detail structure."""
    
    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Client-safe error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
    correlation_id: str = Field(..., description="Correlation ID for debugging")


class ErrorResponse(BaseModel):
    """Standard error response format."""
    
    error: ErrorDetail

