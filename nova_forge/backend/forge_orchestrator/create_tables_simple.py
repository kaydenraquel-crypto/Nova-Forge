#!/usr/bin/env python3
"""Create test orchestration tables manually."""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, Text, JSON, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import datetime

Base = declarative_base()

class TestSuite(Base):
    __tablename__ = "test_suites"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, index=True)
    description = Column(String)
    tags = Column(JSON, nullable=False, default=list)
    configuration = Column(JSON, nullable=False, default=dict)
    test_cases = Column(JSON, nullable=False, default=list)
    parallel_execution = Column(Boolean, nullable=False, default=False)
    timeout_seconds = Column(Integer, nullable=False, default=3600)
    retry_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

class TestEnvironment(Base):
    __tablename__ = "test_environments"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, index=True)
    environment_type = Column(String, nullable=False, index=True)
    configuration = Column(JSON, nullable=False, default=dict)
    status = Column(String, nullable=False, default="creating", index=True)
    resource_limits = Column(JSON, nullable=False, default=dict)
    health_check_url = Column(String)
    env_metadata = Column("metadata", JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    destroyed_at = Column(DateTime)

class TestExecution(Base):
    __tablename__ = "test_executions"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String, nullable=False, unique=True, index=True)
    test_suite_id = Column(Integer, ForeignKey("test_suites.id"), nullable=False, index=True)
    environment_id = Column(Integer, ForeignKey("test_environments.id"), index=True)
    status = Column(String, nullable=False, default="pending", index=True)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_seconds = Column(Float)
    configuration = Column(JSON, nullable=False, default=dict)
    parameters = Column(JSON, nullable=False, default=dict)
    tags = Column(JSON, nullable=False, default=list)
    retry_attempt = Column(Integer, nullable=False, default=0)
    parent_execution_id = Column(String, index=True)
    triggered_by = Column(String, nullable=False, default="manual")
    env_metadata = Column("metadata", JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

class TestResult(Base):
    __tablename__ = "test_results"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String, ForeignKey("test_executions.execution_id"), nullable=False, index=True)
    test_case_name = Column(String, nullable=False, index=True)
    test_case_path = Column(String, nullable=False)
    status = Column(String, nullable=False, index=True)
    duration_seconds = Column(Float)
    error_message = Column(Text)
    stack_trace = Column(Text)
    output = Column(Text)
    assertions = Column(JSON, nullable=False, default=list)
    metrics = Column(JSON, nullable=False, default=dict)
    artifacts = Column(JSON, nullable=False, default=list)
    tags = Column(JSON, nullable=False, default=list)
    retry_attempt = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

class TestReport(Base):
    __tablename__ = "test_reports"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String, ForeignKey("test_executions.execution_id"), nullable=False, index=True)
    report_type = Column(String, nullable=False, default="summary", index=True)
    format = Column(String, nullable=False, default="json")
    content = Column(Text, nullable=False)
    file_path = Column(String)
    size_bytes = Column(Integer)
    checksum = Column(String)
    metrics = Column(JSON, nullable=False, default=dict)
    env_metadata = Column("metadata", JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

class TestMetrics(Base):
    __tablename__ = "test_metrics"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String, ForeignKey("test_executions.execution_id"), nullable=False, index=True)
    metric_name = Column(String, nullable=False, index=True)
    metric_value = Column(Float, nullable=False)
    metric_unit = Column(String, nullable=False)
    metric_type = Column(String, nullable=False, index=True)
    dimensions = Column(JSON, nullable=False, default=dict)
    timestamp = Column(DateTime, nullable=False, default=datetime.datetime.utcnow, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

class TestCoverage(Base):
    __tablename__ = "test_coverage"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String, ForeignKey("test_executions.execution_id"), nullable=False, index=True)
    file_path = Column(String, nullable=False, index=True)
    coverage_type = Column(String, nullable=False, default="line", index=True)
    total_items = Column(Integer, nullable=False)
    covered_items = Column(Integer, nullable=False)
    coverage_percentage = Column(Float, nullable=False)
    uncovered_lines = Column(JSON, nullable=False, default=list)
    branch_coverage = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

def create_tables():
    """Create all tables."""
    # Use SQLite database file
    database_url = "sqlite:///nova_forge.db"
    engine = create_engine(database_url, echo=True)

    print("Creating test orchestration tables...")
    Base.metadata.create_all(engine)
    print("Test orchestration tables created successfully!")

if __name__ == "__main__":
    create_tables()