from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.database import SessionFactory
from app.services.plagiarism_pair import compute_plagiarism_pair

router = APIRouter(prefix="/plagiarism", tags=["plagiarism"])
import logging

logger = logging.getLogger(__name__)

class PairRequest(BaseModel):
    submission_a_id: int = Field(..., gt=0)
    submission_b_id: int = Field(..., gt=0)
    ngram_size: int = Field(3, ge=1, le=10)


class PairResponse(BaseModel):
    submission_a_id: int
    submission_b_id: int
    value: float
    metric: str
    ngram_size: int


@router.post("/pair", response_model=PairResponse)
async def compute_pair(req: PairRequest) -> PairResponse:
    if req.submission_a_id == req.submission_b_id:
        raise HTTPException(400, "submission ids must differ")

    async with SessionFactory() as db:
        pair = await compute_plagiarism_pair(
            db, req.submission_a_id, req.submission_b_id, req.ngram_size
        )

    if pair is None:
        raise HTTPException(422, "submission not found or has no tokens")

    return PairResponse(
        submission_a_id=pair.submission_a_id,
        submission_b_id=pair.submission_b_id,
        value=pair.value,
        metric=pair.metric,
        ngram_size=pair.ngram_size,
    )