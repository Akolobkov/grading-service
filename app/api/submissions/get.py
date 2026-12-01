from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Submission
from app.schemas import SubmissionResult

router = APIRouter()


@router.get("/{submission_id}", response_model=SubmissionResult)
async def get_submission(
    submission_id: int,
    db: AsyncSession = Depends(get_session),
) -> SubmissionResult:
    submission = await db.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(404, f"Submission {submission_id} not found")
    return SubmissionResult.model_validate(submission, from_attributes=True)