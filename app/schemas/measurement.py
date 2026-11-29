from pydantic import BaseModel, Field


class Measurement(BaseModel):
    case_id: int | None = None
    input_size: int | None = Field(None, gt=0)
    time_ms: float = Field(..., gt=0)
    memory_kb: float = Field(..., gt=0)