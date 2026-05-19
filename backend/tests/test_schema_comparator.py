"""
Tests for the schema comparator.
"""

import pytest
from unittest.mock import patch, MagicMock
from app.services.schema_comparator import SchemaComparator
from app.schemas.diagram import DiagramGraph, GraphNode, GraphConnection


@pytest.fixture
def comparator():
    """Create a comparator with a mocked schema."""
    comp = SchemaComparator()
    # Pre-load a minimal test schema
    comp._schemas_cache["test_heart"] = {
        "diagram_type": "test_heart",
        "version": "1.0",
        "required_labels": {
            "Left Atrium": {"weight": 1.0, "aliases": [], "region": "upper_left"},
            "Right Atrium": {"weight": 1.0, "aliases": [], "region": "upper_right"},
            "Left Ventricle": {"weight": 1.0, "aliases": [], "region": "lower_left"},
            "Right Ventricle": {"weight": 1.0, "aliases": [], "region": "lower_right"},
            "Aorta": {"weight": 2.0, "aliases": [], "region": "top_center"},
        },
        "required_connections": [
            {"from": "Right Atrium", "to": "Right Ventricle", "weight": 0.5},
            {"from": "Left Ventricle", "to": "Aorta", "weight": 0.5},
        ],
        "structural_checks": [
            {"check": "four_chambers_present", "weight": 2.0,
             "description": "All four chambers must be identified"},
        ],
        "max_score": 10.0,
    }
    return comp


def make_graph(labels, connections=None):
    """Helper to create a DiagramGraph from label names."""
    nodes = [
        GraphNode(label=name, bbox=[0, 0, 50, 50], confidence=0.9, region="center")
        for name in labels
    ]
    conns = []
    if connections:
        for f, t in connections:
            conns.append(GraphConnection(**{"from": f, "to": t}))
    return DiagramGraph(nodes=nodes, connections=conns)


class TestSchemaComparator:
    def test_all_correct(self, comparator):
        graph = make_graph(
            ["Left Atrium", "Right Atrium", "Left Ventricle", "Right Ventricle", "Aorta"],
            [("Right Atrium", "Right Ventricle"), ("Left Ventricle", "Aorta")],
        )
        result = comparator.compare(graph, "test_heart")
        assert len(result.correct_labels) == 5
        assert len(result.missing_labels) == 0

    def test_missing_labels(self, comparator):
        graph = make_graph(["Left Atrium", "Aorta"])
        result = comparator.compare(graph, "test_heart")
        assert len(result.correct_labels) == 2
        assert "Right Atrium" in result.missing_labels
        assert "Left Ventricle" in result.missing_labels
        assert "Right Ventricle" in result.missing_labels

    def test_empty_graph(self, comparator):
        graph = make_graph([])
        result = comparator.compare(graph, "test_heart")
        assert len(result.correct_labels) == 0
        assert len(result.missing_labels) == 5

    def test_connection_matching(self, comparator):
        graph = make_graph(
            ["Left Atrium", "Right Atrium", "Left Ventricle", "Right Ventricle", "Aorta"],
            [("Right Atrium", "Right Ventricle")],  # Only one of two connections
        )
        result = comparator.compare(graph, "test_heart")
        correct_conns = [c for c in result.connection_matches if c.status == "correct"]
        missing_conns = [c for c in result.connection_matches if c.status == "missing"]
        assert len(correct_conns) == 1
        assert len(missing_conns) == 1

    def test_structural_check_four_chambers(self, comparator):
        # All four chambers present
        graph = make_graph(
            ["Left Atrium", "Right Atrium", "Left Ventricle", "Right Ventricle"]
        )
        result = comparator.compare(graph, "test_heart")
        assert any(
            c.check == "four_chambers_present" and c.passed
            for c in result.structural_checks
        )

        # Missing one chamber
        graph = make_graph(["Left Atrium", "Right Atrium", "Left Ventricle"])
        result = comparator.compare(graph, "test_heart")
        assert any(
            c.check == "four_chambers_present" and not c.passed
            for c in result.structural_checks
        )

    def test_schema_not_found(self, comparator):
        graph = make_graph([])
        with pytest.raises(FileNotFoundError):
            comparator.compare(graph, "nonexistent_schema")
