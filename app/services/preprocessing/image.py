"""Image preprocessing service for OCR accuracy improvement - Enhanced."""
import asyncio
from typing import Optional, Tuple
from io import BytesIO

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

try:
    from PIL import Image, ImageEnhance, ImageOps, ImageFilter
    import cv2
    import numpy as np
    PREPROCESSING_AVAILABLE = True
except ImportError:
    PREPROCESSING_AVAILABLE = False
    np = None
    cv2 = None
    Image = None
    ImageEnhance = None
    ImageOps = None
    logger.warning(
        "PIL/Pillow or OpenCV not available. Install with: pip install Pillow opencv-python numpy"
    )


# =============================================================================
# PREPROCESSING CONFIGURATION
# =============================================================================

class PreprocessingConfig:
    """Configuration for preprocessing steps."""
    
    # Minimum dimensions for good OCR (GCV works best with larger images)
    MIN_WIDTH = 1000
    MIN_HEIGHT = 1000
    MAX_DIMENSION = 4096  # GCV limit
    
    # Deskew settings
    DESKEW_MAX_ANGLE = 10  # Max rotation to correct
    DESKEW_MIN_ANGLE = 0.5  # Min angle to trigger rotation
    
    # Denoise settings
    DENOISE_KERNEL_SIZE = 3
    
    # CLAHE settings
    CLAHE_CLIP_LIMIT = 2.0
    CLAHE_TILE_SIZE = 8
    
    # Binarization settings (for handwritten docs)
    BINARIZE_BLOCK_SIZE = 35
    BINARIZE_CONSTANT = 10


