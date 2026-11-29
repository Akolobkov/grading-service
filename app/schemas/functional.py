from typing import Literal
from pydantic import BaseModel


FunctionalError = Literal[
    "no_measurements", "insufficient_data", "invalid_measurements"
]


class FunctionalMetrics(BaseModel):
    max_time_ms: float
    max_memory_kb: float
    measurements_count: int
    input_size: int | None = None
    complexity_hint: Literal["linear", "quadratic", "unknown"] | None = None