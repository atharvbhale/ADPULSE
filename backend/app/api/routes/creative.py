
import hashlib
import logging
import uuid
import tempfile
from time import perf_counter
from datetime import datetime, timedelta, timezone
from typing import Callable
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.auth import AuthContext, get_current_context, require_writer
from app.core.database import get_db, SessionLocal
from app.models.ad import Ad, AdObservation
from app.models.analysis import AdMediaAsset, CreativeAnalysis
from app.models.analysis_job import AnalysisJob
from app.models.workspace import Workspace
from app.schemas.creative_analysis import AnalyzeRequest, AnalysisRead
from app.schemas.analysis_job import AnalysisJobRead
from app.services.analyzers import GeminiCreativeAnalyzer, PROMPT_VERSION
from app.services.scoring import calculate_conversion_score, calculate_score
from app.services.verification import verify_copy_evidence
from app.services.video import probe_video
from app.services.source_material import build_captured_copy_text, resolve_analysis_basis
from app.services.tenant import get_accessible_ad
from app.services.media_storage import (
    MediaStorageError, delete_media, iter_media, materialize_media,
    media_exists, media_response_headers, parse_byte_range, save_media,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ads", tags=["creative intelligence"])

IMAGE_TYPES = {
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "image/webp": (b"RIFF", ".webp"),
}

VIDEO_TYPES = {
    "video/mp4": (b"\x00\x00\x00", ".mp4")
}


def latest_asset(db: Session, ad_id: int):
    return db.scalar(
        select(AdMediaAsset)
        .where(AdMediaAsset.ad_id == ad_id)
        .order_by(AdMediaAsset.created_at.desc())
    )


def _media_file_response(request: Request, asset: AdMediaAsset):
    try:
        if not media_exists(asset.storage_name):
            raise HTTPException(404, "Stored media file is missing")
    except MediaStorageError as exc:
        raise HTTPException(503, "Media storage is temporarily unavailable") from exc

    try:
        byte_range = parse_byte_range(request.headers.get("range"), asset.byte_size)
    except ValueError as exc:
        raise HTTPException(
            416,
            "Requested media byte range is not satisfiable",
            headers={"Content-Range": f"bytes */{asset.byte_size}", "Accept-Ranges": "bytes"},
        ) from exc

    if byte_range is None:
        start, end = 0, None
        content_length = asset.byte_size
        status_code = 200
        headers = media_response_headers(asset.filename, content_length)
    else:
        start, end = byte_range
        content_length = end - start + 1
        status_code = 206
        headers = media_response_headers(asset.filename, content_length)
        headers["Content-Range"] = f"bytes {start}-{end}/{asset.byte_size}"

    return StreamingResponse(
        iter_media(asset.storage_name, start=start, end=end),
        status_code=status_code,
        media_type=asset.mime_type,
        headers=headers,
    )


@router.post("/{ad_id}/media", status_code=201)
async def upload_media(
    ad_id: int,
    file: UploadFile = File(...),
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db)
):
    require_writer(context)
    ad = get_accessible_ad(db, ad_id, context.organization_id)

    mime = (file.content_type or "").lower()
    allowed = IMAGE_TYPES | VIDEO_TYPES

    if mime not in allowed:
        raise HTTPException(
            415,
            "Supported media: JPEG, PNG, WebP images and MP4 videos"
        )

    is_video = mime in VIDEO_TYPES
    max_bytes = (
        settings.max_video_bytes
        if is_video
        else settings.max_media_bytes
    )

    data = await file.read(max_bytes + 1)

    if not data or len(data) > max_bytes:
        raise HTTPException(
            413,
            f"File must be between 1 byte and {max_bytes} bytes"
        )

    magic, extension = allowed[mime]

    if not data.startswith(magic):
        raise HTTPException(
            415,
            "File contents do not match the declared media type"
        )

    if is_video and data[4:8] != b"ftyp":
        raise HTTPException(
            415,
            "File does not have a valid MP4 container signature"
        )

    storage_name = f"{uuid.uuid4().hex}{extension}"
    metadata = {}
    with tempfile.NamedTemporaryFile(
        prefix="adpulse-upload-", suffix=extension, delete=False
    ) as temporary_file:
        temporary_file.write(data)
        validation_path = Path(temporary_file.name)

    try:
        if is_video:
            metadata = probe_video(validation_path)
        else:
            from io import BytesIO
            from PIL import Image

            with Image.open(BytesIO(data)) as image:
                image.verify()

            with Image.open(BytesIO(data)) as image:
                if (
                    image.width > 8000
                    or image.height > 8000
                    or image.width * image.height > 40_000_000
                ):
                    raise HTTPException(
                        413,
                        "Image dimensions exceed the supported limit"
                    )

                metadata = {
                    "width": image.width,
                    "height": image.height
                }

    except HTTPException:
        raise

    except (ValueError, RuntimeError) as exc:
        raise HTTPException(415, str(exc)) from exc

    except Exception as exc:
        raise HTTPException(
            415,
            "Media is corrupt or cannot be decoded"
        ) from exc

    finally:
        validation_path.unlink(missing_ok=True)

    try:
        save_media(storage_name, data, mime)
    except MediaStorageError as exc:
        logger.exception("Media storage failed for ad_id=%s", ad_id)
        raise HTTPException(503, "Media storage is temporarily unavailable") from exc

    digest = hashlib.sha256(data).hexdigest()

    observation = db.scalar(
        select(AdObservation)
        .where(AdObservation.ad_id == ad_id)
        .order_by(AdObservation.collected_at.desc())
    )

    asset = AdMediaAsset(
        ad_id=ad_id,
        observation_id=observation.id if observation else None,
        filename=Path(file.filename or "creative").name[:255],
        storage_name=storage_name,
        mime_type=mime,
        byte_size=len(data),
        sha256=digest,
        media_kind="video" if is_video else "image",
        duration_seconds=metadata.get("duration_seconds"),
        width=metadata.get("width"),
        height=metadata.get("height"),
        frame_rate=metadata.get("frame_rate"),
        video_codec=metadata.get("video_codec"),
        audio_codec=metadata.get("audio_codec"),
        has_audio=metadata.get("has_audio", False),
    )

    db.add(asset)
    try:
        db.commit()
        db.refresh(asset)
    except Exception:
        db.rollback()
        delete_media(storage_name)
        raise

    return {
        "id": asset.id,
        "ad_id": ad_id,
        "filename": asset.filename,
        "mime_type": mime,
        "media_kind": asset.media_kind,
        "byte_size": len(data),
        "sha256": digest,
        **metadata,
    }


