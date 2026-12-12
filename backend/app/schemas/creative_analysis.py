from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvidenceItem(BaseModel):
    claim: str = Field(min_length=1, max_length=500)
    quote: str | None = Field(default=None, max_length=500)
    source: str = "unverified"
    source_refs: list[str] = Field(default_factory=list)
    source_quotes: dict[str, str] = Field(default_factory=dict)
    verification: str = "unverified"
    classification: str = "MODEL_HYPOTHESIS"
    start_seconds: float | None = Field(default=None, ge=0)
    end_seconds: float | None = Field(default=None, ge=0)
    confidence: str = "low"
    limitations: list[str] = Field(default_factory=list)
    frame_id: str | None = Field(default=None, max_length=12)


class FrameObservation(BaseModel):
    frame_id: str = Field(min_length=1, max_length=12)
    timestamp_seconds: float = Field(ge=0)
    scene_description: str | None = Field(default=None, max_length=700)
    visible_subjects: list[str] = Field(default_factory=list)
    product_visibility: str | None = Field(default=None, max_length=300)
    setting: str | None = Field(default=None, max_length=300)
    visual_elements: list[str] = Field(default_factory=list)
    on_screen_text: list[str] = Field(default_factory=list)
    brand_visibility: str | None = Field(default=None, max_length=300)
    composition: str | None = Field(default=None, max_length=300)
    visual_style: str | None = Field(default=None, max_length=300)
    change_from_previous: str | None = Field(default=None, max_length=400)
    confidence: str = "low"
    limitations: list[str] = Field(default_factory=list)


class DimensionScore(BaseModel):
    score: int = Field(ge=0, le=5)
    rationale: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


class TimelineEvent(BaseModel):
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    event_type: str
    visual_description: str | None = None
    on_screen_text: str | None = None
    spoken_content: str | None = None
    strategic_role: str | None = None
    confidence: str = "medium"


class TranscriptSegment(BaseModel):
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    text: str
    speaker: str | None = None
    confidence: str = "medium"


class ConversionDimensionScore(BaseModel):
    score: int | None = Field(default=None, ge=0, le=5)
    rationale: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ResistanceHypothesis(BaseModel):
    objection: str = Field(min_length=1, max_length=400)
    rationale: str = Field(min_length=1, max_length=800)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    confidence: str = "low"


class OfferIntelligence(BaseModel):
    stated_price: str | None = None
    stated_commitment: str | None = None
    perceived_value: str | None = None
    urgency_claim: str | None = None
    unresolved_terms: list[str] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ConversionIntelligence(BaseModel):
    summary: str
    dimensions: dict[str, ConversionDimensionScore] = Field(default_factory=dict)
    customer_resistance: list[ResistanceHypothesis] = Field(default_factory=list)
    offer_intelligence: OfferIntelligence | None = None
    improvement_priorities: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    confidence: str = "low"
    score: int | None = None
    score_coverage: int = 0


class CreativeAnalysisResult(BaseModel):
    summary: str
    hook: str | None = None
    hook_type: str | None = None
    primary_message: str | None = None
    value_proposition: str | None = None
    target_audience: str | None = None
    emotional_angle: str | None = None
    offer: str | None = None
    cta_assessment: str | None = None
    visual_analysis: str | None = None
    creative_format: str | None = None
    limitations: list[str] = Field(default_factory=list)
    dimensions: dict[str, DimensionScore] = Field(default_factory=dict)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    confidence: str = "low"
    confidence_breakdown: dict[str, str] = Field(default_factory=dict)
    video_analysis: dict[str, Any] | None = None
    timeline: list[TimelineEvent] = Field(default_factory=list)
    transcript: list[TranscriptSegment] = Field(default_factory=list)
    frame_observations: list[FrameObservation] = Field(default_factory=list)
    frame_extraction: dict[str, Any] | None = None
    conversion_intelligence: ConversionIntelligence | None = None


class AnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ad_id: int
    provider: str
    model_name: str
    analysis_version: str
    prompt_version: str = "unknown"
    model_version: str | None = None
    input_sha256: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    retry_count: int = 0
    fallback_model: str | None = None
    processing_ms: float | None = None
    media_asset_id: int | None = None
    status: str
    analysis_basis: str
    result: dict[str, Any]
    score: int | None
    created_at: datetime


class AnalyzeRequest(BaseModel):
    observation_id: int | None = None
