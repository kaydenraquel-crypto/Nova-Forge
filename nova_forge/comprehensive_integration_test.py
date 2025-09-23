#!/usr/bin/env python3
"""
Comprehensive Integration Testing Suite for Nova Forge

This script performs end-to-end integration testing of all Nova Forge components:
1. Service-to-Service Communication
2. Database Integration
3. Redis Event System
4. AI Agent Connectors
5. Authentication & Authorization
6. Infrastructure Components
"""

import asyncio
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

import httpx
import pytest
import redis
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class IntegrationTestResults:
    """Container for test results"""

    def __init__(self):
        self.results = {}
        self.total_tests = 0
        self.passed_tests = 0
        self.failed_tests = 0
        self.errors = []

    def add_result(self, test_name: str, passed: bool, details: str = "", error: Optional[Exception] = None):
        self.total_tests += 1
        if passed:
            self.passed_tests += 1
        else:
            self.failed_tests += 1
            if error:
                self.errors.append(f"{test_name}: {str(error)}")

        self.results[test_name] = {
            "passed": passed,
            "details": details,
            "error": str(error) if error else None,
            "timestamp": datetime.now().isoformat()
        }

    def get_summary(self) -> Dict[str, Any]:
        return {
            "total_tests": self.total_tests,
            "passed": self.passed_tests,
            "failed": self.failed_tests,
            "success_rate": (self.passed_tests / self.total_tests * 100) if self.total_tests > 0 else 0,
            "results": self.results,
            "errors": self.errors
        }

