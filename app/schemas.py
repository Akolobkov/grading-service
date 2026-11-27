from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


SubmissionStatus = Literal["pending", "grading", "graded", "error"]

class Measurement(BaseModel):
    case_id: int | None = None
    input_size: int | None = Field(None, gt=0)
    time_ms: float = Field(..., gt=0)
    memory_kb: float = Field(..., gt=0)


FunctionalError = Literal[
    "no_measurements", "insufficient_data", "invalid_measurements"
]


class FunctionalMetrics(BaseModel):
    max_time_ms: float
    max_memory_kb: float
    measurements_count: int
    input_size: int | None = None
    complexity_hint: Literal["linear", "quadratic", "unknown"] | None = None


class LintWarning(BaseModel):
    rule_id: str
    severity: Literal["error", "warning", "note"]
    line: int | None = None
    message: str
    explanation: str | None = None
    how_to_fix: str | None = None


class LintSummary(BaseModel):
    total: int
    by_severity: dict[str, int]
    with_explanation: int
    coverage: float
class TaskParams(BaseModel):
    ntypes: int = Field(..., ge=1, le=15)
    size: int = Field(..., ge=7, le=80)
    weather: bool
    temp: Literal["low", "mid", "high"]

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
    feedback: dict | None
    error_message: str | None
    parser_version: str | None
    model_version: str | None
    attempt_number: int
    submitted_at: datetime
    graded_at: datetime | None
    task_difficulty: float | None
    score_kind: Literal["quality"] = "quality"   # явно: score = quality
    functional_score: float | None = None
    functional_metrics: FunctionalMetrics | None = None
    functional_error: FunctionalError | None = None
    lint_feedback: dict | None = None
    lint_errors: list[str] | None = None
    functional_version: str | None = None
    lint_version: str | None = None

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

class SubmissionCode(BaseModel):
    submission_id: int
    student_external_id: str
    task_external_id: str
    language: str
    code: str
    code_size_bytes: int
    submitted_at: datetime

class TaskRecommendation(BaseModel):
    student_external_id: str
    params: TaskParams
    target_difficulty: float
    actual_difficulty: float
    reason: dict

# --- новые типы ---

