"""Add critical performance indexes

Revision ID: 001_add_performance_indexes
Revises: 20250922_04_add_test_orchestration_tables
Create Date: 2025-09-22 17:45:00.000000

"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime


# revision identifiers, used by Alembic.
revision = '001_add_performance_indexes'
down_revision = '20250922_04_add_test_orchestration_tables'
branch_labels = None
depends_on = None


def upgrade():
    """Add critical performance indexes for Nova Forge backend optimization."""

    # Create indexes for tasks table performance optimization
    op.create_index('idx_forge_tasks_status_created', 'forge_tasks', ['status', 'created_at'])
    op.create_index('idx_forge_tasks_updated_at', 'forge_tasks', ['updated_at'])
    op.create_index('idx_forge_tasks_status_updated', 'forge_tasks', ['status', 'updated_at'])

    # Create indexes for forge_runs table
    op.create_index('idx_forge_runs_task_status', 'forge_runs', ['task_id', 'status'])
    op.create_index('idx_forge_runs_status_created', 'forge_runs', ['status', 'created_at'])
    op.create_index('idx_forge_runs_thread_id_status', 'forge_runs', ['thread_id', 'status'])

    # Create indexes for connector runs performance
    op.create_index('idx_connector_runs_task_status', 'forge_connector_runs', ['task_id', 'status'])
    op.create_index('idx_connector_runs_connector_stage', 'forge_connector_runs', ['connector_name', 'stage'])
    op.create_index('idx_connector_runs_status_created', 'forge_connector_runs', ['status', 'created_at'])

    # Create indexes for LangGraph checkpoints
    op.create_index('idx_checkpoints_thread_created', 'forge_langgraph_checkpoints', ['thread_id', 'created_at'])

    # Create indexes for monitoring tables
    op.create_index('idx_monitoring_metrics_type_status', 'monitoring_metrics', ['metric_type', 'status'])
    op.create_index('idx_monitoring_metrics_name_measured', 'monitoring_metrics', ['metric_name', 'measured_at'])
    op.create_index('idx_monitoring_metrics_status_measured', 'monitoring_metrics', ['status', 'measured_at'])

    # Create indexes for alert tables
    op.create_index('idx_alerts_type_severity', 'monitoring_alerts', ['alert_type', 'severity'])
    op.create_index('idx_alerts_resolved_created', 'monitoring_alerts', ['is_resolved', 'created_at'])
    op.create_index('idx_alerts_severity_created', 'monitoring_alerts', ['severity', 'created_at'])

    # Create indexes for compliance checks
    op.create_index('idx_compliance_type_compliant', 'compliance_checks', ['check_type', 'is_compliant'])
    op.create_index('idx_compliance_file_checked', 'compliance_checks', ['file_path', 'checked_at'])
    op.create_index('idx_compliance_compliant_checked', 'compliance_checks', ['is_compliant', 'checked_at'])

    # Create indexes for test execution performance
    op.create_index('idx_test_executions_status_started', 'test_executions', ['status', 'started_at'])
    op.create_index('idx_test_executions_suite_status', 'test_executions', ['test_suite_id', 'status'])
    op.create_index('idx_test_executions_env_status', 'test_executions', ['environment_id', 'status'])
    op.create_index('idx_test_executions_triggered_created', 'test_executions', ['triggered_by', 'created_at'])

    # Create indexes for test results performance
    op.create_index('idx_test_results_execution_status', 'test_results', ['execution_id', 'status'])
    op.create_index('idx_test_results_case_status', 'test_results', ['test_case_name', 'status'])
    op.create_index('idx_test_results_status_created', 'test_results', ['status', 'created_at'])

    # Create indexes for test metrics performance
    op.create_index('idx_test_metrics_execution_name', 'test_metrics', ['execution_id', 'metric_name'])
    op.create_index('idx_test_metrics_name_timestamp', 'test_metrics', ['metric_name', 'timestamp'])
    op.create_index('idx_test_metrics_type_timestamp', 'test_metrics', ['metric_type', 'timestamp'])

    # Create indexes for test coverage
    op.create_index('idx_test_coverage_execution_file', 'test_coverage', ['execution_id', 'file_path'])
    op.create_index('idx_test_coverage_file_type', 'test_coverage', ['file_path', 'coverage_type'])

    # Create indexes for audit events tracking (if present in audit tables)
    try:
        # Check if audit events table exists and create index
        op.create_index('idx_audit_events_timestamp', 'audit_events', ['timestamp'])
        op.create_index('idx_audit_events_event_type', 'audit_events', ['event_type', 'timestamp'])
    except Exception:
        # Table might not exist yet, skip for now
        pass


def downgrade():
    """Remove performance indexes."""

    # Drop indexes for tasks table
    op.drop_index('idx_forge_tasks_status_created', 'forge_tasks')
    op.drop_index('idx_forge_tasks_updated_at', 'forge_tasks')
    op.drop_index('idx_forge_tasks_status_updated', 'forge_tasks')

    # Drop indexes for forge_runs table
    op.drop_index('idx_forge_runs_task_status', 'forge_runs')
    op.drop_index('idx_forge_runs_status_created', 'forge_runs')
    op.drop_index('idx_forge_runs_thread_id_status', 'forge_runs')

    # Drop indexes for connector runs
    op.drop_index('idx_connector_runs_task_status', 'forge_connector_runs')
    op.drop_index('idx_connector_runs_connector_stage', 'forge_connector_runs')
    op.drop_index('idx_connector_runs_status_created', 'forge_connector_runs')

    # Drop indexes for LangGraph checkpoints
    op.drop_index('idx_checkpoints_thread_created', 'forge_langgraph_checkpoints')

    # Drop indexes for monitoring tables
    op.drop_index('idx_monitoring_metrics_type_status', 'monitoring_metrics')
    op.drop_index('idx_monitoring_metrics_name_measured', 'monitoring_metrics')
    op.drop_index('idx_monitoring_metrics_status_measured', 'monitoring_metrics')

    # Drop indexes for alert tables
    op.drop_index('idx_alerts_type_severity', 'monitoring_alerts')
    op.drop_index('idx_alerts_resolved_created', 'monitoring_alerts')
    op.drop_index('idx_alerts_severity_created', 'monitoring_alerts')

    # Drop indexes for compliance checks
    op.drop_index('idx_compliance_type_compliant', 'compliance_checks')
    op.drop_index('idx_compliance_file_checked', 'compliance_checks')
    op.drop_index('idx_compliance_compliant_checked', 'compliance_checks')

    # Drop indexes for test execution
    op.drop_index('idx_test_executions_status_started', 'test_executions')
    op.drop_index('idx_test_executions_suite_status', 'test_executions')
    op.drop_index('idx_test_executions_env_status', 'test_executions')
    op.drop_index('idx_test_executions_triggered_created', 'test_executions')

    # Drop indexes for test results
    op.drop_index('idx_test_results_execution_status', 'test_results')
    op.drop_index('idx_test_results_case_status', 'test_results')
    op.drop_index('idx_test_results_status_created', 'test_results')

    # Drop indexes for test metrics
    op.drop_index('idx_test_metrics_execution_name', 'test_metrics')
    op.drop_index('idx_test_metrics_name_timestamp', 'test_metrics')
    op.drop_index('idx_test_metrics_type_timestamp', 'test_metrics')

    # Drop indexes for test coverage
    op.drop_index('idx_test_coverage_execution_file', 'test_coverage')
    op.drop_index('idx_test_coverage_file_type', 'test_coverage')

    # Drop audit indexes if they exist
    try:
        op.drop_index('idx_audit_events_timestamp', 'audit_events')
        op.drop_index('idx_audit_events_event_type', 'audit_events')
    except Exception:
        # Index might not exist, skip
        pass