class NovaForgeIntegrationTester:
    """Main integration testing class"""

    def __init__(self):
        self.results = IntegrationTestResults()
        self.base_url = "http://localhost:8000"
        self.redis_url = "redis://localhost:6379/0"
        self.database_url = "sqlite:///nova_forge.db"

    async def run_all_tests(self) -> IntegrationTestResults:
        """Run all integration tests"""
        logger.info("Starting comprehensive Nova Forge integration tests...")

        # Test categories
        test_suites = [
            ("Service Communication", self.test_service_communication),
            ("Database Integration", self.test_database_integration),
            ("Redis Event System", self.test_redis_integration),
            ("AI Agent Connectors", self.test_ai_agent_integration),
            ("Authentication Flow", self.test_authentication_integration),
            ("Infrastructure", self.test_infrastructure_integration)
        ]

        for suite_name, test_function in test_suites:
            logger.info(f"\n=== Running {suite_name} Tests ===")
            try:
                await test_function()
            except Exception as e:
                logger.error(f"Test suite {suite_name} failed with error: {e}")
                self.results.add_result(f"{suite_name}_suite", False, error=e)

        return self.results

    async def test_service_communication(self):
        """Test API communication between services"""

        # Test 1: Health Check Endpoint
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/health", timeout=10.0)
                if response.status_code == 200:
                    data = response.json()
                    self.results.add_result(
                        "health_endpoint",
                        True,
                        f"Health check returned: {data.get('status', 'unknown')}"
                    )
                else:
                    self.results.add_result(
                        "health_endpoint",
                        False,
                        f"Health check failed with status {response.status_code}"
                    )
        except Exception as e:
            self.results.add_result("health_endpoint", False, error=e)

        # Test 2: Task API Endpoints
        try:
            async with httpx.AsyncClient() as client:
                # Create a task
                task_data = {
                    "task_id": f"integration-test-{uuid.uuid4()}",
                    "description": "Integration test task",
                    "required_capabilities": ["planning"],
                    "metadata": {"test": True}
                }

                create_response = await client.post(
                    f"{self.base_url}/tasks",
                    json=task_data,
                    timeout=10.0
                )

                if create_response.status_code == 201:
                    self.results.add_result("task_creation", True, "Task created successfully")

                    # List tasks
                    list_response = await client.get(f"{self.base_url}/tasks", timeout=10.0)
                    if list_response.status_code == 200:
                        tasks = list_response.json()
                        task_ids = [task.get("task_id") for task in tasks]
                        if task_data["task_id"] in task_ids:
                            self.results.add_result("task_listing", True, "Task found in list")
                        else:
                            self.results.add_result("task_listing", False, "Created task not found in list")
                    else:
                        self.results.add_result("task_listing", False, f"List failed with status {list_response.status_code}")
                else:
                    self.results.add_result("task_creation", False, f"Create failed with status {create_response.status_code}")

        except Exception as e:
            self.results.add_result("task_api", False, error=e)

        # Test 3: Connector Endpoints
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/connectors", timeout=10.0)
                if response.status_code == 200:
                    connectors = response.json()
                    self.results.add_result(
                        "connector_listing",
                        True,
                        f"Found {len(connectors)} connectors"
                    )
                else:
                    self.results.add_result("connector_listing", False, f"Failed with status {response.status_code}")
        except Exception as e:
            self.results.add_result("connector_listing", False, error=e)

    async def test_database_integration(self):
        """Test database connectivity and operations"""

        # Test 1: Database Connection
        try:
            engine = create_engine(self.database_url)
            with Session(engine) as session:
                result = session.execute(text("SELECT 1")).scalar()
                if result == 1:
                    self.results.add_result("database_connection", True, "Database connection successful")
                else:
                    self.results.add_result("database_connection", False, "Database query failed")
        except Exception as e:
            self.results.add_result("database_connection", False, error=e)

        # Test 2: Table Existence Check
        try:
            engine = create_engine(self.database_url)
            with Session(engine) as session:
                # Check for key tables
                tables_to_check = ["tasks", "connectors", "forge_runs"]
                existing_tables = []

                for table in tables_to_check:
                    try:
                        result = session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
                        existing_tables.append(table)
                    except:
                        pass  # Table doesn't exist

                if existing_tables:
                    self.results.add_result(
                        "database_tables",
                        True,
                        f"Found tables: {', '.join(existing_tables)}"
                    )
                else:
                    self.results.add_result("database_tables", False, "No expected tables found")
        except Exception as e:
            self.results.add_result("database_tables", False, error=e)

        # Test 3: Database Transaction Handling
        try:
            engine = create_engine(self.database_url)
            with Session(engine) as session:
                # Test transaction rollback
                session.begin()
                try:
                    # Simulate a transaction that should rollback
                    session.execute(text("CREATE TEMPORARY TABLE test_rollback (id INTEGER)"))
                    session.execute(text("INSERT INTO test_rollback VALUES (1)"))
                    session.rollback()
                    self.results.add_result("database_transactions", True, "Transaction rollback successful")
                except Exception as rollback_error:
                    session.rollback()
                    self.results.add_result("database_transactions", False, error=rollback_error)
        except Exception as e:
            self.results.add_result("database_transactions", False, error=e)

    async def test_redis_integration(self):
        """Test Redis connectivity and pub/sub functionality"""

        # Test 1: Redis Connection
        try:
            r = redis.from_url(self.redis_url)
            r.ping()
            self.results.add_result("redis_connection", True, "Redis connection successful")
        except Exception as e:
            self.results.add_result("redis_connection", False, error=e)
            return  # Skip other Redis tests if connection fails

        # Test 2: Basic Redis Operations
        try:
            r = redis.from_url(self.redis_url)
            test_key = f"integration_test_{uuid.uuid4()}"
            test_value = "integration_test_value"

            # Set and get
            r.set(test_key, test_value)
            retrieved_value = r.get(test_key)

            if retrieved_value and retrieved_value.decode() == test_value:
                self.results.add_result("redis_operations", True, "Redis set/get operations successful")
            else:
                self.results.add_result("redis_operations", False, "Redis set/get operations failed")

            # Clean up
            r.delete(test_key)
        except Exception as e:
            self.results.add_result("redis_operations", False, error=e)

        # Test 3: Pub/Sub Messaging
        try:
            r = redis.from_url(self.redis_url)
            channel = f"test_channel_{uuid.uuid4()}"
            test_message = json.dumps({"type": "test", "data": "integration_test"})

            # Subscribe to channel
            pubsub = r.pubsub()
            pubsub.subscribe(channel)

            # Publish message
            r.publish(channel, test_message)

            # Check for message (with timeout)
            message_received = False
            for _ in range(5):  # Wait up to 5 seconds
                message = pubsub.get_message(timeout=1.0)
                if message and message['type'] == 'message':
                    received_data = json.loads(message['data'])
                    if received_data.get('type') == 'test':
                        message_received = True
                        break

            pubsub.close()

            if message_received:
                self.results.add_result("redis_pubsub", True, "Redis pub/sub messaging successful")
            else:
                self.results.add_result("redis_pubsub", False, "Redis pub/sub messaging failed")

        except Exception as e:
            self.results.add_result("redis_pubsub", False, error=e)

    async def test_ai_agent_integration(self):
        """Test AI agent connector integrations"""

        # Test 1: Connector Registry
        try:
            # Check if connector modules can be imported
            connectors_found = []
            connector_modules = [
                "claude_connector",
                "codex_connector",
                "gemini_connector",
                "cursor_connector"
            ]

            for module in connector_modules:
                try:
                    # Add path to Nova Forge connectors
                    sys.path.insert(0, str(Path(__file__).parent / "connectors" / "agents"))
                    __import__(module)
                    connectors_found.append(module)
                except ImportError:
                    pass

            if connectors_found:
                self.results.add_result(
                    "ai_connector_modules",
                    True,
                    f"Found connectors: {', '.join(connectors_found)}"
                )
            else:
                self.results.add_result("ai_connector_modules", False, "No AI connector modules found")

        except Exception as e:
            self.results.add_result("ai_connector_modules", False, error=e)

        # Test 2: MCP Protocol Support
        try:
            # Check if MCP core modules exist
            mcp_path = Path(__file__).parent / "connectors" / "mcp"
            if mcp_path.exists():
                mcp_files = list(mcp_path.glob("*.py"))
                if mcp_files:
                    self.results.add_result(
                        "mcp_protocol",
                        True,
                        f"Found {len(mcp_files)} MCP modules"
                    )
                else:
                    self.results.add_result("mcp_protocol", False, "No MCP modules found")
            else:
                self.results.add_result("mcp_protocol", False, "MCP directory not found")
        except Exception as e:
            self.results.add_result("mcp_protocol", False, error=e)

        # Test 3: Connector Health Check
        try:
            async with httpx.AsyncClient() as client:
                # Try to get connector status
                response = await client.get(f"{self.base_url}/connectors/status", timeout=10.0)
                if response.status_code == 200:
                    status_data = response.json()
                    self.results.add_result(
                        "connector_health",
                        True,
                        f"Connector status retrieved: {len(status_data)} connectors"
                    )
                elif response.status_code == 404:
                    self.results.add_result("connector_health", False, "Connector status endpoint not found")
                else:
                    self.results.add_result("connector_health", False, f"Status check failed: {response.status_code}")
        except Exception as e:
            self.results.add_result("connector_health", False, error=e)

    async def test_authentication_integration(self):
        """Test authentication and authorization flows"""

        # Test 1: JWT Handler
        try:
            # Check if JWT modules exist
            jwt_path = Path(__file__).parent / "backend" / "forge_orchestrator" / "auth"
            if jwt_path.exists():
                jwt_files = list(jwt_path.glob("*.py"))
                jwt_modules = [f.stem for f in jwt_files if f.stem != "__init__"]

                if "jwt_handler" in jwt_modules:
                    self.results.add_result("jwt_handler", True, "JWT handler module found")
                else:
                    self.results.add_result("jwt_handler", False, "JWT handler module not found")

                if "middleware" in jwt_modules:
                    self.results.add_result("auth_middleware", True, "Auth middleware module found")
                else:
                    self.results.add_result("auth_middleware", False, "Auth middleware module not found")
            else:
                self.results.add_result("auth_modules", False, "Auth directory not found")
        except Exception as e:
            self.results.add_result("auth_modules", False, error=e)

        # Test 2: Protected Endpoint Access
        try:
            async with httpx.AsyncClient() as client:
                # Try to access a protected endpoint without auth
                response = await client.get(f"{self.base_url}/protected/status", timeout=10.0)
                if response.status_code == 401:
                    self.results.add_result("auth_protection", True, "Protected endpoint properly secured")
                elif response.status_code == 404:
                    self.results.add_result("auth_protection", False, "Protected endpoint not found")
                else:
                    self.results.add_result("auth_protection", False, f"Unexpected status: {response.status_code}")
        except Exception as e:
            self.results.add_result("auth_protection", False, error=e)

    async def test_infrastructure_integration(self):
        """Test infrastructure components and deployment readiness"""

        # Test 1: Docker Configuration
        try:
            docker_compose_path = Path(__file__).parent / "docker-compose.yml"
            if docker_compose_path.exists():
                with open(docker_compose_path, 'r') as f:
                    docker_content = f.read()

                # Check for required services
                required_services = ["postgres", "redis", "backend", "frontend"]
                found_services = [svc for svc in required_services if svc in docker_content]

                if len(found_services) == len(required_services):
                    self.results.add_result("docker_config", True, "All required Docker services configured")
                else:
                    missing = set(required_services) - set(found_services)
                    self.results.add_result("docker_config", False, f"Missing services: {missing}")
            else:
                self.results.add_result("docker_config", False, "docker-compose.yml not found")
        except Exception as e:
            self.results.add_result("docker_config", False, error=e)

        # Test 2: Environment Configuration
        try:
            env_example_path = Path(__file__).parent / ".env.example"
            if env_example_path.exists():
                with open(env_example_path, 'r') as f:
                    env_content = f.read()

                # Check for critical environment variables
                required_vars = [
                    "FORGE_DATABASE_URL",
                    "FORGE_REDIS_URL",
                    "FORGE_SECRET_KEY"
                ]
                found_vars = [var for var in required_vars if var in env_content]

                if len(found_vars) >= 2:  # At least 2 critical vars
                    self.results.add_result("env_config", True, f"Found {len(found_vars)} critical env vars")
                else:
                    self.results.add_result("env_config", False, "Missing critical environment variables")
            else:
                self.results.add_result("env_config", False, ".env.example not found")
        except Exception as e:
            self.results.add_result("env_config", False, error=e)

        # Test 3: Migration Scripts
        try:
            migrations_path = Path(__file__).parent / "backend" / "forge_orchestrator" / "alembic"
            if migrations_path.exists():
                migration_files = list(migrations_path.glob("versions/*.py"))
                if migration_files:
                    self.results.add_result(
                        "database_migrations",
                        True,
                        f"Found {len(migration_files)} migration files"
                    )
                else:
                    self.results.add_result("database_migrations", False, "No migration files found")
            else:
                self.results.add_result("database_migrations", False, "Migrations directory not found")
        except Exception as e:
            self.results.add_result("database_migrations", False, error=e)

