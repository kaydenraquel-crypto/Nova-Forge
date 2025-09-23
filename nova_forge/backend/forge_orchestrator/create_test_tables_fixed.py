#!/usr/bin/env python3
"""Create test orchestration tables manually."""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import create_engine
from sqlmodel import SQLModel

# Import models directly to avoid import issues
try:
    from testing.models import (
        TestSuiteModel, TestEnvironmentModel, TestExecutionModel,
        TestResultModel, TestReportModel, TestMetricsModel, TestCoverageModel
    )
    print("Test models imported successfully")
except ImportError as e:
    print(f"Failed to import test models: {e}")
    sys.exit(1)

def create_tables():
    """Create all tables."""
    # Use SQLite database file
    database_url = "sqlite:///nova_forge.db"
    engine = create_engine(database_url, echo=True)

    print("Creating test orchestration tables...")
    SQLModel.metadata.create_all(engine)
    print("Test orchestration tables created successfully!")

if __name__ == "__main__":
    create_tables()