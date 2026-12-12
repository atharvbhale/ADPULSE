
def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ingest_and_list_ad(client):
    payload = {
        "source": "manual",
        "source_ad_id": "test-ad-001",
        "page_name": "Example Page",
        "ad_text": "Speak English with confidence.",
        "collection_run_id": "test-run-001",
        "analysis_basis": "copy_only",
        "raw_record": {"origin": "pytest"},
    }

    response = client.post("/api/v1/ads", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["ad"]["source_ad_id"] == "test-ad-001"
    assert body["created"] is True

    listed = client.get("/api/v1/ads")
    assert listed.status_code == 200
    assert any(
        item["source_ad_id"] == "test-ad-001"
        for item in listed.json()
    )


def test_ingest_same_ad_adds_observation(client):
    payload = {
        "source": "manual",
        "source_ad_id": "test-ad-002",
        "collection_run_id": "run-one",
        "raw_record": {"capture": 1},
    }

    first = client.post("/api/v1/ads", json=payload)

    payload["collection_run_id"] = "run-two"
    payload["raw_record"] = {"capture": 2}

    second = client.post("/api/v1/ads", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["ad"]["id"] == second.json()["ad"]["id"]
    assert second.json()["created"] is False
    assert first.json()["observation_id"] != second.json()["observation_id"]


def test_analysis_requires_gemini_configuration(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "gemini_api_key", None)
    ingest = client.post("/api/v1/ads", json={
        "source_ad_id": "no-key-ad", "ad_text": "Learn English today.",
        "collection_run_id": "test-run",
    })
    ad_id = ingest.json()["ad"]["id"]
    response = client.post(f"/api/v1/ads/{ad_id}/analyze", json={})
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


def test_media_upload_checks_signature_and_persists_metadata(client, monkeypatch, tmp_path):
    from app.core.config import settings

    monkeypatch.setattr(settings, "media_dir", tmp_path)
    ingest = client.post("/api/v1/ads", json={
        "source_ad_id": "media-ad", "ad_text": "A real ad copy sample.",
        "collection_run_id": "media-test",
    })
    ad_id = ingest.json()["ad"]["id"]

    invalid = client.post(
        f"/api/v1/ads/{ad_id}/media",
        files={"file": ("fake.png", b"not-an-image", "image/png")},
    )
    assert invalid.status_code == 415

    # Valid 1×1 PNG fixture for the upload validation path.
    from io import BytesIO
    from PIL import Image
    image_buffer = BytesIO()
    Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
    png_signature = image_buffer.getvalue()
    uploaded = client.post(
        f"/api/v1/ads/{ad_id}/media",
        files={"file": ("creative.png", png_signature, "image/png")},
    )
    assert uploaded.status_code == 201
    assert uploaded.json()["sha256"]
    metadata = client.get(f"/api/v1/ads/{ad_id}/media")
    assert metadata.status_code == 200
    assert metadata.json()["filename"] == "creative.png"

    # Authenticated byte-range playback must remain seekable after storage
    # is abstracted away from the local filesystem.
    playback = client.get(
        f"/api/v1/ads/{ad_id}/media/file",
        headers={"Range": "bytes=0-7"},
    )
    assert playback.status_code == 206
    assert playback.content == png_signature[:8]
    assert playback.headers["content-range"] == f"bytes 0-7/{len(png_signature)}"


def test_mp4_upload_and_metadata(client, monkeypatch, tmp_path):
    import shutil
    from pathlib import Path
    import pytest
    from app.core.config import settings

    if not shutil.which(settings.ffprobe_path):
        pytest.skip("FFprobe is required for the MP4 integration test.")
    sample = Path(__file__).resolve().parents[2] / "sample_assets" / "mysivi-spoken-english-app-2274863216692701.mp4"
    if not sample.exists():
        pytest.skip("Bundled sample video is not present.")
    monkeypatch.setattr(settings, "media_dir", tmp_path)
    ingest = client.post("/api/v1/ads", json={
        "source_ad_id": "mysivi-video-test", "page_name": "MySivi",
        "ad_text": "Speak English fluently with the power of AI!",
        "headline": "MySivi Se Shuru Karo – Sirf ₹1 Mein",
        "collection_run_id": "video-test",
        "analysis_basis": "video",
    })
    ad_id = ingest.json()["ad"]["id"]
    uploaded = client.post(
        f"/api/v1/ads/{ad_id}/media",
        files={"file": (sample.name, sample.read_bytes(), "video/mp4")},
    )
    assert uploaded.status_code == 201
    assert uploaded.json()["media_kind"] == "video"
    assert uploaded.json()["duration_seconds"] == pytest.approx(31.733, abs=0.1)
    assert uploaded.json()["width"] == 360
    assert uploaded.json()["height"] == 640
    assert uploaded.json()["has_audio"] is True
    metadata = client.get(f"/api/v1/ads/{ad_id}/media")
    assert metadata.status_code == 200
    assert metadata.json()["audio_codec"] == "aac"
    playback = client.get(f"/api/v1/ads/{ad_id}/media/file")
    assert playback.status_code == 200
    assert playback.headers["content-type"].startswith("video/mp4")


def test_meta_ad_library_url_import_is_idempotent(client):
    url = "https://www.facebook.com/ads/library/?id=123456789012345"
    first = client.post("/api/v1/imports/meta/url", json={"url": url})
    second = client.post("/api/v1/imports/meta/url", json={"url": url})

    assert first.status_code == 201
    assert second.status_code == 201
    first_body = first.json()
    second_body = second.json()
    assert first_body["created"] is True
    assert second_body["created"] is False
    assert first_body["ad"]["id"] == second_body["ad"]["id"]
    assert first_body["ad"]["source"] == "meta_ad_library"
    assert first_body["ad"]["source_ad_id"] == "123456789012345"
    assert first_body["ad"]["source_url"] == url
    assert first_body["capture_status"] == "manual_capture_required"
    assert first_body["metadata_status"] == "not_configured"



def test_meta_ad_library_url_import_enriches_only_blank_fields(client, monkeypatch):
    from app.api.routes import imports as import_routes
    from app.services.meta_import import MetaAdLookup

    monkeypatch.setattr(import_routes, "lookup_meta_ad_by_id", lambda *args: MetaAdLookup(
        status="imported",
        metadata={
            "page_name": "Authorized Page",
            "ad_text": "Officially returned copy.",
            "headline": "A useful headline",
            "description": "Offer details",
            "ad_delivery_start_time": "2026-11-01T00:00:00+00:00",
            "publisher_platforms": ["facebook"],
            "ad_snapshot_url": "https://www.facebook.com/ads/archive/render_ad/?id=987654321",
        },
    ))
    response = client.post("/api/v1/imports/meta/url", json={
        "url": "https://www.facebook.com/ads/library/?id=987654321",
    })
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["metadata_status"] == "imported"
    assert body["ad"]["page_name"] == "Authorized Page"
    assert body["ad"]["ad_text"] == "Officially returned copy."
    assert body["ad"]["headline"] == "A useful headline"
    assert body["ad"]["normalization_status"] == "metadata_imported"
    assert body["capture_status"] == "manual_capture_required"


def test_meta_ad_library_url_import_preserves_manual_copy_on_enrichment(client, monkeypatch):
    from app.api.routes import imports as import_routes
    from app.services.meta_import import MetaAdLookup

    created = client.post("/api/v1/ads", json={
        "source": "meta_ad_library",
        "source_ad_id": "987654322",
        "ad_text": "Manually reviewed copy.",
        "collection_run_id": "manual-first",
        "raw_record": {},
    })
    assert created.status_code == 201, created.text
    ad_id = created.json()["ad"]["id"]
    monkeypatch.setattr(import_routes, "lookup_meta_ad_by_id", lambda *args: MetaAdLookup(
        status="imported",
        metadata={"ad_text": "Different API text", "page_name": "Resolved Page"},
    ))
    response = client.post("/api/v1/imports/meta/url", json={
        "url": "https://www.facebook.com/ads/library/?id=987654322",
    })
    assert response.status_code == 201, response.text
    assert response.json()["ad"]["id"] == ad_id
    assert response.json()["ad"]["ad_text"] == "Manually reviewed copy."
    assert response.json()["ad"]["page_name"] == "Resolved Page"

def test_meta_ad_library_url_import_rejects_non_meta_hosts(client):
    response = client.post(
        "/api/v1/imports/meta/url",
        json={"url": "https://facebook.com.attacker.example/ads/library/?id=123"},
    )
    assert response.status_code == 422


def test_meta_ad_library_url_import_requires_specific_ad_id(client):
    response = client.post(
        "/api/v1/imports/meta/url",
        json={"url": "https://www.facebook.com/ads/library/?active_status=active"},
    )
    assert response.status_code == 422


def test_manual_ad_copy_update_saves_and_returns_fields(client):
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "copy-edit-ad",
        "collection_run_id": "copy-edit-run",
        "raw_record": {},
    })
    ad_id = created.json()["ad"]["id"]

    updated = client.patch(f"/api/v1/ads/{ad_id}", json={
        "ad_text": "Practice English with an AI partner.",
        "headline": "Speak with confidence",
        "call_to_action": "Sign Up",
    })
    assert updated.status_code == 200
    assert updated.json()["ad_text"] == "Practice English with an AI partner."
    assert updated.json()["headline"] == "Speak with confidence"
    assert updated.json()["call_to_action"] == "Sign Up"


