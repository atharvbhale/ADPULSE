"""Durable database-backed analysis worker.

PostgreSQL workers claim jobs with SELECT ... FOR UPDATE SKIP LOCKED. A lease
heartbeat lets another worker recover work after a process/container crash.
"""
from __future__ import annotations

import logging
import os
import signal
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select, update

from app.api.routes.creative import _run_analysis_job
from app.core.database import SessionLocal
from app.models.analysis_job import AnalysisJob

logger = logging.getLogger("adpulse.worker")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))

WORKER_ID = os.getenv("ADPULSE_WORKER_ID", f"worker-{uuid.uuid4().hex[:12]}")
LEASE_SECONDS = max(60, int(os.getenv("ADPULSE_JOB_LEASE_SECONDS", "1800")))
HEARTBEAT_SECONDS = max(15, min(60, LEASE_SECONDS // 3))
POLL_SECONDS = max(1, float(os.getenv("ADPULSE_JOB_POLL_SECONDS", "2")))
MAX_ATTEMPTS = max(1, int(os.getenv("ADPULSE_JOB_MAX_ATTEMPTS", "3")))
_shutdown = threading.Event()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def claim_next_job(session=None, worker_id: str = WORKER_ID) -> str | None:
    """Atomically claim one queued or expired job, or return None.

    An optional SQLAlchemy session is accepted for deterministic tests. In
    production the worker owns a short-lived independent DB session.
    """
    if session is not None:
        return _claim_with_session(session, worker_id)
    with SessionLocal() as db:
        return _claim_with_session(db, worker_id)


def _claim_with_session(db, worker_id: str) -> str | None:
    now = _now()
    reclaimable_running = and_(
        AnalysisJob.status == "running",
        or_(AnalysisJob.lease_expires_at.is_(None), AnalysisJob.lease_expires_at < now),
    )
    eligible = or_(AnalysisJob.status == "queued", reclaimable_running)
    candidate = db.scalar(
        select(AnalysisJob)
        .where(eligible)
        .order_by(AnalysisJob.created_at.asc(), AnalysisJob.id.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if candidate is None:
        return None

    if candidate.attempt_count >= MAX_ATTEMPTS:
        candidate.status = "failed"
        candidate.stage = "failed"
        candidate.message = "Analysis exceeded the worker recovery attempt limit."
        candidate.error = "The worker repeatedly stopped before completing this job. Submit a new analysis."
        candidate.finished_at = now
        candidate.worker_id = None
        candidate.lease_expires_at = None
        candidate.updated_at = now
        db.commit()
        return None

    # The conditional UPDATE also prevents duplicate claims on SQLite, where
    # SELECT FOR UPDATE is not implemented.
    result = db.execute(
        update(AnalysisJob)
        .where(AnalysisJob.id == candidate.id, eligible)
        .values(
            status="running",
            stage="preparing",
            message="Claimed by an analysis worker.",
            attempt_count=AnalysisJob.attempt_count + 1,
            worker_id=worker_id,
            lease_expires_at=now + timedelta(seconds=LEASE_SECONDS),
            started_at=candidate.started_at or now,
            updated_at=now,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        return None
    job_id = candidate.id
    db.commit()
    logger.info("Claimed analysis job %s", job_id)
    return job_id


def _heartbeat(job_id: str, stop: threading.Event) -> None:
    while not stop.wait(HEARTBEAT_SECONDS):
        now = _now()
        with SessionLocal() as db:
            result = db.execute(
                update(AnalysisJob)
                .where(
                    AnalysisJob.id == job_id,
                    AnalysisJob.worker_id == WORKER_ID,
                    AnalysisJob.status == "running",
                )
                .values(lease_expires_at=now + timedelta(seconds=LEASE_SECONDS), updated_at=now)
            )
            db.commit()
            if result.rowcount != 1:
                logger.warning("Worker lease lost for analysis job %s", job_id)
                return


def run_one_job() -> bool:
    job_id = claim_next_job()
    if job_id is None:
        return False
    stop_heartbeat = threading.Event()
    heartbeat = threading.Thread(
        target=_heartbeat,
        args=(job_id, stop_heartbeat),
        name=f"heartbeat-{job_id[:8]}",
        daemon=True,
    )
    heartbeat.start()
    try:
        _run_analysis_job(job_id)
    finally:
        stop_heartbeat.set()
        heartbeat.join(timeout=2)
    return True


def _request_shutdown(signum, frame) -> None:
    logger.info("Received signal %s; worker will stop after the current job", signum)
    _shutdown.set()


def main() -> None:
    signal.signal(signal.SIGTERM, _request_shutdown)
    signal.signal(signal.SIGINT, _request_shutdown)
    logger.info(
        "ADPULSE worker %s started (lease=%ss, heartbeat=%ss, max_attempts=%s)",
        WORKER_ID, LEASE_SECONDS, HEARTBEAT_SECONDS, MAX_ATTEMPTS,
    )
    while not _shutdown.is_set():
        try:
            did_work = run_one_job()
            if not did_work:
                _shutdown.wait(POLL_SECONDS)
        except Exception:
            logger.exception("Worker loop error")
            _shutdown.wait(POLL_SECONDS)
    logger.info("ADPULSE worker %s stopped", WORKER_ID)


if __name__ == "__main__":
    main()
