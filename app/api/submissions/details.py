from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Submission
from app.schemas.submission import SubmissionDetails

router = APIRouter()
@router.get("/{submission_id}/details", response_model=SubmissionDetails)
async def get_submission_details(
    submission_id: int,
    db: AsyncSession = Depends(get_session),
) -> SubmissionDetails:
    submission = await db.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(404, f"Submission {submission_id} not found")
    return SubmissionDetails.model_validate(submission, from_attributes=True)