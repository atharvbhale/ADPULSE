from datetime import datetime, timezone


def test_workspace_create_rename_filter_and_archive_moves_ads(client):
    listed = client.get("/api/v1/workspaces")
    assert listed.status_code == 200
    default = next(item for item in listed.json() if item["is_default"])

    created = client.post("/api/v1/workspaces", json={"name": "MySivi Research"})
    assert created.status_code == 201
    workspace = created.json()
    assert workspace["name"] == "MySivi Research"

    renamed = client.patch(
        f"/api/v1/workspaces/{workspace['id']}",
        json={"name": "MySivi Creative Audit"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "MySivi Creative Audit"

    ingested = client.post("/api/v1/ads", json={
        "workspace_id": workspace["id"],
        "source_ad_id": "workspace-ad-001",
        "page_name": "MySivi",
        "ad_text": "Practice English every day.",
        "collection_run_id": "workspace-run-001",
    })
    assert ingested.status_code == 201
    ad_id = ingested.json()["ad"]["id"]

    assert [ad["id"] for ad in client.get(f"/api/v1/ads?workspace_id={workspace['id']}").json()] == [ad_id]
    assert client.get(f"/api/v1/ads?workspace_id={default['id']}").json() == []

    archived = client.delete(f"/api/v1/workspaces/{workspace['id']}")
    assert archived.status_code == 204
    default_ads = client.get(f"/api/v1/ads?workspace_id={default['id']}").json()
    assert [ad["id"] for ad in default_ads] == [ad_id]


def test_default_workspace_cannot_be_archived(client):
    default = next(item for item in client.get("/api/v1/workspaces").json() if item["is_default"])
    response = client.delete(f"/api/v1/workspaces/{default['id']}")
    assert response.status_code == 409


def test_analysis_job_returns_stage_updates_and_saved_analysis(client, monkeypatch):
    from app.api.routes import creative as creative_routes
    from app.core.config import settings
    from app.models.analysis import CreativeAnalysis

    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "job-ad-001",
        "ad_text": "Speak English with confidence.",
        "collection_run_id": "job-run-001",
    })
    assert created.status_code == 201
    ad_id = created.json()["ad"]["id"]

    def fake_analysis(ad_id, payload, db, progress_callback=None, job_id=None):
        if progress_callback:
            progress_callback("provider_processing", "Fake provider stage for test.")
            progress_callback("evidence_validation", "Fake evidence validation stage.")
            progress_callback("saving_result", "Saving fake analysis result.")
        record = CreativeAnalysis(
            ad_id=ad_id,
            analysis_job_id=job_id,
            provider="test",
            model_name="fake-model",
            analysis_version="8.0",
            input_sha256="f" * 64,
            status="completed",
            analysis_basis="copy_only",
            result={
                "summary": "Test analysis",
                "hook": None,
                "hook_type": None,
                "primary_message": None,
                "value_proposition": None,
                "target_audience": None,
                "emotional_angle": None,
                "offer": None,
                "cta_assessment": None,
                "visual_analysis": None,
                "limitations": [],
                "confidence": "low",
                "evidence": [],
                "dimensions": {},
                "timeline": [],
                "transcript": [],
                "video_analysis": None,
                "conversion_intelligence": None,
            },
            score=None,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    monkeypatch.setattr(creative_routes, "_perform_analysis", fake_analysis)
    started = client.post(f"/api/v1/ads/{ad_id}/analysis-jobs", json={})
    assert started.status_code == 202
    job_id = started.json()["id"]
    assert started.json()["status"] == "queued"
    assert started.json()["attempt_count"] == 0

    # The API persists work and returns. A separately executing worker claims
    # the row and executes it; this test simulates that process with the same DB.
    from app.core.database import get_db
    from app.worker import claim_next_job
    db_generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        claimed = claim_next_job(db, worker_id="test-worker")
        assert claimed == job_id
    finally:
        db_generator.close()
    creative_routes._run_analysis_job(job_id, bind=db.get_bind())

    status = client.get(f"/api/v1/ads/analysis-jobs/{job_id}")
    assert status.status_code == 200
    assert status.json()["status"] == "completed"
    assert status.json()["stage"] == "completed"
    assert status.json()["analysis_id"] is not None
    assert status.json()["finished_at"] is not None
    assert isinstance(status.json()["stage_timings"], dict)
    assert status.json()["duration_seconds"] is not None

    analyses = client.get(f"/api/v1/ads/{ad_id}/analyses")
    assert analyses.status_code == 200
    assert analyses.json()[0]["model_name"] == "fake-model"


def test_analysis_job_requires_gemini_configuration(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "gemini_api_key", None)
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "job-no-key-ad",
        "ad_text": "Test ad copy.",
        "collection_run_id": "job-no-key-run",
    })
    ad_id = created.json()["ad"]["id"]
    response = client.post(f"/api/v1/ads/{ad_id}/analysis-jobs", json={})
    assert response.status_code == 503


def test_latest_analysis_job_is_restored_for_ad(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "job-latest-ad-001",
        "ad_text": "A source ad for restoring job status.",
        "collection_run_id": "job-latest-run-001",
    })
    assert created.status_code == 201
    ad_id = created.json()["ad"]["id"]

    empty = client.get(f"/api/v1/ads/{ad_id}/analysis-jobs/latest")
    assert empty.status_code == 200
    assert empty.json() is None

    started = client.post(f"/api/v1/ads/{ad_id}/analysis-jobs", json={})
    assert started.status_code == 202
    job_id = started.json()["id"]

    restored = client.get(f"/api/v1/ads/{ad_id}/analysis-jobs/latest")
    assert restored.status_code == 200
    assert restored.json()["id"] == job_id
    assert restored.json()["status"] == "queued"
    assert restored.json()["stage"] == "queued"
