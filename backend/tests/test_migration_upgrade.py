import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text


def test_legacy_sqlite_upgrade_preserves_ads_and_assigns_legacy_workspace(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    database_path = tmp_path / "legacy-adpulse.sqlite"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE ads (
                id INTEGER PRIMARY KEY,
                source_ad_id VARCHAR(120),
                page_name VARCHAR(255),
                ad_text TEXT,
                collection_run_id VARCHAR(120),
                created_at DATETIME
            )
        """))
        connection.execute(text("""
            CREATE TABLE workspaces (
                id INTEGER PRIMARY KEY,
                name VARCHAR(120) NOT NULL,
                description TEXT,
                is_default BOOLEAN NOT NULL DEFAULT 0,
                is_archived BOOLEAN NOT NULL DEFAULT 0,
                created_at DATETIME
            )
        """))
        connection.execute(text("""
            CREATE TABLE analysis_jobs (
                id VARCHAR(36) PRIMARY KEY,
                ad_id INTEGER NOT NULL,
                status VARCHAR(24) NOT NULL,
                stage VARCHAR(40) NOT NULL,
                message VARCHAR(300) NOT NULL,
                analysis_id INTEGER,
                error TEXT,
                created_at DATETIME,
                started_at DATETIME,
                finished_at DATETIME,
                updated_at DATETIME
            )
        """))
        connection.execute(text(
            "INSERT INTO ads (id, source_ad_id, page_name, ad_text) "
            "VALUES (1, 'legacy-ad-1', 'Legacy Brand', 'Captured legacy copy')"
        ))
        connection.execute(text("""
            INSERT INTO analysis_jobs (id, ad_id, status, stage, message, created_at)
            VALUES ('legacy-job-old', 1, 'queued', 'queued', 'Old queued job', '2026-01-01'),
                   ('legacy-job-new', 1, 'running', 'running', 'New running job', '2026-01-02')
        """))
    engine.dispose()

    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=project_root,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    upgraded = create_engine(database_url)
    with upgraded.connect() as connection:
        ad = connection.execute(text(
            "SELECT id, source_ad_id, ad_text, workspace_id, organization_id FROM ads WHERE id = 1"
        )).one()
        workspace = connection.execute(text(
            "SELECT id, organization_id, is_default FROM workspaces WHERE id = :id"
        ), {"id": ad.workspace_id}).one()
        organisation = connection.execute(text(
            "SELECT name FROM organizations WHERE id = :id"
        ), {"id": workspace.organization_id}).scalar_one()
        revision = connection.execute(text(
            "SELECT version_num FROM alembic_version"
        )).scalar_one()
        jobs = connection.execute(text(
            "SELECT id, status FROM analysis_jobs ORDER BY id"
        )).all()
        job_indexes = {row["name"] for row in __import__("sqlalchemy").inspect(connection).get_indexes("analysis_jobs")}

    upgraded.dispose()
    assert ad.source_ad_id == "legacy-ad-1"
    assert ad.ad_text == "Captured legacy copy"
    assert ad.workspace_id is not None
    assert ad.organization_id == workspace.organization_id
    assert workspace.is_default in (True, 1)
    assert organisation == "Legacy ADPULSE workspace"
    assert revision == "0002_workflow_records"
    assert dict(jobs)["legacy-job-old"] == "failed"
    assert dict(jobs)["legacy-job-new"] == "failed"
    assert dict(jobs)["legacy-job-old"] == "failed"
    assert "uq_analysis_jobs_one_active_per_ad" in job_indexes
    assert "ix_analysis_jobs_worker_id" in job_indexes
    assert "ix_analysis_jobs_lease_expires_at" in job_indexes
    assert "ix_analysis_jobs_status_created_at" in job_indexes
