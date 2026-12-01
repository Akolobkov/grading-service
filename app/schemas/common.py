from typing import Literal
from pydantic import BaseModel, Field

SubmissionStatus = Literal["pending", "grading", "graded", "error"]


class TaskParams(BaseModel):
    rows: int = Field(..., ge=10, le=65)
    cols: int = Field(..., ge=10, le=65)
    ntypes: int = Field(..., ge=1, le=25)
    nptypes: int = Field(..., ge=0, le=3)
    perc: int = Field(..., ge=0, le=60)
    weather: bool
    temp: Literal["low", "mid", "high"]