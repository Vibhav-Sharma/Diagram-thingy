"""
Pipeline orchestrator: runs the full evaluation pipeline end-to-end.

Coordinates all services in the correct order:
1. Preprocess image
2. Run OCR, YOLO, contour detection
3. Parse into graph
4. Optionally verify with VLM
5. Compare against schema
6. Score
7. Generate feedback
8. Return complete EvaluationResponse
"""

from __future__ import annotations

from pathlib import Path

from app.schemas.evaluation import (
    EvaluationResponse,
    IncorrectLabel,
    ScoreBreakdownItem,
    StructuralCheck,
)
from app.services.preprocessor import ImagePreprocessor
from app.services.ocr_service import OCRService
from app.services.detector_service import DetectorService
from app.services.contour_service import ContourService
from app.services.diagram_parser import DiagramParser
from app.services.schema_comparator import SchemaComparator
from app.services.scoring_engine import ScoreResult, ScoringEngine
from app.services.feedback_generator import FeedbackGenerator
from app.services.presentation_evaluator import PresentationEvaluator
from app.services.vlm_service import VLMService
from app.core.logging import get_logger

logger = get_logger(__name__)


class EvaluationPipeline:
    """
    Orchestrates the full diagram evaluation pipeline.

    All services are initialized lazily and can be injected
    for testing.
    """

    def __init__(self):
        self.preprocessor = ImagePreprocessor()
        self.ocr_service = OCRService()
        self.detector_service = DetectorService()
        self.contour_service = ContourService()
        self.diagram_parser = DiagramParser()
        self.schema_comparator = SchemaComparator()
        self.scoring_engine = ScoringEngine()
        self.feedback_generator = FeedbackGenerator()
        self.presentation_evaluator = PresentationEvaluator()
        self.vlm_service = VLMService()

    async def evaluate(
        self,
        image_path: str,
        diagram_type: str = "human_heart",
        evaluation_id: str = "",
        filename: str = "",
    ) -> EvaluationResponse:
        """
        Run the full evaluation pipeline on a diagram image.

        Args:
            image_path: Path to the uploaded image file.
            diagram_type: Type of diagram to evaluate against.
            evaluation_id: Unique ID for this evaluation.
            filename: Original uploaded filename.

        Returns:
            Complete EvaluationResponse.
        """
        logger.info(f"Starting evaluation pipeline for: {filename}")

        # --- Step 1: Preprocess ---
        logger.info("Step 1/7: Preprocessing image...")
        preprocessed = self.preprocessor.preprocess(image_path)

        # --- Step 2: OCR extraction ---
        logger.info("Step 2/7: Running OCR extraction...")
        ocr_debug_id = evaluation_id or (Path(filename).stem if filename else "")
        ocr_labels = self.ocr_service.extract_and_match(
            preprocessed.original,
            debug_id=ocr_debug_id,
        )

        # --- Step 3: YOLO detection ---
        logger.info("Step 3/7: Running object detection...")
        yolo_components = self.detector_service.detect(preprocessed.original)

        # --- Step 4: Contour/arrow detection ---
        logger.info("Step 4/7: Running contour analysis...")
        # Build label positions for arrow mapping
        label_positions = []
        for label in ocr_labels:
            if label.matched_term and label.bbox:
                label_positions.append({
                    "label": label.matched_term,
                    "centroid": (
                        label.bbox[0] + label.bbox[2] / 2,
                        label.bbox[1] + label.bbox[3] / 2,
                    ),
                })
        contour_result = self.contour_service.analyze(
            preprocessed.edges, label_positions
        )

        # --- Step 5: Parse into graph ---
        logger.info("Step 5/7: Parsing diagram graph...")
        diagram_graph = self.diagram_parser.parse(
            ocr_labels=ocr_labels,
            yolo_components=yolo_components,
            contour_result=contour_result,
            image_width=preprocessed.width,
            image_height=preprocessed.height,
            ocr_debug=self.ocr_service.last_debug_summary,
        )

        # --- Step 5b: Optional VLM verification ---
        if self.vlm_service.is_enabled:
            logger.info("Step 5b: Running VLM verification...")
            vlm_result = await self.vlm_service.analyze_diagram(image_path)
            if vlm_result:
                # VLM results can supplement the graph
                # (future: cross-reference and resolve conflicts)
                logger.info(
                    f"VLM found {len(vlm_result.get('detected_labels', []))} labels"
                )

        # --- Step 6: Compare against schema ---
        logger.info("Step 6/7: Comparing against answer schema...")
        comparison = self.schema_comparator.compare(diagram_graph, diagram_type)

        # --- Step 7: Score + feedback ---
        logger.info("Step 7/7: Calculating score and generating feedback...")
        score_result = self.scoring_engine.calculate_score(comparison)
        evaluation_summary = self.presentation_evaluator.summarize(
            comparison, diagram_graph, score_result
        )
        score_result = self._normalize_score(score_result)
        feedback = self.feedback_generator.generate(comparison, score_result)

        # --- Build response ---
        incorrect = [
            IncorrectLabel(
                predicted=err["predicted"],
                actual=err["actual"],
                details=err.get("details", ""),
            )
            for err in comparison.incorrect_labels
        ]

        response = EvaluationResponse(
            detected_labels=comparison.correct_labels + comparison.misplaced_labels,
            missing_labels=comparison.missing_labels,
            incorrect_labels=incorrect,
            detected_graph=diagram_graph,
            score=score_result.score,
            max_score=score_result.max_score,
            percentage=score_result.percentage,
            grade=score_result.grade,
            score_breakdown=score_result.breakdown,
            structural_checks=score_result.structural_results,
            feedback=feedback,
            accuracy=self.presentation_evaluator.describe_accuracy(score_result.percentage),
            evaluation_summary=evaluation_summary,
            evaluation_id=evaluation_id,
            diagram_type=diagram_type,
            filename=filename,
        )

        logger.info(
            f"Evaluation complete: {response.score}/{response.max_score} "
            f"({response.percentage}%)"
        )
        return response

    def _normalize_score(self, score_result: ScoreResult, target: float = 10.0) -> ScoreResult:
        """Scale score output to a 10-point grading scale for the API response."""
        if score_result.max_score <= 0 or score_result.max_score == target:
            return score_result

        scale = target / score_result.max_score
        normalized_breakdown = [
            ScoreBreakdownItem(
                component=item.component,
                weight=round(item.weight * scale, 2),
                earned=round(item.earned * scale, 2),
                status=item.status,
                note=item.note,
            )
            for item in score_result.breakdown
        ]
        normalized_structural = [
            StructuralCheck(
                check=item.check,
                description=item.description,
                passed=item.passed,
                weight=round(item.weight * scale, 2),
                earned=round(item.earned * scale, 2),
            )
            for item in score_result.structural_results
        ]

        return ScoreResult(
            score=round(score_result.score * scale, 2),
            max_score=round(target, 2),
            percentage=score_result.percentage,
            grade=score_result.grade,
            breakdown=normalized_breakdown,
            structural_results=normalized_structural,
        )


# Module-level singleton (initialized on first use)
_pipeline: EvaluationPipeline | None = None


def get_pipeline() -> EvaluationPipeline:
    """Get or create the evaluation pipeline singleton."""
    global _pipeline
    if _pipeline is None:
        _pipeline = EvaluationPipeline()
    return _pipeline
