"""Job result repository for database operations."""
import uuid
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.db.job_result import JobResult


class JobResultRepository:
    """Repository for job result database operations."""
    
    def __init__(self, session: AsyncSession):
        """Initialize repository with database session."""
        self.session = session
    
    async def create(
        self,
        job_id: uuid.UUID,
        structured_message: Dict[str, Any],
        processing_time_ms: int,
        pages_processed: int,
        pages_failed: int = 0
    ) -> JobResult:
        """Create a new job result record."""
        result = JobResult(
            job_id=job_id,
            structured_message=structured_message,
            processing_time_ms=processing_time_ms,
            pages_processed=pages_processed,
            pages_failed=pages_failed
        )
        self.session.add(result)
        await self.session.flush()
        return result
    
    async def get_by_job_id(self, job_id: uuid.UUID) -> Optional[JobResult]:
        """Get job result by job ID."""
        result = await self.session.execute(
            select(JobResult).where(JobResult.job_id == job_id)
        )
        return result.scalar_one_or_none()
    
    async def delete(self, job_id: uuid.UUID) -> bool:
        """Delete a job result record."""
        result_obj = await self.get_by_job_id(job_id)
        if not result_obj:
            return False
        
        await self.session.delete(result_obj)
        await self.session.flush()
        return True

