from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.core.auth import AuthContext, get_current_context, require_writer
from app.models.ad import Ad, AdObservation, utc_now
from app.models.workspace import Workspace
from app.services.workspaces import ensure_default_workspace
from app.schemas.ad import MetaAdImportRequest, MetaAdImportResult
from app.services.meta_import import MetaAdLookup, lookup_meta_ad_by_id, parse_meta_ad_library_url

router = APIRouter(prefix="/imports", tags=["ad imports"])


@router.post("/meta/url", response_model=MetaAdImportResult, status_code=201)
def import_meta_ad_url(
    payload: MetaAdImportRequest,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Save a validated ad link and enrich it only through an optional official Meta API token."""
    require_writer(context)
    try:
        parsed = parse_meta_ad_library_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    default_workspace = ensure_default_workspace(db, context.organization_id)
    workspace_id = payload.workspace_id or default_workspace.id
    workspace = db.scalar(select(Workspace).where(
        Workspace.id == workspace_id,
        Workspace.organization_id == context.organization_id,
        Workspace.is_archived.is_(False),
    ))
    if not workspace:
        raise HTTPException(404, "Workspace not found")

    ad = db.scalar(
        select(Ad).where(
            Ad.organization_id == context.organization_id,
            Ad.source == "meta_ad_library",
            Ad.source_ad_id == parsed.ad_id,
        )
    )
    if ad is not None and ad.workspace_id != workspace.id:
        raise HTTPException(409, "This Meta ad reference cannot be added to this workspace.")

    # Avoid repeated Meta calls for ads already enriched. For a reference-only
    # import, retrying is useful after an operator configures/renews API access.
    if ad is not None and ad.normalization_status == "metadata_imported":
        lookup = MetaAdLookup(status="imported")
    else:
        # The API call is optional and bounded. The public Meta page itself is never scraped.
        lookup = lookup_meta_ad_by_id(
            parsed.ad_id,
            settings.meta_ad_library_access_token,
            settings.meta_graph_api_version,
        )
    metadata = lookup.metadata or {}
    delivery_start = metadata.get("ad_delivery_start_time")
    try:
        meta_start_date = datetime.fromisoformat(delivery_start) if delivery_start else None
    except (TypeError, ValueError):
        meta_start_date = None

    created = ad is None

    if created:
        ad = Ad(
            organization_id=context.organization_id,
            workspace_id=workspace.id,
            source="meta_ad_library",
            source_ad_id=parsed.ad_id,
            source_url=parsed.canonical_url,
            page_name=metadata.get("page_name"),
            ad_text=metadata.get("ad_text"),
            headline=metadata.get("headline"),
            description=metadata.get("description"),
            meta_start_date=meta_start_date,
            normalization_status="metadata_imported" if lookup.status == "imported" else "source_saved",
            media_fetch_status="manual_capture_required",
        )
        try:
            db.add(ad)
            db.flush()
            observation = AdObservation(
                ad_id=ad.id,
                collection_run_id=f"meta-url-{parsed.ad_id}",
                collected_at=utc_now(),
                analysis_basis="copy_only",
                raw_record={
                    "source_url": parsed.canonical_url,
                    "source_platform": "meta_ad_library",
                    "capture_method": "official_api" if lookup.status == "imported" else "url_reference_only",
                    "metadata_status": lookup.status,
                    "meta_api_metadata": metadata,
                    "media_retrieval": "not_attempted",
                },
            )
            db.add(observation)
            db.commit()
            db.refresh(ad)
        except IntegrityError:
            # A concurrent request may have inserted this library ID after our
            # first lookup. The database constraint is the final deduplication guard.
            db.rollback()
            ad = db.scalar(
                select(Ad).where(
                    Ad.organization_id == context.organization_id,
                    Ad.source == "meta_ad_library",
                    Ad.source_ad_id == parsed.ad_id,
                )
            )
            if ad is None:
                raise
            if ad.workspace_id != workspace.id:
                raise HTTPException(409, "This Meta ad reference already belongs to another workspace.")
            created = False
    else:
        # Enrichment is additive: never overwrite manually captured or reviewed copy.
        changed_fields: list[str] = []
        for field in ("page_name", "ad_text", "headline", "description"):
            value = metadata.get(field)
            if value and not getattr(ad, field):
                setattr(ad, field, value)
                changed_fields.append(field)
        if not ad.source_url:
            ad.source_url = parsed.canonical_url
            changed_fields.append("source_url")
        if changed_fields:
            ad.normalization_status = "metadata_imported"
            db.add(AdObservation(
                ad_id=ad.id,
                collection_run_id=f"meta-enrich-{parsed.ad_id}",
                collected_at=utc_now(),
                analysis_basis="copy_only",
                raw_record={
                    "capture_method": "official_api_enrichment",
                    "metadata_status": lookup.status,
                    "updated_fields": changed_fields,
                    "meta_api_metadata": metadata,
                },
            ))
            db.commit()
            db.refresh(ad)

    if lookup.status == "imported":
        message = (
            "Ad link saved and metadata retrieved through Meta's authorized API. "
            "Attach the original image or video before running full visual/audio X-Ray."
        )
    elif lookup.status == "not_configured":
        message = (
            "Ad link saved. No Meta Ad Library API token is configured, so ADPULSE "
            "could not retrieve metadata automatically. Open the original ad and "
            "attach its media or enter the captured copy."
        )
    else:
        message = (
            "Ad link saved, but Meta's API did not return this ad. Coverage or "
            "permissions may not include it. Open the original ad and attach its "
            "media or enter the captured copy."
        )

    return MetaAdImportResult(
        ad=ad,
        created=created,
        import_status="link_saved" if created else "already_imported",
        metadata_status=lookup.status if lookup.status in {"imported", "not_configured"} else "not_available",
        capture_status="manual_capture_required",
        message=message,
    )
