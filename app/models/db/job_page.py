"""Job page database model."""
import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum
from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, Index, JSON
from sqlalchemy.dialects.postgresql import UUID, ENUM
from app.models.db.base import Base


class PageStatus(PyEnum):
    """Page status enumeration."""
    SUCCESS = "success"
    FAILED = "failed"


class JobPage(Base):
    """Job page model for tracking page-level processing."""
    
    __tablename__ = "job_pages"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False)
    status = Column(
        ENUM(
            "success", "failed",
            name="pagestatus",
            create_type=False,
            native_enum=True
        ),
        nullable=False
    )
    confidence_score = Column(Float, nullable=True)
    error_details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
    __table_args__ = (
        Index("idx_job_pages_job_page", "job_id", "page_number"),
    )