def test_manual_ad_copy_update_rejects_empty_patch(client):
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "empty-edit-ad",
        "collection_run_id": "empty-edit-run",
    })
    ad_id = created.json()["ad"]["id"]
    response = client.patch(f"/api/v1/ads/{ad_id}", json={})
    assert response.status_code == 422



def test_analysis_history_returns_source_and_media_identity(client):
    from app.core.database import get_db
    from app.main import app
    from app.models.ad import Ad
    from app.models.analysis import AdMediaAsset, CreativeAnalysis
    from app.models.workspace import Workspace

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        workspace = db.query(Workspace).first()
        ad = Ad(
            organization_id=workspace.organization_id,
            workspace_id=workspace.id,
            source="manual",
            source_ad_id="fingerprint-api-test",
        )
        db.add(ad)
        db.commit()
        db.refresh(ad)

        asset = AdMediaAsset(
            ad_id=ad.id,
            filename="creative.mp4",
            storage_name="test-media-asset",
            mime_type="video/mp4",
            byte_size=1234,
            sha256="b" * 64,
            media_kind="video",
        )
        db.add(asset)
        db.flush()
        fingerprint = "a" * 64
        db.add(CreativeAnalysis(
            ad_id=ad.id,
            media_asset_id=asset.id,
            provider="google_gemini",
            model_name="test-model",
            analysis_version="6.0",
            input_sha256=fingerprint,
            status="completed",
            analysis_basis="video",
            result={"summary": "A test creative."},
            score=70,
        ))
        db.commit()

        response = client.get(f"/api/v1/ads/{ad.id}/analyses")
        assert response.status_code == 200
        assert response.json()[0]["input_sha256"] == fingerprint
        assert response.json()[0]["media_asset_id"] == asset.id
    finally:
        try:
            next(generator)
        except StopIteration:
            pass


def test_readiness_revision_comparison_accepts_current_heads_only():
    from app.main import migration_state_is_current

    assert migration_state_is_current(["0001_baseline"], ["0001_baseline"])
    assert migration_state_is_current(["a", "b"], ["b", "a"])
    assert not migration_state_is_current(["0001_baseline"], ["0001_baseline", "0002_review"])
    assert not migration_state_is_current(["unknown"], ["0001_baseline"])
    assert not migration_state_is_current([], ["0001_baseline"])


def test_readiness_endpoint_uses_current_alembic_head(client):
    response = client.get("/ready")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "ready"
    assert "0002_workflow_records" in payload["migration_heads"]


def test_historical_analysis_media_serves_its_original_asset_version(client, monkeypatch, tmp_path):
    from io import BytesIO
    from PIL import Image
    from app.core.config import settings
    from app.core.database import get_db
    from app.main import app
    from app.models.analysis import CreativeAnalysis

    monkeypatch.setattr(settings, "media_dir", tmp_path)
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "historical-media-version-test",
        "ad_text": "A creative with replaceable media.",
        "collection_run_id": "historical-media-test",
    })
    assert created.status_code == 201
    ad_id = created.json()["ad"]["id"]

    def png(color: str) -> bytes:
        stream = BytesIO()
        Image.new("RGB", (2, 2), color).save(stream, format="PNG")
        return stream.getvalue()

    first_bytes = png("red")
    second_bytes = png("blue")
    first = client.post(
        f"/api/v1/ads/{ad_id}/media",
        files={"file": ("first.png", first_bytes, "image/png")},
    )
    second = client.post(
        f"/api/v1/ads/{ad_id}/media",
        files={"file": ("second.png", second_bytes, "image/png")},
    )
    assert first.status_code == 201
    assert second.status_code == 201
    first_asset_id = first.json()["id"]

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        db.add(CreativeAnalysis(
            ad_id=ad_id,
            media_asset_id=first_asset_id,
            provider="test",
            model_name="test-model",
            analysis_version="1.0",
            input_sha256="c" * 64,
            status="completed",
            analysis_basis="image",
            result={"summary": "Historical first-image analysis."},
            score=None,
        ))
        db.commit()
        analysis = db.query(CreativeAnalysis).filter_by(ad_id=ad_id).one()
        analysis_id = analysis.id
    finally:
        try:
            next(generator)
        except StopIteration:
            pass

    historical_metadata = client.get(f"/api/v1/ads/{ad_id}/analyses/{analysis_id}/media")
    historical_file = client.get(f"/api/v1/ads/{ad_id}/analyses/{analysis_id}/media/file")
    latest_file = client.get(f"/api/v1/ads/{ad_id}/media/file")

    assert historical_metadata.status_code == 200
    assert historical_metadata.json()["id"] == first_asset_id
    assert historical_metadata.json()["filename"] == "first.png"
    assert historical_file.status_code == 200
    assert historical_file.content == first_bytes
    assert latest_file.status_code == 200
    assert latest_file.content == second_bytes



def test_historical_analysis_media_is_tenant_scoped(client, monkeypatch, tmp_path):
    from io import BytesIO
    from PIL import Image
    from app.core.config import settings
    from app.core.database import get_db
    from app.main import app
    from app.models.analysis import AdMediaAsset, CreativeAnalysis
    from app.models.ad import Ad
    from app.models.workspace import Workspace

    monkeypatch.setattr(settings, "media_dir", tmp_path)
    image_buffer = BytesIO()
    Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
    data = image_buffer.getvalue()
    storage_name = "tenant-historical-media.png"
    (tmp_path / storage_name).write_bytes(data)

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        workspace = db.query(Workspace).first()
        ad = Ad(
            organization_id=workspace.organization_id,
            workspace_id=workspace.id,
            source="manual",
            source_ad_id="tenant-historical-media",
        )
        db.add(ad)
        db.flush()
        asset = AdMediaAsset(
            ad_id=ad.id, filename="private.png", storage_name=storage_name,
            mime_type="image/png", byte_size=len(data), sha256="d" * 64,
            media_kind="image",
        )
        db.add(asset)
        db.flush()
        analysis = CreativeAnalysis(
            ad_id=ad.id, media_asset_id=asset.id, provider="test",
            model_name="test-model", analysis_version="1.0",
            input_sha256="e" * 64, status="completed", analysis_basis="image",
            result={"summary": "Private test."}, score=None,
        )
        db.add(analysis)
        db.commit()
        ad_id, analysis_id = ad.id, analysis.id
    finally:
        try:
            next(generator)
        except StopIteration:
            pass

    registered = client.post("/api/v1/auth/register", json={
        "email": "second-org@example.com",
        "password": "Another-Correct-Password-53!",
        "organization_name": "Second Test Organisation",
    })
    assert registered.status_code == 201
    response = client.get(f"/api/v1/ads/{ad_id}/analyses/{analysis_id}/media/file")
    assert response.status_code == 404
