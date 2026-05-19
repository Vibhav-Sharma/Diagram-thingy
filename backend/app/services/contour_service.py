"""
Contour and arrow detection service using OpenCV.

Handles:
- Finding contours on edge maps
- Classifying shapes (chambers, vessels, arrows)
- Detecting arrow directions via HoughLinesP
- Mapping arrows to nearest labeled components
"""

from __future__ import annotations
from dataclasses import dataclass, field
import math
import cv2
import numpy as np
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class DetectedShape:
    """A shape detected via contour analysis."""
    shape_type: str  # "chamber", "vessel", "circle", "unknown"
    bbox: list[float] = field(default_factory=list)
    area: float = 0.0
    centroid: tuple[float, float] = (0.0, 0.0)
    aspect_ratio: float = 1.0


@dataclass
class DetectedArrow:
    """An arrow detected in the diagram."""
    start_point: tuple[float, float] = (0.0, 0.0)
    end_point: tuple[float, float] = (0.0, 0.0)
    direction_angle: float = 0.0  # degrees
    length: float = 0.0


@dataclass
class ContourDetectionResult:
    """Combined results from contour analysis."""
    shapes: list[DetectedShape] = field(default_factory=list)
    arrows: list[DetectedArrow] = field(default_factory=list)
    connections: list[dict] = field(default_factory=list)


