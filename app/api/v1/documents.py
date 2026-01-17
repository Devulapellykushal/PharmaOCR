"""Document upload and replace endpoints."""
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_authorization_header, extract_user_id_from_token
from app.core.logging import get_logger, generate_correlation_id
from app.repositories.documents import DocumentRepository
from app.repositories.jobs import JobRepository
from app.services.jobs import JobOrchestrationService
from app.exceptions.service import ServiceUnavailableError
from app.services.storage.base import StorageBackend
from app.services.storage.base import get_storage_backend
from app.utils.ids import generate_document_id, generate_job_id, extract_uuid_from_id
from app.utils.hashing import calculate_file_hash, calculate_file_size
from app.utils.time import utc_now, add_days
from app.models.schemas.document import DocumentUploadResponse, DocumentReplaceResponse
from app.core.config import settings
from io import BytesIO

router = APIRouter()
logger = get_logger(__name__)


@router.post("/documents", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    expected_languages: Optional[str] = Form(None),
    document_type: Optional[str] = Form(None),
    authorization: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Upload a document for OCR processing."""
    correlation_id = generate_correlation_id()
    
    # Validate authentication
    token = get_authorization_header(authorization)
    user_id_str = extract_user_id_from_token(token)
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    user_id = uuid.UUID(user_id_str)
    
    # Check if OCR service is available
    storage_backend = get_storage_backend()
    try:
        # We perform a lightweight check by attempting to initialize the service
        # This will trigger the credentials check we added to JobOrchestrationService.__init__
        JobOrchestrationService(db, storage_backend)
    except ServiceUnavailableError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e)
        )
    
    # Validate file type
    allowed_types = ["application/pdf", "image/jpeg", "image/png", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type: {file.content_type}"
        )
    
    # Read file content
    file_content = await file.read()
    file_size = len(file_content)
    
    # Validate file size
    max_size = settings.max_pdf_size_mb * 1024 * 1024 if file.content_type == "application/pdf" else settings.max_image_size_mb * 1024 * 1024
    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds limit: {max_size / (1024*1024)}MB"
        )
    
    # Calculate hash
    file_hash = calculate_file_hash(BytesIO(file_content))
    
    # Check for duplicates
    doc_repo = DocumentRepository(db)
    existing_doc = await doc_repo.get_by_user_and_hash(user_id, file_hash)
    if existing_doc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Document already exists. Use replace endpoint to overwrite."
        )
    
    # Generate storage path
    doc_id = generate_document_id()
    doc_uuid = extract_uuid_from_id(doc_id)
    stored_filename = f"{doc_uuid}_{int(utc_now().timestamp())}.{file.filename.split('.')[-1]}"
    storage_path = stored_filename
    
    # Store file
    storage_backend = get_storage_backend()
    await storage_backend.store_file(
        BytesIO(file_content),
        storage_path,
        file.content_type
    )
    
    # Create document record
    try:
        document = await doc_repo.create(
            user_id=user_id,
            original_filename=file.filename,
            stored_filename=stored_filename,
            storage_path=storage_path,
            file_size=file_size,
            file_hash=file_hash,
            mime_type=file.content_type
        )
        
        # Create job
        job_repo = JobRepository(db)
        job = await job_repo.create(document.id, user_id)
        
        await db.commit()
        
        estimated_completion = add_days(utc_now(), 0)  # TODO: Calculate based on file size
        
        return DocumentUploadResponse(
            document_id=doc_id,
            job_id=f"job_{job.id}",
            status="pending",
            estimated_completion_time=estimated_completion
        )
        
    except Exception as e:
        await db.rollback()
        # Cleanup stored file
        await storage_backend.delete_file(storage_path)
        logger.error("Failed to create document", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process document upload"
        )


@router.post("/documents/{document_id}/replace", response_model=DocumentReplaceResponse, status_code=status.HTTP_201_CREATED)
async def replace_document(
    document_id: str,
    file: UploadFile = File(...),
    expected_languages: Optional[str] = Form(None),
    document_type: Optional[str] = Form(None),
    authorization: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Replace an existing document."""
    correlation_id = generate_correlation_id()
    
    # Validate document ID format
    if not document_id.startswith("doc_"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    
    doc_uuid = uuid.UUID(extract_uuid_from_id(document_id))
    
    # Validate authentication and authorization
    token = get_authorization_header(authorization)
    user_id_str = extract_user_id_from_token(token)
    if not user_id_str:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    
    user_id = uuid.UUID(user_id_str)
    
    # Check if OCR service is available
    storage_backend = get_storage_backend()
    try:
        # We perform a lightweight check by attempting to initialize the service
        JobOrchestrationService(db, storage_backend)
    except ServiceUnavailableError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e)
        )
    
    # Get existing document
    doc_repo = DocumentRepository(db)
    document = await doc_repo.get_by_id(doc_uuid)
    
    if not document or document.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    
    # Mark existing jobs as replaced
    job_repo = JobRepository(db)
    replaced_jobs = await job_repo.mark_replaced(document.id)
    previous_job_id = f"job_{replaced_jobs[0].id}" if replaced_jobs else None
    
    # Validate file type
    allowed_types = ["application/pdf", "image/jpeg", "image/png", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type: {file.content_type}"
        )
    
    # Read file content
    file_content = await file.read()
    file_size = len(file_content)
    
    # Validate file size
    max_size = settings.max_pdf_size_mb * 1024 * 1024 if file.content_type == "application/pdf" else settings.max_image_size_mb * 1024 * 1024
    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds limit: {max_size / (1024*1024)}MB"
        )
    
    # Calculate hash for new file
    file_hash = calculate_file_hash(BytesIO(file_content))
    
    # Generate new storage path
    stored_filename = f"{document.id}_{int(utc_now().timestamp())}.{file.filename.split('.')[-1]}"
    storage_path = stored_filename
    
    # Store new file
    storage_backend = get_storage_backend()
    
    # Delete old file if exists
    try:
        await storage_backend.delete_file(document.storage_path)
    except Exception as e:
        logger.warning(f"Failed to delete old file: {e}", extra_fields={"path": document.storage_path})
    
    # Store new file
    await storage_backend.store_file(
        BytesIO(file_content),
        storage_path,
        file.content_type
    )
    
    # Update document record
    try:
        document.original_filename = file.filename
        document.stored_filename = stored_filename
        document.storage_path = storage_path
        document.file_size = file_size
        document.file_hash = file_hash
        document.mime_type = file.content_type
        document.updated_at = utc_now()
        
        await doc_repo.session.flush()
        
        # Create new job
        new_job = await job_repo.create(document.id, user_id)
        
        await db.commit()
        
        return DocumentReplaceResponse(
            document_id=document_id,
            job_id=f"job_{new_job.id}",
            previous_job_id=previous_job_id,
            status="pending"
        )
        
    except Exception as e:
        await db.rollback()
        # Cleanup stored file on error
        try:
            await storage_backend.delete_file(storage_path)
        except Exception:
            pass
        logger.error("Failed to replace document", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process document replacement"
        )

