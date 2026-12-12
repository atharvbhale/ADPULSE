"""Add organisation-scoped ad identity and persisted workflow records.

Revision ID: 0002_workflow_records
Revises: 0001_baseline
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text

revision = "0002_workflow_records"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def _columns(bind, table):
    return {item["name"]: item for item in inspect(bind).get_columns(table)}


def _constraints(bind, table):
    inspector = inspect(bind)
    return {
        "unique": {item.get("name") for item in inspector.get_unique_constraints(table)},
        "foreign": {item.get("name") for item in inspector.get_foreign_keys(table)},
    }


def upgrade():
    bind = op.get_bind()

    # Backfill organisation ownership from the existing workspace relation.
    columns = _columns(bind, "ads")
    if "organization_id" not in columns:
        op.add_column("ads", sa.Column("organization_id", sa.Integer(), nullable=True))
        op.execute(text("""
            UPDATE ads
            SET organization_id = (
                SELECT workspaces.organization_id
                FROM workspaces
                WHERE workspaces.id = ads.workspace_id
            )
        """))

    # Old installs may contain a global source-ID constraint. New installs
    # may already have the organisation-scoped column from declarative create.
    current = _constraints(bind, "ads")
    with op.batch_alter_table("ads", recreate="always") as batch:
        if "uq_ad_source_external_id" in current["unique"]:
            batch.drop_constraint("uq_ad_source_external_id", type_="unique")
        if "fk_ads_organization_id_organizations" not in current["foreign"]:
            batch.create_foreign_key(
                "fk_ads_organization_id_organizations",
                "organizations", ["organization_id"], ["id"], ondelete="CASCADE"
            )
        if "uq_ad_org_source_external_id" not in current["unique"]:
            batch.create_unique_constraint(
                "uq_ad_org_source_external_id",
                ["organization_id", "source", "source_ad_id"],
            )
        batch.alter_column("organization_id", existing_type=sa.Integer(), nullable=False)

    if "ix_ads_organization_id" not in {item["name"] for item in inspect(bind).get_indexes("ads")}:
        op.create_index("ix_ads_organization_id", "ads", ["organization_id"], unique=False)

    op.create_table(
        "product_facts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brand_name", sa.String(180), nullable=False, server_default="Unassigned brand"),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("fact_type", sa.String(32), nullable=False, server_default="capability"),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="user_provided"),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_product_facts_organization_id", "product_facts", ["organization_id"])
    op.create_index("ix_product_facts_workspace_id", "product_facts", ["workspace_id"])
    op.create_index("ix_product_facts_workspace_created", "product_facts", ["workspace_id", "created_at"])

    op.create_table(
        "evidence_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ad_id", sa.Integer(), sa.ForeignKey("ads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_id", sa.Integer(), sa.ForeignKey("creative_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_key", sa.String(64), nullable=False),
        sa.Column("evidence_index", sa.Integer(), nullable=False),
        sa.Column("evidence_snapshot", sa.JSON(), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("edited_claim", sa.Text()),
        sa.Column("note", sa.Text()),
        sa.Column("reviewer_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for name, col in [
        ("ix_evidence_reviews_organization_id", "organization_id"),
        ("ix_evidence_reviews_workspace_id", "workspace_id"),
        ("ix_evidence_reviews_ad_id", "ad_id"),
        ("ix_evidence_reviews_analysis_id", "analysis_id"),
        ("ix_evidence_reviews_evidence_key", "evidence_key"),
    ]:
        op.create_index(name, "evidence_reviews", [col])
    op.create_index("ix_evidence_reviews_analysis_created", "evidence_reviews", ["analysis_id", "created_at"])

    op.create_table(
        "opportunities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ad_id", sa.Integer(), sa.ForeignKey("ads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_id", sa.Integer(), sa.ForeignKey("creative_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_key", sa.String(64), nullable=False),
        sa.Column("evidence_snapshot", sa.JSON(), nullable=False),
        sa.Column("title", sa.String(220), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for name, col in [
        ("ix_opportunities_organization_id", "organization_id"),
        ("ix_opportunities_workspace_id", "workspace_id"),
        ("ix_opportunities_ad_id", "ad_id"),
        ("ix_opportunities_analysis_id", "analysis_id"),
    ]:
        op.create_index(name, "opportunities", [col])
    op.create_index("ix_opportunities_workspace_status", "opportunities", ["workspace_id", "status"])

    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ad_id", sa.Integer(), sa.ForeignKey("ads.id", ondelete="SET NULL")),
        sa.Column("analysis_id", sa.Integer(), sa.ForeignKey("creative_analyses.id", ondelete="SET NULL")),
        sa.Column("opportunity_id", sa.Integer(), sa.ForeignKey("opportunities.id", ondelete="SET NULL")),
        sa.Column("title", sa.String(220), nullable=False),
        sa.Column("category", sa.String(80), nullable=False, server_default="creative_test"),
        sa.Column("hypothesis", sa.Text(), nullable=False),
        sa.Column("change_description", sa.Text(), nullable=False),
        sa.Column("primary_metric", sa.String(120), nullable=False),
        sa.Column("guardrail_metric", sa.String(120), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="planned"),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("starts_on", sa.Date()),
        sa.Column("ends_on", sa.Date()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for name, col in [
        ("ix_experiments_organization_id", "organization_id"),
        ("ix_experiments_workspace_id", "workspace_id"),
        ("ix_experiments_ad_id", "ad_id"),
    ]:
        op.create_index(name, "experiments", [col])
    op.create_index("ix_experiments_workspace_status", "experiments", ["workspace_id", "status"])

    op.create_table(
        "experiment_variants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("experiment_id", sa.Integer(), sa.ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_control", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("experiment_id", "name", name="uq_experiment_variant_name"),
    )
    op.create_index("ix_experiment_variants_experiment_id", "experiment_variants", ["experiment_id"])

    op.create_table(
        "experiment_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("experiment_id", sa.Integer(), sa.ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("variant_id", sa.Integer(), sa.ForeignKey("experiment_variants.id", ondelete="SET NULL")),
        sa.Column("metric_name", sa.String(120), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(40), nullable=False, server_default="value"),
        sa.Column("sample_size", sa.Integer()),
        sa.Column("period_start", sa.Date()),
        sa.Column("period_end", sa.Date()),
        sa.Column("source", sa.String(40), nullable=False, server_default="manual"),
        sa.Column("source_reference", sa.Text()),
        sa.Column("note", sa.Text()),
        sa.Column("illustrative", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_experiment_results_experiment_id", "experiment_results", ["experiment_id"])
    op.create_index("ix_experiment_results_variant_id", "experiment_results", ["variant_id"])
    op.create_index("ix_experiment_results_experiment_created", "experiment_results", ["experiment_id", "created_at"])

    op.create_table(
        "learnings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("experiment_id", sa.Integer(), sa.ForeignKey("experiments.id", ondelete="SET NULL")),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("scope", sa.String(80), nullable=False, server_default="workspace"),
        sa.Column("confidence", sa.String(16), nullable=False, server_default="low"),
        sa.Column("source_reference", sa.Text()),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learnings_organization_id", "learnings", ["organization_id"])
    op.create_index("ix_learnings_workspace_id", "learnings", ["workspace_id"])
    op.create_index("ix_learnings_experiment_id", "learnings", ["experiment_id"])
    op.create_index("ix_learnings_workspace_created", "learnings", ["workspace_id", "created_at"])


def downgrade():
    for table in ("learnings", "experiment_results", "experiment_variants", "experiments",
                  "opportunities", "evidence_reviews", "product_facts"):
        op.drop_table(table)
    op.drop_index("ix_ads_organization_id", table_name="ads")
    # The organisation column is retained to avoid deleting tenant ownership data.
