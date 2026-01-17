"""OpenAI OCR service (fallback)."""
from typing import List, Dict, Any, Optional
import base64
from openai import AsyncOpenAI
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class OpenAIOCRService:
    """OpenAI Vision API OCR implementation."""
    
    def __init__(self):
        """Initialize OpenAI service."""
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.timeout = settings.openai_timeout_seconds
    
    async def extract_text(
        self,
        image_data: bytes,
        languages: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Extract text from image using OpenAI Vision API.
        
        Args:
            image_data: Image bytes
            languages: Optional list of language hints (not used by OpenAI)
            
        Returns:
            Dictionary with extracted text and metadata
        """
        # Encode image to base64
        image_base64 = base64.b64encode(image_data).decode("utf-8")
        
        # Build prompt for OCR
        prompt = "Extract all text from this image. Preserve the exact text, formatting, and structure. Include all visible text including headers, body text, and any handwritten content."
        
        if languages:
            prompt += f" The document may contain text in: {', '.join(languages)}"
        
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4-vision-preview",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_base64}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=4096,
                timeout=self.timeout
            )
            
            extracted_text = response.choices[0].message.content or ""
            
            return {
                "text": extracted_text,
                "detected_languages": languages or [],
                "confidence": 0.9  # OpenAI doesn't provide confidence scores
            }
        except Exception as e:
            logger.error("OpenAI OCR failed", exc_info=e)
            raise

