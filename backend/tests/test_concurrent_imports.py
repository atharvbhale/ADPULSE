from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app
from app.models.ad import Ad, AdObservation


def test_parallel_meta_imports_do_not_duplicate_the_same_library_ad(tmp_path):
    database_path = tmp_path / "parallel-imports.sqlite"
    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_size=8,
        max_overflow=8,
    )
    test_sessions = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = test_sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as bootstrap_client:
        registered = bootstrap_client.post("/api/v1/auth/register", json={
            "email": "parallel@example.com", "password": "Parallel-Test-Password-42!",
            "organization_name": "Parallel Imports",
        })
        assert registered.status_code == 201
        session_cookie = bootstrap_client.cookies.get("adpulse_session")
        csrf_token = registered.headers["X-CSRF-Token"]
    url = "https://www.facebook.com/ads/library/?id=999999999999991"

    def submit_import():
        with TestClient(app) as client:
            client.cookies.set("adpulse_session", session_cookie)
            client.headers["X-CSRF-Token"] = csrf_token
            response = client.post("/api/v1/imports/meta/url", json={"url": url})
            return response.status_code, response.json()

    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: submit_import(), range(8)))

        assert all(status == 201 for status, _ in results)
        ids = {body["ad"]["id"] for _, body in results}
        assert len(ids) == 1

        with test_sessions() as db:
            ad_count = db.scalar(select(func.count()).select_from(Ad))
            observation_count = db.scalar(select(func.count()).select_from(AdObservation))
            assert ad_count == 1
            assert observation_count == 1
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def test_parallel_distinct_meta_imports_are_all_persisted(tmp_path):
    database_path = tmp_path / "parallel-distinct-imports.sqlite"
    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_size=12,
        max_overflow=12,
    )
    test_sessions = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = test_sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as bootstrap_client:
        registered = bootstrap_client.post("/api/v1/auth/register", json={
            "email": "parallel-distinct@example.com", "password": "Parallel-Test-Password-42!",
            "organization_name": "Parallel Distinct Imports",
        })
        assert registered.status_code == 201
        session_cookie = bootstrap_client.cookies.get("adpulse_session")
        csrf_token = registered.headers["X-CSRF-Token"]

    def submit_import(ad_number: int):
        url = f"https://www.facebook.com/ads/library/?id={900000000000000 + ad_number}"
        with TestClient(app) as client:
            client.cookies.set("adpulse_session", session_cookie)
            client.headers["X-CSRF-Token"] = csrf_token
            response = client.post("/api/v1/imports/meta/url", json={"url": url})
            return response.status_code, response.json()

    try:
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(submit_import, range(12)))

        assert all(status == 201 for status, _ in results)
        assert len({body["ad"]["id"] for _, body in results}) == 12
        with test_sessions() as db:
            ad_count = db.scalar(select(func.count()).select_from(Ad))
            observation_count = db.scalar(select(func.count()).select_from(AdObservation))
            assert ad_count == 12
            assert observation_count == 12
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()



def test_same_meta_public_ad_can_be_saved_by_two_organisations(client):
    from fastapi.testclient import TestClient
    from app.main import app

    first_import = client.post('/api/v1/imports/meta/url', json={
        'url': 'https://www.facebook.com/ads/library/?id=987654321098765',
    })
    assert first_import.status_code == 201, first_import.text

    with TestClient(app) as second:
        second_registration = second.post('/api/v1/auth/register', json={
            'email': 'meta-second@example.com',
            'password': 'Strong-Second-Password-42!',
            'organization_name': 'Second Import Agency',
        })
        assert second_registration.status_code == 201
        second.headers['X-CSRF-Token'] = second_registration.headers['X-CSRF-Token']
        second_import = second.post('/api/v1/imports/meta/url', json={
            'url': 'https://www.facebook.com/ads/library/?id=987654321098765',
        })
        assert second_import.status_code == 201, second_import.text
        assert second_import.json()['created'] is True
        assert second_import.json()['ad']['id'] != first_import.json()['ad']['id']
