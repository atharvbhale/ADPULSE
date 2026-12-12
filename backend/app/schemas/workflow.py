from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ProductFactCreate(BaseModel):
    workspace_id: int = Field(ge=1)
    brand_name: str = Field(min_length=2, max_length=180)
    title: str = Field(min_length=2, max_length=180)
    statement: str = Field(min_length=5, max_length=3000)
    fact_type: Literal["capability", "proof", "offer", "constraint", "other"] = "capability"
    source_reference: str = Field(min_length=3, max_length=2000)


class EvidenceReviewCreate(BaseModel):
    analysis_id: int = Field(ge=1)
    evidence_index: int = Field(ge=0)
    decision: Literal["accepted", "edited", "rejected"]
    edited_claim: str | None = Field(default=None, max_length=1000)
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def edited_claim_required(self):
        if self.decision == "edited" and not (self.edited_claim or "").strip():
            raise ValueError("edited_claim is required for an edited decision")
        return self


class OpportunityCreate(BaseModel):
    analysis_id: int = Field(ge=1)
    evidence_index: int = Field(ge=0)
    title: str = Field(min_length=3, max_length=220)
    rationale: str = Field(min_length=5, max_length=3000)


class ExperimentCreate(BaseModel):
    workspace_id: int = Field(ge=1)
    ad_id: int | None = Field(default=None, ge=1)
    analysis_id: int | None = Field(default=None, ge=1)
    opportunity_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=3, max_length=220)
    category: str = Field(default="creative_test", max_length=80)
    hypothesis: str = Field(min_length=5, max_length=3000)
    change_description: str = Field(min_length=5, max_length=3000)
    primary_metric: str = Field(min_length=2, max_length=120)
    guardrail_metric: str = Field(min_length=2, max_length=120)
    starts_on: date | None = None
    ends_on: date | None = None

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise ValueError("ends_on must be on or after starts_on")
        return self


class ExperimentUpdate(BaseModel):
    status: Literal["planned", "running", "completed", "paused", "archived"] | None = None
    title: str | None = Field(default=None, min_length=3, max_length=220)
    hypothesis: str | None = Field(default=None, min_length=5, max_length=3000)
    change_description: str | None = Field(default=None, min_length=5, max_length=3000)


class VariantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=3, max_length=2000)
    is_control: bool = False


class ExperimentResultCreate(BaseModel):
    variant_id: int | None = Field(default=None, ge=1)
    metric_name: str = Field(min_length=2, max_length=120)
    metric_value: float
    unit: str = Field(default="value", max_length=40)
    sample_size: int | None = Field(default=None, ge=1)
    period_start: date | None = None
    period_end: date | None = None
    source: Literal["manual", "ads_manager_csv", "illustrative"] = "manual"
    source_reference: str | None = Field(default=None, max_length=2000)
    note: str | None = Field(default=None, max_length=2000)
    illustrative: bool = False

    @model_validator(mode="after")
    def validate_result(self):
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        if self.source == "illustrative" and not self.illustrative:
            raise ValueError("Illustrative source must be explicitly labelled illustrative")
        return self


class LearningCreate(BaseModel):
    workspace_id: int = Field(ge=1)
    experiment_id: int | None = Field(default=None, ge=1)
    statement: str = Field(min_length=5, max_length=3000)
    scope: Literal["workspace", "brand", "creative_type"] = "workspace"
    confidence: Literal["low", "medium", "high"] = "low"
    source_reference: str | None = Field(default=None, max_length=2000)
