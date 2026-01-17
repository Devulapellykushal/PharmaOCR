"""Job result database model."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.db.base import Base


class JobResult(Base):
    """Job result model for storing structured OCR output."""
    
    __tablename__ = "job_results"
    
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id"), primary_key=True)
    structured_message = Column(JSONB, nullable=False)
    processing_time_ms = Column(Integer, nullable=False)
    pages_processed = Column(Integer, nullable=False)
    pages_failed = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

