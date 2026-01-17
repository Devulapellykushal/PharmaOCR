"""Google Cloud Vision OCR service - Enhanced for Indic Languages."""
from typing import List, Dict, Any, Optional
from io import BytesIO
import os
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

try:
    from google.cloud import vision
    from google.oauth2 import service_account
    GOOGLE_VISION_AVAILABLE = True
except ImportError:
    GOOGLE_VISION_AVAILABLE = False
    logger.warning("google-cloud-vision library not installed. Install with: pip install google-cloud-vision")


# =============================================================================
# INDIC LANGUAGE SUPPORT
# =============================================================================

# Default language hints for Indian medical documents
DEFAULT_INDIC_HINTS = ["en", "hi", "bn", "ta", "te", "ml", "kn", "gu", "mr", "pa"]

# Language code mapping
LANGUAGE_CODES = {
    "bengali": "bn",
    "hindi": "hi",
    "tamil": "ta",
    "telugu": "te",
    "malayalam": "ml",
    "kannada": "kn",
    "gujarati": "gu",
    "marathi": "mr",
    "punjabi": "pa",
    "odia": "or",
    "assamese": "as",
    "urdu": "ur",
    "english": "en"
}

# Unicode ranges for script detection
SCRIPT_RANGES = {
    "Bengali": (0x0980, 0x09FF, "bn"),
    "Devanagari": (0x0900, 0x097F, "hi"),
    "Tamil": (0x0B80, 0x0BFF, "ta"),
    "Telugu": (0x0C00, 0x0C7F, "te"),
    "Malayalam": (0x0D00, 0x0D7F, "ml"),
    "Kannada": (0x0C80, 0x0CFF, "kn"),
    "Gujarati": (0x0A80, 0x0AFF, "gu"),
    "Gurmukhi": (0x0A00, 0x0A7F, "pa"),
    "Odia": (0x0B00, 0x0B7F, "or"),
    "Latin": (0x0041, 0x007A, "en")
}


def normalize_language_code(lang_code: str) -> str:
    """
    Normalize language code to base form.
    Examples: "en-US" -> "en", "hi-IN" -> "hi", "te" -> "te"
    
    Args:
        lang_code: Language code from Google Vision (may include region)
        
    Returns:
        Normalized base language code
    """
    if not lang_code:
        return ""
    # Split on hyphen and take first part (base language)
    return lang_code.split("-")[0].split("_")[0].lower()


def resolve_language_conflict(
    gcv_languages: List[str],
    unicode_languages: List[str]
) -> List[str]:
    """
    Resolve conflicts between GCV detection and Unicode-based detection.
    Prioritizes Unicode detection for Indic scripts as it's based on actual character analysis.
    
    Args:
        gcv_languages: Languages detected by Google Cloud Vision
        unicode_languages: Languages detected from Unicode script analysis
        
    Returns:
        Resolved list of languages
    """
    # Dravidian languages that are often confused
    dravidian_languages = {"ta", "ml", "te", "kn"}
    all_indic_scripts = {"bn", "hi", "ta", "te", "ml", "kn", "gu", "mr", "pa", "or", "as", "ur"}
    
    unicode_dravidian = [lang for lang in unicode_languages if lang in dravidian_languages]
    gcv_dravidian = [lang for lang in gcv_languages if lang in dravidian_languages]
    unicode_indic = [lang for lang in unicode_languages if lang in all_indic_scripts]
    
    # SIMPLE RULE: If Unicode detects ANY Indic script, prioritize it over GCV for Dravidian languages
    if unicode_indic and gcv_dravidian:
        # Unicode found Indic scripts - check if there's a conflict with GCV Dravidian detection
        if unicode_dravidian:
            # Unicode detected specific Dravidian language(s)
            if set(unicode_dravidian) != set(gcv_dravidian):
                # Conflict: Different Dravidian languages - prioritize Unicode
                logger.warning(
                    f"Language conflict: GCV={gcv_dravidian}, Unicode={unicode_dravidian}. "
                    f"Using Unicode detection."
                )
                # Remove GCV Dravidian, use Unicode
                resolved = [lang for lang in gcv_languages if lang not in dravidian_languages]
                resolved.extend(unicode_dravidian)
                # Add other Unicode languages
                for lang in unicode_languages:
                    if lang not in resolved:
                        resolved.append(lang)
                return resolved
        else:
            # Unicode detected Indic scripts but not the Dravidian one GCV detected
            # This suggests GCV might be wrong - remove GCV Dravidian detection
            logger.warning(
                f"GCV detected {gcv_dravidian} but Unicode found {unicode_indic}. "
                f"Removing GCV Dravidian detection."
            )
            resolved = [lang for lang in gcv_languages if lang not in dravidian_languages]
            resolved.extend(unicode_indic)
            # Add other Unicode languages
            for lang in unicode_languages:
                if lang not in all_indic_scripts and lang not in resolved:
                    resolved.append(lang)
            return resolved
    
    # No conflict or no Unicode Indic detection - merge normally
    result = list(gcv_languages)
    for lang in unicode_languages:
        if lang not in result:
            result.append(lang)
    
    return result


