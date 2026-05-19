"""
Health check endpoint.
"""

from fastapi import APIRouter
from app.schemas.evaluation import HealthResponse
from app.services.ocr_service import OCRService
from app.services.detector_service import DetectorService
from app.config import get_settings

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Returns the status of the API and its dependent services.",
)
async def health_check() -> HealthResponse:
    """Check health of all services."""
    settings = get_settings()
    ocr = OCRService()
    detector = DetectorService()

    return HealthResponse(
        status="ok",
        version="0.1.0",
        services={
            "api": True,
            "paddleocr": ocr.is_available,
            "yolov8": detector.is_available,
            "vlm": settings.vlm_enabled,
            "database": True,
        },
    )
