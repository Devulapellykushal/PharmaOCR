"""Document-related schemas."""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field


class DocumentUploadRequest(BaseModel):
    """Document upload request (multipart form data)."""
    
    file: bytes = Field(..., description="Document file")
    expected_languages: Optional[List[str]] = Field(None, description="Expected language codes")
    document_type: Optional[str] = Field(None, description="Document type hint")


class DocumentUploadResponse(BaseModel):
    """Document upload response."""
    
    document_id: str = Field(..., description="Document identifier")
    job_id: str = Field(..., description="Job identifier")
    status: str = Field(..., description="Initial job status")
    estimated_completion_time: datetime = Field(..., description="Estimated completion time")


class DocumentReplaceResponse(BaseModel):
    """Document replace response."""
    
    document_id: str = Field(..., description="Document identifier")
    job_id: str = Field(..., description="New job identifier")
    previous_job_id: Optional[str] = Field(None, description="Previous job identifier")
    status: str = Field(..., description="Initial job status")

