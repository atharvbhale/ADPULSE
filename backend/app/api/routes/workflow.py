from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import AuthContext, get_current_context, require_writer
from app.core.database import get_db
from app.models.ad import Ad
from app.models.analysis import CreativeAnalysis
from app.models.identity import User
from app.models.workflow import (
    ProductFact, EvidenceReview, Opportunity, Experiment, ExperimentVariant,
    ExperimentResult, Learning,
)
from app.models.workspace import Workspace
from app.schemas.workflow import (
    ProductFactCreate, EvidenceReviewCreate, OpportunityCreate, ExperimentCreate,
    ExperimentUpdate, VariantCreate, ExperimentResultCreate, LearningCreate,
)

router = APIRouter(prefix="/workflow", tags=["creative workflow"])

FACT_TYPES = {"capability", "proof", "offer", "constraint", "other"}
EXPERIMENT_STATUSES = {"planned", "running", "completed", "paused", "archived"}


def _workspace(db: Session, workspace_id: int, context: AuthContext) -> Workspace:
    workspace = db.scalar(select(Workspace).where(
        Workspace.id == workspace_id,
        Workspace.organization_id == context.organization_id,
        Workspace.is_archived.is_(False),
    ))
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    return workspace


def _analysis(db: Session, analysis_id: int, context: AuthContext):
    row = db.scalar(
        select(CreativeAnalysis)
        .join(Ad, Ad.id == CreativeAnalysis.ad_id)
        .where(
            CreativeAnalysis.id == analysis_id,
            Ad.organization_id == context.organization_id,
        )
    )
    if row is None:
        raise HTTPException(404, "Analysis not found")
    return row


def _evidence_snapshot(analysis: CreativeAnalysis, evidence_index: int) -> tuple[dict, str]:
    evidence = (analysis.result or {}).get("evidence") or []
    if evidence_index >= len(evidence):
        raise HTTPException(422, "Evidence index is not present in this saved analysis")
    snapshot = evidence[evidence_index]
    if not isinstance(snapshot, dict):
        raise HTTPException(422, "Evidence item is not a structured object")
    stable = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    key = hashlib.sha256(f"{analysis.id}:{evidence_index}:{stable}".encode("utf-8")).hexdigest()
    return snapshot, key


def _fact(row: ProductFact) -> dict:
    return {
        "id": row.id, "organization_id": row.organization_id, "workspace_id": row.workspace_id,
        "brand_name": row.brand_name, "title": row.title, "statement": row.statement, "fact_type": row.fact_type,
        "source_reference": row.source_reference, "status": row.status,
        "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat(),
    }


def _review(row: EvidenceReview) -> dict:
    return {
        "id": row.id, "analysis_id": row.analysis_id, "ad_id": row.ad_id,
        "evidence_key": row.evidence_key, "evidence_index": row.evidence_index,
        "evidence_snapshot": row.evidence_snapshot, "decision": row.decision,
        "edited_claim": row.edited_claim, "note": row.note,
        "reviewer_user_id": row.reviewer_user_id, "created_at": row.created_at.isoformat(),
    }


def _opportunity(row: Opportunity) -> dict:
    return {
        "id": row.id, "workspace_id": row.workspace_id, "ad_id": row.ad_id,
        "analysis_id": row.analysis_id, "evidence_key": row.evidence_key,
        "evidence_snapshot": row.evidence_snapshot, "title": row.title,
        "rationale": row.rationale, "status": row.status,
        "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat(),
    }


def _experiment(row: Experiment) -> dict:
    return {
        "id": row.id, "workspace_id": row.workspace_id, "ad_id": row.ad_id,
        "analysis_id": row.analysis_id, "opportunity_id": row.opportunity_id,
        "title": row.title, "category": row.category, "hypothesis": row.hypothesis,
        "change_description": row.change_description, "primary_metric": row.primary_metric,
        "guardrail_metric": row.guardrail_metric, "status": row.status,
        "owner_user_id": row.owner_user_id,
        "starts_on": row.starts_on.isoformat() if row.starts_on else None,
        "ends_on": row.ends_on.isoformat() if row.ends_on else None,
        "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat(),
    }


