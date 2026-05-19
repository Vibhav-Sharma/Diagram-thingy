"""
Tests for the scoring engine.
"""

import pytest
from app.services.scoring_engine import ScoringEngine, ScoreResult
from app.services.schema_comparator import (
    ComparisonResult, LabelMatch, ConnectionMatch, StructuralCheckResult,
)


@pytest.fixture
def engine():
    return ScoringEngine()


@pytest.fixture
def perfect_comparison():
    """A comparison where everything is correct."""
    return ComparisonResult(
        matched_labels=[
            LabelMatch(label="Left Atrium", status="correct", weight=1.0),
            LabelMatch(label="Right Atrium", status="correct", weight=1.0),
            LabelMatch(label="Left Ventricle", status="correct", weight=1.0),
            LabelMatch(label="Right Ventricle", status="correct", weight=1.0),
            LabelMatch(label="Aorta", status="correct", weight=2.0),
        ],
        connection_matches=[
            ConnectionMatch(from_label="RA", to_label="RV", status="correct", weight=0.5),
            ConnectionMatch(from_label="LV", to_label="Aorta", status="correct", weight=0.5),
        ],
        structural_checks=[
            StructuralCheckResult(
                check="four_chambers_present",
                description="All four chambers",
                passed=True,
                weight=2.0,
            ),
        ],
    )


@pytest.fixture
def partial_comparison():
    """A comparison with some correct, some missing, some misplaced."""
    return ComparisonResult(
        matched_labels=[
            LabelMatch(label="Left Atrium", status="correct", weight=1.0),
            LabelMatch(label="Right Atrium", status="misplaced", weight=1.0),
            LabelMatch(label="Left Ventricle", status="missing", weight=1.0),
            LabelMatch(label="Right Ventricle", status="missing", weight=1.0),
            LabelMatch(label="Aorta", status="correct", weight=2.0),
        ],
        connection_matches=[
            ConnectionMatch(from_label="RA", to_label="RV", status="missing", weight=0.5),
        ],
        structural_checks=[
            StructuralCheckResult(
                check="four_chambers_present",
                description="All four chambers",
                passed=False,
                weight=2.0,
            ),
        ],
    )


@pytest.fixture
def empty_comparison():
    """Everything missing."""
    return ComparisonResult(
        matched_labels=[
            LabelMatch(label="Left Atrium", status="missing", weight=1.0),
            LabelMatch(label="Right Atrium", status="missing", weight=1.0),
        ],
        connection_matches=[],
        structural_checks=[],
    )


class TestScoringEngine:
    def test_perfect_score(self, engine, perfect_comparison):
        result = engine.calculate_score(perfect_comparison)
        # 1+1+1+1+2 (labels) + 0.5+0.5 (connections) + 2.0 (structural) = 9.0
        assert result.score == 9.0
        assert result.max_score == 9.0
        assert result.percentage == 100.0
        assert result.grade == "Excellent"

    def test_partial_score(self, engine, partial_comparison):
        result = engine.calculate_score(partial_comparison)
        # correct: LA=1.0, Aorta=2.0 = 3.0
        # misplaced: RA=1.0*0.5 = 0.5
        # missing: LV=0, RV=0, connection=0, structural=0
        # total = 3.5
        assert result.score == 3.5
        # max = 1+1+1+1+2 + 0.5 + 2 = 8.5
        assert result.max_score == 8.5
        assert result.grade in ("Needs Improvement", "Satisfactory")

    def test_zero_score(self, engine, empty_comparison):
        result = engine.calculate_score(empty_comparison)
        assert result.score == 0.0
        assert result.max_score == 2.0
        assert result.percentage == 0.0
        assert result.grade == "Poor"

    def test_grade_boundaries(self, engine):
        assert engine._determine_grade(100) == "Excellent"
        assert engine._determine_grade(90) == "Excellent"
        assert engine._determine_grade(89.9) == "Good"
        assert engine._determine_grade(75) == "Good"
        assert engine._determine_grade(60) == "Satisfactory"
        assert engine._determine_grade(40) == "Needs Improvement"
        assert engine._determine_grade(39.9) == "Poor"
        assert engine._determine_grade(0) == "Poor"

    def test_breakdown_populated(self, engine, perfect_comparison):
        result = engine.calculate_score(perfect_comparison)
        assert len(result.breakdown) > 0
        # Each label + connection + structural check should have an entry
        assert len(result.breakdown) == 8  # 5 labels + 2 connections + 1 structural
