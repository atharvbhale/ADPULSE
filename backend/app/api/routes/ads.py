from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.auth import AuthContext, get_current_context, require_writer
from app.models.ad import Ad, AdObservation, utc_now
from app.models.workspace import Workspace
from app.services.workspaces import ensure_default_workspace
from app.services.tenant import get_accessible_ad
from app.schemas.ad import AdIngest, AdRead, AdUpdate, IngestResult

router = APIRouter(prefix="/ads", tags=["ads"])


@router.post("", response_model=IngestResult, status_code=201)
def ingest_ad(
    payload: AdIngest,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    require_writer(context)
    default_workspace = ensure_default_workspace(db, context.organization_id)
    requested_workspace_id = payload.workspace_id or default_workspace.id
    workspace = db.scalar(select(Workspace).where(
        Workspace.id == requested_workspace_id,
        Workspace.organization_id == context.organization_id,
        Workspace.is_archived.is_(False),
    ))
    if not workspace:
        raise HTTPException(404, "Workspace not found")
    ad = db.scalar(
        select(Ad).where(
            Ad.organization_id == context.organization_id,
            Ad.source == payload.source,
            Ad.source_ad_id == payload.source_ad_id,
        )
    )
    created = ad is None

    if created:
        ad = Ad(
            organization_id=context.organization_id,
            workspace_id=workspace.id,
            source=payload.source,
            source_ad_id=payload.source_ad_id,
        )
        db.add(ad)

    elif ad.workspace_id != workspace.id:
        # Do not reveal which organisation owns an existing source record.
        raise HTTPException(409, "This source ad reference cannot be added to this workspace.")

    # Update the current normalized view, but preserve every raw ingestion below.
    fields = [
        "page_name", "page_url", "source_url", "ad_text", "headline", "description",
        "call_to_action", "media_type", "media_url", "meta_start_date",
        "first_seen_at", "last_seen_at",
    ]
    for field in fields:
        value = getattr(payload, field)
        if value is not None:
            setattr(ad, field, str(value) if field in {"page_url", "source_url", "media_url"} else value)

    db.flush()

    observation = AdObservation(
        ad_id=ad.id,
        collection_run_id=payload.collection_run_id,
        collected_at=payload.collected_at or utc_now(),
        raw_record=payload.raw_record,
        analysis_basis=payload.analysis_basis,
    )
    db.add(observation)
    db.commit()
    db.refresh(ad)
    db.refresh(observation)

    return IngestResult(
        ad=ad,
        observation_id=observation.id,
        created=created,
    )


@router.get("", response_model=list[AdRead])
def list_ads(limit: int = 50, workspace_id: int | None = Query(default=None, ge=1), context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 200")

    statement = select(Ad).join(Workspace, Workspace.id == Ad.workspace_id).where(Workspace.organization_id == context.organization_id).order_by(Ad.created_at.desc()).limit(limit)
    if workspace_id is not None:
        statement = statement.where(Ad.workspace_id == workspace_id)
    return list(db.scalars(statement).all())


@router.patch("/{ad_id}", response_model=AdRead)
def update_ad(ad_id: int, payload: AdUpdate, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    """Save user-captured ad copy and preserve the edit as an observation."""
    require_writer(context)
    ad = get_accessible_ad(db, ad_id, context.organization_id)

    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")

    for field, value in values.items():
        setattr(ad, field, value)

    observation = AdObservation(
        ad_id=ad.id,
        collection_run_id=f"manual-edit-{uuid4().hex[:20]}",
        collected_at=utc_now(),
        raw_record={"capture_method": "manual_user_edit", "updated_fields": list(values)},
        analysis_basis="copy_only",
    )
    db.add(observation)
    db.commit()
    db.refresh(ad)
    return ad
