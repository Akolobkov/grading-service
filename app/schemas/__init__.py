"""
Реэкспорт всех схем — `from app.schemas import X` работает как раньше.
"""
from app.schemas.common import SubmissionStatus, TaskParams
from app.schemas.measurement import Measurement
from app.schemas.functional import FunctionalError, FunctionalMetrics
from app.schemas.lint import LintWarning, LintSummary
from app.schemas.submission import (
    SubmissionCreate, SubmissionAccepted, SubmissionResult, SubmissionStatusResult,
)
from app.schemas.plagiarism import PlagiarismMatch, PlagiarismReport
from app.schemas.analytics import DynamicsPoint, StudentDynamics
from app.schemas.recommendation import TaskRecommendation
from app.schemas.code import SubmissionCode

__all__ = [
    "SubmissionStatus", "TaskParams",
    "Measurement",
    "FunctionalError", "FunctionalMetrics",
    "LintWarning", "LintSummary",
    "SubmissionCreate", "SubmissionAccepted", "SubmissionResult", "SubmissionStatusResult",
    "PlagiarismMatch", "PlagiarismReport",
    "DynamicsPoint", "StudentDynamics",
    "TaskRecommendation",
    "SubmissionCode",
]