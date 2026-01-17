"""Storage usage endpoint."""
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_authorization_header, extract_user_id_from_token
from app.repositories.documents import DocumentRepository
from app.models.schemas.storage import StorageUsageResponse, StorageInfo, DocumentInfo
from app.core.config import settings

router = APIRouter()


@router.get("/users/{user_id}/storage", response_model=StorageUsageResponse)
async def get_storage_usage(
    user_id: str,
    authorization: str = None,
    db: AsyncSession = Depends(get_db)
):
    """Get storage usage and quota for a user."""
    # Validate authentication
    token = get_authorization_header(authorization)
    authenticated_user_id = extract_user_id_from_token(token)
    
    if not authenticated_user_id or authenticated_user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user_uuid = uuid.UUID(user_id)
    
    # Get storage stats
    doc_repo = DocumentRepository(db)
    total_bytes, document_count = await doc_repo.get_user_storage_stats(user_uuid)
    
    # Default quotas (should come from user service)
    storage_quota = 1 * 1024 * 1024 * 1024  # 1 GB
    document_quota = 100
    
    return StorageUsageResponse(
        storage=StorageInfo(
            total_storage_used_bytes=total_bytes,
            storage_quota_bytes=storage_quota,
            remaining_quota_bytes=max(0, storage_quota - total_bytes)
        ),
        documents=DocumentInfo(
            document_count=document_count,
            document_quota=document_quota,
            remaining_document_quota=max(0, document_quota - document_count)
        )
    )

