from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Submission
from app.schemas import SubmissionCode

router = APIRouter()


@router.get("/{submission_id}/code", response_model=SubmissionCode)
async def get_submission_code(
    submission_id: int,
    db: AsyncSession = Depends(get_session),
) -> SubmissionCode:
    submission = await db.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Submission {submission_id} not found",
        )

    return SubmissionCode(
        submission_id=submission.id,
        student_external_id=submission.student_external_id,
        task_external_id=submission.task_external_id,
        language=submission.language,
        code=submission.code,
        code_size_bytes=submission.code_size_bytes,
        submitted_at=submission.submitted_at,
    )