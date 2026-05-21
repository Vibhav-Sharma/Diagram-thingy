"""
Diagram parser: combines OCR, YOLO, and contour detection into a unified graph.

This is the integration layer that takes raw outputs from individual
detection services and produces a structured DiagramGraph.
"""

from __future__ import annotations

from app.schemas.diagram import DiagramGraph, GraphNode, GraphConnection, DiagramMetadata
from app.services.ocr_service import DetectedLabel
from app.services.detector_service import DetectedComponent
from app.services.contour_service import ContourDetectionResult
from app.core.logging import get_logger

logger = get_logger(__name__)


def _compute_region(bbox: list[float], img_w: int, img_h: int) -> str:
    """Determine spatial region of a bounding box within the image."""
    if not bbox or img_w == 0 or img_h == 0:
        return "unknown"
    cx = bbox[0] + bbox[2] / 2
    cy = bbox[1] + bbox[3] / 2
    # Divide image into 3x3 grid
    col = "left" if cx < img_w / 3 else ("right" if cx > 2 * img_w / 3 else "center")
    row = "upper" if cy < img_h / 3 else ("lower" if cy > 2 * img_h / 3 else "middle")

    if row == "middle" and col == "center":
        return "center"
    if row == "upper" and col == "center":
        return "top_center"
    return f"{row}_{col}"


class DiagramParser:
    """
    Combines outputs from OCR, YOLO, and contour services
    into a unified DiagramGraph representation.
    """

    def parse(
        self,
        ocr_labels: list[DetectedLabel],
        yolo_components: list[DetectedComponent],
        contour_result: ContourDetectionResult,
        image_width: int,
        image_height: int,
        ocr_debug: dict | None = None,
    ) -> DiagramGraph:
        """
        Build a DiagramGraph from all detection sources.

        Priority logic:
        1. OCR labels that fuzzy-matched anatomy terms → primary nodes
        2. YOLO detections → supplement/verify OCR nodes
        3. Contour connections → graph edges

        Args:
            ocr_labels: Matched labels from OCR service.
            yolo_components: Detected components from YOLO.
            contour_result: Shapes, arrows, connections from contour service.
            image_width: Original image width.
            image_height: Original image height.

        Returns:
            Unified DiagramGraph.
        """
        nodes: list[GraphNode] = []
        seen_labels: set[str] = set()

        # --- Step 1: Add OCR-matched labels as nodes ---
        ocr_confidences = []
        for label in ocr_labels:
            if not label.matched_term:
                continue
            if label.matched_term in seen_labels:
                # Keep the higher-confidence detection
                existing = next(
                    (n for n in nodes if n.label == label.matched_term), None
                )
                if existing and label.confidence > existing.confidence:
                    existing.confidence = label.confidence
                    existing.bbox = label.bbox
                    existing.raw_text = label.text
                continue

            region = _compute_region(label.bbox, image_width, image_height)
            nodes.append(GraphNode(
                label=label.matched_term,
                raw_text=label.text,
                bbox=label.bbox,
                confidence=label.confidence,
                region=region,
                source="ocr",
            ))
            seen_labels.add(label.matched_term)
            ocr_confidences.append(label.confidence)

        # --- Step 2: Add YOLO detections not already found by OCR ---
        det_confidences = []
        for comp in yolo_components:
            if comp.label in ("Arrow", "Valve"):
                continue  # Arrows handled by contour service
            if comp.label in seen_labels:
                # Cross-validate: if YOLO agrees with OCR, boost confidence
                existing = next(
                    (n for n in nodes if n.label == comp.label), None
                )
                if existing:
                    existing.confidence = min(
                        1.0, existing.confidence * 0.6 + comp.confidence * 0.4
                    )
                continue

            region = _compute_region(comp.bbox, image_width, image_height)
            nodes.append(GraphNode(
                label=comp.label,
                raw_text="",
                bbox=comp.bbox,
                confidence=comp.confidence,
                region=region,
                source="yolo",
            ))
            seen_labels.add(comp.label)
            det_confidences.append(comp.confidence)

        # --- Step 3: Build connections from contour arrow mapping ---
        connections: list[GraphConnection] = []
        for conn in contour_result.connections:
            connections.append(GraphConnection(**{
                "from": conn["from"],
                "to": conn["to"],
                "connection_type": "arrow",
                "confidence": conn.get("confidence", 0.5),
            }))

        # --- Step 4: Compute metadata ---
        avg_ocr = (
            sum(ocr_confidences) / len(ocr_confidences)
            if ocr_confidences else 0.0
        )
        avg_det = (
            sum(det_confidences) / len(det_confidences)
            if det_confidences else 0.0
        )

        metadata = DiagramMetadata(
            total_labels_detected=len(nodes),
            total_arrows_detected=len(contour_result.arrows),
            total_shapes_detected=len(contour_result.shapes),
            ocr_avg_confidence=round(avg_ocr, 3),
            detection_avg_confidence=round(avg_det, 3),
            image_width=image_width,
            image_height=image_height,
            ocr_regions_detected=(ocr_debug or {}).get("regions_detected", 0),
            ocr_debug=ocr_debug or {},
        )

        graph = DiagramGraph(
            nodes=nodes,
            connections=connections,
            metadata=metadata,
        )

        logger.info(
            f"Diagram parsed: {len(nodes)} nodes, "
            f"{len(connections)} connections"
        )
        return graph
