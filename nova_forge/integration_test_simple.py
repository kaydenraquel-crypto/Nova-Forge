#!/usr/bin/env python3
"""
Simplified Integration Testing Suite for Nova Forge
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

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class IntegrationTestResults:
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
    def __init__(self):
        self.results = IntegrationTestResults()

    async def run_all_tests(self) -> IntegrationTestResults:
        logger.info("Starting Nova Forge integration tests...")

        # Test service structure
        await self.test_service_structure()
        await self.test_database_files()
        await self.test_redis_configuration()
        await self.test_connector_modules()
        await self.test_authentication_modules()
        await self.test_infrastructure_config()

        return self.results

    async def test_service_structure(self):
        """Test service structure and key files"""

        # Test 1: Backend structure
        try:
            backend_path = Path(__file__).parent / "backend" / "forge_orchestrator"
            if backend_path.exists():
                key_modules = ["app.py", "persistence", "auth", "cache", "connectors"]
                found_modules = []

                for module in key_modules:
                    module_path = backend_path / module
                    if module_path.exists():
                        found_modules.append(module)

                if len(found_modules) >= 3:
                    self.results.add_result("backend_structure", True, f"Found {len(found_modules)} key modules")
                else:
                    self.results.add_result("backend_structure", False, f"Missing modules: {set(key_modules) - set(found_modules)}")
            else:
                self.results.add_result("backend_structure", False, "Backend directory not found")
        except Exception as e:
            self.results.add_result("backend_structure", False, error=e)

        # Test 2: API routes
        try:
            api_path = Path(__file__).parent / "backend" / "forge_orchestrator" / "api"
            if api_path.exists():
                api_files = list(api_path.glob("*.py"))
                if api_files:
                    self.results.add_result("api_routes", True, f"Found {len(api_files)} API modules")
                else:
                    self.results.add_result("api_routes", False, "No API modules found")
            else:
                self.results.add_result("api_routes", False, "API directory not found")
        except Exception as e:
            self.results.add_result("api_routes", False, error=e)

    async def test_database_files(self):
        """Test database configuration and files"""

        # Test 1: Database files
        try:
            db_files = list(Path(__file__).parent.glob("*.db"))
            if db_files:
                self.results.add_result("database_files", True, f"Found {len(db_files)} database files")
            else:
                self.results.add_result("database_files", False, "No database files found")
        except Exception as e:
            self.results.add_result("database_files", False, error=e)

        # Test 2: Migration scripts
        try:
            migrations_path = Path(__file__).parent / "backend" / "forge_orchestrator" / "alembic"
            if migrations_path.exists():
                version_files = list((migrations_path / "versions").glob("*.py"))
                if version_files:
                    self.results.add_result("database_migrations", True, f"Found {len(version_files)} migration files")
                else:
                    self.results.add_result("database_migrations", False, "No migration files found")
            else:
                self.results.add_result("database_migrations", False, "Migrations directory not found")
        except Exception as e:
            self.results.add_result("database_migrations", False, error=e)

    async def test_redis_configuration(self):
        """Test Redis configuration"""

        # Test 1: Redis client module
        try:
            redis_path = Path(__file__).parent / "backend" / "forge_orchestrator" / "cache" / "redis_client.py"
            if redis_path.exists():
                with open(redis_path, 'r') as f:
                    content = f.read()
                if "RedisManager" in content and "pub" in content.lower():
                    self.results.add_result("redis_modules", True, "Redis client with pub/sub support found")
                else:
                    self.results.add_result("redis_modules", False, "Redis client lacks expected features")
            else:
                self.results.add_result("redis_modules", False, "Redis client module not found")
        except Exception as e:
            self.results.add_result("redis_modules", False, error=e)

        # Test 2: Event system
        try:
            event_files = list(Path(__file__).parent.glob("**/event_*.py", recursive=True))
            if event_files:
                self.results.add_result("event_system", True, f"Found {len(event_files)} event modules")
            else:
                self.results.add_result("event_system", False, "No event system modules found")
        except Exception as e:
            self.results.add_result("event_system", False, error=e)

    async def test_connector_modules(self):
        """Test AI connector modules"""

        # Test 1: Connector directory
        try:
            connectors_path = Path(__file__).parent / "connectors"
            if connectors_path.exists():
                agent_files = list((connectors_path / "agents").glob("*_connector.py"))
                if agent_files:
                    connector_names = [f.stem for f in agent_files]
                    self.results.add_result("ai_connectors", True, f"Found connectors: {', '.join(connector_names)}")
                else:
                    self.results.add_result("ai_connectors", False, "No AI connector files found")
            else:
                self.results.add_result("ai_connectors", False, "Connectors directory not found")
        except Exception as e:
            self.results.add_result("ai_connectors", False, error=e)

        # Test 2: MCP protocol support
        try:
            mcp_path = Path(__file__).parent / "connectors" / "mcp"
            if mcp_path.exists():
                mcp_files = list(mcp_path.glob("*.py"))
                if mcp_files:
                    self.results.add_result("mcp_protocol", True, f"Found {len(mcp_files)} MCP modules")
                else:
                    self.results.add_result("mcp_protocol", False, "No MCP modules found")
            else:
                self.results.add_result("mcp_protocol", False, "MCP directory not found")
        except Exception as e:
            self.results.add_result("mcp_protocol", False, error=e)

    async def test_authentication_modules(self):
        """Test authentication and authorization"""

        # Test 1: Auth modules
        try:
            auth_path = Path(__file__).parent / "backend" / "forge_orchestrator" / "auth"
            if auth_path.exists():
                auth_files = list(auth_path.glob("*.py"))
                auth_modules = [f.stem for f in auth_files if f.stem != "__init__"]

                required_modules = ["jwt_handler", "middleware", "models"]
                found_modules = [m for m in required_modules if m in auth_modules]

                if len(found_modules) >= 2:
                    self.results.add_result("auth_modules", True, f"Found auth modules: {', '.join(found_modules)}")
                else:
                    missing = set(required_modules) - set(found_modules)
                    self.results.add_result("auth_modules", False, f"Missing modules: {missing}")
            else:
                self.results.add_result("auth_modules", False, "Auth directory not found")
        except Exception as e:
            self.results.add_result("auth_modules", False, error=e)

    async def test_infrastructure_config(self):
        """Test infrastructure configuration"""

        # Test 1: Docker configuration
        try:
            docker_compose_path = Path(__file__).parent / "docker-compose.yml"
            if docker_compose_path.exists():
                with open(docker_compose_path, 'r') as f:
                    docker_content = f.read()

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

        # Test 2: Environment configuration
        try:
            env_files = list(Path(__file__).parent.glob(".env*"))
            if env_files:
                self.results.add_result("env_config", True, f"Found {len(env_files)} environment files")
            else:
                self.results.add_result("env_config", False, "No environment configuration files found")
        except Exception as e:
            self.results.add_result("env_config", False, error=e)

        # Test 3: Testing infrastructure
        try:
            tests_path = Path(__file__).parent / "tests"
            if tests_path.exists():
                test_files = list(tests_path.glob("**/*.py", recursive=True))
                if test_files:
                    self.results.add_result("test_infrastructure", True, f"Found {len(test_files)} test files")
                else:
                    self.results.add_result("test_infrastructure", False, "No test files found")
            else:
                self.results.add_result("test_infrastructure", False, "Tests directory not found")
        except Exception as e:
            self.results.add_result("test_infrastructure", False, error=e)

async def main():
    print("Nova Forge Integration Test Suite")
    print("=" * 50)

    tester = NovaForgeIntegrationTester()
    results = await tester.run_all_tests()

    # Generate report
    summary = results.get_summary()

    print("\nTEST RESULTS SUMMARY")
    print("=" * 30)
    print(f"Total Tests: {summary['total_tests']}")
    print(f"Passed: {summary['passed']}")
    print(f"Failed: {summary['failed']}")
    print(f"Success Rate: {summary['success_rate']:.1f}%")

    if summary['failed'] > 0:
        print("\nFAILED TESTS:")
        for test_name, result in summary['results'].items():
            if not result['passed']:
                error_msg = result.get('error', 'Unknown error')
                print(f"  - {test_name}: {error_msg}")

    print("\nDETAILED RESULTS:")
    for test_name, result in summary['results'].items():
        status = "PASS" if result['passed'] else "FAIL"
        details = result.get('details', '')
        print(f"  [{status}] {test_name}: {details}")

    # Save results to file
    output_file = "integration_test_results.json"
    with open(output_file, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\nResults saved to: {output_file}")
    return 0 if summary['failed'] == 0 else 1

if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nTest suite interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\nTest suite failed with error: {e}")
        sys.exit(1)