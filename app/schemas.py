from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


SubmissionStatus = Literal["pending", "grading", "graded", "error"]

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
    task_params: TaskParams | None = None    # ← новое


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