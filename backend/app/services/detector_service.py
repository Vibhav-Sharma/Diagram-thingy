"""
YOLOv8 object detection service for heart component detection.

Handles:
- Loading pretrained or custom YOLOv8 model
- Running inference on diagram images
- Extracting detected components with bounding boxes
- Graceful fallback when no custom model is available
"""

from __future__ import annotations
from dataclasses import dataclass, field
import os
import numpy as np
from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

CLASS_TO_LABEL: dict[str, str] = {
    "left_atrium": "Left Atrium",
    "right_atrium": "Right Atrium",
    "left_ventricle": "Left Ventricle",
    "right_ventricle": "Right Ventricle",
    "aorta": "Aorta",
    "pulmonary_artery": "Pulmonary Artery",
    "pulmonary_vein": "Pulmonary Vein",
    "superior_vena_cava": "Superior Vena Cava",
    "inferior_vena_cava": "Inferior Vena Cava",
    "septum": "Septum",
    "arrow": "Arrow",
    "valve": "Valve",
}


@dataclass
class DetectedComponent:
    """A single component detected by YOLO."""
    class_name: str
    label: str = ""
    bbox: list[float] = field(default_factory=list)
    confidence: float = 0.0
    class_id: int = -1


class DetectorService:
    """YOLOv8 wrapper with graceful fallback."""

    def __init__(self):
        self._model = None
        self._settings = get_settings()
        self._available = False

    def _configure_ultralytics_runtime(self) -> None:
        config_dir = self._settings.results_path / "ultralytics"
        config_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("YOLO_CONFIG_DIR", str(config_dir))

    def _init_model(self) -> None:
        if self._model is not None:
            return
        try:
            self._configure_ultralytics_runtime()
            from ultralytics import YOLO
            model_path = self._settings.yolo_model_path
            if self._settings.yolo_use_custom_model:
                model_path = self._settings.yolo_custom_model_path
            logger.info(f"Loading YOLOv8 model: {model_path}")
            self._model = YOLO(model_path)
            self._available = True
            logger.info("YOLOv8 model loaded successfully")
        except Exception as e:
            logger.warning(f"Failed to load YOLOv8 model: {e}")
            self._available = False

    @property
    def is_available(self) -> bool:
        try:
            self._configure_ultralytics_runtime()
            import ultralytics  # noqa: F401
            return True
        except Exception as e:
            logger.warning(f"YOLOv8 availability check failed: {e}")
            return False

    def detect(self, image: np.ndarray) -> list[DetectedComponent]:
        """Run object detection on an image. Returns empty list on fallback."""
        self._init_model()
        if not self._available or self._model is None:
            logger.warning("YOLO not available — skipping detection.")
            return []

        logger.info("Running YOLOv8 inference...")
        results = self._model(
            image, conf=self._settings.yolo_confidence_threshold, verbose=False,
        )
        detected: list[DetectedComponent] = []
        for result in results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                confidence = float(box.conf[0])
                class_id = int(box.cls[0])
                class_name = result.names.get(class_id, f"class_{class_id}")
                label = CLASS_TO_LABEL.get(class_name, class_name)
                detected.append(DetectedComponent(
                    class_name=class_name, label=label,
                    bbox=[x1, y1, x2 - x1, y2 - y1],
                    confidence=confidence, class_id=class_id,
                ))
        logger.info(f"YOLO detected {len(detected)} components")
        return detected