class ImagePreprocessingService:
    """Service for preprocessing images to improve OCR accuracy."""
    
    def __init__(self):
        """Initialize preprocessing service."""
        self.enabled = settings.preprocessing_enabled
        self.quality_threshold = settings.preprocessing_quality_threshold
        self.config = PreprocessingConfig()
        
        if not PREPROCESSING_AVAILABLE and self.enabled:
            logger.warning(
                "Preprocessing enabled but required libraries not available. "
                "Preprocessing will be skipped."
            )
    
    async def preprocess_image(
        self,
        image_bytes: bytes,
        mime_type: str = "image/png",
        apply_binarization: bool = False
    ) -> bytes:
        """
        Preprocess image to improve OCR accuracy.
        
        Args:
            image_bytes: Raw image bytes
            mime_type: MIME type of the image
            apply_binarization: If True, apply adaptive thresholding (for handwritten)
            
        Returns:
            Preprocessed image bytes (PNG format)
        """
        if not self.enabled:
            return image_bytes
        
        if not PREPROCESSING_AVAILABLE:
            logger.warning("Preprocessing libraries not available, skipping")
            return image_bytes
        
        loop = asyncio.get_event_loop()
        preprocessed_bytes = await loop.run_in_executor(
            None,
            lambda: self._preprocess_image_sync(image_bytes, mime_type, apply_binarization)
        )
        
        return preprocessed_bytes
    
    def _preprocess_image_sync(
        self,
        image_bytes: bytes,
        mime_type: str,
        apply_binarization: bool = False
    ) -> bytes:
        """Synchronous image preprocessing."""
        try:
            # Load image
            image = Image.open(BytesIO(image_bytes))
            
            # Fix orientation from EXIF
            image = ImageOps.exif_transpose(image)
            
            # Convert to RGB
            if image.mode != 'RGB':
                rgb_image = Image.new('RGB', image.size, (255, 255, 255))
                if image.mode == 'RGBA':
                    rgb_image.paste(image, mask=image.split()[3])
                else:
                    rgb_image.paste(image)
                image = rgb_image
            
            # Convert to numpy array
            img_array = np.array(image)
            
            # Step 1: Resize if too small
            img_array = self._resize_for_ocr(img_array)
            
            # Step 2: Convert to grayscale
            if len(img_array.shape) == 3:
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                gray = img_array
            
            # Step 3: Deskew (skip for handwritten to avoid corruption)
            gray = self._deskew_image(gray, skip_for_handwritten=apply_binarization)
            
            # Step 4: Denoise (lighter for handwritten)
            if apply_binarization:
                # For handwritten, use lighter denoising to preserve stroke details
                gray = self._reduce_noise_light(gray)
            else:
                gray = self._reduce_noise(gray)
            
            # Step 5: Contrast enhancement (skip for handwritten if binarization will be applied)
            if not apply_binarization:
                gray = self._enhance_contrast(gray)
            
            # Step 6: Binarization (optional, for handwritten)
            if apply_binarization:
                gray = self._binarize(gray)
            
            # Convert back to PIL and save
            processed_image = Image.fromarray(gray, mode='L').convert('RGB')
            
            output = BytesIO()
            processed_image.save(output, format='PNG', optimize=True)
            output.seek(0)
            
            return output.read()
            
        except Exception as e:
            logger.warning(f"Preprocessing failed: {e}, returning original")
            return image_bytes
    
    def _resize_for_ocr(self, image: np.ndarray) -> np.ndarray:
        """
        Resize image to optimal size for OCR.
        GCV works better with larger images.
        """
        h, w = image.shape[:2]
        
        # Check if resize needed
        if w >= self.config.MIN_WIDTH and h >= self.config.MIN_HEIGHT:
            # Check max dimension
            if max(w, h) <= self.config.MAX_DIMENSION:
                return image
        
        # Calculate scale
        scale = 1.0
        
        # Scale up if too small
        if w < self.config.MIN_WIDTH or h < self.config.MIN_HEIGHT:
            scale = max(
                self.config.MIN_WIDTH / w,
                self.config.MIN_HEIGHT / h
            )
        
        # Scale down if too large
        if max(w * scale, h * scale) > self.config.MAX_DIMENSION:
            scale = self.config.MAX_DIMENSION / max(w, h)
        
        if scale != 1.0:
            new_w = int(w * scale)
            new_h = int(h * scale)
            image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
            logger.debug(f"Resized image from {w}x{h} to {new_w}x{new_h}")
        
        return image
    
    def _deskew_image(self, image: np.ndarray, skip_for_handwritten: bool = False) -> np.ndarray:
        """
        Correct skew/rotation in the image.
        
        Args:
            image: Grayscale image array
            skip_for_handwritten: If True, skip deskewing (handwritten docs are often naturally skewed)
        """
        if skip_for_handwritten:
            logger.debug("Skipping deskewing for handwritten document")
            return image
            
        try:
            _, binary = cv2.threshold(
                image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
            )
            
            contours, _ = cv2.findContours(
                binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            
            if not contours:
                return image
            
            # Filter out very small contours (noise)
            min_contour_area = (image.shape[0] * image.shape[1]) * 0.01  # 1% of image area
            significant_contours = [c for c in contours if cv2.contourArea(c) > min_contour_area]
            
            if not significant_contours:
                return image
            
            largest_contour = max(significant_contours, key=cv2.contourArea)
            rect = cv2.minAreaRect(largest_contour)
            angle = rect[2]
            
            if angle < -45:
                angle = -(90 + angle)
            else:
                angle = -angle
            
            # More conservative: only rotate if angle is significant and within strict limits
            # For handwritten docs, even small rotations can corrupt text
            if self.config.DESKEW_MIN_ANGLE < abs(angle) < self.config.DESKEW_MAX_ANGLE:
                # Additional validation: check if rotation would improve alignment
                # by analyzing horizontal line density before/after
                h, w = image.shape
                
                # Check horizontal line density (straight text should have strong horizontal lines)
                horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (w // 20, 1))
                horizontal_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horizontal_kernel)
                current_horizontal_density = np.sum(horizontal_lines) / (w * h)
                
                # If horizontal density is already good, skip rotation
                if current_horizontal_density > 0.05:  # 5% threshold
                    logger.debug(f"Skipping deskew: image already well-aligned (density={current_horizontal_density:.3f})")
                    return image
                
                center = (w // 2, h // 2)
                rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
                
                rotated = cv2.warpAffine(
                    image,
                    rotation_matrix,
                    (w, h),
                    flags=cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_REPLICATE
                )
                logger.debug(f"Deskewed image by {angle:.2f} degrees")
                return rotated
            
            return image
            
        except Exception as e:
            logger.debug(f"Deskewing failed: {e}")
            return image
    
    def _reduce_noise(self, image: np.ndarray) -> np.ndarray:
        """Reduce noise using bilateral filter (preserves edges better)."""
        try:
            # Bilateral filter - better than Gaussian for documents
            denoised = cv2.bilateralFilter(
                image,
                d=self.config.DENOISE_KERNEL_SIZE,
                sigmaColor=75,
                sigmaSpace=75
            )
            return denoised
        except Exception as e:
            logger.debug(f"Noise reduction failed: {e}")
            return image
    
    def _reduce_noise_light(self, image: np.ndarray) -> np.ndarray:
        """Light noise reduction for handwritten documents (preserves stroke details)."""
        try:
            # Lighter bilateral filter for handwritten to preserve stroke variations
            denoised = cv2.bilateralFilter(
                image,
                d=3,  # Smaller kernel
                sigmaColor=50,  # Lower color sigma
                sigmaSpace=50   # Lower space sigma
            )
            return denoised
        except Exception as e:
            logger.debug(f"Light noise reduction failed: {e}")
            return image
    
    def _enhance_contrast(self, image: np.ndarray) -> np.ndarray:
        """Enhance contrast using CLAHE."""
        try:
            clahe = cv2.createCLAHE(
                clipLimit=self.config.CLAHE_CLIP_LIMIT,
                tileGridSize=(self.config.CLAHE_TILE_SIZE, self.config.CLAHE_TILE_SIZE)
            )
            enhanced = clahe.apply(image)
            return enhanced
        except Exception as e:
            logger.debug(f"Contrast enhancement failed: {e}")
            return image
    
    def _binarize(self, image: np.ndarray) -> np.ndarray:
        """
        Apply adaptive thresholding for handwritten documents.
        Converts to black and white for clearer text.
        """
        try:
            binary = cv2.adaptiveThreshold(
                image,
                255,
                cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY,
                self.config.BINARIZE_BLOCK_SIZE,
                self.config.BINARIZE_CONSTANT
            )
            return binary
        except Exception as e:
            logger.debug(f"Binarization failed: {e}")
            return image
    
    def should_preprocess(self, image_bytes: bytes, is_handwritten: bool = False) -> bool:
        """
        Determine if preprocessing should be applied based on quality.
        
        Returns True only if image quality is significantly below threshold.
        Very conservative approach: skip preprocessing for already-readable documents.
        
        Args:
            image_bytes: Image bytes to assess
            is_handwritten: If True, always skip preprocessing (handwritten docs are often already readable)
        """
        if not self.enabled or not PREPROCESSING_AVAILABLE:
            return False
        
        # CRITICAL: Always skip preprocessing for handwritten documents
        # Handwritten documents are often already readable and preprocessing can corrupt them
        if is_handwritten:
            logger.debug("Skipping preprocessing: document is handwritten (preprocessing often degrades quality)")
            return False
        
        try:
            image = Image.open(BytesIO(image_bytes))
            img_array = np.array(image.convert('RGB'))
            
            if len(img_array.shape) == 3:
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                gray = img_array
            
            quality = self._assess_quality(gray)
            
            # VERY conservative: only preprocess if quality is VERY low
            # Default quality_threshold is 0.8, so we use 0.4 as the threshold
            # This means we only preprocess images with quality < 0.4 (very poor quality)
            # Most readable documents will have quality > 0.4, so preprocessing will be skipped
            very_conservative_threshold = 0.4
            
            should_process = quality < very_conservative_threshold
            
            if should_process:
                logger.info(f"Preprocessing recommended: quality={quality:.3f} < threshold={very_conservative_threshold:.3f} (very poor quality)")
            else:
                logger.debug(f"Skipping preprocessing: quality={quality:.3f} >= threshold={very_conservative_threshold:.3f} (image is readable)")
            
            return should_process
            
        except Exception as e:
            logger.warning(f"Quality assessment failed: {e}, defaulting to skip preprocessing to avoid degradation")
            # Default to False (skip) to avoid degrading good images
            return False
    
    def _assess_quality(self, image: np.ndarray) -> float:
        """Assess image quality (0.0 to 1.0)."""
        try:
            # Contrast (variance)
            contrast = np.std(image)
            normalized_contrast = min(contrast / 50.0, 1.0)
            
            # Sharpness (Laplacian variance)
            laplacian = cv2.Laplacian(image, cv2.CV_64F)
            sharpness = laplacian.var()
            normalized_sharpness = min(sharpness / 100.0, 1.0)
            
            # Size factor (larger is better for OCR)
            h, w = image.shape[:2]
            size_factor = min((w * h) / (1000 * 1000), 1.0)
            
            # Combined score
            quality = (normalized_contrast + normalized_sharpness + size_factor) / 3.0
            return quality
            
        except Exception:
            return 0.5
    
    def is_handwritten(self, image_bytes: bytes) -> bool:
        """
        Detect if document is likely handwritten.
        Useful to decide if binarization should be applied.
        """
        if not PREPROCESSING_AVAILABLE:
            return False
        
        try:
            image = Image.open(BytesIO(image_bytes))
            img_array = np.array(image.convert('L'))
            
            # Handwritten docs typically have:
            # 1. Irregular line spacing
            # 2. Variable stroke width
            # 3. Less uniform text alignment
            
            # Simple heuristic: check edge density variance
            edges = cv2.Canny(img_array, 50, 150)
            
            # Divide into horizontal strips and check variance
            h = edges.shape[0]
            strip_height = h // 10
            densities = []
            
            for i in range(10):
                strip = edges[i * strip_height:(i + 1) * strip_height]
                density = np.sum(strip) / strip.size
                densities.append(density)
            
            variance = np.var(densities)
            
            # High variance suggests handwritten
            return variance > 0.01
            
        except Exception:
            return False
