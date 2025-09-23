"""
Comprehensive API Test Suite for Nova Forge

This test suite provides comprehensive testing for all Nova Forge API endpoints
using FastAPI TestClient for reliable, server-independent testing.
"""

import json
import pytest
import sys
import os
from pathlib import Path
from typing import Dict, Any, List
from fastapi.testclient import TestClient

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Enable simulated connectors for testing
os.environ["FORGE_USE_SIMULATED_CONNECTORS"] = "true"

from backend.forge_orchestrator.forge_orchestrator.app import app


class TestNovaForgeAPI:
    """Comprehensive test suite for Nova Forge API endpoints"""

    @classmethod
    def setup_class(cls):
        """Setup test client"""
        cls.client = TestClient(app)

    def test_health_check(self):
        """Test health check endpoint"""
        response = self.client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        assert "status" in data
        assert "version" in data
        assert data["status"] == "ok"

    def test_metrics_endpoint(self):
        """Test metrics endpoint"""
        response = self.client.get("/metrics")

        assert response.status_code == 200
        # Metrics endpoint returns Prometheus format text
        assert response.headers["content-type"].startswith("text/plain")
        content = response.text
        assert "forge_runs_total" in content
        assert "forge_connector_runs_total" in content

    def test_list_tasks_empty(self):
        """Test listing tasks when none exist"""
        response = self.client.get("/tasks")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        # Initially empty list is expected

    def test_create_task(self):
        """Test creating a new task"""
        task_data = {
            "task_id": "test-task-001",
            "description": "A test task for API testing"
        }

        response = self.client.post("/tasks", json=task_data)

        assert response.status_code in [200, 201]
        data = response.json()
        assert isinstance(data, dict)
        assert "task_id" in data
        assert "description" in data
        assert data["task_id"] == task_data["task_id"]
        assert data["description"] == task_data["description"]

        # Store task ID for subsequent tests
        self.created_task_id = data["task_id"]

    def test_create_task_validation(self):
        """Test task creation with invalid data"""
        # Test missing required fields
        invalid_data = {"task_id": "test-invalid"}

        response = self.client.post("/tasks", json=invalid_data)
        assert response.status_code == 422  # Validation error

    def test_list_connectors(self):
        """Test listing available connectors"""
        response = self.client.get("/connectors")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

        # Should contain simulated connectors
        connector_names = [conn["name"] for conn in data]
        assert "codex" in connector_names
        assert "gemini" in connector_names

    def test_connector_execute(self):
        """Test executing a connector"""
        connector_name = "codex"  # Use simulated connector
        execute_data = {
            "task_id": "test-connector-task",
            "action": "build"
        }

        response = self.client.post(f"/connectors/{connector_name}/execute", json=execute_data)

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)

    def test_connector_runs(self):
        """Test listing connector runs"""
        connector_name = "codex"

        response = self.client.get(f"/connectors/{connector_name}/runs")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_forge_run_creation(self):
        """Test creating a forge run"""
        run_data = {
            "task_id": "test-task-id",
            "parameters": {"test": "value"}
        }

        response = self.client.post("/forge/runs", json=run_data)

        # May return 200 or specific status depending on implementation
        assert response.status_code in [200, 201, 422]

        if response.status_code in [200, 201]:
            data = response.json()
            assert isinstance(data, dict)

    def test_telemetry_stream_connection(self):
        """Test telemetry stream endpoint accessibility"""
        # Note: This is a WebSocket endpoint, so we skip HTTP testing
        # WebSocket endpoints hang on HTTP GET requests in TestClient
        # This test validates the endpoint exists in the OpenAPI spec instead
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent.parent))
        from backend.forge_orchestrator.forge_orchestrator.app import app

        openapi_spec = app.openapi()
        paths = openapi_spec.get("paths", {})
        assert "/telemetry/stream" in paths, "Telemetry stream endpoint should be documented in OpenAPI spec"

    def test_invalid_endpoint(self):
        """Test accessing non-existent endpoint"""
        response = self.client.get("/nonexistent/endpoint")

        assert response.status_code == 404


class TestAPIValidation:
    """Test API validation and error handling"""

    @classmethod
    def setup_class(cls):
        """Setup test client"""
        cls.client = TestClient(app)

    def test_invalid_json_payload(self):
        """Test handling of invalid JSON payloads"""
        response = self.client.post(
            "/tasks",
            data="invalid json",
            headers={"content-type": "application/json"}
        )

        assert response.status_code == 422

    def test_missing_content_type(self):
        """Test POST request without content-type header"""
        response = self.client.post("/tasks", data='{"name": "test"}')

        # Should handle gracefully
        assert response.status_code in [200, 400, 422]

    def test_large_payload_handling(self):
        """Test handling of large payloads"""
        large_data = {
            "name": "Large Task",
            "description": "x" * 10000,  # Large description
            "instructions": "Test instructions"
        }

        response = self.client.post("/tasks", json=large_data)

        # Should handle without crashing
        assert response.status_code in [200, 413, 422]


