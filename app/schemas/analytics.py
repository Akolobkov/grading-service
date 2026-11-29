from datetime import datetime

from pydantic import BaseModel


class DynamicsPoint(BaseModel):
    submission_id: int
    task_external_id: str
    score: float
    max_score: float
    submitted_at: datetime


class StudentDynamics(BaseModel):
    student_external_id: str
    points: list[DynamicsPoint]
    average_score: float
    trend_delta: float | None
    submissions_count: int