def _variant(row: ExperimentVariant) -> dict:
    return {
        "id": row.id, "experiment_id": row.experiment_id, "name": row.name,
        "description": row.description, "is_control": row.is_control,
        "created_at": row.created_at.isoformat(),
    }


def _result(row: ExperimentResult) -> dict:
    return {
        "id": row.id, "experiment_id": row.experiment_id, "variant_id": row.variant_id,
        "metric_name": row.metric_name, "metric_value": row.metric_value, "unit": row.unit,
        "sample_size": row.sample_size,
        "period_start": row.period_start.isoformat() if row.period_start else None,
        "period_end": row.period_end.isoformat() if row.period_end else None,
        "source": row.source, "source_reference": row.source_reference, "note": row.note,
        "illustrative": row.illustrative, "created_at": row.created_at.isoformat(),
    }


def _learning(row: Learning) -> dict:
    return {
        "id": row.id, "workspace_id": row.workspace_id, "experiment_id": row.experiment_id,
        "statement": row.statement, "scope": row.scope, "confidence": row.confidence,
        "source_reference": row.source_reference, "created_at": row.created_at.isoformat(),
    }


@router.get("/product-facts")
def list_product_facts(
    workspace_id: int,
    brand_name: str | None = None,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    _workspace(db, workspace_id, context)
    statement = select(ProductFact).where(
        ProductFact.organization_id == context.organization_id,
        ProductFact.workspace_id == workspace_id,
    )
    if brand_name:
        statement = statement.where(ProductFact.brand_name == brand_name.strip())
    rows = db.scalars(statement.order_by(ProductFact.created_at.desc())).all()
    return [_fact(row) for row in rows]


@router.post("/product-facts", status_code=201)
def create_product_fact(
    payload: ProductFactCreate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    _workspace(db, payload.workspace_id, context)
    row = ProductFact(
        organization_id=context.organization_id,
        workspace_id=payload.workspace_id,
        brand_name=payload.brand_name.strip(),
        title=payload.title.strip(),
        statement=payload.statement.strip(),
        fact_type=payload.fact_type,
        source_reference=payload.source_reference.strip(),
        status="user_provided",
        created_by_user_id=context.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _fact(row)


@router.delete("/product-facts/{fact_id}", status_code=204)
def delete_product_fact(
    fact_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    row = db.scalar(select(ProductFact).where(
        ProductFact.id == fact_id,
        ProductFact.organization_id == context.organization_id,
    ))
    if row is None:
        raise HTTPException(404, "Product fact not found")
    db.delete(row)
    db.commit()


@router.get("/reviews")
def list_reviews(
    analysis_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    analysis = _analysis(db, analysis_id, context)
    ad = db.get(Ad, analysis.ad_id)
    rows = db.scalars(select(EvidenceReview).where(
        EvidenceReview.organization_id == context.organization_id,
        EvidenceReview.analysis_id == analysis_id,
    ).order_by(EvidenceReview.created_at.desc())).all()
    return [_review(row) for row in rows]


@router.post("/reviews", status_code=201)
def create_review(
    payload: EvidenceReviewCreate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    analysis = _analysis(db, payload.analysis_id, context)
    ad = db.get(Ad, analysis.ad_id)
    if ad is None:
        raise HTTPException(404, "Creative not found")
    snapshot, evidence_key = _evidence_snapshot(analysis, payload.evidence_index)
    row = EvidenceReview(
        organization_id=context.organization_id,
        workspace_id=ad.workspace_id,
        ad_id=ad.id,
        analysis_id=analysis.id,
        evidence_key=evidence_key,
        evidence_index=payload.evidence_index,
        evidence_snapshot=snapshot,
        decision=payload.decision,
        edited_claim=payload.edited_claim.strip() if payload.edited_claim else None,
        note=payload.note.strip() if payload.note else None,
        reviewer_user_id=context.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _review(row)


@router.get("/opportunities")
def list_opportunities(
    workspace_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    _workspace(db, workspace_id, context)
    rows = db.scalars(select(Opportunity).where(
        Opportunity.organization_id == context.organization_id,
        Opportunity.workspace_id == workspace_id,
    ).order_by(Opportunity.created_at.desc())).all()
    return [_opportunity(row) for row in rows]


@router.post("/opportunities", status_code=201)
def create_opportunity(
    payload: OpportunityCreate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    analysis = _analysis(db, payload.analysis_id, context)
    ad = db.get(Ad, analysis.ad_id)
    if ad is None:
        raise HTTPException(404, "Creative not found")
    snapshot, evidence_key = _evidence_snapshot(analysis, payload.evidence_index)
    latest_review = db.scalar(select(EvidenceReview).where(
        EvidenceReview.organization_id == context.organization_id,
        EvidenceReview.analysis_id == analysis.id,
        EvidenceReview.evidence_key == evidence_key,
    ).order_by(EvidenceReview.created_at.desc()))
    if latest_review is None or latest_review.decision == "rejected":
        raise HTTPException(409, "Review and accept or edit this evidence before creating an opportunity")
    row = Opportunity(
        organization_id=context.organization_id,
        workspace_id=ad.workspace_id,
        ad_id=ad.id,
        analysis_id=analysis.id,
        evidence_key=evidence_key,
        evidence_snapshot=snapshot,
        title=payload.title.strip(),
        rationale=payload.rationale.strip(),
        status="open",
        created_by_user_id=context.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _opportunity(row)


@router.get("/experiments")
def list_experiments(
    workspace_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    _workspace(db, workspace_id, context)
    rows = db.scalars(select(Experiment).where(
        Experiment.organization_id == context.organization_id,
        Experiment.workspace_id == workspace_id,
    ).order_by(Experiment.created_at.desc())).all()
    output = []
    for row in rows:
        variants = db.scalars(select(ExperimentVariant).where(
            ExperimentVariant.experiment_id == row.id
        ).order_by(ExperimentVariant.id)).all()
        results = db.scalars(select(ExperimentResult).where(
            ExperimentResult.experiment_id == row.id
        ).order_by(ExperimentResult.created_at.desc())).all()
        output.append({**_experiment(row), "variants": [_variant(item) for item in variants],
                       "results": [_result(item) for item in results]})
    return output


@router.post("/experiments", status_code=201)
def create_experiment(
    payload: ExperimentCreate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    _workspace(db, payload.workspace_id, context)
    resolved_ad_id = payload.ad_id
    resolved_analysis_id = payload.analysis_id
    if payload.ad_id is not None:
        ad = db.get(Ad, payload.ad_id)
        if ad is None or ad.organization_id != context.organization_id or ad.workspace_id != payload.workspace_id:
            raise HTTPException(404, "Creative not found in this workspace")
    if payload.analysis_id is not None:
        analysis = _analysis(db, payload.analysis_id, context)
        analysis_ad = db.get(Ad, analysis.ad_id)
        if analysis_ad is None or analysis_ad.workspace_id != payload.workspace_id:
            raise HTTPException(422, "Analysis does not belong to the selected workspace")
        if payload.ad_id is not None and analysis.ad_id != payload.ad_id:
            raise HTTPException(422, "Analysis does not belong to the selected creative")
        resolved_ad_id = analysis.ad_id
    if payload.opportunity_id is not None:
        opportunity = db.scalar(select(Opportunity).where(
            Opportunity.id == payload.opportunity_id,
            Opportunity.organization_id == context.organization_id,
            Opportunity.workspace_id == payload.workspace_id,
        ))
        if opportunity is None:
            raise HTTPException(404, "Opportunity not found")
        if payload.analysis_id is not None and opportunity.analysis_id != payload.analysis_id:
            raise HTTPException(422, "Opportunity and analysis do not belong to the same source")
        if resolved_ad_id is not None and opportunity.ad_id != resolved_ad_id:
            raise HTTPException(422, "Opportunity and creative do not match")
        if resolved_analysis_id is not None and opportunity.analysis_id != resolved_analysis_id:
            raise HTTPException(422, "Opportunity and analysis do not match")
        resolved_ad_id = opportunity.ad_id
        resolved_analysis_id = opportunity.analysis_id
    row = Experiment(
        organization_id=context.organization_id,
        workspace_id=payload.workspace_id,
        ad_id=resolved_ad_id,
        analysis_id=resolved_analysis_id,
        opportunity_id=payload.opportunity_id,
        title=payload.title.strip(),
        category=payload.category.strip(),
        hypothesis=payload.hypothesis.strip(),
        change_description=payload.change_description.strip(),
        primary_metric=payload.primary_metric.strip(),
        guardrail_metric=payload.guardrail_metric.strip(),
        status="planned",
        owner_user_id=context.user_id,
        starts_on=payload.starts_on,
        ends_on=payload.ends_on,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {**_experiment(row), "variants": [], "results": []}


@router.patch("/experiments/{experiment_id}")
def update_experiment(
    experiment_id: int,
    payload: ExperimentUpdate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    row = db.scalar(select(Experiment).where(
        Experiment.id == experiment_id,
        Experiment.organization_id == context.organization_id,
    ))
    if row is None:
        raise HTTPException(404, "Experiment not found")
    values = payload.model_dump(exclude_unset=True)
    for key, value in values.items():
        if value is not None:
            setattr(row, key, value)
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _experiment(row)


@router.post("/experiments/{experiment_id}/variants", status_code=201)
def create_variant(
    experiment_id: int,
    payload: VariantCreate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    experiment = db.scalar(select(Experiment).where(
        Experiment.id == experiment_id,
        Experiment.organization_id == context.organization_id,
    ))
    if experiment is None:
        raise HTTPException(404, "Experiment not found")
    row = ExperimentVariant(
        experiment_id=experiment.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        is_control=payload.is_control,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A variant with this name already exists for this experiment") from exc
    db.refresh(row)
    return _variant(row)


@router.get("/experiments/{experiment_id}/results")
def list_experiment_results(
    experiment_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    experiment = db.scalar(select(Experiment).where(
        Experiment.id == experiment_id,
        Experiment.organization_id == context.organization_id,
    ))
    if experiment is None:
        raise HTTPException(404, "Experiment not found")
    rows = db.scalars(select(ExperimentResult).where(
        ExperimentResult.experiment_id == experiment_id
    ).order_by(ExperimentResult.created_at.desc())).all()
    return [_result(row) for row in rows]


@router.post("/experiments/{experiment_id}/results", status_code=201)
def create_experiment_result(
    experiment_id: int,
    payload: ExperimentResultCreate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    experiment = db.scalar(select(Experiment).where(
        Experiment.id == experiment_id,
        Experiment.organization_id == context.organization_id,
    ))
    if experiment is None:
        raise HTTPException(404, "Experiment not found")
    if not math.isfinite(payload.metric_value):
        raise HTTPException(422, "metric_value must be finite")
    if payload.variant_id is not None:
        variant = db.scalar(select(ExperimentVariant).where(
            ExperimentVariant.id == payload.variant_id,
            ExperimentVariant.experiment_id == experiment.id,
        ))
        if variant is None:
            raise HTTPException(404, "Variant not found")
    row = ExperimentResult(
        experiment_id=experiment.id,
        variant_id=payload.variant_id,
        metric_name=payload.metric_name.strip(),
        metric_value=payload.metric_value,
        unit=payload.unit.strip(),
        sample_size=payload.sample_size,
        period_start=payload.period_start,
        period_end=payload.period_end,
        source=payload.source,
        source_reference=payload.source_reference.strip() if payload.source_reference else None,
        note=payload.note.strip() if payload.note else None,
        illustrative=payload.illustrative,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _result(row)


@router.post("/experiments/{experiment_id}/results/import", status_code=201)
async def import_experiment_results_csv(
    experiment_id: int,
    file: UploadFile = File(...),
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    experiment = db.scalar(select(Experiment).where(
        Experiment.id == experiment_id,
        Experiment.organization_id == context.organization_id,
    ))
    if experiment is None:
        raise HTTPException(404, "Experiment not found")
    raw = await file.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(413, "CSV must be 2 MB or smaller")
    try:
        text_value = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text_value))
        required = {"metric_name", "metric_value"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("CSV requires metric_name and metric_value columns")
        parsed_rows = []
        variants = db.scalars(select(ExperimentVariant).where(
            ExperimentVariant.experiment_id == experiment.id
        )).all()
        variant_map = {item.name.casefold(): item.id for item in variants}
        for line_number, item in enumerate(reader, start=2):
            metric_name = (item.get("metric_name") or "").strip()
            metric_raw = (item.get("metric_value") or "").strip()
            if not metric_name and not metric_raw:
                continue
            if not metric_name:
                raise ValueError(f"Line {line_number}: metric_name is required")
            if not metric_raw:
                raise ValueError(f"Line {line_number}: metric_value is required")
            metric_value = float(metric_raw)
            if not math.isfinite(metric_value):
                raise ValueError(f"Line {line_number}: metric_value must be finite")
            variant_name = (item.get("variant_name") or "").strip()
            variant_id = variant_map.get(variant_name.casefold()) if variant_name else None
            if variant_name and variant_id is None:
                raise ValueError(f"Line {line_number}: unknown variant_name '{variant_name}'")
            sample_size = int(item["sample_size"]) if (item.get("sample_size") or "").strip() else None
            if sample_size is not None and sample_size < 1:
                raise ValueError(f"Line {line_number}: sample_size must be positive")
            period_start = date.fromisoformat(item["period_start"]) if (item.get("period_start") or "").strip() else None
            period_end = date.fromisoformat(item["period_end"]) if (item.get("period_end") or "").strip() else None
            if period_start and period_end and period_end < period_start:
                raise ValueError(f"Line {line_number}: period_end precedes period_start")
            parsed_rows.append(ExperimentResult(
                experiment_id=experiment.id, variant_id=variant_id,
                metric_name=metric_name, metric_value=metric_value,
                unit=(item.get("unit") or "value").strip() or "value",
                sample_size=sample_size, period_start=period_start, period_end=period_end,
                source="ads_manager_csv", source_reference=(file.filename or "uploaded.csv"),
                note=(item.get("note") or "").strip() or None, illustrative=False,
            ))
    except (UnicodeDecodeError, csv.Error, ValueError, TypeError) as exc:
        raise HTTPException(422, f"CSV import failed: {exc}") from exc
    if not parsed_rows:
        raise HTTPException(422, "CSV contains no result rows")
    if len(parsed_rows) > 10000:
        raise HTTPException(413, "CSV is limited to 10,000 result rows")
    db.add_all(parsed_rows)
    db.commit()
    for item in parsed_rows:
        db.refresh(item)
    return {"imported": len(parsed_rows), "results": [_result(item) for item in parsed_rows],
            "notice": "Imported observations only. ADPULSE does not declare a winning variant."}


@router.get("/learnings")
def list_learnings(
    workspace_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    _workspace(db, workspace_id, context)
    rows = db.scalars(select(Learning).where(
        Learning.organization_id == context.organization_id,
        Learning.workspace_id == workspace_id,
    ).order_by(Learning.created_at.desc())).all()
    return [_learning(row) for row in rows]


@router.post("/learnings", status_code=201)
def create_learning(
    payload: LearningCreate,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    _workspace(db, payload.workspace_id, context)
    if payload.experiment_id is not None:
        experiment = db.scalar(select(Experiment).where(
            Experiment.id == payload.experiment_id,
            Experiment.organization_id == context.organization_id,
            Experiment.workspace_id == payload.workspace_id,
        ))
        if experiment is None:
            raise HTTPException(404, "Experiment not found")
    row = Learning(
        organization_id=context.organization_id,
        workspace_id=payload.workspace_id,
        experiment_id=payload.experiment_id,
        statement=payload.statement.strip(),
        scope=payload.scope,
        confidence=payload.confidence,
        source_reference=payload.source_reference.strip() if payload.source_reference else None,
        created_by_user_id=context.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _learning(row)
