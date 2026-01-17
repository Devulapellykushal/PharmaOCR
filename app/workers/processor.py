"""Background job processor."""
import asyncio
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.logging import get_logger
from app.repositories.jobs import JobRepository
from app.services.jobs import JobOrchestrationService
from app.services.storage.base import get_storage_backend

logger = get_logger(__name__)


class JobProcessor:
    """Background worker for processing OCR jobs."""
    
    def __init__(self):
        """Initialize job processor."""
        self.running = False
        self.task: Optional[asyncio.Task] = None
    
    async def start(self) -> None:
        """Start the job processor."""
        if self.running:
            return
        
        self.running = True
        self.task = asyncio.create_task(self._process_loop())
        logger.info("Job processor started")
    
    async def stop(self, grace_period: int = 30) -> None:
        """Stop the job processor gracefully."""
        if not self.running:
            return
        
        logger.info(f"Stopping job processor (grace period: {grace_period}s)")
        self.running = False
        
        if self.task:
            try:
                await asyncio.wait_for(self.task, timeout=grace_period)
            except asyncio.TimeoutError:
                logger.warning("Job processor stopped after grace period")
                self.task.cancel()
    
    async def _process_loop(self) -> None:
        """Main processing loop."""
        while self.running:
            try:
                async with AsyncSessionLocal() as session:
                    job_repo = JobRepository(session)
                    pending_jobs = await job_repo.get_pending_jobs(limit=5)
                    
                    if not pending_jobs:
                        await asyncio.sleep(1)  # Wait before checking again
                        continue
                    
                    storage_backend = get_storage_backend()
                    orchestration_service = JobOrchestrationService(session, storage_backend)
                    
                    # Process jobs concurrently
                    tasks = [
                        orchestration_service.process_job(job.id)
                        for job in pending_jobs
                    ]
                    await asyncio.gather(*tasks, return_exceptions=True)
                    
            except Exception as e:
                logger.error("Error in job processing loop", exc_info=e)
                await asyncio.sleep(5)  # Wait before retrying

