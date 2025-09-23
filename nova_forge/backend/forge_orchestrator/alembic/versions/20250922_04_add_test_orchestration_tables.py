"""Add test orchestration tables

Revision ID: 20250922_04_test_orchestration
Revises: 20250922_03_add_monitoring_tables
Create Date: 2025-09-22 15:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '20250922_04_test_orchestration'
down_revision = '20250922_03_add_monitoring_tables'
branch_labels = None
depends_on = None


def upgrade():
    # Create test suites table
    op.create_table(
        'test_suites',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('tags', sa.JSON(), nullable=False),
        sa.Column('configuration', sa.JSON(), nullable=False),
        sa.Column('test_cases', sa.JSON(), nullable=False),
        sa.Column('parallel_execution', sa.Boolean(), nullable=False),
        sa.Column('timeout_seconds', sa.Integer(), nullable=False),
        sa.Column('retry_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_test_suites_name'), 'test_suites', ['name'], unique=False)

    # Create test environments table
    op.create_table(
        'test_environments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('environment_type', sa.String(), nullable=False),
        sa.Column('configuration', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('resource_limits', sa.JSON(), nullable=False),
        sa.Column('health_check_url', sa.String(), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('destroyed_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_test_environments_name'), 'test_environments', ['name'], unique=False)
    op.create_index(op.f('ix_test_environments_environment_type'), 'test_environments', ['environment_type'], unique=False)
    op.create_index(op.f('ix_test_environments_status'), 'test_environments', ['status'], unique=False)

    # Create test executions table
    op.create_table(
        'test_executions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('execution_id', sa.String(), nullable=False),
        sa.Column('test_suite_id', sa.Integer(), nullable=False),
        sa.Column('environment_id', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('duration_seconds', sa.Float(), nullable=True),
        sa.Column('configuration', sa.JSON(), nullable=False),
        sa.Column('parameters', sa.JSON(), nullable=False),
        sa.Column('tags', sa.JSON(), nullable=False),
        sa.Column('retry_attempt', sa.Integer(), nullable=False),
        sa.Column('parent_execution_id', sa.String(), nullable=True),
        sa.Column('triggered_by', sa.String(), nullable=False),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['test_suite_id'], ['test_suites.id'], ),
        sa.ForeignKeyConstraint(['environment_id'], ['test_environments.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('execution_id')
    )
    op.create_index(op.f('ix_test_executions_execution_id'), 'test_executions', ['execution_id'], unique=False)
    op.create_index(op.f('ix_test_executions_test_suite_id'), 'test_executions', ['test_suite_id'], unique=False)
    op.create_index(op.f('ix_test_executions_environment_id'), 'test_executions', ['environment_id'], unique=False)
    op.create_index(op.f('ix_test_executions_status'), 'test_executions', ['status'], unique=False)
    op.create_index(op.f('ix_test_executions_parent_execution_id'), 'test_executions', ['parent_execution_id'], unique=False)

    # Create test results table
    op.create_table(
        'test_results',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('execution_id', sa.String(), nullable=False),
        sa.Column('test_case_name', sa.String(), nullable=False),
        sa.Column('test_case_path', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('duration_seconds', sa.Float(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('stack_trace', sa.Text(), nullable=True),
        sa.Column('output', sa.Text(), nullable=True),
        sa.Column('assertions', sa.JSON(), nullable=False),
        sa.Column('metrics', sa.JSON(), nullable=False),
        sa.Column('artifacts', sa.JSON(), nullable=False),
        sa.Column('tags', sa.JSON(), nullable=False),
        sa.Column('retry_attempt', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['execution_id'], ['test_executions.execution_id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_test_results_execution_id'), 'test_results', ['execution_id'], unique=False)
    op.create_index(op.f('ix_test_results_test_case_name'), 'test_results', ['test_case_name'], unique=False)
    op.create_index(op.f('ix_test_results_status'), 'test_results', ['status'], unique=False)

    # Create test reports table
    op.create_table(
        'test_reports',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('execution_id', sa.String(), nullable=False),
        sa.Column('report_type', sa.String(), nullable=False),
        sa.Column('format', sa.String(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('file_path', sa.String(), nullable=True),
        sa.Column('size_bytes', sa.Integer(), nullable=True),
        sa.Column('checksum', sa.String(), nullable=True),
        sa.Column('metrics', sa.JSON(), nullable=False),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['execution_id'], ['test_executions.execution_id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_test_reports_execution_id'), 'test_reports', ['execution_id'], unique=False)
    op.create_index(op.f('ix_test_reports_report_type'), 'test_reports', ['report_type'], unique=False)

    # Create test metrics table
    op.create_table(
        'test_metrics',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('execution_id', sa.String(), nullable=False),
        sa.Column('metric_name', sa.String(), nullable=False),
        sa.Column('metric_value', sa.Float(), nullable=False),
        sa.Column('metric_unit', sa.String(), nullable=False),
        sa.Column('metric_type', sa.String(), nullable=False),
        sa.Column('dimensions', sa.JSON(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['execution_id'], ['test_executions.execution_id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_test_metrics_execution_id'), 'test_metrics', ['execution_id'], unique=False)
    op.create_index(op.f('ix_test_metrics_metric_name'), 'test_metrics', ['metric_name'], unique=False)
    op.create_index(op.f('ix_test_metrics_metric_type'), 'test_metrics', ['metric_type'], unique=False)
    op.create_index(op.f('ix_test_metrics_timestamp'), 'test_metrics', ['timestamp'], unique=False)

    # Create test coverage table
    op.create_table(
        'test_coverage',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('execution_id', sa.String(), nullable=False),
        sa.Column('file_path', sa.String(), nullable=False),
        sa.Column('coverage_type', sa.String(), nullable=False),
        sa.Column('total_items', sa.Integer(), nullable=False),
        sa.Column('covered_items', sa.Integer(), nullable=False),
        sa.Column('coverage_percentage', sa.Float(), nullable=False),
        sa.Column('uncovered_lines', sa.JSON(), nullable=False),
        sa.Column('branch_coverage', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['execution_id'], ['test_executions.execution_id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_test_coverage_execution_id'), 'test_coverage', ['execution_id'], unique=False)
    op.create_index(op.f('ix_test_coverage_file_path'), 'test_coverage', ['file_path'], unique=False)
    op.create_index(op.f('ix_test_coverage_coverage_type'), 'test_coverage', ['coverage_type'], unique=False)


def downgrade():
    # Drop tables in reverse order
    op.drop_table('test_coverage')
    op.drop_table('test_metrics')
    op.drop_table('test_reports')
    op.drop_table('test_results')
    op.drop_table('test_executions')
    op.drop_table('test_environments')
    op.drop_table('test_suites')