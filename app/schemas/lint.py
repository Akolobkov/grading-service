from typing import Literal
from pydantic import BaseModel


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