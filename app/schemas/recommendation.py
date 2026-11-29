from pydantic import BaseModel

from app.schemas.common import TaskParams


class TaskRecommendation(BaseModel):
    student_external_id: str
    params: TaskParams
    target_difficulty: float
    actual_difficulty: float
    reason: dict