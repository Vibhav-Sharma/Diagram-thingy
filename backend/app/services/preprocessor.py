"""
Image preprocessing service using OpenCV.

Handles:
- Grayscale conversion
- Adaptive thresholding (for uneven lighting)
- Noise removal via morphological operations
- Deskew correction
- Contrast enhancement (CLAHE)
- Edge detection (Canny)

All operations are designed for handwritten/scanned diagram images.
"""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PreprocessedImage:
    """Container for all preprocessed image variants."""

    original: np.ndarray          # Original BGR image
    grayscale: np.ndarray         # Grayscale version
    binary: np.ndarray            # Binary (thresholded) version
    denoised: np.ndarray          # Noise-removed version
    enhanced: np.ndarray          # Contrast-enhanced version
    edges: np.ndarray             # Canny edge map
    width: int
    height: int


class ImagePreprocessor:
    """
    OpenCV-based preprocessing pipeline for diagram images.

    Applies a series of transformations to optimize the image
    for OCR and shape detection downstream.
    """

    def __init__(
        self,
        clahe_clip: float = 2.0,
        clahe_grid: int = 8,
        blur_kernel: int = 5,
        morph_kernel: int = 3,
        canny_low: int = 50,
        canny_high: int = 150,
    ):
        self.clahe_clip = clahe_clip
        self.clahe_grid = clahe_grid
        self.blur_kernel = blur_kernel
        self.morph_kernel = morph_kernel
        self.canny_low = canny_low
        self.canny_high = canny_high

    def load_image(self, image_path: str) -> np.ndarray:
        """
        Load an image from disk, handling various formats.

        Args:
            image_path: Path to the image file.

        Returns:
            BGR numpy array.

        Raises:
            FileNotFoundError: If image cannot be loaded.
        """
        image = cv2.imread(image_path)
        if image is None:
            raise FileNotFoundError(f"Cannot load image: {image_path}")
        logger.info(f"Loaded image: {image_path} ({image.shape})")
        return image

    def to_grayscale(self, image: np.ndarray) -> np.ndarray:
        """Convert BGR image to grayscale."""
        if len(image.shape) == 2:
            return image
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    def adaptive_threshold(self, grayscale: np.ndarray) -> np.ndarray:
        """
        Apply adaptive thresholding for uneven lighting conditions.

        Uses Gaussian adaptive method which handles shadows and
        lighting gradients common in scanned images.
        """
        return cv2.adaptiveThreshold(
            grayscale,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            blockSize=11,
            C=2,
        )

    def remove_noise(self, image: np.ndarray) -> np.ndarray:
        """
        Remove noise using morphological operations.

        Applies opening (erosion → dilation) to remove small noise
        while preserving text and diagram strokes.
        """
        kernel = cv2.getStructuringElement(
            cv2.MORPH_RECT,
            (self.morph_kernel, self.morph_kernel),
        )
        # Opening removes small noise
        opened = cv2.morphologyEx(image, cv2.MORPH_OPEN, kernel)
        # Closing fills small gaps in strokes
        closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)
        return closed

    def enhance_contrast(self, grayscale: np.ndarray) -> np.ndarray:
        """
        Enhance contrast using CLAHE (Contrast Limited Adaptive
        Histogram Equalization).

        CLAHE is superior to global histogram equalization for
        images with varying lighting conditions.
        """
        clahe = cv2.createCLAHE(
            clipLimit=self.clahe_clip,
            tileGridSize=(self.clahe_grid, self.clahe_grid),
        )
        return clahe.apply(grayscale)

    def detect_edges(self, image: np.ndarray) -> np.ndarray:
        """
        Detect edges using Canny edge detector.

        The edge map is used for contour detection of shapes and arrows.
        """
        blurred = cv2.GaussianBlur(
            image,
            (self.blur_kernel, self.blur_kernel),
            0,
        )
        return cv2.Canny(blurred, self.canny_low, self.canny_high)

    def deskew(self, image: np.ndarray) -> np.ndarray:
        """
        Correct image skew using minimum area rectangle detection.

        Detects the dominant angle of text/lines and rotates to correct.
        Only corrects small angles (< 15°) to avoid over-rotation.
        """
        # Find all non-zero points (text/lines)
        coords = np.column_stack(np.where(image > 0))
        if len(coords) < 50:
            # Not enough content to determine skew
            return image

        # Get the minimum area bounding rectangle
        angle = cv2.minAreaRect(coords)[-1]

        # Normalize angle
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle

        # Only correct small skews
        if abs(angle) > 15 or abs(angle) < 0.5:
            return image

        logger.info(f"Deskewing image by {angle:.2f}°")
        h, w = image.shape[:2]
        center = (w // 2, h // 2)
        rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        return cv2.warpAffine(
            image,
            rotation_matrix,
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )

    def preprocess(self, image_path: str) -> PreprocessedImage:
        """
        Run the full preprocessing pipeline.

        Args:
            image_path: Path to the input image.

        Returns:
            PreprocessedImage with all variants.
        """
        logger.info(f"Starting preprocessing pipeline for: {image_path}")

        # Step 1: Load
        original = self.load_image(image_path)
        h, w = original.shape[:2]

        # Step 2: Grayscale
        grayscale = self.to_grayscale(original)

        # Step 3: Contrast enhancement
        enhanced = self.enhance_contrast(grayscale)

        # Step 4: Adaptive threshold
        binary = self.adaptive_threshold(enhanced)

        # Step 5: Deskew (on binary image)
        binary = self.deskew(binary)

        # Step 6: Noise removal
        denoised = self.remove_noise(binary)

        # Step 7: Edge detection (on enhanced grayscale)
        edges = self.detect_edges(enhanced)

        logger.info(
            f"Preprocessing complete: {w}x{h}, "
            f"binary unique={len(np.unique(binary))}"
        )

        return PreprocessedImage(
            original=original,
            grayscale=grayscale,
            binary=binary,
            denoised=denoised,
            enhanced=enhanced,
            edges=edges,
            width=w,
            height=h,
        )
