"""
Shared FastAPI dependencies for route handlers.
"""

from app.services.pipeline import get_pipeline, EvaluationPipeline


def get_evaluation_pipeline() -> EvaluationPipeline:
    """Dependency that provides the evaluation pipeline."""
    return get_pipeline()
