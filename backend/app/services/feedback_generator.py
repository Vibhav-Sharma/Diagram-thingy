"""
Feedback generator for human-readable evaluation explanations.

Produces categorized feedback messages based on scoring results,
comparison data, and structural checks.
"""

from __future__ import annotations
from app.services.schema_comparator import ComparisonResult
from app.services.scoring_engine import ScoreResult
from app.core.logging import get_logger

logger = get_logger(__name__)


class FeedbackGenerator:
    """Generates human-readable feedback from evaluation results."""

    def generate(
        self,
        comparison: ComparisonResult,
        score_result: ScoreResult,
    ) -> list[str]:
        """
        Generate feedback messages from comparison and scoring results.

        Categories:
        1. Overall performance summary
        2. Correct identifications (positive reinforcement)
        3. Missing labels
        4. Incorrect/misplaced labels
        5. Blood flow accuracy
        6. Structural feedback
        7. Improvement suggestions

        Returns:
            Ordered list of feedback strings.
        """
        feedback: list[str] = []

        # --- Overall summary ---
        feedback.append(
            f"Overall Score: {score_result.score}/{score_result.max_score} "
            f"({score_result.percentage}%) — {score_result.grade}"
        )

        # --- Correct labels ---
        correct = comparison.correct_labels
        if correct:
            if len(correct) >= 8:
                feedback.append(
                    f"Excellent work! All major components identified: "
                    f"{', '.join(correct[:5])} and {len(correct) - 5} more."
                )
            elif len(correct) >= 4:
                feedback.append(
                    f"Good identification of key structures: "
                    f"{', '.join(correct)}."
                )
            else:
                feedback.append(
                    f"Correctly identified: {', '.join(correct)}."
                )

        # --- Missing labels ---
        missing = comparison.missing_labels
        if missing:
            feedback.append(
                f"Missing labels ({len(missing)}): {', '.join(missing)}. "
                f"Make sure to label all major structures."
            )

        # --- Misplaced labels ---
        misplaced = comparison.misplaced_labels
        if misplaced:
            feedback.append(
                f"Labels found but in incorrect positions: "
                f"{', '.join(misplaced)}. "
                f"Review the spatial arrangement of heart structures."
            )

        # --- Incorrect labels ---
        for err in comparison.incorrect_labels:
            feedback.append(
                f"Labeling error: '{err['predicted']}' appears to be "
                f"'{err['actual']}'. {err.get('details', '')}"
            )

        # --- Blood flow connections ---
        correct_conns = [c for c in comparison.connection_matches if c.status == "correct"]
        missing_conns = [c for c in comparison.connection_matches if c.status == "missing"]
        total_conns = len(comparison.connection_matches)

        if total_conns > 0:
            if len(correct_conns) == total_conns:
                feedback.append(
                    "Blood flow direction: All flow arrows correctly indicated."
                )
            elif correct_conns:
                feedback.append(
                    f"Blood flow: {len(correct_conns)}/{total_conns} "
                    f"flow connections correctly shown."
                )
            if missing_conns:
                missing_flows = [
                    f"{c.from_label} → {c.to_label}" for c in missing_conns
                ]
                feedback.append(
                    f"Missing blood flow arrows: {'; '.join(missing_flows)}."
                )

        # --- Structural checks ---
        for check in comparison.structural_checks:
            if check.passed:
                feedback.append(f"✓ Structural check passed: {check.description}")
            else:
                feedback.append(f"✗ Structural issue: {check.description}")

        # --- Improvement suggestions ---
        if score_result.percentage < 50:
            feedback.append(
                "Suggestion: Review the anatomy of the human heart, focusing on "
                "the four chambers, major blood vessels, and blood flow direction."
            )
        elif score_result.percentage < 75:
            feedback.append(
                "Suggestion: Pay attention to the spatial arrangement of "
                "structures and ensure all blood flow arrows are drawn."
            )
        elif score_result.percentage < 90:
            feedback.append(
                "Good work! To achieve a perfect score, ensure all labels "
                "are in their correct positions and all flow connections shown."
            )

        logger.info(f"Generated {len(feedback)} feedback messages")
        return feedback