class ContourService:
    """OpenCV contour and arrow detection for diagram structure analysis."""

    def __init__(
        self,
        min_contour_area: float = 500,
        min_arrow_length: float = 30,
        hough_threshold: int = 50,
        hough_min_length: float = 30,
        hough_max_gap: float = 10,
    ):
        self.min_contour_area = min_contour_area
        self.min_arrow_length = min_arrow_length
        self.hough_threshold = hough_threshold
        self.hough_min_length = hough_min_length
        self.hough_max_gap = hough_max_gap

    def detect_shapes(self, edges: np.ndarray) -> list[DetectedShape]:
        """
        Find and classify shapes from an edge map.

        Classification rules:
        - Large closed contours with aspect ratio ~1 → chambers
        - Elongated contours → vessels
        - Small circular contours → labels/markers
        """
        contours, _ = cv2.findContours(
            edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE,
        )
        shapes: list[DetectedShape] = []

        for contour in contours:
            area = cv2.contourArea(contour)
            if area < self.min_contour_area:
                continue

            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = float(w) / max(h, 1)
            moments = cv2.moments(contour)
            cx = moments["m10"] / max(moments["m00"], 1)
            cy = moments["m01"] / max(moments["m00"], 1)

            # Classify shape based on geometry
            if area > 5000 and 0.5 < aspect_ratio < 2.0:
                shape_type = "chamber"
            elif aspect_ratio > 3.0 or aspect_ratio < 0.33:
                shape_type = "vessel"
            elif area < 2000:
                # Check circularity
                perimeter = cv2.arcLength(contour, True)
                circularity = (4 * math.pi * area) / max(perimeter ** 2, 1)
                shape_type = "circle" if circularity > 0.7 else "unknown"
            else:
                shape_type = "unknown"

            shapes.append(DetectedShape(
                shape_type=shape_type,
                bbox=[float(x), float(y), float(w), float(h)],
                area=area,
                centroid=(cx, cy),
                aspect_ratio=aspect_ratio,
            ))

        logger.info(f"Detected {len(shapes)} shapes from contours")
        return shapes

    def detect_arrows(self, edges: np.ndarray) -> list[DetectedArrow]:
        """
        Detect arrows using probabilistic Hough line transform.

        Identifies lines and groups nearby lines to form arrows,
        then determines direction based on endpoint analysis.
        """
        lines = cv2.HoughLinesP(
            edges,
            rho=1,
            theta=np.pi / 180,
            threshold=self.hough_threshold,
            minLineLength=self.hough_min_length,
            maxLineGap=self.hough_max_gap,
        )

        if lines is None:
            logger.info("No lines detected by HoughLinesP")
            return []

        arrows: list[DetectedArrow] = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            length = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

            if length < self.min_arrow_length:
                continue

            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))

            arrows.append(DetectedArrow(
                start_point=(float(x1), float(y1)),
                end_point=(float(x2), float(y2)),
                direction_angle=angle,
                length=length,
            ))

        # Merge nearby parallel lines (likely the same arrow)
        arrows = self._merge_nearby_arrows(arrows)
        logger.info(f"Detected {len(arrows)} arrows")
        return arrows

    def _merge_nearby_arrows(
        self, arrows: list[DetectedArrow], distance_threshold: float = 30
    ) -> list[DetectedArrow]:
        """Merge arrows that are close and roughly parallel."""
        if len(arrows) <= 1:
            return arrows

        merged: list[DetectedArrow] = []
        used = set()

        for i, a in enumerate(arrows):
            if i in used:
                continue
            best = a
            for j, b in enumerate(arrows):
                if j <= i or j in used:
                    continue
                # Check if angles are similar (within 15°)
                angle_diff = abs(a.direction_angle - b.direction_angle) % 180
                if angle_diff > 15:
                    continue
                # Check if midpoints are close
                mid_a = (
                    (a.start_point[0] + a.end_point[0]) / 2,
                    (a.start_point[1] + a.end_point[1]) / 2,
                )
                mid_b = (
                    (b.start_point[0] + b.end_point[0]) / 2,
                    (b.start_point[1] + b.end_point[1]) / 2,
                )
                dist = math.sqrt(
                    (mid_a[0] - mid_b[0]) ** 2 + (mid_a[1] - mid_b[1]) ** 2
                )
                if dist < distance_threshold:
                    used.add(j)
                    # Keep the longer arrow
                    if b.length > best.length:
                        best = b
            merged.append(best)

        return merged

    def map_connections(
        self,
        arrows: list[DetectedArrow],
        label_positions: list[dict],
        proximity_threshold: float = 100,
    ) -> list[dict]:
        """
        Map arrow endpoints to nearest labeled components.

        Args:
            arrows: Detected arrows.
            label_positions: List of {"label": str, "centroid": (x, y)}.
            proximity_threshold: Max distance to associate an arrow endpoint.

        Returns:
            List of {"from": label, "to": label, "confidence": float}.
        """
        connections: list[dict] = []

        for arrow in arrows:
            # Find nearest label to start point
            from_label = self._nearest_label(
                arrow.start_point, label_positions, proximity_threshold,
            )
            # Find nearest label to end point
            to_label = self._nearest_label(
                arrow.end_point, label_positions, proximity_threshold,
            )

            if from_label and to_label and from_label != to_label:
                connections.append({
                    "from": from_label,
                    "to": to_label,
                    "confidence": 0.6,  # Heuristic confidence
                })

        logger.info(f"Mapped {len(connections)} connections from arrows")
        return connections

    def _nearest_label(
        self,
        point: tuple[float, float],
        labels: list[dict],
        threshold: float,
    ) -> str | None:
        """Find the nearest label to a given point."""
        best_label = None
        best_dist = float("inf")

        for lbl in labels:
            cx, cy = lbl["centroid"]
            dist = math.sqrt((point[0] - cx) ** 2 + (point[1] - cy) ** 2)
            if dist < best_dist and dist < threshold:
                best_dist = dist
                best_label = lbl["label"]

        return best_label

    def analyze(
        self, edges: np.ndarray, label_positions: list[dict] | None = None
    ) -> ContourDetectionResult:
        """
        Run full contour analysis pipeline.

        Args:
            edges: Canny edge map.
            label_positions: Optional label positions for connection mapping.

        Returns:
            ContourDetectionResult with shapes, arrows, and connections.
        """
        shapes = self.detect_shapes(edges)
        arrows = self.detect_arrows(edges)

        connections = []
        if label_positions:
            connections = self.map_connections(arrows, label_positions)

        return ContourDetectionResult(
            shapes=shapes, arrows=arrows, connections=connections,
        )
