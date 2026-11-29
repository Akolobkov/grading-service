from datetime import datetime

from pydantic import BaseModel


class PlagiarismMatch(BaseModel):
    submission_id: int
    student_external_id: str
    task_external_id: str
    submitted_at: datetime
    jsd: float
    ngram_size: int


class PlagiarismReport(BaseModel):
    submission_id: int
    metric: str
    count: int
    matches: list[PlagiarismMatch]