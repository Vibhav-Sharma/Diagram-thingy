"""
Weighted partial scoring engine.

Scoring is additive — students earn points for correct items,
with partial credit for misplaced labels. No negative scoring.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from app.services.schema_comparator import ComparisonResult
from app.schemas.evaluation import ScoreBreakdownItem, StructuralCheck
from app.core.logging import get_logger

logger = get_logger(__name__)

# Partial credit multipliers
CORRECT_MULTIPLIER = 1.0       # Full credit
MISPLACED_MULTIPLIER = 0.5     # Half credit for correct label, wrong position
MISSING_MULTIPLIER = 0.0       # No credit


@dataclass
class ScoreResult:
    """Complete scoring output."""
    score: float = 0.0
    max_score: float = 0.0
    percentage: float = 0.0
    grade: str = ""
    breakdown: list[ScoreBreakdownItem] = field(default_factory=list)
    structural_results: list[StructuralCheck] = field(default_factory=list)


class ScoringEngine:
    """Weighted partial scoring engine for diagram evaluation."""

    GRADE_THRESHOLDS = [
        (90, "Excellent"),
        (75, "Good"),
        (60, "Satisfactory"),
        (40, "Needs Improvement"),
        (0, "Poor"),
    ]

    def calculate_score(self, comparison: ComparisonResult) -> ScoreResult:
        """
        Calculate weighted score from comparison results.

        Scoring breakdown:
        1. Label scores: full/partial/zero based on match status
        2. Connection scores: binary correct/missing
        3. Structural check scores: binary pass/fail

        Args:
            comparison: Result from SchemaComparator.

        Returns:
            ScoreResult with total score, breakdown, and grade.
        """
        result = ScoreResult()
        breakdown: list[ScoreBreakdownItem] = []

        # --- Score labels ---
        for match in comparison.matched_labels:
            if match.status == "correct":
                earned = match.weight * CORRECT_MULTIPLIER
                status = "correct"
                note = f"Correctly identified in {match.student_region or 'diagram'}"
            elif match.status == "misplaced":
                earned = match.weight * MISPLACED_MULTIPLIER
                status = "partial"
                note = (
                    f"Label found but in wrong region "
                    f"(expected: {match.expected_region}, "
                    f"found: {match.student_region})"
                )
            else:  # missing
                earned = 0.0
                status = "missing"
                note = "Not found in diagram"

            breakdown.append(ScoreBreakdownItem(
                component=match.label,
                weight=match.weight,
                earned=round(earned, 2),
                status=status,
                note=note,
            ))
            result.score += earned
            result.max_score += match.weight

        # --- Score connections ---
        for conn in comparison.connection_matches:
            earned = conn.weight if conn.status == "correct" else 0.0
            status = "correct" if conn.status == "correct" else "missing"
            note = (
                f"Blood flow: {conn.from_label} → {conn.to_label}"
                if status == "correct"
                else f"Missing flow: {conn.from_label} → {conn.to_label}"
            )

            breakdown.append(ScoreBreakdownItem(
                component=f"Flow: {conn.from_label} → {conn.to_label}",
                weight=conn.weight,
                earned=round(earned, 2),
                status=status,
                note=note,
            ))
            result.score += earned
            result.max_score += conn.weight

        # --- Score structural checks ---
        structural_results: list[StructuralCheck] = []
        for check in comparison.structural_checks:
            earned = check.weight if check.passed else 0.0

            structural_results.append(StructuralCheck(
                check=check.check,
                description=check.description,
                passed=check.passed,
                weight=check.weight,
                earned=round(earned, 2),
            ))

            breakdown.append(ScoreBreakdownItem(
                component=f"Structure: {check.check}",
                weight=check.weight,
                earned=round(earned, 2),
                status="correct" if check.passed else "missing",
                note=check.description,
            ))
            result.score += earned
            result.max_score += check.weight

        # --- Calculate percentage and grade ---
        result.score = round(result.score, 2)
        result.max_score = round(result.max_score, 2)
        result.percentage = (
            round((result.score / result.max_score) * 100, 1)
            if result.max_score > 0 else 0.0
        )
        result.grade = self._determine_grade(result.percentage)
        result.breakdown = breakdown
        result.structural_results = structural_results

        logger.info(
            f"Score: {result.score}/{result.max_score} "
            f"({result.percentage}%) — {result.grade}"
        )
        return result

    def _determine_grade(self, percentage: float) -> str:
        """Map percentage to letter/word grade."""
        for threshold, grade in self.GRADE_THRESHOLDS:
            if percentage >= threshold:
                return grade
        return "Poor"
