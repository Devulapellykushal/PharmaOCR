"""Job repository for database operations."""
import uuid
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.models.db.job import Job, JobStatus


class JobRepository:
    """Repository for job database operations."""
    
    def __init__(self, session: AsyncSession):
        """Initialize repository with database session."""
        self.session = session
    
    async def create(
        self,
        document_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> Job:
        """Create a new job record."""
        job = Job(
            id=uuid.uuid4(),
            document_id=document_id,
            user_id=user_id,
            status=JobStatus.PENDING.value
        )
        self.session.add(job)
        await self.session.flush()
        return job
    
    async def get_by_id(self, job_id: uuid.UUID) -> Optional[Job]:
        """Get job by ID."""
        result = await self.session.execute(
            select(Job).where(Job.id == job_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_document_id(
        self,
        document_id: uuid.UUID
    ) -> Optional[Job]:
        """Get active job for a document."""
        result = await self.session.execute(
            select(Job).where(
                and_(
                    Job.document_id == document_id,
                    Job.status != JobStatus.REPLACED.value
                )
            ).order_by(Job.created_at.desc())
        )
        return result.scalar_one_or_none()
    
    async def get_pending_jobs(self, limit: int = 10) -> List[Job]:
        """Get pending jobs for processing."""
        result = await self.session.execute(
            select(Job)
            .where(Job.status == JobStatus.PENDING.value)
            .order_by(Job.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    async def update_status(
        self,
        job_id: uuid.UUID,
        status: JobStatus,
        provider_used: Optional[str] = None,
        error_details: Optional[dict] = None
    ) -> Optional[Job]:
        """Update job status."""
        job = await self.get_by_id(job_id)
        if not job:
            return None
        
        job.status = status.value
        if provider_used:
            job.provider_used = provider_used
        if error_details:
            job.error_details = error_details
        if status == JobStatus.COMPLETED:
            from app.utils.time import utc_now
            job.completed_at = utc_now()
        
        await self.session.flush()
        return job
    
    async def increment_retry_count(self, job_id: uuid.UUID) -> Optional[Job]:
        """Increment job retry count."""
        job = await self.get_by_id(job_id)
        if not job:
            return None
        
        job.retry_count += 1
        await self.session.flush()
        return job
    
    async def mark_replaced(
        self,
        document_id: uuid.UUID
    ) -> List[Job]:
        """Mark all pending/processing jobs for a document as replaced."""
        result = await self.session.execute(
            select(Job).where(
                and_(
                    Job.document_id == document_id,
                    Job.status.in_([JobStatus.PENDING.value, JobStatus.PROCESSING.value])
                )
            )
        )
        jobs = list(result.scalars().all())
        
        for job in jobs:
            job.status = JobStatus.REPLACED.value
        
        await self.session.flush()
        return jobs

