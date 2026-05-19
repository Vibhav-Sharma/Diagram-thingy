"""
Upload and evaluation endpoint.

POST /api/v1/evaluate — accepts an image upload and returns evaluation results.
"""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.session import get_db
from app.models.evaluation import EvaluationRecord
from app.schemas.evaluation import EvaluationResponse
from app.services.pipeline import EvaluationPipeline, get_pipeline
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}


@router.post(
    "/evaluate",
    response_model=EvaluationResponse,
    summary="Evaluate a heart diagram",
    description=(
        "Upload a scanned or handwritten heart diagram image. "
        "The system will extract labels, detect structures, "
        "compare against the answer schema, and return a "
        "detailed score with feedback."
    ),
)
async def evaluate_diagram(
    file: UploadFile = File(
        ...,
        description="Image file (JPEG, PNG, WebP, BMP, TIFF)",
    ),
    diagram_type: str = "human_heart",
    db: AsyncSession = Depends(get_db),
) -> EvaluationResponse:
    """
    Evaluate an uploaded heart diagram image.

    1. Validates the uploaded file
    2. Saves to the upload directory
    3. Runs the full evaluation pipeline
    4. Stores the result in the database
    5. Returns the evaluation response
    """
    settings = get_settings()

    # --- Validate file ---
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Allowed: {ALLOWED_EXTENSIONS}",
        )

    # Check file size
    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size: {settings.max_upload_size_mb}MB",
        )

    # --- Save file ---
    evaluation_id = str(uuid.uuid4())
    save_filename = f"{evaluation_id}{ext}"
    save_path = settings.upload_path / save_filename

    with open(save_path, "wb") as f:
        f.write(content)

    logger.info(f"Saved upload: {save_path} ({len(content)} bytes)")

    # --- Run evaluation pipeline ---
    try:
        pipeline = get_pipeline()
        result = await pipeline.evaluate(
            image_path=str(save_path),
            diagram_type=diagram_type,
            evaluation_id=evaluation_id,
            filename=file.filename,
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Pipeline error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Evaluation failed: {str(e)}",
        )

    # --- Store result in DB ---
    try:
        record = EvaluationRecord(
            id=evaluation_id,
            filename=file.filename,
            file_path=str(save_path),
            diagram_type=diagram_type,
            detected_labels=result.detected_labels,
            missing_labels=result.missing_labels,
            incorrect_labels=[il.model_dump() for il in result.incorrect_labels],
            detected_graph=result.detected_graph.model_dump(),
            score=result.score,
            max_score=result.max_score,
            feedback=result.feedback,
            full_result=result.model_dump(),
        )
        db.add(record)
        await db.flush()
        logger.info(f"Stored evaluation record: {evaluation_id}")
    except Exception as e:
        logger.warning(f"Failed to store result in DB: {e}")
        # Non-critical — still return the result

    return result
