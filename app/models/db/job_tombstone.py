"""Job tombstone database model."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID
from app.models.db.base import Base


class JobTombstone(Base):
    """Job tombstone model for preserving audit records after deletion."""
    
    __tablename__ = "job_tombstones"
    
    job_id = Column(UUID(as_uuid=True), primary_key=True)
    final_status = Column(String(50), nullable=False)
    purge_timestamp = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
    __table_args__ = (
        Index("idx_tombstones_purge_time", "purge_timestamp"),
    )

