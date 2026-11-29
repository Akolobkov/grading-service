from datetime import datetime

from pydantic import BaseModel


class SubmissionCode(BaseModel):
    submission_id: int
    student_external_id: str
    task_external_id: str
    language: str
    code: str
    code_size_bytes: int
    submitted_at: datetime