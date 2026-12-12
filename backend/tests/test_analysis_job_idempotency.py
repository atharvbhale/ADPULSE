import pytest
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.models.analysis_job import AnalysisJob


def test_database_prevents_two_active_jobs_for_one_ad(client):
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "job-idempotency-ad",
        "page_name": "Idempotency Test",
        "ad_text": "One creative, one active analysis job.",
        "collection_run_id": "job-idempotency-run",
    })
    assert created.status_code == 201, created.text
    ad_id = created.json()["ad"]["id"]

    db_generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        db.add(AnalysisJob(id="job-active-1", ad_id=ad_id, status="queued", stage="queued"))
        db.commit()
        db.add(AnalysisJob(id="job-active-2", ad_id=ad_id, status="running", stage="running"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Completed jobs are retained and do not block a future run.
        first = db.get(AnalysisJob, "job-active-1")
        first.status = "completed"
        db.commit()
        db.add(AnalysisJob(id="job-active-3", ad_id=ad_id, status="queued", stage="queued"))
        db.commit()
    finally:
        db_generator.close()


def test_worker_reclaims_expired_lease_and_enforces_attempt_limit(client):
    from datetime import datetime, timedelta, timezone
    from app.core.database import get_db
    from app.models.analysis_job import AnalysisJob
    from app.worker import claim_next_job

    created = client.post("/api/v1/ads", json={
        "source_ad_id": "worker-recovery-ad",
        "page_name": "Worker Recovery",
        "ad_text": "A persisted job request.",
        "collection_run_id": "worker-recovery-run",
    })
    assert created.status_code == 201
    ad_id = created.json()["ad"]["id"]
    db_generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        expired = AnalysisJob(
            id="job-expired-lease",
            ad_id=ad_id,
            status="running",
            stage="provider_processing",
            request_payload={"observation_id": None},
            attempt_count=1,
            worker_id="dead-worker",
            lease_expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        db.add(expired)
        db.commit()

        assert claim_next_job(db, worker_id="recovery-worker") == "job-expired-lease"
        db.refresh(expired)
        assert expired.status == "running"
        assert expired.worker_id == "recovery-worker"
        assert expired.attempt_count == 2
        assert expired.lease_expires_at is not None

        expired.status = "running"
        expired.attempt_count = 3
        expired.lease_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
        assert claim_next_job(db, worker_id="recovery-worker") is None
        db.refresh(expired)
        assert expired.status == "failed"
        assert expired.worker_id is None
    finally:
        db_generator.close()


def test_worker_recovery_marks_persisted_result_complete_without_duplicate_analysis(client, monkeypatch):
    from app.core.database import get_db
    from app.models.analysis import CreativeAnalysis
    from app.models.analysis_job import AnalysisJob
    from app.api.routes import creative as creative_routes

    created = client.post("/api/v1/ads", json={
        "source_ad_id": "worker-result-recovery-ad",
        "page_name": "Result Recovery",
        "ad_text": "The model result has already been committed.",
        "collection_run_id": "worker-result-recovery-run",
    })
    assert created.status_code == 201
    ad_id = created.json()["ad"]["id"]

    db_generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    db = next(db_generator)
    job_id = "job-result-already-saved"
    try:
        job = AnalysisJob(
            id=job_id,
            ad_id=ad_id,
            status="running",
            stage="saving_result",
            request_payload={"observation_id": None},
            attempt_count=1,
            worker_id="restart-worker",
        )
        record = CreativeAnalysis(
            ad_id=ad_id,
            analysis_job_id=job_id,
            provider="test",
            model_name="test-model",
            analysis_version="test",
            input_sha256="a" * 64,
            status="completed",
            analysis_basis="copy_only",
            result={"summary": "Persisted before simulated crash"},
            score=None,
        )
        db.add_all([job, record])
        db.commit()
        record_id = record.id
        bind = db.get_bind()
    finally:
        db_generator.close()

    def should_not_run(*args, **kwargs):
        raise AssertionError("The saved analysis must be reused during job recovery")

    monkeypatch.setattr(creative_routes, "_perform_analysis", should_not_run)
    creative_routes._run_analysis_job(job_id, bind=bind)

    verification_generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    verification_db = next(verification_generator)
    try:
        recovered = verification_db.get(AnalysisJob, job_id)
        assert recovered.status == "completed"
        assert recovered.analysis_id == record_id
        assert recovered.worker_id is None
        assert verification_db.query(CreativeAnalysis).filter_by(analysis_job_id=job_id).count() == 1
    finally:
        verification_generator.close()
