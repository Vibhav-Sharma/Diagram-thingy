"""
Background evaluation job endpoints.
"""

import datetime
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.logging import get_logger
from app.db.session import async_session_factory, get_db
from app.models.evaluation import EvaluationRecord
from app.models.job import EvaluationJob
from app.schemas.evaluation import (
    EvaluationJobCreateResponse,
    EvaluationJobStatusResponse,
)
from app.services.pipeline import get_pipeline

logger = get_logger(__name__)
router = APIRouter()

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}


async def _update_job(
    session: AsyncSession,
    job_id: str,
    status: str,
    error_message: str | None = None,
    result: dict | None = None,
) -> None:
    job = await session.get(EvaluationJob, job_id)
    if not job:
        return

    job.status = status
    job.updated_at = datetime.datetime.utcnow()
    if error_message is not None:
        job.error_message = error_message
    if result is not None:
        job.result = result

    await session.commit()


async def _run_background_evaluation(
    job_id: str,
    image_path: str,
    diagram_type: str,
    filename: str,
) -> None:
    async with async_session_factory() as session:
        try:
            await _update_job(session, job_id, status="running")
            pipeline = get_pipeline()
            evaluation = await pipeline.evaluate(
                image_path=image_path,
                diagram_type=diagram_type,
                evaluation_id=job_id,
                filename=filename,
            )
            await _update_job(
                session,
                job_id=job_id,
                status="completed",
                result=evaluation.model_dump(),
            )

            # Persist a historical record for completed evaluations.
            record = EvaluationRecord(
                id=job_id,
                filename=filename,
                file_path=image_path,
                diagram_type=diagram_type,
                detected_labels=evaluation.detected_labels,
                missing_labels=evaluation.missing_labels,
                incorrect_labels=[il.model_dump() for il in evaluation.incorrect_labels],
                detected_graph=evaluation.detected_graph.model_dump(),
                score=evaluation.score,
                max_score=evaluation.max_score,
                feedback=evaluation.feedback,
                full_result=evaluation.model_dump(),
            )
            session.add(record)
            await session.commit()
        except Exception as exc:
            logger.error(f"Background evaluation failed for job {job_id}: {exc}", exc_info=True)
            await _update_job(
                session,
                job_id=job_id,
                status="failed",
                error_message=str(exc),
            )


@router.post(
    "/evaluate-async",
    response_model=EvaluationJobCreateResponse,
    summary="Start async heart diagram evaluation",
    description=(
        "Upload a diagram and start evaluation in the background. "
        "The response contains a job ID which can be polled for completion."
    ),
)
async def start_evaluation_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="Image file for evaluation."),
    diagram_type: str = "human_heart",
    db: AsyncSession = Depends(get_db),
) -> EvaluationJobCreateResponse:
    settings = get_settings()

    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File too large. Max size: {settings.max_upload_size_mb}MB")

    job_id = str(uuid.uuid4())
    filename = file.filename
    save_path = settings.upload_path / f"{job_id}{ext}"
    with open(save_path, "wb") as f:
        f.write(content)

    job = EvaluationJob(
        id=job_id,
        filename=filename,
        file_path=str(save_path),
        diagram_type=diagram_type,
        status="pending",
    )
    db.add(job)
    await db.flush()
    await db.commit()

    background_tasks.add_task(
        _run_background_evaluation,
        job_id=job_id,
        image_path=str(save_path),
        diagram_type=diagram_type,
        filename=filename,
    )

    return EvaluationJobCreateResponse(
        job_id=job_id,
        status="pending",
        message="Evaluation started; poll /api/v1/jobs/{job_id} for updates.",
    )


@router.get(
    "/jobs/{job_id}",
    response_model=EvaluationJobStatusResponse,
    summary="Get async evaluation job status",
    description="Return the current state and final result for a background evaluation job.",
)
async def get_job_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> EvaluationJobStatusResponse:
    job = await db.get(EvaluationJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

    return EvaluationJobStatusResponse(
        job_id=job.id,
        status=job.status,
        error_message=job.error_message,
        result=job.result if job.status == "completed" else None,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
