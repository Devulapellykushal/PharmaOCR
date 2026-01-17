"""Job-related schemas."""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class ExtractedFields(BaseModel):
    """Dynamically extracted medical fields."""
    
    class Config:
        extra = "allow"  # Allow dynamic fields


class ConfidenceScores(BaseModel):
    """Confidence scores for OCR processing."""
    
    overall: float = Field(..., ge=0.0, le=1.0, description="Overall confidence score")
    pages: List[float] = Field(..., description="Per-page confidence scores")


class Metadata(BaseModel):
    """Processing metadata."""
    
    document_type: Optional[str] = Field(None, description="Detected document type")
    detected_languages: List[str] = Field(default_factory=list, description="Detected languages")
    confidence_scores: Optional[ConfidenceScores] = Field(None, description="Confidence scores")
    warnings: List[str] = Field(default_factory=list, description="Processing warnings")


class StructuredMessage(BaseModel):
    """Structured OCR output message."""
    
    paragraph_en: str = Field(..., description="Exact English translation paragraph")
    aicorrected: Optional[str] = Field(None, description="AI-enhanced and corrected version of paragraph_en with improved grammar, formatting, and OCR error corrections")
    extracted_fields: ExtractedFields = Field(..., description="Dynamically extracted fields")
    metadata: Metadata = Field(..., description="Processing metadata")


class JobStatus(str):
    """Job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REPLACED = "replaced"


class JobStatusResponse(BaseModel):
    """Job status response."""
    
    job_id: str = Field(..., description="Job identifier")
    document_id: str = Field(..., description="Document identifier")
    status: str = Field(..., description="Current job status")
    correlation_id: str = Field(..., description="Correlation ID")
    created_at: datetime = Field(..., description="Job creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    # Status-specific fields
    estimated_completion_time: Optional[datetime] = Field(None, description="Estimated completion (pending)")
    progress_percentage: Optional[int] = Field(None, ge=0, le=100, description="Progress percentage (processing)")
    pages_processed: Optional[int] = Field(None, description="Pages processed (processing/completed)")
    pages_total: Optional[int] = Field(None, description="Total pages (processing)")
    current_step: Optional[str] = Field(None, description="Current processing step (processing)")
    
    # Completed state fields
    structured_message: Optional[StructuredMessage] = Field(None, description="Structured output (completed)")
    processing_time_ms: Optional[int] = Field(None, description="Processing time in milliseconds (completed)")
    provider_used: Optional[str] = Field(None, description="OCR provider used (completed)")
    
    # Failed state fields
    error_code: Optional[str] = Field(None, description="Error code (failed)")
    error_message: Optional[str] = Field(None, description="Error message (failed)")
    error_details: Optional[Dict[str, Any]] = Field(None, description="Error details (failed)")
    retry_count: Optional[int] = Field(None, description="Retry count (failed)")

