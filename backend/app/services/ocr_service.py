"""
OCR service using PaddleOCR for handwritten text extraction.

Handles:
- Initializing PaddleOCR engine
- Running OCR on preprocessed images
- Post-processing: fuzzy matching detected text against known anatomy terms
- Returning structured label detections with bounding boxes and confidence
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from thefuzz import fuzz, process

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Canonical heart anatomy terms for fuzzy matching
HEART_ANATOMY_TERMS: dict[str, list[str]] = {
    "Left Atrium": ["left atrium", "la", "l. atrium", "lt atrium", "left auricle"],
    "Right Atrium": ["right atrium", "ra", "r. atrium", "rt atrium", "right auricle"],
    "Left Ventricle": ["left ventricle", "lv", "l. ventricle", "lt ventricle"],
    "Right Ventricle": ["right ventricle", "rv", "r. ventricle", "rt ventricle"],
    "Aorta": ["aorta", "aortic arch", "ascending aorta", "descending aorta"],
    "Pulmonary Artery": ["pulmonary artery", "pa", "pulmonary trunk", "lung artery"],
    "Pulmonary Vein": ["pulmonary vein", "pv", "pulmonary veins", "lung vein"],
    "Superior Vena Cava": ["superior vena cava", "svc", "sup. vena cava", "upper vena cava"],
    "Inferior Vena Cava": ["inferior vena cava", "ivc", "inf. vena cava", "lower vena cava"],
    "Septum": ["septum", "interventricular septum", "ivs", "cardiac septum", "wall"],
    "Tricuspid Valve": ["tricuspid valve", "tricuspid", "tv"],
    "Mitral Valve": ["mitral valve", "mitral", "bicuspid valve", "bicuspid", "mv"],
    "Pulmonary Valve": ["pulmonary valve", "pulmonic valve"],
    "Aortic Valve": ["aortic valve", "av"],
}


@dataclass
class DetectedLabel:
    """A single text label detected by OCR."""

    text: str                       # Raw OCR text
    matched_term: str = ""          # Matched canonical anatomy term
    bbox: list[float] = field(default_factory=list)  # [x, y, w, h]
    confidence: float = 0.0         # OCR confidence score
    match_score: int = 0            # Fuzzy match score (0-100)


class OCRService:
    """
    PaddleOCR wrapper for extracting handwritten labels from diagrams.

    Initializes the OCR engine lazily on first use to avoid
    loading models at import time.
    """

    def __init__(self):
        self._ocr = None
        self._settings = get_settings()

    def _init_engine(self) -> None:
        """Lazily initialize PaddleOCR engine."""
        if self._ocr is not None:
            return

        logger.info("Initializing PaddleOCR engine...")
        try:
            from paddleocr import PaddleOCR

            self._ocr = PaddleOCR(
                use_textline_orientation=True,
                lang=self._settings.ocr_lang,
            )
            logger.info("PaddleOCR engine initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize PaddleOCR: {e}")
            raise

    @property
    def is_available(self) -> bool:
        """Check if PaddleOCR can be imported."""
        try:
            import paddleocr  # noqa: F401
            return True
        except ImportError:
            return False

    def extract_text(self, image: np.ndarray) -> list[DetectedLabel]:
        """
        Run OCR on an image and extract text regions.

        Args:
            image: Preprocessed image as numpy array (BGR or grayscale).

        Returns:
            List of DetectedLabel with raw text, bounding boxes,
            and confidence scores.
        """
        self._init_engine()

        logger.info("Running OCR extraction...")
        results = self._ocr.ocr(image, cls=True)

        detected: list[DetectedLabel] = []

        if not results or not results[0]:
            logger.warning("No text detected by OCR")
            return detected

        for line in results[0]:
            # PaddleOCR format: [bbox_points, (text, confidence)]
            bbox_points = line[0]
            text = line[1][0]
            confidence = float(line[1][1])

            # Convert polygon bbox to [x, y, w, h]
            xs = [p[0] for p in bbox_points]
            ys = [p[1] for p in bbox_points]
            x = min(xs)
            y = min(ys)
            w = max(xs) - x
            h = max(ys) - y

            # Skip very short or low-confidence detections
            if len(text.strip()) < 2 or confidence < 0.3:
                continue

            detected.append(DetectedLabel(
                text=text.strip(),
                bbox=[x, y, w, h],
                confidence=confidence,
            ))

        logger.info(f"OCR detected {len(detected)} text regions")
        return detected

    def match_labels(
        self,
        detected: list[DetectedLabel],
        threshold: int | None = None,
    ) -> list[DetectedLabel]:
        """
        Fuzzy-match detected OCR text against known anatomy terms.

        Uses thefuzz library for approximate string matching to handle
        handwriting recognition errors (e.g., "Aorla" → "Aorta").

        Args:
            detected: List of DetectedLabel from extract_text.
            threshold: Minimum fuzzy match score (0-100). Defaults to config value.

        Returns:
            Updated list with matched_term and match_score populated.
        """
        if threshold is None:
            threshold = self._settings.fuzzy_match_threshold

        # Build flat list of all aliases → canonical term
        alias_map: dict[str, str] = {}
        all_aliases: list[str] = []
        for canonical, aliases in HEART_ANATOMY_TERMS.items():
            for alias in aliases:
                alias_map[alias] = canonical
                all_aliases.append(alias)

        for label in detected:
            query = label.text.lower().strip()

            # Try exact match first
            if query in alias_map:
                label.matched_term = alias_map[query]
                label.match_score = 100
                continue

            # Fuzzy match
            match = process.extractOne(
                query,
                all_aliases,
                scorer=fuzz.token_sort_ratio,
            )

            if match and match[1] >= threshold:
                matched_alias = match[0]
                label.matched_term = alias_map[matched_alias]
                label.match_score = match[1]
                logger.debug(
                    f"Fuzzy matched '{label.text}' → '{label.matched_term}' "
                    f"(score: {label.match_score})"
                )
            else:
                label.matched_term = ""
                label.match_score = match[1] if match else 0
                logger.debug(
                    f"No match for '{label.text}' "
                    f"(best: {match[1] if match else 0})"
                )

        matched_count = sum(1 for l in detected if l.matched_term)
        logger.info(
            f"Label matching: {matched_count}/{len(detected)} "
            f"labels matched to anatomy terms"
        )
        return detected

    def extract_and_match(self, image: np.ndarray) -> list[DetectedLabel]:
        """
        Convenience method: extract text then fuzzy-match in one call.

        Args:
            image: Input image array.

        Returns:
            List of DetectedLabel with matching applied.
        """
        detected = self.extract_text(image)
        return self.match_labels(detected)