async def main():
    """Main test runner function"""
    print("🚀 Nova Forge Comprehensive Integration Test Suite")
    print("=" * 60)

    tester = NovaForgeIntegrationTester()
    results = await tester.run_all_tests()

    # Generate report
    summary = results.get_summary()

    print("\n" + "=" * 60)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 60)
    print(f"Total Tests: {summary['total_tests']}")
    print(f"Passed: {summary['passed']} ✅")
    print(f"Failed: {summary['failed']} ❌")
    print(f"Success Rate: {summary['success_rate']:.1f}%")

    if summary['failed'] > 0:
        print("\n❌ FAILED TESTS:")
        for test_name, result in summary['results'].items():
            if not result['passed']:
                print(f"  - {test_name}: {result.get('error', 'Unknown error')}")

    print("\n📝 DETAILED RESULTS:")
    for test_name, result in summary['results'].items():
        status = "✅" if result['passed'] else "❌"
        details = result.get('details', '')
        print(f"  {status} {test_name}: {details}")

    # Save results to file
    output_file = "integration_test_results.json"
    with open(output_file, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\n💾 Results saved to: {output_file}")

    # Return exit code based on success
    return 0 if summary['failed'] == 0 else 1

if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n⚠️  Test suite interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test suite failed with error: {e}")
        sys.exit(1)