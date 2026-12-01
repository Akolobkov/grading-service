import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.models import Submission
from app.schemas import SubmissionAccepted, SubmissionCreate

router = APIRouter()


@router.post("/", response_model=SubmissionAccepted, status_code=status.HTTP_202_ACCEPTED)
async def create_submission(
    payload: SubmissionCreate,
    request: Request,
    db: AsyncSession = Depends(get_session),
) -> SubmissionAccepted:
    code_size_bytes = len(payload.code.encode("utf-8"))
    if code_size_bytes > settings.max_code_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Code size {code_size_bytes} exceeds limit {settings.max_code_size_bytes}",
        )

    code_hash = hashlib.sha256(payload.code.encode("utf-8")).hexdigest()

    count_stmt = select(func.count()).select_from(Submission).where(
        Submission.student_external_id == payload.student_external_id,
        Submission.task_external_id == payload.task_external_id,
    )
    existing = (await db.execute(count_stmt)).scalar_one()
    attempt_number = existing + 1

    submission = Submission(
        student_external_id=payload.student_external_id,
        task_external_id=payload.task_external_id,
        group_external_id=payload.group_external_id,
        language=payload.language,
        code=payload.code,
        code_hash=code_hash,
        code_size_bytes=code_size_bytes,
        status="pending",
        max_score=payload.max_score,
        attempt_number=attempt_number,
        submitted_at=datetime.now(timezone.utc),
        measurements=(
            [m.model_dump() for m in payload.measurements]
            if payload.measurements
            else None
        ),
    )
    if payload.task_params:
        from app.ml.task_difficulty import params_to_eval_dict

        tp = payload.task_params
        submission.task_size = tp.rows * tp.cols
        submission.task_rows = tp.rows
        submission.task_cols = tp.cols
        submission.task_ntypes = tp.ntypes
        submission.task_nptypes = tp.nptypes
        submission.task_perc = tp.perc
        submission.task_weather = tp.weather
        submission.task_temp = tp.temp
        submission.task_difficulty = round(params_to_eval_dict(tp.model_dump()), 2)

    db.add(submission)
    await db.commit()
    await db.refresh(submission)

    await request.app.state.arq_redis.enqueue_job("grade_submission", submission.id)

    return SubmissionAccepted(
        submission_id=submission.id,
        status=submission.status,
    )