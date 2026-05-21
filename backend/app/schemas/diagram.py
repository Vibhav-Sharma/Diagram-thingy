"""
Pydantic models for diagram graph representations.

These models define the structured output of the diagram parsing pipeline,
representing diagrams as graphs with nodes (labeled components) and
connections (arrows/flow).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class GraphNode(BaseModel):
    """A single labeled component detected in the diagram."""

    label: str = Field(..., description="Matched anatomical term")
    raw_text: str = Field("", description="Raw OCR text before matching")
    bbox: list[float] = Field(
        default_factory=list,
        description="Bounding box [x, y, width, height]",
    )
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    region: str = Field("", description="Spatial region (e.g., 'upper_left')")
    source: str = Field(
        "ocr",
        description="Detection source: 'ocr', 'yolo', or 'vlm'",
    )


class GraphConnection(BaseModel):
    """A directional connection between two components (arrow/flow)."""

    from_label: str = Field(..., alias="from", description="Source node label")
    to_label: str = Field(..., alias="to", description="Target node label")
    connection_type: str = Field("arrow", description="Type: 'arrow', 'flow', 'line'")
    confidence: float = Field(0.0, ge=0.0, le=1.0)

    model_config = {"populate_by_name": True}


class DiagramMetadata(BaseModel):
    """Metadata about the parsed diagram."""

    total_labels_detected: int = 0
    total_arrows_detected: int = 0
    total_shapes_detected: int = 0
    ocr_avg_confidence: float = 0.0
    detection_avg_confidence: float = 0.0
    image_width: int = 0
    image_height: int = 0
    ocr_regions_detected: int = 0
    ocr_debug: dict[str, Any] = Field(default_factory=dict)


class DiagramGraph(BaseModel):
    """
    Complete structured representation of a student's diagram.

    This is the core data structure that gets compared against
    the teacher's answer schema.
    """

    nodes: list[GraphNode] = Field(default_factory=list)
    connections: list[GraphConnection] = Field(default_factory=list)
    metadata: DiagramMetadata = Field(default_factory=DiagramMetadata)

    def get_node_labels(self) -> list[str]:
        """Return a list of all node labels."""
        return [node.label for node in self.nodes]

    def get_connections_as_tuples(self) -> list[tuple[str, str]]:
        """Return connections as (from, to) tuples."""
        return [(c.from_label, c.to_label) for c in self.connections]
