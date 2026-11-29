from typing import Literal
from pydantic import BaseModel, Field


SubmissionStatus = Literal["pending", "grading", "graded", "error"]


class TaskParams(BaseModel):
    ntypes: int = Field(..., ge=1, le=15)
    size: int = Field(..., ge=7, le=80)
    weather: bool
    temp: Literal["low", "mid", "high"]