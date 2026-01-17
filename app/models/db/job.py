"""Job database model."""
import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Index, JSON
from sqlalchemy.dialects.postgresql import UUID, ENUM
from sqlalchemy.orm import relationship
from app.models.db.base import Base


class JobStatus(PyEnum):
    """Job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REPLACED = "replaced"


class Job(Base):
    """Job model for tracking asynchronous processing."""
    
    __tablename__ = "jobs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    status = Column(
        ENUM(
            "pending", "processing", "completed", "failed", "replaced",
            name="jobstatus",
            create_type=False,
            native_enum=True
        ),
        nullable=False,
        default=JobStatus.PENDING.value,
        index=True
    )
    provider_used = Column(String(50), nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    error_details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    document = relationship("Document", backref="jobs")
    result = relationship("JobResult", backref="job", uselist=False)
    pages = relationship("JobPage", backref="job", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_jobs_user_status", "user_id", "status"),
        Index("idx_jobs_document_status", "document_id", "status"),
    )

