#!/usr/bin/env python3
"""Simple test for test orchestration tables."""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import datetime

def test_database_tables():
    """Test that the test orchestration tables exist and work."""

    print("Testing test orchestration database tables...")

    # Connect to database
    database_url = "sqlite:///nova_forge.db"
    engine = create_engine(database_url)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # Test 1: Insert a test suite
        print("1. Testing test suite insertion...")
        suite_query = text("""
            INSERT INTO test_suites (name, description, tags, configuration, test_cases,
                                   parallel_execution, timeout_seconds, retry_count,
                                   created_at, updated_at)
            VALUES (:name, :description, :tags, :configuration, :test_cases,
                   :parallel_execution, :timeout_seconds, :retry_count,
                   :created_at, :updated_at)
        """)

        result = session.execute(suite_query, {
            'name': 'Integration Test Suite',
            'description': 'Test suite for integration testing',
            'tags': '["integration", "test"]',
            'configuration': '{"test_mode": "integration"}',
            'test_cases': '["test_example.py"]',
            'parallel_execution': False,
            'timeout_seconds': 300,
            'retry_count': 0,
            'created_at': datetime.datetime.now(datetime.timezone.utc),
            'updated_at': datetime.datetime.now(datetime.timezone.utc)
        })
        suite_id = result.lastrowid
        print(f"   [OK] Test suite created with ID: {suite_id}")

        # Test 2: Query the test suite
        print("2. Testing test suite query...")
        query_result = session.execute(
            text("SELECT * FROM test_suites WHERE id = :id"),
            {'id': suite_id}
        ).fetchone()
        if query_result:
            print(f"   [OK] Test suite found: {query_result[1]}")  # name is second column

        # Test 3: Insert a test environment
        print("3. Testing test environment insertion...")
        env_query = text("""
            INSERT INTO test_environments (name, environment_type, configuration, status,
                                         resource_limits, metadata, created_at, updated_at)
            VALUES (:name, :environment_type, :configuration, :status,
                   :resource_limits, :metadata, :created_at, :updated_at)
        """)

        result = session.execute(env_query, {
            'name': 'Test Environment',
            'environment_type': 'docker',
            'configuration': '{"image": "test:latest"}',
            'status': 'active',
            'resource_limits': '{"memory": "512M"}',
            'metadata': '{"created_by": "integration_test"}',
            'created_at': datetime.datetime.now(datetime.timezone.utc),
            'updated_at': datetime.datetime.now(datetime.timezone.utc)
        })
        env_id = result.lastrowid
        print(f"   [OK] Test environment created with ID: {env_id}")

        # Test 4: Insert a test execution
        print("4. Testing test execution insertion...")
        exec_query = text("""
            INSERT INTO test_executions (execution_id, test_suite_id, environment_id, status,
                                       configuration, parameters, tags, retry_attempt,
                                       triggered_by, metadata, created_at)
            VALUES (:execution_id, :test_suite_id, :environment_id, :status,
                   :configuration, :parameters, :tags, :retry_attempt,
                   :triggered_by, :metadata, :created_at)
        """)

        execution_id = "test-exec-001"
        session.execute(exec_query, {
            'execution_id': execution_id,
            'test_suite_id': suite_id,
            'environment_id': env_id,
            'status': 'pending',
            'configuration': '{"test_mode": "integration"}',
            'parameters': '{"verbose": true}',
            'tags': '["automated"]',
            'retry_attempt': 0,
            'triggered_by': 'integration_test',
            'metadata': '{"test_run": "integration"}',
            'created_at': datetime.datetime.now(datetime.timezone.utc)
        })
        print(f"   [OK] Test execution created with ID: {execution_id}")

        # Test 5: Insert a test result
        print("5. Testing test result insertion...")
        result_query = text("""
            INSERT INTO test_results (execution_id, test_case_name, test_case_path, status,
                                    duration_seconds, output, assertions, metrics, artifacts,
                                    tags, retry_attempt, created_at)
            VALUES (:execution_id, :test_case_name, :test_case_path, :status,
                   :duration_seconds, :output, :assertions, :metrics, :artifacts,
                   :tags, :retry_attempt, :created_at)
        """)

        session.execute(result_query, {
            'execution_id': execution_id,
            'test_case_name': 'test_example',
            'test_case_path': 'test_example.py::test_example',
            'status': 'passed',
            'duration_seconds': 1.5,
            'output': 'Test passed successfully',
            'assertions': '[]',
            'metrics': '{"execution_time": 1.5}',
            'artifacts': '[]',
            'tags': '[]',
            'retry_attempt': 0,
            'created_at': datetime.datetime.now(datetime.timezone.utc)
        })
        print("   [OK] Test result created")

        # Test 6: Query execution with results
        print("6. Testing joined query...")
        join_query = text("""
            SELECT
                e.execution_id,
                s.name as suite_name,
                e.status as execution_status,
                COUNT(r.id) as result_count
            FROM test_executions e
            JOIN test_suites s ON e.test_suite_id = s.id
            LEFT JOIN test_results r ON e.execution_id = r.execution_id
            WHERE e.execution_id = :execution_id
            GROUP BY e.execution_id, s.name, e.status
        """)

        result = session.execute(join_query, {'execution_id': execution_id}).fetchone()
        if result:
            print(f"   [OK] Execution {result[0]} for suite '{result[1]}' has {result[3]} result(s)")

        session.commit()
        print("\n[SUCCESS] All database tests passed!")
        return True

    except Exception as e:
        session.rollback()
        print(f"\n[ERROR] Database test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        session.close()

if __name__ == "__main__":
    success = test_database_tables()
    sys.exit(0 if success else 1)