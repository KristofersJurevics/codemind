"""Add reviewable patch proposals and sandbox runs."""

import sqlalchemy as sa
from alembic import op

revision = "20261213_0010"
down_revision = "20261206_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "patch_proposals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "repository_id",
            sa.String(length=36),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "ingestion_id",
            sa.String(length=36),
            sa.ForeignKey("ingestions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("base_commit", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("patch_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft"),
        sa.Column(
            "created_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_patch_proposals_repository_id", "patch_proposals", ["repository_id"])
    op.create_index("ix_patch_proposals_ingestion_id", "patch_proposals", ["ingestion_id"])
    op.create_index(
        "ix_patch_proposals_repo_created", "patch_proposals", ["repository_id", "created_at"]
    )

    op.create_table(
        "patch_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "proposal_id",
            sa.String(length=36),
            sa.ForeignKey("patch_proposals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "background_job_id",
            sa.String(length=36),
            sa.ForeignKey("background_jobs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("test_command_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="queued"),
        sa.Column("stdout", sa.Text(), nullable=False, server_default=""),
        sa.Column("stderr", sa.Text(), nullable=False, server_default=""),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_patch_runs_proposal_id", "patch_runs", ["proposal_id"])
    op.create_index("ix_patch_runs_background_job_id", "patch_runs", ["background_job_id"])
    op.create_index("ix_patch_runs_proposal_created", "patch_runs", ["proposal_id", "created_at"])


def downgrade() -> None:
    op.drop_table("patch_runs")
    op.drop_table("patch_proposals")
