from datetime import datetime

from pydantic import BaseModel


class DynamicsPoint(BaseModel):
    submission_id: int
    task_external_id: str
    score: float
    lint_score: float | None = None
    functional_score: float | None = None
    max_score: float
    submitted_at: datetime


class StudentDynamics(BaseModel):
    student_external_id: str
    points: list[DynamicsPoint]
    average_score: float
    average_lint_score: float | None = None
    average_functional_score: float | None = None
    trend_delta: float | None
    trend_delta_lint: float | None = None
    trend_delta_functional: float | None = None
    submissions_count: int