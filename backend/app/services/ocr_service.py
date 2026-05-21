"""
Region-based OCR service for handwritten heart diagram labels.

The important rule here is that OCR is never run directly over the whole
diagram. OpenCV first proposes probable label regions, then PaddleOCR is run
on individually enhanced crops. OCR output is accepted only when it maps
reasonably to known heart anatomy terms.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
import uuid
from typing import Any

import cv2
import numpy as np
from thefuzz import fuzz, process

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


EXPECTED_HEART_LABELS: tuple[str, ...] = (
    "Left Atrium",
    "Right Atrium",
    "Left Ventricle",
    "Right Ventricle",
    "Aorta",
    "Pulmonary Artery",
    "Pulmonary Vein",
    "Superior Vena Cava",
    "Inferior Vena Cava",
    "Septum",
)


HEART_ANATOMY_TERMS: dict[str, list[str]] = {
    "Left Atrium": [
        "left atrium",
        "left atria",
        "left auricle",
        "l atrium",
        "lt atrium",
        "l atria",
        "la",
    ],
    "Right Atrium": [
        "right atrium",
        "right atria",
        "right auricle",
        "r atrium",
        "rt atrium",
        "r atria",
        "ra",
    ],
    "Left Ventricle": [
        "left ventricle",
        "left ventricular",
        "l ventricle",
        "lt ventricle",
        "lv",
    ],
    "Right Ventricle": [
        "right ventricle",
        "right ventricular",
        "r ventricle",
        "rt ventricle",
        "rv",
    ],
    "Aorta": [
        "aorta",
        "aortic arch",
        "ascending aorta",
        "descending aorta",
    ],
    "Pulmonary Artery": [
        "pulmonary artery",
        "pulmonary arteries",
        "pulmonary trunk",
        "pulmonary art",
        "lung artery",
        "pa",
    ],
    "Pulmonary Vein": [
        "pulmonary vein",
        "pulmonary veins",
        "lung vein",
        "pv",
    ],
    "Superior Vena Cava": [
        "superior vena cava",
        "sup vena cava",
        "upper vena cava",
        "superior venacava",
        "svc",
    ],
    "Inferior Vena Cava": [
        "inferior vena cava",
        "inf vena cava",
        "lower vena cava",
        "inferior venacava",
        "ivc",
    ],
    "Septum": [
        "septum",
        "interventricular septum",
        "cardiac septum",
        "heart septum",
        "ivs",
        "wall",
    ],
}


# Common PaddleOCR handwriting confusions seen in student biology diagrams.
KNOWN_OCR_CONFUSIONS: dict[str, str] = {
    "aort": "Aorta",
    "aorla": "Aorta",
    "aorta": "Aorta",
    "aorta.": "Aorta",
    "aoita": "Aorta",
    "aorta arch": "Aorta",
    "vase": "Aorta",
    "vaes": "Aorta",
    "l atium": "Left Atrium",
    "left atium": "Left Atrium",
    "left atrun": "Left Atrium",
    "left atrim": "Left Atrium",
    "r atium": "Right Atrium",
    "right atium": "Right Atrium",
    "right atrun": "Right Atrium",
    "left ventriclee": "Left Ventricle",
    "left venticle": "Left Ventricle",
    "left ventricie": "Left Ventricle",
    "right venticle": "Right Ventricle",
    "right ventricie": "Right Ventricle",
    "pulmonary art": "Pulmonary Artery",
    "pulmonary artry": "Pulmonary Artery",
    "pulmonary ater": "Pulmonary Artery",
    "pulmonary vien": "Pulmonary Vein",
    "pulmonary vtin": "Pulmonary Vein",
    "superior ven cava": "Superior Vena Cava",
    "superior vena cova": "Superior Vena Cava",
    "inferior ven cava": "Inferior Vena Cava",
    "inferior vena cova": "Inferior Vena Cava",
    "septun": "Septum",
    "seplum": "Septum",
}


SHORT_EXACT_ALIASES = {
    alias: canonical
    for canonical, aliases in HEART_ANATOMY_TERMS.items()
    for alias in aliases
    if len(alias) <= 3
}


AMBIGUOUS_SINGLE_WORDS = {
    "left",
    "right",
    "upper",
    "lower",
    "superior",
    "inferior",
    "pulmonary",
    "vena",
    "cava",
    "atrium",
    "atria",
    "ventricle",
    "ventricular",
    "artery",
    "vein",
}


@dataclass
class TextRegion:
    """OpenCV-proposed probable label crop in original image coordinates."""

    region_id: int
    bbox: list[int]
    area: float
    density: float
    source: str = "contour"


@dataclass
class OCRCrop:
    """Preprocessed crop plus coordinate transform back to the original image."""

    image: np.ndarray
    scale: float
    border: int
    variant: str


@dataclass
class DetectedLabel:
    """A single text label detected by OCR."""

    text: str
    matched_term: str = ""
    bbox: list[float] = field(default_factory=list)
    confidence: float = 0.0
    match_score: int = 0
    region_id: int = -1
    preprocessing: str = ""
    accepted: bool = False


class OCRService:
    """
    PaddleOCR wrapper optimized for handwritten heart diagram labels.

    The pipeline is:
    1. Detect probable text regions with OpenCV contours and morphology.
    2. Crop and preprocess each region independently.
    3. Upscale each crop before OCR.
    4. Fuzzy-map OCR text to expected heart anatomy labels only.
    5. Save visual and JSON debug artifacts for inspection.
    """

    def __init__(self):
        self._ocr = None
        self._settings = get_settings()
        self._last_regions: list[TextRegion] = []
        self._last_debug_summary: dict[str, Any] = {}

    @property
    def last_debug_summary(self) -> dict[str, Any]:
        return self._last_debug_summary

    def _init_engine(self) -> None:
        """Lazily initialize PaddleOCR with relaxed small-text settings."""
        if self._ocr is not None:
            return

        self._configure_paddle_runtime()
        logger.info("Initializing PaddleOCR engine for region-based OCR...")
        try:
            from paddleocr import PaddleOCR

            self._ocr = PaddleOCR(
                lang=self._settings.ocr_lang,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
                text_det_thresh=0.20,
                text_det_box_thresh=0.30,
                text_det_unclip_ratio=2.2,
                text_rec_score_thresh=0.20,
                text_recognition_batch_size=8,
            )
            logger.info("PaddleOCR engine initialized successfully")
        except TypeError:
            # PaddleOCR 2.x accepts the older names and maps them internally in
            # newer builds. Keep the same tuning intent for both APIs.
            self._ocr = PaddleOCR(
                lang=self._settings.ocr_lang,
                use_angle_cls=False,
                use_gpu=self._settings.ocr_use_gpu,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                det_db_thresh=0.20,
                det_db_box_thresh=0.30,
                det_db_unclip_ratio=2.2,
                drop_score=0.20,
                rec_batch_num=8,
            )
            logger.info("PaddleOCR engine initialized with legacy settings")
        except Exception as e:
            logger.error(f"Failed to initialize PaddleOCR: {e}")
            raise

    @property
    def is_available(self) -> bool:
        """Check if PaddleOCR can be imported."""
        try:
            self._configure_paddle_runtime()
            import paddleocr  # noqa: F401

            return True
        except ImportError:
            return False

    def extract_text(
        self,
        image: np.ndarray,
        debug_id: str = "",
    ) -> list[DetectedLabel]:
        """
        Detect label regions and run OCR on each crop.

        Args:
            image: Original or preprocessed image as a numpy array.
            debug_id: Optional stable suffix for debug artifact filenames.

        Returns:
            Raw OCR labels with original-image bounding boxes.
        """
        self._init_engine()

        if image is None or image.size == 0:
            logger.warning("OCR extraction skipped: empty image")
            return []

        source_image = self._ensure_bgr(image)
        regions = self.detect_label_regions(source_image)
        self._last_regions = regions

        detected: list[DetectedLabel] = []
        logger.info(f"Running region-based OCR on {len(regions)} candidate crops")

        for region in regions:
            x, y, w, h = region.bbox
            crop = source_image[y : y + h, x : x + w]
            if crop.size == 0:
                continue

            best_for_region = self._ocr_crop(crop, region)
            for label in best_for_region:
                label.bbox = self._map_crop_bbox_to_image(label.bbox, region)
                detected.append(label)

        logger.info(f"Region OCR produced {len(detected)} raw text candidates")
        self._last_debug_summary = {
            "regions_detected": len(regions),
            "raw_ocr_candidates": len(detected),
            "debug_id": self._safe_debug_id(debug_id),
        }
        return detected

    def detect_label_regions(self, image: np.ndarray) -> list[TextRegion]:
        """
        Find probable handwritten label regions using contours and morphology.

        The detector first builds a mask of small, text-like components, then
        connects nearby characters into word/phrase boxes. Large diagram
        outlines are intentionally filtered out before OCR.
        """
        bgr = self._ensure_bgr(image)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        enhanced = self._clahe(gray)
        denoised = cv2.fastNlMeansDenoising(enhanced, None, h=14)
        sharpened = self._sharpen(denoised)
        binary_inv = cv2.adaptiveThreshold(
            sharpened,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            blockSize=31,
            C=12,
        )

        img_h, img_w = binary_inv.shape[:2]
        image_area = img_h * img_w
        char_mask = np.zeros_like(binary_inv)

        contours, _ = cv2.findContours(
            binary_inv,
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE,
        )

        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = float(w * h)
            if area < max(6, image_area * 0.00001):
                continue
            if area > image_area * 0.015:
                continue
            if h < max(4, img_h * 0.006) or h > img_h * 0.18:
                continue
            if w > img_w * 0.28:
                continue
            aspect = w / max(h, 1)
            if aspect > 10:
                continue
            density = cv2.countNonZero(binary_inv[y : y + h, x : x + w]) / max(area, 1)
            if density < 0.05 or density > 0.92:
                continue
            cv2.drawContours(char_mask, [contour], -1, 255, thickness=cv2.FILLED)

        close_w = max(15, img_w // 45)
        close_h = max(5, img_h // 180)
        close_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (close_w, close_h))
        connected = cv2.morphologyEx(char_mask, cv2.MORPH_CLOSE, close_kernel)

        dilate_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 3))
        connected = cv2.dilate(connected, dilate_kernel, iterations=1)

        contours, _ = cv2.findContours(
            connected,
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE,
        )

        boxes: list[list[int]] = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = float(w * h)
            if not self._is_plausible_label_box(x, y, w, h, img_w, img_h, image_area):
                continue

            density = cv2.countNonZero(binary_inv[y : y + h, x : x + w]) / max(area, 1)
            if density < 0.015 or density > 0.70:
                continue

            boxes.append(self._pad_box([x, y, w, h], img_w, img_h, pad_ratio=0.22))

        boxes = self._merge_overlapping_boxes(boxes, img_w, img_h)
        used_fallback = False
        if not boxes:
            boxes = self._fallback_label_regions(img_w, img_h)
            used_fallback = True

        regions: list[TextRegion] = []
        for idx, box in enumerate(sorted(boxes, key=lambda b: (b[1], b[0]))):
            x, y, w, h = box
            crop_mask = binary_inv[y : y + h, x : x + w]
            density = cv2.countNonZero(crop_mask) / max(float(w * h), 1.0)
            regions.append(
                TextRegion(
                    region_id=idx,
                    bbox=[int(x), int(y), int(w), int(h)],
                    area=float(w * h),
                    density=round(float(density), 4),
                    source="fallback" if used_fallback else "contour",
                )
            )

        logger.info(f"Detected {len(regions)} probable OCR label regions")
        return regions[:48]

    def match_labels(
        self,
        detected: list[DetectedLabel],
        threshold: int | None = None,
    ) -> list[DetectedLabel]:
        """
        Fuzzy-match OCR text against expected heart anatomy labels only.

        Random text is left unmatched and will not enter the parsed graph.
        """
        if threshold is None:
            threshold = min(self._settings.fuzzy_match_threshold, 78)

        alias_map, all_aliases = self._build_alias_index()

        for label in detected:
            query = self._normalize_text(label.text)
            label.accepted = False
            label.matched_term = ""
            label.match_score = 0

            if not query or len(query) < 2:
                continue

            if query in AMBIGUOUS_SINGLE_WORDS:
                continue

            if query in KNOWN_OCR_CONFUSIONS:
                label.matched_term = KNOWN_OCR_CONFUSIONS[query]
                label.match_score = 96
                label.accepted = True
                continue

            if query in alias_map:
                label.matched_term = alias_map[query]
                label.match_score = 100
                label.accepted = True
                continue

            # Do not fuzzy-match tiny abbreviations; "la", "ra", "pa", etc.
            # are accepted only when OCR gets the exact acronym.
            if len(query) <= 3:
                if query in SHORT_EXACT_ALIASES:
                    label.matched_term = SHORT_EXACT_ALIASES[query]
                    label.match_score = 100
                    label.accepted = True
                continue

            match = process.extractOne(
                query,
                all_aliases,
                scorer=self._anatomy_score,
            )
            if not match:
                continue

            matched_alias, match_score = match[0], int(match[1])
            canonical = alias_map[matched_alias]
            dynamic_threshold = self._dynamic_threshold(query, matched_alias, threshold)

            if match_score >= dynamic_threshold:
                label.matched_term = canonical
                label.match_score = match_score
                label.accepted = True
                logger.debug(
                    "Fuzzy matched '%s' -> '%s' (score=%s, threshold=%s)",
                    label.text,
                    canonical,
                    match_score,
                    dynamic_threshold,
                )
            else:
                logger.debug(
                    "Rejected OCR text '%s' (best=%s score=%s threshold=%s)",
                    label.text,
                    matched_alias,
                    match_score,
                    dynamic_threshold,
                )

        matched_count = sum(1 for label in detected if label.accepted)
        logger.info(
            "Label validation accepted %s/%s OCR candidates",
            matched_count,
            len(detected),
        )
        return detected

    def extract_and_match(
        self,
        image: np.ndarray,
        debug_id: str = "",
    ) -> list[DetectedLabel]:
        """
        Detect regions, OCR each crop, fuzzy-match, validate, and deduplicate.
        """
        detected = self.extract_text(image, debug_id=debug_id)
        matched = self.match_labels(detected)
        accepted = self._dedupe_accepted_labels(matched)
        self._save_debug_artifacts(image, self._last_regions, matched, accepted, debug_id)
        return accepted

    def _ocr_crop(
        self,
        crop: np.ndarray,
        region: TextRegion,
    ) -> list[DetectedLabel]:
        labels: list[DetectedLabel] = []

        for prepared in self._preprocess_label_crop(crop):
            results = self._run_ocr(prepared.image)
            crop_labels = self._parse_ocr_results(
                results,
                region_id=region.region_id,
                preprocessing=prepared.variant,
            )
            if crop_labels:
                for label in crop_labels:
                    label.bbox = self._unscale_crop_bbox(label.bbox, prepared)
                labels.extend(crop_labels)

        return self._dedupe_region_text(labels)

    def _run_ocr(self, image: np.ndarray) -> Any:
        """Run PaddleOCR with relaxed thresholds on a single preprocessed crop."""
        try:
            if hasattr(self._ocr, "predict"):
                return self._ocr.predict(
                    image,
                    use_textline_orientation=False,
                    text_det_thresh=0.20,
                    text_det_box_thresh=0.30,
                    text_det_unclip_ratio=2.2,
                    text_rec_score_thresh=0.20,
                )
            return self._ocr.ocr(image, cls=True)
        except TypeError:
            try:
                return self._ocr.ocr(image)
            except Exception as e:
                logger.error(f"PaddleOCR.ocr() failed for crop: {e}")
                return []
        except Exception as e:
            logger.error(f"PaddleOCR failed for crop: {e}")
            return []

    def _parse_ocr_results(
        self,
        results: Any,
        region_id: int,
        preprocessing: str,
    ) -> list[DetectedLabel]:
        if not results:
            return []

        labels: list[DetectedLabel] = []

        # PaddleOCR 3.x returns OCRResult objects with rec_texts/rec_scores.
        for result in self._as_iterable_results(results):
            rec_texts = self._result_get(result, "rec_texts")
            rec_scores = self._result_get(result, "rec_scores")
            rec_polys = self._first_present(
                self._result_get(result, "rec_polys"),
                self._result_get(result, "dt_polys"),
                self._result_get(result, "rec_boxes"),
            )
            if rec_texts is not None:
                labels.extend(
                    self._labels_from_rec_fields(
                        rec_texts,
                        rec_scores,
                        rec_polys,
                        region_id,
                        preprocessing,
                    )
                )
                continue

            labels.extend(
                self._labels_from_legacy_result(result, region_id, preprocessing)
            )

        return labels

    def _labels_from_rec_fields(
        self,
        rec_texts: Any,
        rec_scores: Any,
        rec_polys: Any,
        region_id: int,
        preprocessing: str,
    ) -> list[DetectedLabel]:
        labels: list[DetectedLabel] = []
        texts = list(rec_texts) if rec_texts is not None else []
        scores = list(rec_scores) if rec_scores is not None else [1.0] * len(texts)
        polys = list(rec_polys) if rec_polys is not None else [[] for _ in texts]

        for idx, text in enumerate(texts):
            clean_text = str(text).strip()
            score = self._safe_float(scores[idx] if idx < len(scores) else 1.0)
            if len(clean_text) < 2 or score < 0.12:
                continue
            bbox = self._poly_to_bbox(polys[idx] if idx < len(polys) else [])
            labels.append(
                DetectedLabel(
                    text=clean_text,
                    bbox=bbox,
                    confidence=score,
                    region_id=region_id,
                    preprocessing=preprocessing,
                )
            )

        return labels

    def _labels_from_legacy_result(
        self,
        result: Any,
        region_id: int,
        preprocessing: str,
    ) -> list[DetectedLabel]:
        lines = self._legacy_lines(result)
        labels: list[DetectedLabel] = []

        for line in lines:
            try:
                bbox_points = line[0]
                text = str(line[1][0]).strip()
                confidence = float(line[1][1])
            except (TypeError, ValueError, IndexError):
                continue

            if len(text) < 2 or confidence < 0.12:
                continue

            labels.append(
                DetectedLabel(
                    text=text,
                    bbox=self._poly_to_bbox(bbox_points),
                    confidence=confidence,
                    region_id=region_id,
                    preprocessing=preprocessing,
                )
            )

        return labels

    def _preprocess_label_crop(self, crop: np.ndarray) -> list[OCRCrop]:
        gray = cv2.cvtColor(self._ensure_bgr(crop), cv2.COLOR_BGR2GRAY)
        enhanced = self._clahe(gray)
        denoised = cv2.fastNlMeansDenoising(enhanced, None, h=12)
        sharpened = self._sharpen(denoised)
        binary = cv2.adaptiveThreshold(
            sharpened,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            blockSize=31,
            C=10,
        )

        variants = [
            ("enhanced_sharp_x3", sharpened),
            ("adaptive_binary_x3", binary),
            ("enhanced_sharp_rot_neg8_x3", self._rotate_crop(sharpened, -8)),
            ("enhanced_sharp_rot_pos8_x3", self._rotate_crop(sharpened, 8)),
        ]
        prepared: list[OCRCrop] = []
        scale = 3.0
        border = 18

        for name, variant in variants:
            upscaled = cv2.resize(
                variant,
                None,
                fx=scale,
                fy=scale,
                interpolation=cv2.INTER_CUBIC,
            )
            bordered = cv2.copyMakeBorder(
                upscaled,
                border,
                border,
                border,
                border,
                cv2.BORDER_CONSTANT,
                value=255,
            )
            prepared.append(
                OCRCrop(
                    image=cv2.cvtColor(bordered, cv2.COLOR_GRAY2BGR),
                    scale=scale,
                    border=border,
                    variant=name,
                )
            )

        return prepared

    def _build_alias_index(self) -> tuple[dict[str, str], list[str]]:
        alias_map: dict[str, str] = {}
        for canonical in EXPECTED_HEART_LABELS:
            aliases = HEART_ANATOMY_TERMS[canonical]
            alias_map[self._normalize_text(canonical)] = canonical
            for alias in aliases:
                alias_map[self._normalize_text(alias)] = canonical
        for alias, canonical in KNOWN_OCR_CONFUSIONS.items():
            alias_map[self._normalize_text(alias)] = canonical
        all_aliases = sorted(alias_map)
        return alias_map, all_aliases

    def _anatomy_score(self, query: str, alias: str, **_: Any) -> int:
        return max(
            fuzz.WRatio(query, alias),
            fuzz.token_sort_ratio(query, alias),
            fuzz.token_set_ratio(query, alias),
            fuzz.partial_ratio(query, alias) if len(query) >= 5 else 0,
        )

    def _dynamic_threshold(self, query: str, alias: str, base_threshold: int) -> int:
        query_tokens = query.split()
        alias_tokens = alias.split()
        if len(query_tokens) >= 2 or len(alias_tokens) >= 2:
            return min(base_threshold, 72)
        if len(query) <= 5:
            return min(base_threshold, 80)
        return min(base_threshold, 76)

    def _dedupe_accepted_labels(
        self,
        labels: list[DetectedLabel],
    ) -> list[DetectedLabel]:
        by_term: dict[str, DetectedLabel] = {}
        for label in labels:
            if not label.accepted or not label.matched_term:
                continue
            existing = by_term.get(label.matched_term)
            if existing is None or self._effective_score(label) > self._effective_score(existing):
                by_term[label.matched_term] = label
        return sorted(by_term.values(), key=lambda label: label.matched_term)

    def _dedupe_region_text(
        self,
        labels: list[DetectedLabel],
    ) -> list[DetectedLabel]:
        best: dict[str, DetectedLabel] = {}
        for label in labels:
            key = self._normalize_text(label.text)
            existing = best.get(key)
            if existing is None or label.confidence > existing.confidence:
                best[key] = label
        return list(best.values())

    def _effective_score(self, label: DetectedLabel) -> float:
        return (label.confidence * 0.55) + ((label.match_score / 100.0) * 0.45)

    def _is_plausible_label_box(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        img_w: int,
        img_h: int,
        image_area: int,
    ) -> bool:
        area = w * h
        if area < max(45, image_area * 0.00008):
            return False
        if area > image_area * 0.08:
            return False
        if w < max(10, img_w * 0.018) or h < max(7, img_h * 0.012):
            return False
        if w > img_w * 0.78 or h > img_h * 0.22:
            return False
        aspect = w / max(h, 1)
        return 0.35 <= aspect <= 18

    def _merge_overlapping_boxes(
        self,
        boxes: list[list[int]],
        img_w: int,
        img_h: int,
    ) -> list[list[int]]:
        if not boxes:
            return []

        merged = [box[:] for box in boxes]
        changed = True
        while changed:
            changed = False
            next_boxes: list[list[int]] = []
            while merged:
                current = merged.pop(0)
                i = 0
                while i < len(merged):
                    if self._boxes_close(current, merged[i]):
                        current = self._union_boxes(current, merged.pop(i), img_w, img_h)
                        changed = True
                    else:
                        i += 1
                next_boxes.append(current)
            merged = next_boxes

        return merged

    def _boxes_close(self, a: list[int], b: list[int]) -> bool:
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        ax2, ay2 = ax + aw, ay + ah
        bx2, by2 = bx + bw, by + bh

        horizontal_gap = max(0, max(bx - ax2, ax - bx2))
        vertical_gap = max(0, max(by - ay2, ay - by2))
        vertical_overlap = min(ay2, by2) - max(ay, by)
        min_h = max(1, min(ah, bh))

        intersects = horizontal_gap == 0 and vertical_gap == 0
        same_line = vertical_overlap > min_h * 0.35 and horizontal_gap < max(28, min_h * 2.5)
        stacked_label = horizontal_gap < 20 and vertical_gap < max(12, min_h * 0.8)
        return intersects or same_line or stacked_label

    def _union_boxes(
        self,
        a: list[int],
        b: list[int],
        img_w: int,
        img_h: int,
    ) -> list[int]:
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        x1 = max(0, min(ax, bx))
        y1 = max(0, min(ay, by))
        x2 = min(img_w, max(ax + aw, bx + bw))
        y2 = min(img_h, max(ay + ah, by + bh))
        return [x1, y1, x2 - x1, y2 - y1]

    def _pad_box(
        self,
        box: list[int],
        img_w: int,
        img_h: int,
        pad_ratio: float,
    ) -> list[int]:
        x, y, w, h = box
        pad_x = max(6, int(w * pad_ratio))
        pad_y = max(5, int(h * pad_ratio))
        x1 = max(0, x - pad_x)
        y1 = max(0, y - pad_y)
        x2 = min(img_w, x + w + pad_x)
        y2 = min(img_h, y + h + pad_y)
        return [x1, y1, x2 - x1, y2 - y1]

    def _fallback_label_regions(self, img_w: int, img_h: int) -> list[list[int]]:
        """Non-whole-image fallback tiles when contour text detection fails."""
        logger.warning("No contour text regions found; using label-band fallback crops")
        band_h = max(32, img_h // 4)
        band_w = max(48, img_w // 3)
        return [
            [0, 0, img_w, band_h],
            [0, img_h - band_h, img_w, band_h],
            [0, band_h // 2, band_w, img_h - band_h],
            [img_w - band_w, band_h // 2, band_w, img_h - band_h],
        ]

    def _save_debug_artifacts(
        self,
        image: np.ndarray,
        regions: list[TextRegion],
        all_labels: list[DetectedLabel],
        accepted_labels: list[DetectedLabel],
        debug_id: str,
    ) -> None:
        try:
            results_dir = Path(self._settings.results_path)
            results_dir.mkdir(parents=True, exist_ok=True)
            safe_id = self._safe_debug_id(debug_id)

            visual_path = results_dir / f"ocr_debug_{safe_id}.png"
            json_path = results_dir / f"ocr_debug_{safe_id}.json"

            canvas = self._ensure_bgr(image).copy()
            for region in regions:
                x, y, w, h = region.bbox
                cv2.rectangle(canvas, (x, y), (x + w, y + h), (255, 180, 0), 2)
                cv2.putText(
                    canvas,
                    f"R{region.region_id}",
                    (x, max(15, y - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (255, 140, 0),
                    1,
                    cv2.LINE_AA,
                )

            for label in all_labels:
                x, y, w, h = [int(round(v)) for v in label.bbox]
                color = (36, 180, 75) if label.accepted else (40, 40, 230)
                cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 2)
                caption = self._debug_caption(label)
                cv2.putText(
                    canvas,
                    caption[:58],
                    (x, min(canvas.shape[0] - 5, y + h + 16)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.43,
                    color,
                    1,
                    cv2.LINE_AA,
                )

            cv2.imwrite(str(visual_path), canvas)

            payload = {
                "regions": [asdict(region) for region in regions],
                "ocr_outputs": [self._label_debug_dict(label) for label in all_labels],
                "accepted_labels": [
                    self._label_debug_dict(label) for label in accepted_labels
                ],
            }
            json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

            self._last_debug_summary = {
                "regions_detected": len(regions),
                "raw_ocr_candidates": len(all_labels),
                "accepted_labels": len(accepted_labels),
                "visualization": str(visual_path),
                "details": str(json_path),
            }
            logger.info("OCR debug artifacts written to %s", visual_path)
        except Exception as e:
            logger.warning(f"Failed to write OCR debug artifacts: {e}")

    def _debug_caption(self, label: DetectedLabel) -> str:
        if label.accepted:
            return (
                f"{label.text}->{label.matched_term} "
                f"ocr={label.confidence:.2f} match={label.match_score}"
            )
        return f"{label.text} rejected ocr={label.confidence:.2f}"

    def _label_debug_dict(self, label: DetectedLabel) -> dict[str, Any]:
        return {
            "region_id": label.region_id,
            "raw_text": label.text,
            "matched_term": label.matched_term,
            "ocr_confidence": round(float(label.confidence), 4),
            "match_score": int(label.match_score),
            "accepted": bool(label.accepted),
            "bbox": [round(float(v), 2) for v in label.bbox],
            "preprocessing": label.preprocessing,
        }

    def _normalize_text(self, text: str) -> str:
        value = text.lower().strip()
        value = value.replace("|", "l")
        value = value.replace("0", "o")
        value = value.replace("1", "l")
        value = value.replace("5", "s")
        value = re.sub(r"[^a-z]+", " ", value)
        return re.sub(r"\s+", " ", value).strip()

    def _ensure_bgr(self, image: np.ndarray) -> np.ndarray:
        if image.ndim == 2:
            return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        if image.shape[2] == 4:
            return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
        return image

    def _clahe(self, gray: np.ndarray) -> np.ndarray:
        clahe = cv2.createCLAHE(clipLimit=2.6, tileGridSize=(8, 8))
        return clahe.apply(gray)

    def _sharpen(self, gray: np.ndarray) -> np.ndarray:
        blurred = cv2.GaussianBlur(gray, (0, 0), sigmaX=1.0)
        return cv2.addWeighted(gray, 1.65, blurred, -0.65, 0)

    def _rotate_crop(self, gray: np.ndarray, angle: float) -> np.ndarray:
        h, w = gray.shape[:2]
        matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        return cv2.warpAffine(
            gray,
            matrix,
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=255,
        )

    def _unscale_crop_bbox(self, bbox: list[float], prepared: OCRCrop) -> list[float]:
        if not bbox:
            return []
        x, y, w, h = bbox
        x = max(0.0, (x - prepared.border) / prepared.scale)
        y = max(0.0, (y - prepared.border) / prepared.scale)
        return [x, y, max(1.0, w / prepared.scale), max(1.0, h / prepared.scale)]

    def _map_crop_bbox_to_image(
        self,
        bbox: list[float],
        region: TextRegion,
    ) -> list[float]:
        rx, ry, rw, rh = region.bbox
        if not bbox:
            return [float(rx), float(ry), float(rw), float(rh)]
        x, y, w, h = bbox
        x = min(max(0.0, x), float(rw))
        y = min(max(0.0, y), float(rh))
        w = min(max(1.0, w), float(rw) - x)
        h = min(max(1.0, h), float(rh) - y)
        return [round(rx + x, 2), round(ry + y, 2), round(w, 2), round(h, 2)]

    def _poly_to_bbox(self, points: Any) -> list[float]:
        try:
            arr = np.array(points, dtype=float)
            if arr.size == 0:
                return []
            if arr.ndim == 1 and arr.size == 4:
                x1, y1, x2, y2 = arr.tolist()
                return [x1, y1, max(1.0, x2 - x1), max(1.0, y2 - y1)]
            arr = arr.reshape(-1, 2)
            xs = arr[:, 0]
            ys = arr[:, 1]
            x1 = float(xs.min())
            y1 = float(ys.min())
            return [x1, y1, float(xs.max() - x1), float(ys.max() - y1)]
        except Exception:
            return []

    def _as_iterable_results(self, results: Any) -> list[Any]:
        if isinstance(results, list):
            if len(results) == 1 and isinstance(results[0], list):
                return [results[0]]
            return results
        return [results]

    def _legacy_lines(self, result: Any) -> list[Any]:
        if not isinstance(result, list):
            return []
        if result and self._is_legacy_line(result[0]):
            return result
        if len(result) == 1 and isinstance(result[0], list):
            nested = result[0]
            if nested and self._is_legacy_line(nested[0]):
                return nested
        return []

    def _is_legacy_line(self, item: Any) -> bool:
        return (
            isinstance(item, (list, tuple))
            and len(item) >= 2
            and isinstance(item[1], (list, tuple))
            and len(item[1]) >= 2
        )

    def _result_get(self, result: Any, key: str) -> Any:
        try:
            if isinstance(result, dict):
                return result.get(key)
            if key in result:
                return result[key]
        except Exception:
            pass
        try:
            return result.json["res"].get(key)
        except Exception:
            return None

    def _first_present(self, *values: Any) -> Any:
        for value in values:
            if value is not None:
                return value
        return None

    def _safe_float(self, value: Any) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    def _safe_debug_id(self, debug_id: str) -> str:
        clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", debug_id or "").strip("_")
        return (clean[:60] if clean else uuid.uuid4().hex[:12])

    def _configure_paddle_runtime(self) -> None:
        """Avoid PaddlePaddle oneDNN/PIR crashes seen on some Windows builds."""
        os.environ.setdefault("FLAGS_use_mkldnn", "0")
        os.environ.setdefault("FLAGS_use_onednn", "0")
        os.environ.setdefault("FLAGS_enable_pir_api", "0")