def _perform_analysis(
    ad_id: int,
    payload: AnalyzeRequest,
    db: Session,
    progress_callback: Callable[[str, str], None] | None = None,
    job_id: str | None = None,
):
    def report(stage: str, message: str):
        if progress_callback:
            progress_callback(stage, message)

    report("preparing", "Checking the ad, captured copy and attached media.")
    ad = db.get(Ad, ad_id)

    if not ad:
        raise HTTPException(404, "Ad not found")

    if not settings.gemini_api_key:
        raise HTTPException(
            503,
            "Gemini is not configured. Set GEMINI_API_KEY in .env and restart the API."
        )

    observation = (
        db.get(AdObservation, payload.observation_id)
        if payload.observation_id
        else None
    )

    if payload.observation_id and (
        not observation or observation.ad_id != ad_id
    ):
        raise HTTPException(
            422,
            "Observation does not belong to this ad"
        )

    if not observation:
        observation = db.scalar(
            select(AdObservation)
            .where(AdObservation.ad_id == ad_id)
            .order_by(AdObservation.collected_at.desc())
        )

    asset = latest_asset(db, ad_id)

    try:
        media_path = materialize_media(asset.storage_name) if asset else None
    except FileNotFoundError as exc:
        raise HTTPException(
            409,
            "Stored media asset is missing; upload the media again"
        ) from exc
    except MediaStorageError as exc:
        logger.exception("Unable to materialize media for ad_id=%s", ad_id)
        raise HTTPException(503, "Media storage is temporarily unavailable") from exc

    source_text = build_captured_copy_text(
        ad.ad_text,
        ad.headline,
        ad.description,
        ad.call_to_action,
    )
    has_copy = bool(source_text)

    if not (has_copy or media_path):
        raise HTTPException(
            422,
            "This ad has no captured copy or media to analyze"
        )

    input_hash = hashlib.sha256(
        (
            source_text
            + (asset.sha256 if asset else "no-media")
        ).encode("utf-8")
    ).hexdigest()

    report("media_validation", "Validating creative media and video metadata.")
    video_metadata = None

    if asset and asset.media_kind == "video":
        try:
            video_metadata = probe_video(media_path)

        except (RuntimeError, ValueError) as exc:
            raise HTTPException(
                409,
                f"Video validation failed: {exc}"
            ) from exc

    # Run Gemini analysis without logging provider exception text that could
    # contain sensitive request metadata.
    report("provider_processing", "Gemini is analysing the creative. This stage may take several minutes.")
    analyzer_started = perf_counter()
    try:
        analyzer = GeminiCreativeAnalyzer(
            settings.gemini_api_key,
            settings.gemini_model
        )

        result = analyzer.analyze(
            ad,
            media_path,
            asset.mime_type if asset else None,
            video_metadata
        )
        processing_ms = round((perf_counter() - analyzer_started) * 1000, 2)

    except RuntimeError as exc:
        logger.error(
            "Gemini runtime error for ad_id=%s | error_type=%s | detail=%s",
            ad_id,
            type(exc).__name__,
            str(exc)[:1200],
        )

        raise HTTPException(
            502,
            f"Gemini analysis could not be completed ({type(exc).__name__}). No result was saved."
        ) from exc

    except Exception as exc:
        logger.error(
            "Gemini analysis failed for ad_id=%s | error_type=%s",
            ad_id,
            type(exc).__name__,
        )

        raise HTTPException(
            502,
            (
                f"Gemini analysis failed ({type(exc).__name__}). "
                "Check backend logs for details. No result was saved."
            )
        ) from exc

    report("evidence_validation", f"Validating output from {analyzer.last_used_model or settings.gemini_model}; checking evidence and timestamps.")
    # Evidence enrichment must be brand-agnostic. The verifier can classify
    # model observations, but it must never synthesize claims from brand names.
    result = verify_copy_evidence(
        result,
        source_text,
        has_media=bool(asset or media_path),
        has_copy=has_copy,
        media_duration_seconds=(video_metadata or {}).get("duration_seconds"),
    )

    if result.conversion_intelligence:
        conversion_score, conversion_coverage = calculate_conversion_score(
            {key: value.model_dump() for key, value in result.conversion_intelligence.dimensions.items()}
        )
        result.conversion_intelligence.score = conversion_score
        result.conversion_intelligence.score_coverage = conversion_coverage

    if video_metadata:
        duration = video_metadata["duration_seconds"]

        invalid_timeline = [
            event
            for event in result.timeline
            if (
                event.end_seconds < event.start_seconds
                or event.end_seconds > duration
            )
        ]

        invalid_transcript = [
            segment
            for segment in result.transcript
            if (
                segment.end_seconds < segment.start_seconds
                or segment.end_seconds > duration
            )
        ]

        if invalid_timeline or invalid_transcript:
            raise HTTPException(
                502,
                "Gemini returned timestamps outside the source video. No analysis was saved."
            )

        if not result.video_analysis:
            result.limitations.append(
                "Video-specific structured analysis was not returned by the model."
            )

    score = calculate_score({
        key: value.model_dump()
        for key, value in result.dimensions.items()
    })

    basis = resolve_analysis_basis(
        has_video=bool(asset and asset.media_kind == "video"),
        has_image=bool(asset and asset.media_kind == "image"),
        has_copy=has_copy,
    )

    report("saving_result", "Saving the analysis and its source-linked evidence.")
    record = CreativeAnalysis(
        ad_id=ad_id,
        analysis_job_id=job_id,
        observation_id=observation.id if observation else None,
        media_asset_id=asset.id if asset else None,
        provider="google_gemini",
        model_name=analyzer.last_used_model or settings.gemini_model,
        analysis_version="10.0",
        prompt_version=PROMPT_VERSION,
        model_version=analyzer.model_version,
        input_sha256=input_hash,
        input_tokens=analyzer.usage.get("input_tokens"),
        output_tokens=analyzer.usage.get("output_tokens"),
        total_tokens=analyzer.usage.get("total_tokens"),
        estimated_cost_usd=None,
        retry_count=analyzer.retry_count,
        fallback_model=analyzer.fallback_model_used,
        processing_ms=processing_ms,
        analysis_basis=basis,
        result=result.model_dump(mode="json"),
        score=score,
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return record


@router.post("/{ad_id}/analyze", response_model=AnalysisRead, status_code=201)
def analyze_ad(
    ad_id: int,
    payload: AnalyzeRequest,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Synchronous compatibility endpoint retained for scripts and older clients."""
    require_writer(context)
    get_accessible_ad(db, ad_id, context.organization_id)
    return _perform_analysis(ad_id, payload, db)


def _run_analysis_job(job_id: str, bind=None):
    """Execute a persisted job claimed by a separate worker process."""
    session_factory = SessionLocal if bind is None else sessionmaker(
        bind=bind, autoflush=False, autocommit=False
    )
    with session_factory() as db:
        job = db.get(AnalysisJob, job_id)
        if not job or job.status != "running":
            return
        payload_data = job.request_payload
        if not isinstance(payload_data, dict):
            job.status = "failed"
            job.stage = "failed"
            job.error = "This queued job has no persisted request payload. Submit a new analysis."
            job.message = "Analysis could not be recovered."
            job.finished_at = datetime.now(timezone.utc)
            job.worker_id = None
            job.lease_expires_at = None
            db.commit()
            return
        try:
            payload = AnalyzeRequest.model_validate(payload_data)
        except ValidationError:
            job.status = "failed"
            job.stage = "failed"
            job.error = "The persisted analysis request is invalid. Submit a new analysis."
            job.message = "Analysis could not be recovered."
            job.finished_at = datetime.now(timezone.utc)
            job.worker_id = None
            job.lease_expires_at = None
            db.commit()
            return
        ad_id = job.ad_id
        worker_id = job.worker_id
        now = datetime.now(timezone.utc)
        job.stage = "preparing"
        job.message = "Preparing analysis inputs."
        job.started_at = job.started_at or now
        job.stage_started_at = now
        job.updated_at = now
        db.commit()

        def mark_completed(record_id: int):
            current = db.get(AnalysisJob, job_id)
            if current is None or current.worker_id != worker_id:
                return
            finished = datetime.now(timezone.utc)
            current.status = "completed"
            current.stage = "completed"
            current.message = "Analysis saved successfully."
            current.analysis_id = record_id
            current.worker_id = None
            current.lease_expires_at = None
            current.finished_at = finished
            timings = dict(current.stage_timings or {})
            if current.stage_started_at:
                stage_start = current.stage_started_at
                if stage_start.tzinfo is None:
                    stage_start = stage_start.replace(tzinfo=timezone.utc)
                timings["completed"] = round(timings.get("completed", 0.0) + max(0.0, (finished - stage_start).total_seconds()), 3)
            current.stage_timings = timings
            started_at = current.started_at
            if started_at and started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=timezone.utc)
            current.duration_seconds = round((finished - started_at).total_seconds(), 3) if started_at else None
            current.updated_at = finished
            db.commit()

        # A worker may have persisted the result and crashed before it could
        # mark the job complete. The unique analysis_job_id makes recovery safe.
        existing = db.scalar(select(CreativeAnalysis).where(CreativeAnalysis.analysis_job_id == job_id))
        if existing is not None:
            mark_completed(existing.id)
            return

        def report(stage: str, message: str):
            current = db.get(AnalysisJob, job_id)
            if current is None or current.worker_id != worker_id:
                raise RuntimeError("Analysis worker lease is no longer owned by this process")
            now = datetime.now(timezone.utc)
            timings = dict(current.stage_timings or {})
            if current.stage_started_at and current.stage:
                previous_start = current.stage_started_at
                if previous_start.tzinfo is None:
                    previous_start = previous_start.replace(tzinfo=timezone.utc)
                timings[current.stage] = round(timings.get(current.stage, 0.0) + max(0.0, (now - previous_start).total_seconds()), 3)
            current.stage_timings = timings
            current.stage_started_at = now
            current.status = "running"
            current.stage = stage
            current.message = message
            current.updated_at = now
            current.lease_expires_at = now + timedelta(minutes=30)
            db.commit()

        try:
            record = _perform_analysis(ad_id, payload, db, progress_callback=report, job_id=job_id)
            mark_completed(record.id)
        except HTTPException as exc:
            db.rollback()
            current = db.get(AnalysisJob, job_id)
            if current and current.worker_id == worker_id:
                current.status = "failed"
                current.stage = "failed"
                current.error = str(exc.detail)
                current.message = "Analysis could not be completed."
                current.finished_at = datetime.now(timezone.utc)
                current.worker_id = None
                current.lease_expires_at = None
                db.commit()
        except Exception as exc:
            logger.exception("Analysis job failed | job_id=%s | error_type=%s", job_id, type(exc).__name__)
            db.rollback()
            current = db.get(AnalysisJob, job_id)
            if current and current.worker_id == worker_id:
                current.status = "failed"
                current.stage = "failed"
                current.error = f"Unexpected analysis error ({type(exc).__name__}). Check backend logs."
                current.message = "Analysis could not be completed."
                current.finished_at = datetime.now(timezone.utc)
                current.worker_id = None
                current.lease_expires_at = None
                db.commit()


@router.post("/{ad_id}/analysis-jobs", response_model=AnalysisJobRead, status_code=202)
def start_analysis_job(
    ad_id: int,
    payload: AnalyzeRequest,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Persist an analysis request; a separately deployed worker executes it."""
    require_writer(context)
    get_accessible_ad(db, ad_id, context.organization_id)
    if not settings.gemini_api_key:
        raise HTTPException(503, "Gemini is not configured. Set GEMINI_API_KEY in .env and restart the API.")
    active = db.scalar(
        select(AnalysisJob).where(
            AnalysisJob.ad_id == ad_id,
            AnalysisJob.status.in_(["queued", "running"]),
        ).order_by(AnalysisJob.created_at.desc())
    )
    if active:
        return active
    job = AnalysisJob(
        id=str(uuid.uuid4()),
        ad_id=ad_id,
        request_payload=payload.model_dump(mode="json"),
    )
    db.add(job)
    try:
        db.commit()
        db.refresh(job)
    except IntegrityError:
        db.rollback()
        active = db.scalar(
            select(AnalysisJob).where(
                AnalysisJob.ad_id == ad_id,
                AnalysisJob.status.in_(["queued", "running"]),
            ).order_by(AnalysisJob.created_at.desc())
        )
        if active:
            return active
        raise HTTPException(409, "An analysis job could not be created; retry the request.")
    return job


@router.get("/{ad_id}/analysis-jobs/latest", response_model=AnalysisJobRead | None)
def get_latest_analysis_job(
    ad_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Return the latest persisted analysis job for an ad, including active/failed jobs."""
    get_accessible_ad(db, ad_id, context.organization_id)
    return db.scalar(
        select(AnalysisJob)
        .where(AnalysisJob.ad_id == ad_id)
        .order_by(AnalysisJob.created_at.desc())
        .limit(1)
    )


@router.get("/analysis-jobs/{job_id}", response_model=AnalysisJobRead)
def get_analysis_job(
    job_id: str,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    job = db.scalar(
        select(AnalysisJob)
        .join(Ad, Ad.id == AnalysisJob.ad_id)
        .join(Workspace, Workspace.id == Ad.workspace_id)
        .where(AnalysisJob.id == job_id, Workspace.organization_id == context.organization_id)
    )
    if not job:
        raise HTTPException(404, "Analysis job not found")
    return job


@router.get(
    "/{ad_id}/analyses",
    response_model=list[AnalysisRead]
)
def list_analyses(
    ad_id: int,
    limit: int = 20,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db)
):
    get_accessible_ad(db, ad_id, context.organization_id)

    if not 1 <= limit <= 100:
        raise HTTPException(
            422,
            "limit must be between 1 and 100"
        )

    return list(
        db.scalars(
            select(CreativeAnalysis)
            .where(CreativeAnalysis.ad_id == ad_id)
            .order_by(CreativeAnalysis.created_at.desc())
            .limit(limit)
        ).all()
    )


@router.get("/{ad_id}/media")
def get_media_metadata(
    ad_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db)
):
    get_accessible_ad(db, ad_id, context.organization_id)

    asset = latest_asset(db, ad_id)

    if not asset:
        raise HTTPException(
            404,
            "No media uploaded for this ad"
        )

    return {
        "id": asset.id,
        "filename": asset.filename,
        "mime_type": asset.mime_type,
        "media_kind": asset.media_kind,
        "byte_size": asset.byte_size,
        "sha256": asset.sha256,
        "duration_seconds": asset.duration_seconds,
        "width": asset.width,
        "height": asset.height,
        "frame_rate": asset.frame_rate,
        "video_codec": asset.video_codec,
        "audio_codec": asset.audio_codec,
        "has_audio": asset.has_audio,
    }


@router.get("/{ad_id}/media/file")
def get_media_file(
    ad_id: int,
    request: Request,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db)
):
    get_accessible_ad(db, ad_id, context.organization_id)

    asset = latest_asset(db, ad_id)

    if not asset:
        raise HTTPException(
            404,
            "No media uploaded for this ad"
        )

    return _media_file_response(request, asset)


@router.get("/{ad_id}/analyses/{analysis_id}/media")
def get_analysis_media_metadata(
    ad_id: int,
    analysis_id: int,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Return metadata for the exact asset version referenced by an analysis."""
    get_accessible_ad(db, ad_id, context.organization_id)
    analysis = db.scalar(select(CreativeAnalysis).where(
        CreativeAnalysis.id == analysis_id,
        CreativeAnalysis.ad_id == ad_id,
    ))
    if analysis is None:
        raise HTTPException(404, "Analysis not found")
    if analysis.media_asset_id is None:
        raise HTTPException(404, "This analysis has no attached media asset")
    asset = db.scalar(select(AdMediaAsset).where(
        AdMediaAsset.id == analysis.media_asset_id,
        AdMediaAsset.ad_id == ad_id,
    ))
    if asset is None:
        raise HTTPException(404, "The media asset for this analysis was not found")
    return {
        "id": asset.id,
        "filename": asset.filename,
        "mime_type": asset.mime_type,
        "media_kind": asset.media_kind,
        "byte_size": asset.byte_size,
        "sha256": asset.sha256,
        "duration_seconds": asset.duration_seconds,
        "width": asset.width,
        "height": asset.height,
        "frame_rate": asset.frame_rate,
        "video_codec": asset.video_codec,
        "audio_codec": asset.audio_codec,
        "has_audio": asset.has_audio,
    }


@router.get("/{ad_id}/analyses/{analysis_id}/media/file")
def get_analysis_media_file(
    ad_id: int,
    analysis_id: int,
    request: Request,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Serve the immutable media version analysed by this historical run."""
    get_accessible_ad(db, ad_id, context.organization_id)
    analysis = db.scalar(select(CreativeAnalysis).where(
        CreativeAnalysis.id == analysis_id,
        CreativeAnalysis.ad_id == ad_id,
    ))
    if analysis is None:
        raise HTTPException(404, "Analysis not found")
    if analysis.media_asset_id is None:
        raise HTTPException(404, "This analysis has no attached media asset")
    asset = db.scalar(select(AdMediaAsset).where(
        AdMediaAsset.id == analysis.media_asset_id,
        AdMediaAsset.ad_id == ad_id,
    ))
    if asset is None:
        raise HTTPException(404, "The media asset for this analysis was not found")
    return _media_file_response(request, asset)
