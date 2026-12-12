"""Baseline existing ADPULSE schemas and add identity foundations.

Revision ID: 0001_baseline
Revises:
"""
from alembic import op
from sqlalchemy import bindparam, inspect, text

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def _columns(connection, table_name):
    return {column["name"] for column in inspect(connection).get_columns(table_name)}


def upgrade():
    # Create missing tables from the current declarative schema. Existing tables
    # are intentionally not dropped or rebuilt; additive legacy fixes follow.
    from app.core.database import Base
    from app.models.ad import Ad, AdObservation  # noqa: F401
    from app.models.analysis import AdMediaAsset, CreativeAnalysis  # noqa: F401
    from app.models.analysis_job import AnalysisJob  # noqa: F401
    from app.models.identity import Membership, Organization, User, UserSession  # noqa: F401
    from app.models.workspace import Workspace  # noqa: F401

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    tables = set(inspect(bind).get_table_names())
    additions = {
        "ads": {
            "workspace_id": "INTEGER",
            "source_url": "TEXT",
        },
        "workspaces": {
            "organization_id": "INTEGER REFERENCES organizations(id)",
        },
        "ad_media_assets": {
            "media_kind": "VARCHAR(20) NOT NULL DEFAULT 'image'",
            "duration_seconds": "FLOAT",
            "width": "INTEGER",
            "height": "INTEGER",
            "frame_rate": "FLOAT",
            "video_codec": "VARCHAR(40)",
            "audio_codec": "VARCHAR(40)",
            "has_audio": "BOOLEAN NOT NULL DEFAULT FALSE",
        },
        "analysis_jobs": {
            "stage_started_at": "TIMESTAMP",
            "stage_timings": "JSON NOT NULL DEFAULT '{}'",
            "duration_seconds": "FLOAT",
            "request_payload": "JSON",
            "attempt_count": "INTEGER NOT NULL DEFAULT 0",
            "worker_id": "VARCHAR(80)",
            "lease_expires_at": "TIMESTAMP",
        },
        "user_sessions": {
            "csrf_token_hash": "VARCHAR(64)",
        },
        "creative_analyses": {
            "analysis_job_id": "VARCHAR(36)",
            "prompt_version": "VARCHAR(40) NOT NULL DEFAULT 'unknown'",
            "model_version": "VARCHAR(100)",
            "input_tokens": "INTEGER",
            "output_tokens": "INTEGER",
            "total_tokens": "INTEGER",
            "estimated_cost_usd": "FLOAT",
            "retry_count": "INTEGER NOT NULL DEFAULT 0",
            "fallback_model": "VARCHAR(100)",
            "processing_ms": "FLOAT",
        },
    }
    for table_name, columns_to_add in additions.items():
        if table_name not in tables:
            continue
        columns = _columns(bind, table_name)
        for column_name, declaration in columns_to_add.items():
            if column_name not in columns:
                op.execute(text(
                    f'ALTER TABLE "{table_name}" ADD COLUMN "{column_name}" {declaration}'
                ))

    # Existing single-user installations are placed in an unclaimed legacy
    # organisation. Data remains intact and is not exposed to newly registered
    # users; an explicit owner transfer is required before SaaS exposure.
    if "workspaces" in tables:
        organization_id = bind.execute(text(
            "SELECT id FROM organizations WHERE name = :name ORDER BY id LIMIT 1"
        ), {"name": "Legacy ADPULSE workspace"}).scalar()
        has_unassigned = bind.execute(text(
            "SELECT 1 FROM workspaces WHERE organization_id IS NULL LIMIT 1"
        )).first()
        has_legacy_ads = False
        if "ads" in tables and "workspace_id" in _columns(bind, "ads"):
            has_legacy_ads = bind.execute(text(
                "SELECT 1 FROM ads WHERE workspace_id IS NULL LIMIT 1"
            )).first() is not None
        if (has_unassigned or has_legacy_ads) and organization_id is None:
            organization_id = bind.execute(text(
                "INSERT INTO organizations (name, created_at) VALUES (:name, CURRENT_TIMESTAMP) RETURNING id"
            ), {"name": "Legacy ADPULSE workspace"}).scalar()
        if organization_id is not None:
            bind.execute(text(
                "UPDATE workspaces SET organization_id = :org_id WHERE organization_id IS NULL"
            ), {"org_id": organization_id})

            # Upgrade pre-workspace databases without discarding existing ads.
            if "ads" in tables:
                default_id = bind.execute(text(
                    "SELECT id FROM workspaces WHERE organization_id = :org_id AND is_default = TRUE ORDER BY id LIMIT 1"
                ), {"org_id": organization_id}).scalar()
                if default_id is None:
                    default_id = bind.execute(text(
                        "INSERT INTO workspaces (organization_id, name, description, is_default, is_archived, created_at) "
                        "VALUES (:org_id, 'Default workspace', 'Migrated existing ADPULSE library', TRUE, FALSE, CURRENT_TIMESTAMP) RETURNING id"
                    ), {"org_id": organization_id}).scalar()
                if "workspace_id" in _columns(bind, "ads"):
                    bind.execute(text(
                        "UPDATE ads SET workspace_id = :workspace_id WHERE workspace_id IS NULL"
                    ), {"workspace_id": default_id})

    # Backfill legacy ads without a workspace into the migrated default workspace.
    # This runs after workspace creation so old single-user databases remain visible
    # only inside the unclaimed legacy organisation.
    if "ads" in tables and "workspace_id" in _columns(bind, "ads"):
        legacy_org_id = bind.execute(text(
            "SELECT id FROM organizations WHERE name = :name ORDER BY id LIMIT 1"
        ), {"name": "Legacy ADPULSE workspace"}).scalar()
        if legacy_org_id is not None:
            legacy_workspace_id = bind.execute(text(
                "SELECT id FROM workspaces WHERE organization_id = :org_id ORDER BY is_default DESC, id LIMIT 1"
            ), {"org_id": legacy_org_id}).scalar()
            if legacy_workspace_id is not None:
                bind.execute(text(
                    "UPDATE ads SET workspace_id = :workspace_id WHERE workspace_id IS NULL"
                ), {"workspace_id": legacy_workspace_id})

    # Requests queued by the pre-durable BackgroundTasks implementation did
    # not persist their payload. They cannot be replayed safely, so close them
    # explicitly rather than silently running them with default inputs.
    if "analysis_jobs" in tables:
        job_columns = _columns(bind, "analysis_jobs")
        if "request_payload" in job_columns:
            bind.execute(text(
                "UPDATE analysis_jobs SET status = 'failed', stage = 'failed', "
                "message = 'Legacy in-process job cannot be recovered; submit a new analysis', "
                "error = 'The original request payload was not persisted by the previous release', "
                "finished_at = CURRENT_TIMESTAMP WHERE status IN ('queued', 'running') "
                "AND request_payload IS NULL"
            ))

    # Resolve historical duplicate queued/running jobs before enforcing idempotency.
    if "analysis_jobs" in tables:
        active_rows = bind.execute(text(
            "SELECT id, ad_id FROM analysis_jobs WHERE status IN ('queued', 'running') "
            "ORDER BY ad_id, created_at DESC, id DESC"
        )).fetchall()
        seen_ads = set()
        superseded_ids = []
        for row in active_rows:
            if row.ad_id in seen_ads:
                superseded_ids.append(row.id)
            else:
                seen_ads.add(row.ad_id)
        if superseded_ids:
            bind.execute(text(
                "UPDATE analysis_jobs SET status = 'failed', stage = 'failed', "
                "message = 'Superseded by active-job uniqueness migration', "
                "error = 'Duplicate active job closed during migration', "
                "finished_at = CURRENT_TIMESTAMP WHERE id IN :job_ids"
            ).bindparams(bindparam("job_ids", expanding=True)), {"job_ids": superseded_ids})
        existing_job_indexes = {item["name"] for item in inspect(bind).get_indexes("analysis_jobs")}
        if "ix_analysis_jobs_worker_id" not in existing_job_indexes:
            op.create_index("ix_analysis_jobs_worker_id", "analysis_jobs", ["worker_id"], unique=False)
        if "ix_analysis_jobs_lease_expires_at" not in existing_job_indexes:
            op.create_index("ix_analysis_jobs_lease_expires_at", "analysis_jobs", ["lease_expires_at"], unique=False)
        if "ix_analysis_jobs_status_created_at" not in existing_job_indexes:
            op.create_index("ix_analysis_jobs_status_created_at", "analysis_jobs", ["status", "created_at"], unique=False)
        if "uq_analysis_jobs_one_active_per_ad" not in existing_job_indexes:
            op.create_index(
                "uq_analysis_jobs_one_active_per_ad",
                "analysis_jobs",
                ["ad_id"],
                unique=True,
                sqlite_where=text("status IN ('queued', 'running')"),
                postgresql_where=text("status IN ('queued', 'running')"),
            )

    # One durable analysis result per job. This closes the recovery gap where
    # a worker could save an analysis and crash before marking the job complete.
    if "creative_analyses" in tables:
        analysis_columns = _columns(bind, "creative_analyses")
        if "analysis_job_id" in analysis_columns:
            analysis_indexes = {item["name"] for item in inspect(bind).get_indexes("creative_analyses")}
            if "uq_creative_analyses_analysis_job_id" not in analysis_indexes:
                op.create_index(
                    "uq_creative_analyses_analysis_job_id",
                    "creative_analyses",
                    ["analysis_job_id"],
                    unique=True,
                )

    # Ensure the lookup index exists for legacy schemas too.
    existing_indexes = {item["name"] for item in inspect(bind).get_indexes("ads")}
    if "ix_ads_workspace_id" not in existing_indexes:
        op.create_index("ix_ads_workspace_id", "ads", ["workspace_id"], unique=False)


def downgrade():
    # This is a baseline/adoption migration. Destructive downgrades would risk
    # customer data; roll back using a database backup instead.
    raise RuntimeError("The baseline migration is intentionally irreversible; restore a pre-migration backup.")
