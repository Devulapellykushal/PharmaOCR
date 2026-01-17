"""Document repository for database operations."""
import uuid
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.db.document import Document


class DocumentRepository:
    """Repository for document database operations."""
    
    def __init__(self, session: AsyncSession):
        """Initialize repository with database session."""
        self.session = session
    
    async def create(
        self,
        user_id: uuid.UUID,
        original_filename: str,
        stored_filename: str,
        storage_path: str,
        file_size: int,
        file_hash: str,
        mime_type: str
    ) -> Document:
        """Create a new document record."""
        document = Document(
            id=uuid.uuid4(),
            user_id=user_id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=storage_path,
            file_size=file_size,
            file_hash=file_hash,
            mime_type=mime_type
        )
        self.session.add(document)
        await self.session.flush()
        return document
    
    async def get_by_id(self, document_id: uuid.UUID) -> Optional[Document]:
        """Get document by ID."""
        result = await self.session.execute(
            select(Document).where(Document.id == document_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_user_and_hash(
        self,
        user_id: uuid.UUID,
        file_hash: str
    ) -> Optional[Document]:
        """Get document by user ID and file hash (for duplicate detection)."""
        result = await self.session.execute(
            select(Document).where(
                Document.user_id == user_id,
                Document.file_hash == file_hash
            )
        )
        return result.scalar_one_or_none()
    
    async def get_user_storage_stats(
        self,
        user_id: uuid.UUID
    ) -> tuple[int, int]:
        """Get user storage statistics (total bytes, document count)."""
        result = await self.session.execute(
            select(
                func.sum(Document.file_size).label("total_bytes"),
                func.count(Document.id).label("document_count")
            ).where(Document.user_id == user_id)
        )
        row = result.first()
        total_bytes = row.total_bytes or 0
        document_count = row.document_count or 0
        return total_bytes, document_count
    
    async def delete(self, document_id: uuid.UUID) -> bool:
        """Delete a document record."""
        document = await self.get_by_id(document_id)
        if not document:
            return False
        
        await self.session.delete(document)
        await self.session.flush()
        return True

