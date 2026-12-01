from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import SubmissionStatus, TaskParams
from app.schemas.measurement import Measurement
from app.schemas.functional import FunctionalError, FunctionalMetrics


class SubmissionCreate(BaseModel):
    student_external_id: str = Field(..., max_length=64)
    task_external_id: str = Field(..., max_length=64)
    group_external_id: str | None = Field(None, max_length=64)
    language: Literal["cpp"] = "cpp"
    code: str = Field(..., min_length=1)
    max_score: float = Field(10.0, gt=0)
    task_params: TaskParams | None = None
    measurements: list[Measurement] | None = Field(None, min_length=1)


class SubmissionAccepted(BaseModel):
    submission_id: int
    status: SubmissionStatus


class SubmissionResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_external_id: str
    task_external_id: str
    group_external_id: str | None
    language: str
    status: SubmissionStatus
    score: float | None
    max_score: float
    error_message: str | None
    parser_version: str | None
    model_version: str | None
    attempt_number: int
    submitted_at: datetime
    graded_at: datetime | None
    task_difficulty: float | None
    score_kind: Literal["quality"] = "quality"
    functional_score: float | None = None
    functional_metrics: FunctionalMetrics | None = None
    functional_error: FunctionalError | None = None
    lint_score: float | None = None
    lint_summary: dict | None = None
    functional_version: str | None = None
    lint_version: str | None = None

    # Служебное: читается из ORM, но не отдаётся в JSON
    lint_feedback: dict | None = Field(default=None, exclude=True)

    @field_validator("functional_metrics", mode="before")
    @classmethod
    def _coerce_functional_metrics(cls, v):
        if isinstance(v, dict):
            return FunctionalMetrics(**v)
        return v

    @model_validator(mode="after")
    def _fill_lint_summary(self):
        if self.lint_summary is None and self.lint_feedback:
            self.lint_summary = self.lint_feedback.get("summary")
        return self


class SubmissionDetails(SubmissionResult):
    """Карточка + полные детали."""
    feedback: dict | None = None
    lint_feedback: dict | None = None   # ← переопределяет exclude=True


class SubmissionStatusResult(BaseModel):
    id: int
    status: SubmissionStatus
    score: float | None
    functional_score: float | None
    lint_score: float | None
    graded_at: datetime | None
    error_message: str | None