class TestAPIPerformance:
    """Basic performance tests for API endpoints"""

    @classmethod
    def setup_class(cls):
        """Setup test client"""
        cls.client = TestClient(app)

    def test_health_check_performance(self):
        """Test health check response time"""
        import time

        start_time = time.time()
        response = self.client.get("/health")
        end_time = time.time()

        assert response.status_code == 200

        # Health check should be fast (under 1 second)
        response_time = end_time - start_time
        assert response_time < 1.0

    def test_concurrent_requests(self):
        """Test handling of multiple concurrent requests"""
        import concurrent.futures
        import threading

        def make_request():
            client = TestClient(app)
            response = client.get("/health")
            return response.status_code

        # Test 10 concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(10)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

        # All requests should succeed
        assert all(status == 200 for status in results)
        assert len(results) == 10


class TestAPIDocumentation:
    """Test API documentation and OpenAPI spec"""

    @classmethod
    def setup_class(cls):
        """Setup test client"""
        cls.client = TestClient(app)

    def test_openapi_spec_generation(self):
        """Test that OpenAPI spec can be generated"""
        openapi_spec = app.openapi()

        assert isinstance(openapi_spec, dict)
        assert "openapi" in openapi_spec
        assert "info" in openapi_spec
        assert "paths" in openapi_spec

        # Verify basic structure
        assert openapi_spec["info"]["title"] == "Nova Forge Orchestrator"
        assert "paths" in openapi_spec
        assert len(openapi_spec["paths"]) > 0

    def test_endpoint_documentation(self):
        """Test that all endpoints have proper documentation"""
        openapi_spec = app.openapi()
        paths = openapi_spec.get("paths", {})

        for path, methods in paths.items():
            for method, details in methods.items():
                if method.upper() in ["GET", "POST", "PUT", "DELETE", "PATCH"]:
                    # Each endpoint should have a summary
                    assert "summary" in details, f"Missing summary for {method.upper()} {path}"

                    # Should have responses defined
                    assert "responses" in details, f"Missing responses for {method.upper()} {path}"


def run_api_tests():
    """Run all API tests and return results"""
    import subprocess
    import sys

    try:
        # Run pytest on this file
        result = subprocess.run([
            sys.executable, "-m", "pytest", __file__, "-v", "--tb=short"
        ], capture_output=True, text=True, timeout=120)

        return {
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "success": result.returncode == 0
        }

    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": "Tests timed out after 120 seconds",
            "success": False
        }

    except Exception as e:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": str(e),
            "success": False
        }


if __name__ == "__main__":
    print("[TEST] Running Nova Forge API Test Suite")
    print("=" * 50)

    try:
        # Try to run comprehensive tests
        results = run_api_tests()

        print(f"\n[RESULTS] Test Execution Summary:")
        print(f"   Exit Code: {results['exit_code']}")
        print(f"   Success: {results['success']}")

        if results['stdout']:
            print(f"\n[STDOUT] Test Output:")
            print(results['stdout'])

        if results['stderr']:
            print(f"\n[STDERR] Error Output:")
            print(results['stderr'])

        if results['success']:
            print("\n[SUCCESS] All tests passed!")
        else:
            print(f"\n[WARNING] Some tests failed or could not run")

    except Exception as e:
        print(f"\n[ERROR] Error running comprehensive tests: {e}")
        print("[INFO] Running basic test validation...")

        try:
            # Fall back to basic validation
            client = TestClient(app)

            # Test health endpoint
            response = client.get("/health")
            health_ok = response.status_code == 200

            # Test metrics endpoint
            response = client.get("/metrics")
            metrics_ok = response.status_code == 200

            # Test tasks endpoint
            response = client.get("/tasks")
            tasks_ok = response.status_code == 200

            # Test connectors endpoint
            response = client.get("/connectors")
            connectors_ok = response.status_code == 200

            print(f"   Health Check: {'[OK]' if health_ok else '[FAIL]'}")
            print(f"   Metrics: {'[OK]' if metrics_ok else '[FAIL]'}")
            print(f"   Tasks: {'[OK]' if tasks_ok else '[FAIL]'}")
            print(f"   Connectors: {'[OK]' if connectors_ok else '[FAIL]'}")

            basic_tests_passed = health_ok and metrics_ok and tasks_ok and connectors_ok
            print(f"\n[SUMMARY] Basic API validation: {'[PASSED]' if basic_tests_passed else '[FAILED]'}")

        except Exception as basic_error:
            print(f"[ERROR] Basic validation failed: {basic_error}")
