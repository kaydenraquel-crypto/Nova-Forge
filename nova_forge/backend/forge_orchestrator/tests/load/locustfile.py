"""Load testing configuration for Nova Forge API endpoints."""

from locust import HttpUser, task, between
import random
import json


class NovaForgeAPIUser(HttpUser):
    """Load test user for Nova Forge API."""

    wait_time = between(1, 3)

    def on_start(self):
        """Setup before test execution."""
        # Test health endpoint on startup
        self.client.get("/health")

    @task(3)
    def get_health(self):
        """Test health endpoint."""
        self.client.get("/health")

    @task(2)
    def get_tasks(self):
        """Test tasks listing endpoint."""
        self.client.get("/api/tasks")

    @task(1)
    def create_task(self):
        """Test task creation endpoint."""
        task_data = {
            "description": f"Load test task {random.randint(1000, 9999)}",
            "required_capabilities": ["coding", "analysis"],
            "context": {"test": True, "load_test_id": random.randint(1, 1000)}
        }

        with self.client.post(
            "/api/tasks",
            json=task_data,
            catch_response=True
        ) as response:
            if response.status_code == 201:
                response.success()
            else:
                response.failure(f"Failed to create task: {response.status_code}")

    @task(1)
    def get_monitoring_metrics(self):
        """Test monitoring endpoints."""
        self.client.get("/api/monitoring/metrics")

    @task(1)
    def get_system_status(self):
        """Test system status endpoint."""
        self.client.get("/api/monitoring/status")


class AdminUser(HttpUser):
    """Load test admin user for advanced endpoints."""

    wait_time = between(2, 5)
    weight = 1  # Lower weight than regular users

    @task(1)
    def get_advanced_workflows(self):
        """Test advanced workflow endpoints."""
        self.client.get("/api/advanced-workflows/workflows/types")

    @task(1)
    def get_performance_metrics(self):
        """Test performance metrics endpoint."""
        self.client.get("/api/advanced-workflows/metrics/performance")


class HighVolumeUser(HttpUser):
    """High-volume user for stress testing."""

    wait_time = between(0.1, 0.5)
    weight = 2

    @task(5)
    def rapid_health_checks(self):
        """Rapid health check requests."""
        self.client.get("/health")

    @task(2)
    def rapid_task_queries(self):
        """Rapid task listing requests."""
        self.client.get("/api/tasks?limit=10")