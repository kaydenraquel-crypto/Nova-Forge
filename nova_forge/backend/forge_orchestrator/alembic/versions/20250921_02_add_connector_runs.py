"""Add connector run table"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20250921_02_add_connector_runs"
down_revision = "20250921_01_create_forge_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "forge_connector_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.String(), nullable=False),
        sa.Column("connector_name", sa.String(), nullable=False),
        sa.Column("stage", sa.String(), nullable=False, server_default="manual"),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("request_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("artifacts", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("log", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_forge_connector_runs_task_id",
        "forge_connector_runs",
        ["task_id"],
    )
    op.create_index(
        "ix_forge_connector_runs_connector_name",
        "forge_connector_runs",
        ["connector_name"],
    )
    op.create_index(
        "ix_forge_connector_runs_stage",
        "forge_connector_runs",
        ["stage"],
    )
    op.create_index(
        "ix_forge_connector_runs_action",
        "forge_connector_runs",
        ["action"],
    )
    op.create_index(
        "ix_forge_connector_runs_created_at",
        "forge_connector_runs",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_forge_connector_runs_created_at", table_name="forge_connector_runs")
    op.drop_index("ix_forge_connector_runs_action", table_name="forge_connector_runs")
    op.drop_index("ix_forge_connector_runs_stage", table_name="forge_connector_runs")
    op.drop_index("ix_forge_connector_runs_connector_name", table_name="forge_connector_runs")
    op.drop_index("ix_forge_connector_runs_task_id", table_name="forge_connector_runs")
    op.drop_table("forge_connector_runs")
