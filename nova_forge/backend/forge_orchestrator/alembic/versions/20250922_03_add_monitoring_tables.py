"""Add monitoring system tables"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20250922_03_add_monitoring_tables"
down_revision = "20250921_02_add_connector_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create monitoring_metrics table
    op.create_table(
        "monitoring_metrics",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("metric_name", sa.String(), nullable=False),
        sa.Column("metric_type", sa.String(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_monitoring_metrics_metric_name", "monitoring_metrics", ["metric_name"])
    op.create_index("ix_monitoring_metrics_metric_type", "monitoring_metrics", ["metric_type"])
    op.create_index("ix_monitoring_metrics_status", "monitoring_metrics", ["status"])
    op.create_index("ix_monitoring_metrics_measured_at", "monitoring_metrics", ["measured_at"])

    # Create monitoring_alerts table
    op.create_table(
        "monitoring_alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("alert_type", sa.String(), nullable=False),
        sa.Column("severity", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("recommendation", sa.Text(), nullable=False),
        sa.Column("assigned_to", sa.String(), nullable=True),
        sa.Column("is_resolved", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_monitoring_alerts_alert_type", "monitoring_alerts", ["alert_type"])
    op.create_index("ix_monitoring_alerts_severity", "monitoring_alerts", ["severity"])
    op.create_index("ix_monitoring_alerts_is_resolved", "monitoring_alerts", ["is_resolved"])
    op.create_index("ix_monitoring_alerts_created_at", "monitoring_alerts", ["created_at"])

    # Create compliance_checks table
    op.create_table(
        "compliance_checks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("file_path", sa.String(), nullable=False),
        sa.Column("check_type", sa.String(), nullable=False),
        sa.Column("is_compliant", sa.Boolean(), nullable=False),
        sa.Column("violations", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_compliance_checks_file_path", "compliance_checks", ["file_path"])
    op.create_index("ix_compliance_checks_check_type", "compliance_checks", ["check_type"])
    op.create_index("ix_compliance_checks_is_compliant", "compliance_checks", ["is_compliant"])
    op.create_index("ix_compliance_checks_checked_at", "compliance_checks", ["checked_at"])

    # Create progress_tracking table
    op.create_table(
        "progress_tracking",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tasks_started", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tasks_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tasks_blocked", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("velocity", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("agent_utilization", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("bottlenecks", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("metadata", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_progress_tracking_date", "progress_tracking", ["date"])

    # Create quality_metrics table
    op.create_table(
        "quality_metrics",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("metric_name", sa.String(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("is_passing", sa.Boolean(), nullable=False),
        sa.Column("file_path", sa.String(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_quality_metrics_metric_name", "quality_metrics", ["metric_name"])
    op.create_index("ix_quality_metrics_is_passing", "quality_metrics", ["is_passing"])
    op.create_index("ix_quality_metrics_measured_at", "quality_metrics", ["measured_at"])

    # Create integration_health table
    op.create_table(
        "integration_health",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("integration_point", sa.String(), nullable=False),
        sa.Column("is_healthy", sa.Boolean(), nullable=False),
        sa.Column("response_time", sa.Float(), nullable=True),
        sa.Column("error_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("dependencies", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_integration_health_integration_point", "integration_health", ["integration_point"])
    op.create_index("ix_integration_health_is_healthy", "integration_health", ["is_healthy"])
    op.create_index("ix_integration_health_checked_at", "integration_health", ["checked_at"])

    # Create daily_reports table
    op.create_table(
        "daily_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("report_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("overall_status", sa.String(), nullable=False),
        sa.Column("compliance_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("progress_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("quality_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("integration_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("active_alerts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("critical_issues", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("recommendations", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_daily_reports_report_date", "daily_reports", ["report_date"])
    op.create_index("ix_daily_reports_overall_status", "daily_reports", ["overall_status"])


def downgrade() -> None:
    # Drop daily_reports table
    op.drop_index("ix_daily_reports_overall_status", table_name="daily_reports")
    op.drop_index("ix_daily_reports_report_date", table_name="daily_reports")
    op.drop_table("daily_reports")

    # Drop integration_health table
    op.drop_index("ix_integration_health_checked_at", table_name="integration_health")
    op.drop_index("ix_integration_health_is_healthy", table_name="integration_health")
    op.drop_index("ix_integration_health_integration_point", table_name="integration_health")
    op.drop_table("integration_health")

    # Drop quality_metrics table
    op.drop_index("ix_quality_metrics_measured_at", table_name="quality_metrics")
    op.drop_index("ix_quality_metrics_is_passing", table_name="quality_metrics")
    op.drop_index("ix_quality_metrics_metric_name", table_name="quality_metrics")
    op.drop_table("quality_metrics")

    # Drop progress_tracking table
    op.drop_index("ix_progress_tracking_date", table_name="progress_tracking")
    op.drop_table("progress_tracking")

    # Drop compliance_checks table
    op.drop_index("ix_compliance_checks_checked_at", table_name="compliance_checks")
    op.drop_index("ix_compliance_checks_is_compliant", table_name="compliance_checks")
    op.drop_index("ix_compliance_checks_check_type", table_name="compliance_checks")
    op.drop_index("ix_compliance_checks_file_path", table_name="compliance_checks")
    op.drop_table("compliance_checks")

    # Drop monitoring_alerts table
    op.drop_index("ix_monitoring_alerts_created_at", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_is_resolved", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_severity", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_alert_type", table_name="monitoring_alerts")
    op.drop_table("monitoring_alerts")

    # Drop monitoring_metrics table
    op.drop_index("ix_monitoring_metrics_measured_at", table_name="monitoring_metrics")
    op.drop_index("ix_monitoring_metrics_status", table_name="monitoring_metrics")
    op.drop_index("ix_monitoring_metrics_metric_type", table_name="monitoring_metrics")
    op.drop_index("ix_monitoring_metrics_metric_name", table_name="monitoring_metrics")
    op.drop_table("monitoring_metrics")