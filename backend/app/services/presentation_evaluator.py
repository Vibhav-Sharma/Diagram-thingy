"""
Presentation evaluation service.

Provides teacher-style assessment of diagram clarity, layout, and
anatomical presentation in addition to raw score results.
"""

from __future__ import annotations

from app.services.schema_comparator import ComparisonResult
from app.schemas.diagram import DiagramGraph
from app.schemas.evaluation import EvaluationSummary
from app.services.scoring_engine import ScoreResult
from app.core.logging import get_logger

logger = get_logger(__name__)


class PresentationEvaluator:
    """Evaluates diagram presentation and returns a teacher-style summary."""

    def summarize(
        self,
        comparison: ComparisonResult,
        graph: DiagramGraph,
        score_result: ScoreResult,
    ) -> EvaluationSummary:
        """Generate a narrative summary from comparison and graph metadata."""
        total_labels = len(comparison.matched_labels)
        correct = len(comparison.correct_labels)
        misplaced = len(comparison.misplaced_labels)
        missing = len(comparison.missing_labels)
        total_connections = len(comparison.connection_matches)
        correct_connections = len([c for c in comparison.connection_matches if c.status == "correct"])

        structure_message = self._diagram_structure_message(comparison)
        labeling_message = self._labeling_message(
            total_labels, correct, misplaced, missing
        )
        neatness_message = self._neatness_message(graph)
        cleanliness_message = self._cleanliness_message(graph)
        proportions_message = self._proportions_message(comparison, graph)

        comments = [
            structure_message,
            labeling_message,
            neatness_message,
            cleanliness_message,
            proportions_message,
        ]

        if total_connections > 0:
            if correct_connections == total_connections:
                comments.append("Blood flow arrows are consistent with the expected circulation.")
            elif correct_connections > 0:
                comments.append(
                    f"Some blood flow connections are correct ({correct_connections}/{total_connections}). "
                    "Review any missing arrows."
                )
            else:
                comments.append(
                    "The diagram needs clearer blood flow arrows to show circulation direction."
                )

        if score_result.percentage >= 90:
            comments.append(
                "Excellent work — the diagram is well organized and anatomically accurate."
            )
        elif score_result.percentage >= 75:
            comments.append(
                "Good effort! A few spatial or labeling details can be refined for a stronger answer."
            )
        elif score_result.percentage >= 50:
            comments.append(
                "The basic anatomy is visible, but review the heart layout and label placement carefully."
            )
        else:
            comments.append(
                "Focus on the four chambers, major vessels, and blood flow path to improve the diagram."
            )

        summary = EvaluationSummary(
            diagram_structure=structure_message,
            labeling=labeling_message,
            neatness=neatness_message,
            cleanliness=cleanliness_message,
            proportions=proportions_message,
            comments=comments,
        )

        logger.info("Generated evaluation summary")
        return summary

    def _diagram_structure_message(self, comparison: ComparisonResult) -> str:
        if not comparison.structural_checks:
            return "The diagram structure has been assessed against labels and connections."

        passed = [c for c in comparison.structural_checks if c.passed]
        if len(passed) == len(comparison.structural_checks):
            return "Anatomical structure is well organized and the main relationships are correct."
        if len(passed) >= len(comparison.structural_checks) / 2:
            return "Most structural elements are placed well, but one or two spatial checks need improvement."
        return "The structural layout needs review: check how the chambers and vessels are arranged."

    def _labeling_message(
        self, total_labels: int, correct: int, misplaced: int, missing: int
    ) -> str:
        if total_labels == 0:
            return "No labels were confidently identified."

        if correct == total_labels:
            return "Labeling is accurate and complete."

        if correct + misplaced >= total_labels * 0.8:
            return "Most labels are present and recognizable, with only a few requiring repositioning."

        if correct >= total_labels * 0.5:
            return "Half of the labels are correct; refine the remaining labels and their placement."

        if missing > 0:
            return "Several important labels are missing or incorrect, so review the anatomy carefully."

        return "Label accuracy is inconsistent; pay attention to the correct anatomical terms."

    def _neatness_message(self, graph: DiagramGraph) -> str:
        confidence = graph.metadata.ocr_avg_confidence
        strokes = graph.metadata.total_shapes_detected

        if confidence >= 0.75 and strokes <= 18:
            return "The diagram is neat and the text is legible."
        if confidence >= 0.5:
            return "The diagram is readable but could use clearer lines and darker writing."
        return "The drawing is difficult to interpret; use neater handwriting and clearer strokes."

    def _cleanliness_message(self, graph: DiagramGraph) -> str:
        shapes = graph.metadata.total_shapes_detected
        arrows = graph.metadata.total_arrows_detected

        if shapes <= 18 and arrows <= 8:
            return "The diagram is clean with minimal stray marks."
        if shapes <= 26:
            return "Some stray lines or marks are present, but the main diagram remains clear."
        return "There is too much visual noise; remove stray strokes and clarify the drawing."

    def _proportions_message(
        self, comparison: ComparisonResult, graph: DiagramGraph
    ) -> str:
        if not graph.nodes:
            return "Proportions cannot be evaluated without detected components."

        atria_above = any(
            node.region.startswith("upper")
            for node in graph.nodes
            if "Atrium" in node.label
        )
        ventricles_below = any(
            node.region.startswith("lower")
            for node in graph.nodes
            if "Ventricle" in node.label
        )

        if atria_above and ventricles_below:
            return "Proportions and orientation are generally balanced."

        return "The relative position of the chambers looks uneven; check the atria and ventricles placement."

    def describe_accuracy(self, percentage: float) -> str:
        if percentage >= 90:
            return "Very high accuracy"
        if percentage >= 75:
            return "High accuracy"
        if percentage >= 50:
            return "Moderate accuracy"
        return "Needs improvement"
