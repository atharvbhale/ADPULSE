from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnalysisJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ad_id: int
    status: str
    attempt_count: int = 0
    stage: str
    message: str
    analysis_id: int | None = None
    error: str | None = None
    stage_timings: dict[str, float] = Field(default_factory=dict)
    duration_seconds: float | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime
