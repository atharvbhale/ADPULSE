from fastapi.testclient import TestClient

from app.main import app


def test_private_routes_reject_anonymous_requests(client):
    client.cookies.clear()
    assert client.get("/api/v1/ads").status_code == 401
    assert client.get("/api/v1/workspaces").status_code == 401


def test_login_logout_and_revocation(client):
    client.cookies.clear()
    bad_login = client.post("/api/v1/auth/login", json={
        "email": "test-owner@example.com", "password": "wrong-password",
    })
    assert bad_login.status_code == 401

    login = client.post("/api/v1/auth/login", json={
        "email": "TEST-OWNER@example.com", "password": "Correct-Horse-Battery-42!",
    })
    assert login.status_code == 200
    client.headers["X-CSRF-Token"] = login.headers["X-CSRF-Token"]
    assert client.get("/api/v1/auth/me").status_code == 200
    token = client.cookies.get("adpulse_session")
    assert token

    logout = client.post("/api/v1/auth/logout")
    assert logout.status_code == 204
    assert client.get("/api/v1/ads").status_code == 401

    # A copied cookie cannot be replayed after the session was revoked.
    client.cookies.set("adpulse_session", token)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_cross_organisation_ads_workspaces_and_media_are_isolated(client):
    created = client.post("/api/v1/ads", json={
        "source_ad_id": "tenant-private-ad",
        "page_name": "Private Customer",
        "ad_text": "A private creative.",
        "collection_run_id": "tenant-private-run",
    })
    assert created.status_code == 201
    ad_id = created.json()["ad"]["id"]
    original_workspace_id = created.json()["ad"]["workspace_id"]

    with TestClient(app) as other:
        registration = other.post("/api/v1/auth/register", json={
            "email": "other-owner@example.com",
            "password": "Another-Strong-Password-42!",
            "organization_name": "Other Agency",
        })
        assert registration.status_code == 201
        other.headers["X-CSRF-Token"] = registration.headers["X-CSRF-Token"]

        assert other.get("/api/v1/ads").json() == []
        workspaces = other.get("/api/v1/workspaces").json()
        assert len(workspaces) == 1
        assert workspaces[0]["id"] != original_workspace_id

        patched = other.patch(f"/api/v1/ads/{ad_id}", json={"ad_text": "Tampered"})
        assert patched.status_code == 404
        media = other.get(f"/api/v1/ads/{ad_id}/media")
        assert media.status_code == 404
        analyses = other.get(f"/api/v1/ads/{ad_id}/analyses")
        assert analyses.status_code == 404
        jobs = other.post(f"/api/v1/ads/{ad_id}/analysis-jobs", json={})
        assert jobs.status_code == 404
        move = other.patch(f"/api/v1/workspaces/{original_workspace_id}", json={"name": "Stolen"})
        assert move.status_code == 404

    # The owning organisation still retains access to its record.
    owned = client.get("/api/v1/ads")
    assert owned.status_code == 200
    assert any(item["id"] == ad_id for item in owned.json())


def test_cookie_authenticated_mutation_requires_csrf_header(client):
    client.headers.pop("X-CSRF-Token", None)
    response = client.post("/api/v1/workspaces", json={"name": "Blocked write"})
    assert response.status_code == 403
    assert response.json()["detail"] == "CSRF validation failed"


def test_registration_rejects_weak_password_and_duplicate_email(client):
    weak = client.post("/api/v1/auth/register", json={
        "email": "weak@example.com", "password": "short", "organization_name": "Weak Org",
    })
    assert weak.status_code == 422
    duplicate = client.post("/api/v1/auth/register", json={
        "email": "test-owner@example.com", "password": "Correct-Horse-Battery-42!",
        "organization_name": "Duplicate Org",
    })
    assert duplicate.status_code == 409


def test_production_configuration_requires_secure_cookie_and_explicit_origins():
    import pytest
    from pydantic import ValidationError
    from app.core.config import Settings

    s3_storage = {
        "media_storage_backend": "s3",
        "s3_endpoint_url": "https://storage.example.com",
        "s3_bucket": "adpulse-test",
        "s3_access_key_id": "test-access-key",
        "s3_secret_access_key": "test-secret-key",
        "proxy_shared_secret": "unit-test-value-which-is-not-a-secret-123456789",
    }

    with pytest.raises(ValidationError, match="SESSION_COOKIE_SECURE"):
        Settings(environment="production", session_cookie_secure=False,
                 allowed_origins="https://app.example.com", **s3_storage)

    with pytest.raises(ValidationError, match="ALLOWED_ORIGINS"):
        Settings(environment="production", session_cookie_secure=True,
                 allowed_origins="http://localhost:3000", **s3_storage)

    valid = Settings(environment="production", session_cookie_secure=True,
                     allowed_origins="https://app.example.com", **s3_storage)
    assert valid.session_cookie_secure is True
    assert valid.media_storage_backend == "s3"


def test_production_configuration_requires_https_origins():
    import pytest
    from pydantic import ValidationError
    from app.core.config import Settings

    with pytest.raises(ValidationError, match="ALLOWED_ORIGINS"):
        Settings(
            environment="production",
            session_cookie_secure=True,
            allowed_origins="http://app.example.com",
            media_storage_backend="s3",
            s3_endpoint_url="https://storage.example.com",
            s3_bucket="adpulse-test",
            s3_access_key_id="test-access-key",
            s3_secret_access_key="test-secret-key",
            proxy_shared_secret="unit-test-value-which-is-not-a-secret-123456789",
        )


def test_csrf_endpoint_returns_stable_session_bound_token(client):
    first = client.get("/api/v1/auth/csrf")
    second = client.get("/api/v1/auth/csrf")
    assert first.status_code == second.status_code == 200
    assert first.headers["X-CSRF-Token"] == second.headers["X-CSRF-Token"]

    # A token obtained in one tab remains valid after a second tab refreshes its token.
    client.headers["X-CSRF-Token"] = first.headers["X-CSRF-Token"]
    created = client.post("/api/v1/workspaces", json={"name": "Multi-tab workspace"})
    assert created.status_code == 201


def test_legacy_password_hash_is_upgraded_after_successful_login(client):
    import hashlib
    import os
    from app.core.database import get_db
    from app.main import app
    from app.models.identity import User
    from app.core.auth import PASSWORD_HASH_ITERATIONS

    password = "Correct-Horse-Battery-42!"
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    legacy_hash = f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        user = db.query(User).filter_by(email="test-owner@example.com").one()
        user.password_hash = legacy_hash
        db.commit()
        user_id = user.id
    finally:
        try:
            next(generator)
        except StopIteration:
            pass

    client.cookies.clear()
    login = client.post("/api/v1/auth/login", json={
        "email": "test-owner@example.com", "password": password,
    })
    assert login.status_code == 200

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        upgraded = db.get(User, user_id).password_hash
        assert upgraded.startswith(f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}$")
    finally:
        try:
            next(generator)
        except StopIteration:
            pass


def test_login_attempts_are_throttled_with_retry_after(client):
    from app.core.login_throttle import reset_for_tests

    reset_for_tests()
    client.cookies.clear()
    for _ in range(10):
        failed = client.post('/api/v1/auth/login', json={
            'email': 'spray-target@example.com', 'password': 'incorrect-password',
        })
        assert failed.status_code == 401
    limited = client.post('/api/v1/auth/login', json={
        'email': 'spray-target@example.com', 'password': 'incorrect-password',
    })
    assert limited.status_code == 429
    assert int(limited.headers['Retry-After']) > 0
    reset_for_tests()


def test_production_api_requires_trusted_frontend_proxy(client, monkeypatch):
    from app.core.config import settings

    test_value = "unit-test-value-which-is-not-a-secret-123456789"
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "proxy_shared_secret", test_value)

    direct = client.get("/api/v1/auth/me")
    assert direct.status_code == 403

    through_proxy = client.get(
        "/api/v1/auth/me",
        headers={"X-ADPULSE-Proxy-Secret": test_value},
    )
    assert through_proxy.status_code == 200
    assert client.get("/health").status_code == 200
