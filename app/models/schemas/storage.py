"""Storage-related schemas."""
from pydantic import BaseModel, Field


class StorageInfo(BaseModel):
    """Storage quota information."""
    
    total_storage_used_bytes: int = Field(..., ge=0, description="Total storage used in bytes")
    storage_quota_bytes: int = Field(..., ge=0, description="Storage quota in bytes")
    remaining_quota_bytes: int = Field(..., ge=0, description="Remaining quota in bytes")


class DocumentInfo(BaseModel):
    """Document count information."""
    
    document_count: int = Field(..., ge=0, description="Number of active documents")
    document_quota: int = Field(..., ge=0, description="Maximum allowed documents")
    remaining_document_quota: int = Field(..., ge=0, description="Remaining document quota")


class StorageUsageResponse(BaseModel):
    """Storage usage response."""
    
    storage: StorageInfo = Field(..., description="Storage quota information")
    documents: DocumentInfo = Field(..., description="Document count information")

