from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class AdIngest(BaseModel):
    workspace_id: int | None = Field(default=None, ge=1)
    source: Literal["manual", "apify", "api", "meta_ad_library"] = "manual"
    source_ad_id: str = Field(min_length=1, max_length=200)
    page_name: str | None = Field(default=None, max_length=300)
    page_url: HttpUrl | None = None
    source_url: HttpUrl | None = None
    ad_text: str | None = None
    headline: str | None = None
    description: str | None = None
    call_to_action: str | None = Field(default=None, max_length=150)
    media_type: Literal["image", "video", "carousel", "unknown"] | None = None
    media_url: HttpUrl | None = None
    meta_start_date: datetime | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    collection_run_id: str = Field(min_length=1, max_length=120)
    collected_at: datetime | None = None
    analysis_basis: Literal["copy_only", "image", "video", "video_audio"] = "copy_only"
    raw_record: dict[str, Any] = Field(default_factory=dict)


class AdRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    source: str
    source_ad_id: str
    page_name: str | None
    page_url: str | None
    source_url: str | None
    ad_text: str | None
    headline: str | None
    description: str | None
    call_to_action: str | None
    media_type: str | None
    media_url: str | None
    normalization_status: str
    media_fetch_status: str
    created_at: datetime


class IngestResult(BaseModel):
    ad: AdRead
    observation_id: int
    created: bool


class AdUpdate(BaseModel):
    page_name: str | None = Field(default=None, max_length=300)
    ad_text: str | None = Field(default=None, max_length=20000)
    headline: str | None = Field(default=None, max_length=2000)
    description: str | None = Field(default=None, max_length=5000)
    call_to_action: str | None = Field(default=None, max_length=150)


class MetaAdImportRequest(BaseModel):
    workspace_id: int | None = Field(default=None, ge=1)
    url: str = Field(min_length=8, max_length=2048)


class MetaAdImportResult(BaseModel):
    ad: AdRead
    created: bool
    import_status: Literal["link_saved", "already_imported"]
    metadata_status: Literal["imported", "not_available", "not_configured"]
    capture_status: Literal["manual_capture_required"]
    message: str