def detect_scripts_from_text(text: str) -> List[str]:
    """
    Detect scripts/languages present in text using Unicode ranges.
    Useful as fallback when GCV doesn't detect language.
    
    Args:
        text: Input text
        
    Returns:
        List of language codes detected
    """
    detected = set()
    
    # Count characters per script to determine primary languages
    script_counts = {}
    
    for char in text:
        code = ord(char)
        for script, (start, end, lang_code) in SCRIPT_RANGES.items():
            if start <= code <= end:
                script_counts[script] = script_counts.get(script, 0) + 1
                detected.add(lang_code)
                break
    
    # Always include English if Latin script is present or if no other script detected
    if not detected or any("Latin" in script for script in script_counts.keys()):
        detected.add("en")
    
    # Sort by frequency (most common first)
    result = list(detected)
    if script_counts:
        # Sort by character count (descending)
        sorted_scripts = sorted(script_counts.items(), key=lambda x: x[1], reverse=True)
        # Reorder result based on frequency
        result = []
        for script, _ in sorted_scripts:
            lang_code = SCRIPT_RANGES[script][2]
            if lang_code in detected and lang_code not in result:
                result.append(lang_code)
        # Add any remaining languages
        for lang in detected:
            if lang not in result:
                result.append(lang)
    
    return result if result else ["en"]


