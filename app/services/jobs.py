"""Job orchestration service - Enhanced."""
import uuid
import asyncio
from typing import Optional, Dict, Any, List
from io import BytesIO
from sqlalchemy.ext.asyncio import AsyncSession

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

from app.models.db.job import Job, JobStatus
from app.repositories.jobs import JobRepository
from app.repositories.documents import DocumentRepository
from app.repositories.results import JobResultRepository
from app.services.ocr.google import GoogleVisionOCRService
from app.services.ocr.openai import OpenAIOCRService
from app.services.structuring.openai import OpenAIStructuringService
from app.services.preprocessing.image import ImagePreprocessingService
from app.services.storage.base import StorageBackend
from app.core.config import settings
from app.core.logging import get_logger
from app.exceptions.service import ServiceUnavailableError
from app.utils.time import utc_now

logger = get_logger(__name__)


# =============================================================================
# DEFAULT INDIC LANGUAGE HINTS
# =============================================================================

DEFAULT_INDIC_HINTS = ["en", "hi", "bn", "ta", "te", "ml", "kn", "gu", "mr", "pa"]


class JobOrchestrationService:
    """Service for orchestrating job processing."""
    
    def __init__(
        self,
        session: AsyncSession,
        storage_backend: StorageBackend
    ):
        """Initialize job orchestration service."""
        self.session = session
        self.storage_backend = storage_backend
        self.job_repo = JobRepository(session)
        self.document_repo = DocumentRepository(session)
        self.result_repo = JobResultRepository(session)
        
        # Initialize OCR services
        self.google_ocr = None
        self.openai_ocr = None
        
        if settings.ocr_primary_provider == "google_vision":
            try:
                self.google_ocr = GoogleVisionOCRService()
                if not self.google_ocr.credentials_available:
                    raise ServiceUnavailableError(
                        "Google Cloud Vision",
                        "Service unavailable, please contact us for more details."
                    )
            except ImportError as e:
                raise ServiceUnavailableError(
                    "Google Cloud Vision",
                    "Service unavailable, please contact us for more details."
                )
            except ServiceUnavailableError:
                raise
            except Exception as e:
                raise ServiceUnavailableError(
                    "Google Cloud Vision",
                    "Service unavailable, please contact us for more details."
                )
        
        if settings.ocr_primary_provider == "openai":
            try:
                self.openai_ocr = OpenAIOCRService()
            except Exception as e:
                raise ServiceUnavailableError(
                    "OpenAI",
                    "Service unavailable, please contact us for more details."
                )
        
        try:
            self.structuring_service = OpenAIStructuringService()
        except Exception as e:
            raise ServiceUnavailableError(
                "OpenAI Structuring",
                "Service unavailable, please contact us for more details."
            )
        
        self.preprocessing_service = ImagePreprocessingService()
    
    async def process_job(self, job_id: uuid.UUID) -> None:
        """Process a job through OCR and structuring."""
        job = await self.job_repo.get_by_id(job_id)
        if not job:
            logger.error("Job not found", extra_fields={"job_id": str(job_id)})
            return
        
        if job.status != JobStatus.PENDING.value:
            logger.warning(
                "Job not in pending state",
                extra_fields={"job_id": str(job_id), "status": job.status}
            )
            return
        
        await self.job_repo.update_status(job_id, JobStatus.PROCESSING)
        
        try:
            document = await self.document_repo.get_by_id(job.document_id)
            if not document:
                raise ValueError(f"Document not found: {job.document_id}")
            
            file_data = await self.storage_backend.retrieve_file(document.storage_path)
            file_bytes = file_data.read()
            
            # Track if document is handwritten (for binarization)
            is_handwritten = False
            
            if document.mime_type == "application/pdf":
                page_images = await self._convert_pdf_to_images(file_bytes)
                if not page_images:
                    raise ValueError("Failed to convert PDF to images")
                
                # Check first page for handwriting
                if self.preprocessing_service.enabled and page_images:
                    is_handwritten = self.preprocessing_service.is_handwritten(page_images[0])
                
                # Apply preprocessing with binarization if handwritten (only if quality check indicates)
                # Pass is_handwritten flag to skip preprocessing for handwritten docs
                if self.preprocessing_service.enabled and page_images:
                    # Check if preprocessing is needed based on quality
                    should_preprocess = self.preprocessing_service.should_preprocess(
                        page_images[0],
                        is_handwritten=is_handwritten
                    )
                    if should_preprocess:
                        logger.info("Applying preprocessing to PDF pages based on quality assessment (very poor quality detected)")
                        page_images = await self._preprocess_images(
                            page_images,
                            document.mime_type,
                            apply_binarization=is_handwritten
                        )
                    else:
                        logger.info("Skipping preprocessing for PDF: image quality is sufficient or document is handwritten")
                
                ocr_result = await self._perform_multi_page_ocr(page_images, job)
                page_count = len(page_images)
            else:
                # Check if handwritten
                if self.preprocessing_service.enabled:
                    is_handwritten = self.preprocessing_service.is_handwritten(file_bytes)
                
                # Apply preprocessing only if quality check indicates it's needed
                # Pass is_handwritten flag to skip preprocessing for handwritten docs
                if self.preprocessing_service.enabled:
                    should_preprocess = self.preprocessing_service.should_preprocess(
                        file_bytes, 
                        is_handwritten=is_handwritten
                    )
                    if should_preprocess:
                        logger.info("Applying preprocessing based on quality assessment (very poor quality detected)")
                        file_bytes = await self.preprocessing_service.preprocess_image(
                            file_bytes,
                            document.mime_type,
                            apply_binarization=is_handwritten
                        )
                    else:
                        logger.info("Skipping preprocessing: image quality is sufficient or document is handwritten")
                
                ocr_result = await self._perform_ocr(file_bytes, job)
                page_count = 1
                
                # Direct check: If text contains Malayalam Unicode characters, ensure "ml" is detected
                ocr_text = ocr_result.get("text", "")
                detected_langs = ocr_result.get("detected_languages", [])
                has_malayalam = any(0x0D00 <= ord(char) <= 0x0D7F for char in ocr_text)
                if has_malayalam and "ta" in detected_langs and "ml" not in detected_langs:
                    logger.warning(
                        "OCR text contains Malayalam Unicode but detected Tamil. "
                        "Overriding to Malayalam."
                    )
                    detected_langs = [lang if lang != "ta" else "ml" for lang in detected_langs]
                    if "ml" not in detected_langs:
                        detected_langs.append("ml")
                    ocr_result["detected_languages"] = detected_langs
            
            # Perform structuring
            structured_message = await self._perform_structuring(
                ocr_result,
                document,
                job,
                page_count=page_count,
                is_handwritten=is_handwritten
            )
            
            processing_time = (utc_now() - job.created_at).total_seconds() * 1000
            
            await self.result_repo.create(
                job_id=job_id,
                structured_message=structured_message,
                processing_time_ms=int(processing_time),
                pages_processed=page_count,
                pages_failed=ocr_result.get("pages_failed", 0)
            )
            
            await self.job_repo.update_status(
                job_id,
                JobStatus.COMPLETED,
                provider_used=job.provider_used or "primary"
            )
            
            await self.session.commit()
            
            logger.info(
                "Job completed successfully",
                extra_fields={
                    "job_id": str(job_id),
                    "is_handwritten": is_handwritten,
                    "pages": page_count
                }
            )
            
        except Exception as e:
            logger.error(
                "Job processing failed",
                extra_fields={"job_id": str(job_id)},
                exc_info=e
            )
            
            await self.job_repo.increment_retry_count(job_id)
            
            job = await self.job_repo.get_by_id(job_id)
            max_retries = settings.max_retry_count_primary
            
            if job.retry_count >= max_retries:
                await self.job_repo.update_status(
                    job_id,
                    JobStatus.FAILED,
                    error_details={"error": str(e), "retry_count": job.retry_count}
                )
            else:
                await self.job_repo.update_status(job_id, JobStatus.PENDING)
            
            await self.session.commit()
    
    async def _convert_pdf_to_images(self, pdf_bytes: bytes) -> List[bytes]:
        """Convert PDF to list of image bytes."""
        if not PYMUPDF_AVAILABLE:
            raise ImportError(
                "PyMuPDF (fitz) is required for PDF processing. "
                "Install with: pip install PyMuPDF"
            )
        
        loop = asyncio.get_event_loop()
        page_images = await loop.run_in_executor(
            None,
            lambda: self._convert_pdf_sync(pdf_bytes)
        )
        
        return page_images
    
    def _convert_pdf_sync(self, pdf_bytes: bytes) -> List[bytes]:
        """Synchronous PDF to image conversion."""
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_images = []
        
        try:
            for page_num in range(len(doc)):
                page = doc[page_num]
                mat = fitz.Matrix(300/72, 300/72)  # 300 DPI
                pix = page.get_pixmap(matrix=mat)
                img_bytes = pix.tobytes("png")
                page_images.append(img_bytes)
        finally:
            doc.close()
        
        return page_images
    
    async def _preprocess_images(
        self,
        page_images: List[bytes],
        mime_type: str = "image/png",
        apply_binarization: bool = False
    ) -> List[bytes]:
        """Preprocess multiple images."""
        if not self.preprocessing_service.enabled:
            return page_images
        
        preprocessed_images = []
        for idx, page_image in enumerate(page_images):
            try:
                # Check quality for each page individually
                # Pass is_handwritten flag (apply_binarization indicates handwritten)
                should_preprocess = self.preprocessing_service.should_preprocess(
                    page_image,
                    is_handwritten=apply_binarization
                )
                if should_preprocess:
                    preprocessed = await self.preprocessing_service.preprocess_image(
                        page_image,
                        mime_type,
                        apply_binarization=apply_binarization
                    )
                    preprocessed_images.append(preprocessed)
                else:
                    logger.debug(f"Skipping preprocessing for page {idx + 1}: quality sufficient or handwritten")
                    preprocessed_images.append(page_image)
            except Exception as e:
                logger.warning(f"Preprocessing failed for page {idx + 1}, using original", exc_info=e)
                preprocessed_images.append(page_image)
        
        return preprocessed_images
    
    async def _perform_multi_page_ocr(
        self,
        page_images: List[bytes],
        job: Job
    ) -> Dict[str, Any]:
        """Perform OCR on multiple pages and merge results."""
        all_texts = []
        all_languages = []
        all_confidences = []
        pages_failed = 0
        
        for page_num, page_image in enumerate(page_images, start=1):
            try:
                page_result = await self._perform_ocr(page_image, job)
                all_texts.append(page_result.get("text", ""))
                all_languages.extend(page_result.get("detected_languages", []))
                all_confidences.append(page_result.get("confidence", 0.0))
            except ServiceUnavailableError:
                raise
            except Exception as e:
                logger.warning(
                    f"OCR failed for page {page_num}",
                    extra_fields={"job_id": str(job.id), "page": page_num},
                    exc_info=e
                )
                pages_failed += 1
                all_texts.append("")
                all_confidences.append(0.0)
        
        merged_text = "\n\n--- Page Break ---\n\n".join(all_texts)
        
        successful_confidences = [c for c in all_confidences if c > 0]
        overall_confidence = (
            sum(successful_confidences) / len(successful_confidences)
            if successful_confidences else 0.0
        )
        
        unique_languages = list(dict.fromkeys(all_languages))
        
        # Direct check: If merged text contains Malayalam Unicode characters, ensure "ml" is detected
        has_malayalam = any(0x0D00 <= ord(char) <= 0x0D7F for char in merged_text)
        if has_malayalam and "ta" in unique_languages and "ml" not in unique_languages:
            logger.warning(
                "Merged text contains Malayalam Unicode but detected Tamil. "
                "Overriding to Malayalam."
            )
            unique_languages = [lang if lang != "ta" else "ml" for lang in unique_languages]
            if "ml" not in unique_languages:
                unique_languages.append("ml")
        
        # Fallback: if no languages detected, use defaults
        if not unique_languages:
            unique_languages = ["en"]
        
        return {
            "text": merged_text,
            "detected_languages": unique_languages,
            "confidence": overall_confidence,
            "pages_processed": len(page_images),
            "pages_failed": pages_failed,
            "page_confidences": all_confidences
        }
    
    async def _perform_ocr(
        self,
        file_data: bytes,
        job: Job
    ) -> Dict[str, Any]:
        """Perform OCR using primary provider with Indic language hints."""
        use_primary = settings.ocr_primary_provider == "google_vision"
        
        if use_primary:
            if not self.google_ocr:
                raise ServiceUnavailableError(
                    "Google Cloud Vision",
                    "Google Cloud Vision service is not available."
                )
            try:
                # Pass default Indic language hints
                result = await self.google_ocr.extract_text(
                    file_data,
                    languages=DEFAULT_INDIC_HINTS
                )
                job.provider_used = "primary"
                return result
            except ImportError as e:
                raise ServiceUnavailableError(
                    "Google Cloud Vision",
                    "Service unavailable, please contact us for more details."
                )
            except Exception as e:
                logger.error(
                    "Google Cloud Vision OCR failed",
                    extra_fields={"job_id": str(job.id)},
                    exc_info=e
                )
                raise ServiceUnavailableError(
                    "Google Cloud Vision",
                    "Service unavailable, please contact us for more details."
                )
        else:
            if not self.openai_ocr:
                raise ServiceUnavailableError(
                    "OpenAI",
                    "OpenAI OCR service is not available."
                )
            try:
                result = await self.openai_ocr.extract_text(file_data)
                job.provider_used = "primary"
                return result
            except Exception as e:
                logger.error(
                    "OpenAI OCR failed",
                    extra_fields={"job_id": str(job.id)},
                    exc_info=e
                )
                raise ServiceUnavailableError(
                    "OpenAI",
                    "Service unavailable, please contact us for more details."
                )
    
    async def _perform_structuring(
        self,
        ocr_result: Dict[str, Any],
        document: Any,
        job: Job,
        page_count: int = 1,
        is_handwritten: bool = False
    ) -> Dict[str, Any]:
        """Perform structuring of OCR text."""
        page_confidences = ocr_result.get("page_confidences", [ocr_result.get("confidence", 0.0)])
        
        # Determine document type hint
        document_type = None
        if is_handwritten:
            document_type = "handwritten_document"
        
        # Perform initial structuring
        structured_result = await self.structuring_service.structure_text(
            ocr_text=ocr_result["text"],
            detected_languages=ocr_result.get("detected_languages", []),
            document_type=document_type,
            page_count=page_count,
            confidence_scores={
                "overall": ocr_result.get("confidence", 0.0),
                "pages": page_confidences
            }
        )
        
        # Enhance the paragraph_en with AI correction
        if structured_result.get("paragraph_en"):
            try:
                enhanced_paragraph = await self.structuring_service.enhance_paragraph(
                    paragraph_en=structured_result["paragraph_en"],
                    extracted_fields=structured_result.get("extracted_fields")
                )
                structured_result["aicorrected"] = enhanced_paragraph
                logger.debug("AI enhancement completed successfully")
            except Exception as e:
                logger.warning(f"AI enhancement failed, continuing without enhancement: {e}", exc_info=e)
                # Continue without enhancement if it fails
                structured_result["aicorrected"] = None
        
        return structured_result
