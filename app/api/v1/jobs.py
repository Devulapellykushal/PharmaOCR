"""Job status endpoint."""
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.logging import get_logger, generate_correlation_id
from app.repositories.jobs import JobRepository
from app.repositories.results import JobResultRepository
from app.repositories.documents import DocumentRepository
from app.utils.ids import extract_uuid_from_id
from app.models.schemas.job import JobStatusResponse
from app.models.db.job import JobStatus

router = APIRouter()
logger = get_logger(__name__)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get job status and results."""
    correlation_id = generate_correlation_id()
    
    # Validate job ID format
    if not job_id.startswith("job_"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    
    job_uuid = uuid.UUID(extract_uuid_from_id(job_id))
    
    # Get job
    job_repo = JobRepository(db)
    job = await job_repo.get_by_id(job_uuid)
    
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    
    # Always fetch result data if it exists, regardless of status
    result_repo = JobResultRepository(db)
    result = await result_repo.get_by_job_id(job_uuid)
    
    # Build response with all required fields
    response_data = {
        "job_id": job_id,
        "document_id": f"doc_{job.document_id}",
        "status": job.status.value,
        "correlation_id": correlation_id,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }
    
    # Always include result data if available (regardless of status)
    if result:
        response_data["structured_message"] = result.structured_message
        response_data["processing_time_ms"] = result.processing_time_ms
        response_data["pages_processed"] = result.pages_processed
    
    # Include provider_used if available
    if job.provider_used:
        response_data["provider_used"] = job.provider_used
    
    # Add status-specific fields
    if job.status == JobStatus.PENDING.value:
        from app.utils.time import add_days, utc_now
        response_data["estimated_completion_time"] = add_days(utc_now(), 0)
    
    elif job.status == JobStatus.PROCESSING.value:
        response_data["progress_percentage"] = 50  # TODO: Calculate actual progress
        response_data["pages_total"] = 1
        response_data["current_step"] = "ocr"
    
    elif job.status == JobStatus.FAILED.value:
        response_data["error_code"] = "PROCESSING_FAILED"
        response_data["error_message"] = "Job processing failed"
        response_data["error_details"] = job.error_details
        response_data["retry_count"] = job.retry_count
    
    return JobStatusResponse(**response_data)

