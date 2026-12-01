from datetime import datetime

from pydantic import BaseModel


class DynamicsPoint(BaseModel):
    submission_id: int
    task_external_id: str
    score: float
    lint_score: float | None = None          # ← добавить
    functional_score: float | None = None    # ← добавить
    max_score: float
    submitted_at: datetime


class StudentDynamics(BaseModel):
    student_external_id: str
    points: list[DynamicsPoint]
    average_score: float
    average_lint_score: float | None = None          # ← добавить
    average_functional_score: float | None = None    # ← добавить
    trend_delta: float | None
    trend_delta_lint: float | None = None            # ← добавить
    trend_delta_functional: float | None = None      # ← добавить
    submissions_count: int