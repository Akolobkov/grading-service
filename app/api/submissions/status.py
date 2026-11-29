from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from app.database import get_session
from app.models import Submission
from app.schemas import SubmissionStatusResult

router = APIRouter()


@router.get("/{submission_id}/status", response_model=SubmissionStatusResult)
async def get_submission_status(
    submission_id: int,
    db: AsyncSession = Depends(get_session),
) -> SubmissionStatusResult:
    """
    Лёгкий эндпоинт для поллинга: только статус и скоры.
    Не тянет code/tokens/feedback/lint_feedback/measurements.
    """
    submission = await db.get(
        Submission, submission_id,
        options=[load_only(
            Submission.id,
            Submission.status,
            Submission.score,
            Submission.functional_score,
            Submission.lint_score,
            Submission.graded_at,
            Submission.error_message,
        )],
    )
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Submission {submission_id} not found",
        )
    return SubmissionStatusResult(
        id=submission.id,
        status=submission.status,
        score=submission.score,
        functional_score=submission.functional_score,
        lint_score=submission.lint_score,
        graded_at=submission.graded_at,
        error_message=submission.error_message,
    )