class GoogleVisionOCRService:
    """Google Cloud Vision OCR implementation with Indic language support."""
    
    def __init__(self):
        """Initialize Google Cloud Vision service."""
        if not GOOGLE_VISION_AVAILABLE:
            raise ImportError(
                "google-cloud-vision library is required. "
                "Install with: pip install google-cloud-vision"
            )
        
        # Initialize credentials
        credentials = None
        self.credentials_available = False
        
        # Try service account credentials first (preferred)
        if settings.google_cloud_vision_credentials_path:
            creds_path = settings.google_cloud_vision_credentials_path
            # Handle relative paths
            if not os.path.isabs(creds_path):
                base_dir = os.getcwd()
                creds_path = os.path.join(base_dir, creds_path)
            
            if os.path.exists(creds_path):
                credentials = service_account.Credentials.from_service_account_file(
                    creds_path
                )
                logger.info(f"Using Google service account from: {creds_path}")
                self.credentials_available = True
            else:
                logger.warning(f"Credentials file not found: {creds_path}")
                logger.warning("Google Vision will not be available until credentials are configured")
        
        # Fallback to API key if no service account
        if not credentials and settings.google_cloud_vision_api_key:
            self.use_api_key = True
            self.api_key = settings.google_cloud_vision_api_key
            self.base_url = "https://vision.googleapis.com/v1/images:annotate"
            self.credentials_available = True
        else:
            self.use_api_key = False
            if credentials:
                self.client = vision.ImageAnnotatorClient(credentials=credentials)
            else:
                # No credentials available - service will fail when used
                self.client = None
                logger.warning("Google Cloud Vision credentials not configured")
        
        self.timeout = settings.google_vision_timeout_seconds
    
    async def extract_text(
        self,
        image_data: bytes,
        languages: Optional[List[str]] = None,
        use_indic_defaults: bool = True
    ) -> Dict[str, Any]:
        """
        Extract text from image using Google Cloud Vision.
        
        Args:
            image_data: Image bytes
            languages: Optional list of language hints
            use_indic_defaults: If True and no languages provided, use DEFAULT_INDIC_HINTS
            
        Returns:
            Dictionary with extracted text and metadata
        """
        # Check if credentials are available
        if not self.credentials_available:
            from app.exceptions.service import ServiceUnavailableError
            raise ServiceUnavailableError(
                "Google Cloud Vision",
                "Service unavailable, please contact us for more details"
            )
        
        # Apply default Indic language hints if none provided
        if not languages and use_indic_defaults:
            languages = DEFAULT_INDIC_HINTS
        
        if self.use_api_key:
            return await self._extract_text_with_api_key(image_data, languages)
        else:
            return await self._extract_text_with_service_account(image_data, languages)
    
    async def _extract_text_with_service_account(
        self,
        image_data: bytes,
        languages: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Extract text using service account (SDK)."""
        import asyncio
        
        # Create image object
        image = vision.Image(content=image_data)
        
        # Build image context with language hints
        image_context = vision.ImageContext()
        if languages:
            image_context.language_hints = languages
        
        # Perform OCR (run in thread pool since SDK is sync)
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.document_text_detection(
                image=image,
                image_context=image_context
            )
        )
        
        # Check for errors
        if response.error.message:
            raise Exception(f"Google Vision API error: {response.error.message}")
        
        # Extract results
        full_text = ""
        detected_languages = []
        confidence = 0.0
        
        if response.full_text_annotation:
            full_text = response.full_text_annotation.text or ""
            
            # Get confidence from first page
            if response.full_text_annotation.pages:
                confidence = response.full_text_annotation.pages[0].confidence
                
                # Extract detected languages from pages (more reliable)
                for page in response.full_text_annotation.pages:
                    if page.property and page.property.detected_languages:
                        for lang in page.property.detected_languages:
                            if lang.language_code:
                                normalized = normalize_language_code(lang.language_code)
                                if normalized and normalized not in detected_languages:
                                    detected_languages.append(normalized)
            
            # Fallback: get locale from text_annotations
            if not detected_languages and response.text_annotations:
                locale = response.text_annotations[0].locale
                if locale:
                    normalized = normalize_language_code(locale)
                    if normalized and normalized not in detected_languages:
                        detected_languages.append(normalized)
            
            # Fallback: detect from text content using Unicode
            if not detected_languages and full_text:
                detected_languages = detect_scripts_from_text(full_text)
            elif full_text:
                # Direct check: If text contains Malayalam Unicode characters, ensure "ml" is detected
                has_malayalam = any(0x0D00 <= ord(char) <= 0x0D7F for char in full_text)
                has_tamil = any(0x0B80 <= ord(char) <= 0x0BFF for char in full_text)
                
                # Validate detected languages against actual text content
                text_based_langs = detect_scripts_from_text(full_text)
                
                # Direct override: If text has Malayalam chars but GCV detected Tamil, fix it
                if has_malayalam and "ta" in detected_languages and "ml" not in detected_languages:
                    logger.warning(
                        f"Text contains Malayalam Unicode characters but GCV detected Tamil. "
                        f"Overriding to Malayalam."
                    )
                    detected_languages = [lang if lang != "ta" else "ml" for lang in detected_languages]
                    if "ml" not in detected_languages:
                        detected_languages.append("ml")
                
                # Log for debugging
                if detected_languages:
                    logger.debug(
                        f"Language detection (service account): GCV={detected_languages}, "
                        f"Unicode={text_based_langs}, has_malayalam={has_malayalam}, "
                        f"has_tamil={has_tamil}, text_sample={full_text[:100]}..."
                    )
                
                # Resolve conflicts (prioritize Unicode for Indic scripts)
                detected_languages = resolve_language_conflict(
                    detected_languages,
                    text_based_langs
                )
        
        return {
            "text": full_text,
            "detected_languages": detected_languages,
            "confidence": confidence
        }
    
    async def _extract_text_with_api_key(
        self,
        image_data: bytes,
        languages: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Extract text using API key (REST API)."""
        import base64
        import httpx
        
        # Encode image to base64
        image_content = base64.b64encode(image_data).decode("utf-8")
        
        # Build request
        request_body = {
            "requests": [{
                "image": {"content": image_content},
                "features": [{"type": "DOCUMENT_TEXT_DETECTION"}],
            }]
        }
        
        # Add language hints
        if languages:
            request_body["requests"][0]["imageContext"] = {
                "languageHints": languages
            }
        
        # Make API call
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}?key={self.api_key}",
                json=request_body
            )
            response.raise_for_status()
            result = response.json()
        
        # Parse response
        if "responses" in result and result["responses"]:
            response_data = result["responses"][0]
            
            if "error" in response_data:
                error_msg = response_data["error"].get("message", "Unknown error")
                raise Exception(f"Google Vision API error: {error_msg}")
            
            full_text = response_data.get("fullTextAnnotation", {}).get("text", "")
            detected_languages = self._extract_languages_from_response(response_data)
            confidence = 0.0
            
            # Get confidence from pages
            pages = response_data.get("fullTextAnnotation", {}).get("pages", [])
            if pages:
                confidence = pages[0].get("confidence", 0.0)
            
            # Fallback: detect from text
            if not detected_languages and full_text:
                detected_languages = detect_scripts_from_text(full_text)
            elif full_text:
                # Direct check: If text contains Malayalam Unicode characters, ensure "ml" is detected
                has_malayalam = any(0x0D00 <= ord(char) <= 0x0D7F for char in full_text)
                has_tamil = any(0x0B80 <= ord(char) <= 0x0BFF for char in full_text)
                
                # Validate detected languages against actual text content
                text_based_langs = detect_scripts_from_text(full_text)
                
                # Direct override: If text has Malayalam chars but GCV detected Tamil, fix it
                if has_malayalam and "ta" in detected_languages and "ml" not in detected_languages:
                    logger.warning(
                        f"Text contains Malayalam Unicode characters but GCV detected Tamil. "
                        f"Overriding to Malayalam."
                    )
                    detected_languages = [lang if lang != "ta" else "ml" for lang in detected_languages]
                    if "ml" not in detected_languages:
                        detected_languages.append("ml")
                
                # Log for debugging
                if detected_languages:
                    logger.debug(
                        f"Language detection (API key): GCV={detected_languages}, "
                        f"Unicode={text_based_langs}, has_malayalam={has_malayalam}, "
                        f"has_tamil={has_tamil}, text_sample={full_text[:100]}..."
                    )
                
                # Resolve conflicts (prioritize Unicode for Indic scripts)
                detected_languages = resolve_language_conflict(
                    detected_languages,
                    text_based_langs
                )
            
            return {
                "text": full_text,
                "detected_languages": detected_languages,
                "confidence": confidence
            }
        
        return {"text": "", "detected_languages": [], "confidence": 0.0}
    
    def _extract_languages_from_response(self, response_data: Dict[str, Any]) -> List[str]:
        """Extract detected languages from API response."""
        languages = []
        
        # Try to get from pages (most reliable)
        pages = response_data.get("fullTextAnnotation", {}).get("pages", [])
        for page in pages:
            detected = page.get("property", {}).get("detectedLanguages", [])
            for lang in detected:
                code = lang.get("languageCode", "")
                if code:
                    normalized = normalize_language_code(code)
                    if normalized and normalized not in languages:
                        languages.append(normalized)
        
        # Fallback: get from text_annotations
        if not languages:
            text_annotations = response_data.get("textAnnotations", [])
            if text_annotations:
                locale = text_annotations[0].get("locale", "")
                if locale:
                    normalized = normalize_language_code(locale)
                    if normalized and normalized not in languages:
                        languages.append(normalized)
        
        return languages
