"""Create Nova Forge baseline tables"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20250921_01_create_forge_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "forge_tasks",
        sa.Column("task_id", sa.String(), primary_key=True),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("required_capabilities", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column("last_run_id", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "forge_runs",
        sa.Column("run_id", sa.String(), primary_key=True),
        sa.Column("task_id", sa.String(), nullable=False),
        sa.Column("plan", sa.Text(), nullable=False),
        sa.Column("build_summary", sa.Text(), nullable=False),
        sa.Column("log", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["forge_tasks.task_id"], ondelete="CASCADE"),
    )
    op.create_index("ix_forge_runs_task_id", "forge_runs", ["task_id"])
    op.create_index("ix_forge_runs_status", "forge_runs", ["status"])

    op.create_table(
        "forge_langgraph_checkpoints",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("thread_id", sa.String(), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_forge_langgraph_checkpoints_thread_id",
        "forge_langgraph_checkpoints",
        ["thread_id"],
    )
    op.create_index(
        "ix_forge_langgraph_checkpoints_created_at",
        "forge_langgraph_checkpoints",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_forge_langgraph_checkpoints_created_at",
        table_name="forge_langgraph_checkpoints",
    )
    op.drop_index(
        "ix_forge_langgraph_checkpoints_thread_id",
        table_name="forge_langgraph_checkpoints",
    )
    op.drop_table("forge_langgraph_checkpoints")

    op.drop_index("ix_forge_runs_status", table_name="forge_runs")
    op.drop_index("ix_forge_runs_task_id", table_name="forge_runs")
    op.drop_table("forge_runs")

    op.drop_table("forge_tasks")