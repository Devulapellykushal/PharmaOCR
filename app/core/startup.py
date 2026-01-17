"""Application startup and shutdown logic."""
import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI

from app.core.config import settings
from app.core.database import engine
from app.core.logging import setup_logging, get_logger
from app.services.storage.base import StorageBackend, get_storage_backend
from app.workers.processor import JobProcessor

logger = get_logger(__name__)


# Global storage backend instance
storage_backend: StorageBackend | None = None
job_processor: JobProcessor | None = None


async def startup_tasks() -> None:
    """Execute startup tasks."""
    global storage_backend, job_processor
    
    logger.info("Starting OCR service", extra_fields={"phase": "startup"})
    
    # Initialize storage backend
    storage_backend = get_storage_backend()
    await storage_backend.initialize()
    logger.info(
        "Storage backend initialized",
        extra_fields={"backend": settings.storage_backend}
    )
    
    # Initialize job processor
    job_processor = JobProcessor()
    asyncio.create_task(job_processor.start())
    logger.info("Job processor started")


async def shutdown_tasks() -> None:
    """Execute shutdown tasks."""
    global job_processor, storage_backend
    
    logger.info("Shutting down OCR service", extra_fields={"phase": "shutdown"})
    
    # Stop accepting new jobs
    if job_processor:
        await job_processor.stop(grace_period=settings.shutdown_grace_period_seconds)
    
    # Close storage backend
    if storage_backend:
        await storage_backend.close()
    
    # Close database connections
    await engine.dispose()
    
    logger.info("Shutdown complete")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context manager."""
    await startup_tasks()
    yield
    await shutdown_tasks()

