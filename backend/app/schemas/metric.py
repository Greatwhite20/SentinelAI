from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class MetricCreate(BaseModel):
    service_name: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_.-]+$")
    cpu_usage: float = Field(ge=0, le=100)
    memory_usage: float = Field(ge=0, le=100)
    response_time: float = Field(ge=0, description="milliseconds")
    request_count: int | None = Field(default=None, ge=0)
    error_rate: float | None = Field(default=None, ge=0, le=100)
    timestamp: datetime


class MetricOut(MetricCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
