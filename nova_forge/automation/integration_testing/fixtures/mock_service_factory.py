"""
Mock Service Factory for Nova Forge Integration Tests

Creates mock services and endpoints for testing integration scenarios
without requiring actual service dependencies. Provides realistic
service behavior simulation for comprehensive testing.
"""

import asyncio
import json
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from uuid import uuid4

import aiohttp
from aiohttp import web
from pydantic import BaseModel, Field


class ServiceType(str, Enum):
    """Types of mock services."""
    ORCHESTRATOR = "orchestrator"
    WORKFLOW_ENGINE = "workflow_engine"
    APPROVAL_SERVICE = "approval_service"
    SECURITY_SCANNER = "security_scanner"
    ARTIFACT_MANAGER = "artifact_manager"
    MONITORING_SERVICE = "monitoring_service"
    NOTIFICATION_SERVICE = "notification_service"
    AUTH_SERVICE = "auth_service"
    DATABASE_SERVICE = "database_service"
    MESSAGE_QUEUE = "message_queue"


class MockBehavior(str, Enum):
    """Mock service behavior types."""
    NORMAL = "normal"
    SLOW = "slow"
    ERROR = "error"
    INTERMITTENT = "intermittent"
    OVERLOADED = "overloaded"
    TIMEOUT = "timeout"
    PARTIAL_FAILURE = "partial_failure"


@dataclass
class MockEndpoint:
    """Mock service endpoint definition."""
    path: str
    method: str
    response_data: Any = None
    status_code: int = 200
    response_delay: float = 0.1
    error_rate: float = 0.0
    headers: Dict[str, str] = field(default_factory=dict)
    behavior: MockBehavior = MockBehavior.NORMAL
    validation_schema: Optional[Dict[str, Any]] = None
    auth_required: bool = False


@dataclass
class MockService:
    """Mock service definition."""
    service_id: str
    service_type: ServiceType
    name: str
    host: str = "localhost"
    port: int = 8000
    endpoints: List[MockEndpoint] = field(default_factory=list)
    global_behavior: MockBehavior = MockBehavior.NORMAL
    startup_delay: float = 0.0
    health_check_enabled: bool = True
    metrics_enabled: bool = True
    rate_limit: Optional[int] = None  # requests per second
    middleware: List[str] = field(default_factory=list)


class MockServiceFactory:
    """
    Factory for creating and managing mock services for integration testing.

    Creates realistic mock implementations of Nova Forge services that can
    simulate various behaviors, error conditions, and performance characteristics
    for comprehensive integration testing.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._default_config()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.services: Dict[str, MockService] = {}
        self.running_services: Dict[str, Dict[str, Any]] = {}
        self.request_logs: Dict[str, List[Dict[str, Any]]] = {}

        # Shared state for cross-service communication
        self.shared_state: Dict[str, Any] = {
            "tasks": {},
            "workflows": {},
            "approvals": {},
            "artifacts": {},
            "users": {},
            "metrics": {}
        }

        self._initialize_mock_services()

    def _default_config(self) -> Dict[str, Any]:
        """Default configuration for mock service factory."""
        return {
            "base_port": 9000,
            "enable_cors": True,
            "enable_logging": True,
            "simulate_latency": True,
            "default_response_delay": 0.1,
            "auth_simulation": True,
            "metrics_collection": True,
            "error_simulation": True,
            "rate_limiting": False
        }

    def _initialize_mock_services(self):
        """Initialize all Nova Forge mock services."""

        # Mock Forge Orchestrator
        orchestrator_endpoints = [
            MockEndpoint(
                path="/health",
                method="GET",
                response_data={"status": "healthy", "timestamp": "dynamic"},
                status_code=200
            ),
            MockEndpoint(
                path="/api/v1/tasks",
                method="GET",
                response_data=[],  # Will be populated dynamically
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/tasks",
                method="POST",
                response_data={"task_id": "dynamic", "status": "created"},
                status_code=201,
                auth_required=True,
                validation_schema={
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                        "required_capabilities": {"type": "array"},
                        "metadata": {"type": "object"}
                    },
                    "required": ["description"]
                }
            ),
            MockEndpoint(
                path="/api/v1/tasks/{task_id}",
                method="GET",
                response_data={},  # Dynamic based on task_id
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/tasks/{task_id}/runs",
                method="POST",
                response_data={"run_id": "dynamic", "status": "started"},
                status_code=201,
                auth_required=True
            )
        ]

        orchestrator_service = MockService(
            service_id="mock_orchestrator",
            service_type=ServiceType.ORCHESTRATOR,
            name="Mock Forge Orchestrator",
            port=9000,
            endpoints=orchestrator_endpoints
        )
        self.services[orchestrator_service.service_id] = orchestrator_service

        # Mock Workflow Engine
        workflow_endpoints = [
            MockEndpoint(
                path="/health",
                method="GET",
                response_data={"status": "healthy", "active_workflows": "dynamic"}
            ),
            MockEndpoint(
                path="/api/v1/workflows",
                method="GET",
                response_data=[],
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/workflows",
                method="POST",
                response_data={"workflow_id": "dynamic", "status": "created"},
                status_code=201,
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/workflows/execute",
                method="POST",
                response_data={"execution_id": "dynamic", "status": "started"},
                status_code=201,
                response_delay=1.0,  # Simulate longer processing
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/workflows/executions/{execution_id}/status",
                method="GET",
                response_data={"status": "running", "progress": "dynamic"},
                auth_required=True
            )
        ]

        workflow_service = MockService(
            service_id="mock_workflow_engine",
            service_type=ServiceType.WORKFLOW_ENGINE,
            name="Mock Workflow Engine",
            port=9001,
            endpoints=workflow_endpoints
        )
        self.services[workflow_service.service_id] = workflow_service

        # Mock Approval Service
        approval_endpoints = [
            MockEndpoint(
                path="/health",
                method="GET",
                response_data={"status": "healthy", "pending_approvals": "dynamic"}
            ),
            MockEndpoint(
                path="/api/v1/approvals",
                method="GET",
                response_data=[],
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/approvals",
                method="POST",
                response_data={"approval_id": "dynamic", "status": "pending"},
                status_code=201,
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/approvals/{approval_id}/approve",
                method="POST",
                response_data={"status": "approved", "approved_by": "dynamic"},
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/approvals/{approval_id}/reject",
                method="POST",
                response_data={"status": "rejected", "rejected_by": "dynamic"},
                auth_required=True
            )
        ]

        approval_service = MockService(
            service_id="mock_approval_service",
            service_type=ServiceType.APPROVAL_SERVICE,
            name="Mock Approval Service",
            port=9002,
            endpoints=approval_endpoints
        )
        self.services[approval_service.service_id] = approval_service

        # Mock Security Scanner
        security_endpoints = [
            MockEndpoint(
                path="/health",
                method="GET",
                response_data={"status": "healthy", "scanner_version": "1.0.0"}
            ),
            MockEndpoint(
                path="/api/v1/scans",
                method="POST",
                response_data={"scan_id": "dynamic", "status": "started"},
                status_code=201,
                response_delay=2.0,  # Security scans take longer
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/scans/{scan_id}/status",
                method="GET",
                response_data={"status": "completed", "findings": "dynamic"},
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/scans/{scan_id}/report",
                method="GET",
                response_data={"vulnerabilities": [], "risk_score": "dynamic"},
                auth_required=True
            )
        ]

        security_service = MockService(
            service_id="mock_security_scanner",
            service_type=ServiceType.SECURITY_SCANNER,
            name="Mock Security Scanner",
            port=9003,
            endpoints=security_endpoints
        )
        self.services[security_service.service_id] = security_service

        # Mock Artifact Manager
        artifact_endpoints = [
            MockEndpoint(
                path="/health",
                method="GET",
                response_data={"status": "healthy", "storage_usage": "dynamic"}
            ),
            MockEndpoint(
                path="/api/v1/artifacts",
                method="GET",
                response_data=[],
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/artifacts",
                method="POST",
                response_data={"artifact_id": "dynamic", "status": "uploaded"},
                status_code=201,
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/artifacts/{artifact_id}",
                method="GET",
                response_data={},
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/artifacts/{artifact_id}/download",
                method="GET",
                response_data={"download_url": "dynamic", "expires_at": "dynamic"},
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/artifacts/cleanup",
                method="POST",
                response_data={"cleaned_items": "dynamic"},
                auth_required=True
            )
        ]

        artifact_service = MockService(
            service_id="mock_artifact_manager",
            service_type=ServiceType.ARTIFACT_MANAGER,
            name="Mock Artifact Manager",
            port=9004,
            endpoints=artifact_endpoints
        )
        self.services[artifact_service.service_id] = artifact_service

        # Mock Monitoring Service
        monitoring_endpoints = [
            MockEndpoint(
                path="/health",
                method="GET",
                response_data={"status": "healthy"}
            ),
            MockEndpoint(
                path="/metrics",
                method="GET",
                response_data="# Prometheus metrics format\n# Will be generated dynamically",
                headers={"Content-Type": "text/plain"}
            ),
            MockEndpoint(
                path="/api/v1/alerts",
                method="GET",
                response_data=[],
                auth_required=True
            ),
            MockEndpoint(
                path="/api/v1/dashboards",
                method="GET",
                response_data=[],
                auth_required=True
            )
        ]

        monitoring_service = MockService(
            service_id="mock_monitoring_service",
            service_type=ServiceType.MONITORING_SERVICE,
            name="Mock Monitoring Service",
            port=9005,
            endpoints=monitoring_endpoints
        )
        self.services[monitoring_service.service_id] = monitoring_service

        # Mock Auth Service
        auth_endpoints = [
            MockEndpoint(
                path="/health",
                method="GET",
                response_data={"status": "healthy"}
            ),
            MockEndpoint(
                path="/auth/login",
                method="POST",
                response_data={"access_token": "dynamic", "token_type": "Bearer", "expires_in": 3600},
                validation_schema={
                    "type": "object",
                    "properties": {
                        "username": {"type": "string"},
                        "password": {"type": "string"}
                    },
                    "required": ["username", "password"]
                }
            ),
            MockEndpoint(
                path="/auth/verify",
                method="POST",
                response_data={"valid": True, "user_id": "dynamic", "permissions": []},
                auth_required=True
            ),
            MockEndpoint(
                path="/auth/refresh",
                method="POST",
                response_data={"access_token": "dynamic", "expires_in": 3600},
                auth_required=True
            )
        ]

        auth_service = MockService(
            service_id="mock_auth_service",
            service_type=ServiceType.AUTH_SERVICE,
            name="Mock Auth Service",
            port=9006,
            endpoints=auth_endpoints
        )
        self.services[auth_service.service_id] = auth_service

    async def create_mock_service(self, service_id: str, behavior: MockBehavior = MockBehavior.NORMAL) -> MockService:
        """Create and configure a mock service with specified behavior."""
        service = self.services.get(service_id)
        if not service:
            raise ValueError(f"Service {service_id} not found")

        # Apply behavior modifications
        service.global_behavior = behavior
        if behavior == MockBehavior.SLOW:
            for endpoint in service.endpoints:
                endpoint.response_delay *= 5
        elif behavior == MockBehavior.ERROR:
            for endpoint in service.endpoints:
                endpoint.error_rate = 0.3
        elif behavior == MockBehavior.INTERMITTENT:
            for endpoint in service.endpoints:
                endpoint.error_rate = 0.1
        elif behavior == MockBehavior.TIMEOUT:
            for endpoint in service.endpoints:
                endpoint.response_delay = 30.0  # Force timeout

        self.logger.info(f"Created mock service: {service.name} with behavior: {behavior}")
        return service

    async def start_mock_service(self, service_id: str) -> Dict[str, Any]:
        """Start a mock service."""
        service = self.services.get(service_id)
        if not service:
            raise ValueError(f"Service {service_id} not found")

        if service_id in self.running_services:
            self.logger.warning(f"Service {service_id} is already running")
            return self.running_services[service_id]

        # Create web application
        app = web.Application()

        # Add CORS middleware if enabled
        if self.config.get("enable_cors", True):
            app.middlewares.append(self._cors_middleware)

        # Add logging middleware if enabled
        if self.config.get("enable_logging", True):
            app.middlewares.append(self._logging_middleware)

        # Add authentication middleware for protected endpoints
        if self.config.get("auth_simulation", True):
            app.middlewares.append(self._auth_middleware)

        # Add rate limiting middleware if enabled
        if self.config.get("rate_limiting", False) and service.rate_limit:
            app.middlewares.append(self._rate_limit_middleware)

        # Add routes for all endpoints
        for endpoint in service.endpoints:
            handler = self._create_endpoint_handler(service, endpoint)
            app.router.add_route(endpoint.method, endpoint.path, handler)

        # Start the service
        runner = web.AppRunner(app)
        await runner.setup()

        site = web.TCPSite(runner, service.host, service.port)
        await site.start()

        service_info = {
            "service": service,
            "runner": runner,
            "site": site,
            "started_at": datetime.now(),
            "request_count": 0,
            "error_count": 0
        }

        self.running_services[service_id] = service_info
        self.request_logs[service_id] = []

        # Simulate startup delay if configured
        if service.startup_delay > 0:
            await asyncio.sleep(service.startup_delay)

        self.logger.info(f"Started mock service: {service.name} on {service.host}:{service.port}")
        return service_info

    async def stop_mock_service(self, service_id: str):
        """Stop a running mock service."""
        service_info = self.running_services.get(service_id)
        if not service_info:
            self.logger.warning(f"Service {service_id} is not running")
            return

        await service_info["runner"].cleanup()
        del self.running_services[service_id]

        service_name = service_info["service"].name
        self.logger.info(f"Stopped mock service: {service_name}")

    async def start_all_services(self, behavior: MockBehavior = MockBehavior.NORMAL) -> Dict[str, Any]:
        """Start all mock services."""
        results = {}

        for service_id in self.services.keys():
            try:
                await self.create_mock_service(service_id, behavior)
                service_info = await self.start_mock_service(service_id)
                results[service_id] = {"status": "started", "port": service_info["service"].port}
            except Exception as e:
                results[service_id] = {"status": "failed", "error": str(e)}
                self.logger.error(f"Failed to start service {service_id}: {e}")

        return results

    async def stop_all_services(self):
        """Stop all running mock services."""
        for service_id in list(self.running_services.keys()):
            await self.stop_mock_service(service_id)

    def _create_endpoint_handler(self, service: MockService, endpoint: MockEndpoint):
        """Create a request handler for a mock endpoint."""
        async def handler(request):
            # Simulate processing delay
            if self.config.get("simulate_latency", True):
                await asyncio.sleep(endpoint.response_delay)

            # Simulate errors based on error rate
            if endpoint.error_rate > 0 and random.random() < endpoint.error_rate:
                error_status = random.choice([500, 502, 503, 504])
                return web.json_response(
                    {"error": "Simulated service error", "timestamp": datetime.now().isoformat()},
                    status=error_status
                )

            # Handle behavior-specific responses
            if endpoint.behavior == MockBehavior.TIMEOUT:
                await asyncio.sleep(30)  # Force timeout

            # Extract path parameters
            path_params = {}
            if "{" in endpoint.path:
                # Simple path parameter extraction
                path_parts = endpoint.path.split("/")
                request_parts = str(request.path).split("/")
                for i, part in enumerate(path_parts):
                    if part.startswith("{") and part.endswith("}") and i < len(request_parts):
                        param_name = part[1:-1]
                        path_params[param_name] = request_parts[i]

            # Get request data
            request_data = {}
            if request.method in ["POST", "PUT", "PATCH"]:
                try:
                    if request.content_type == "application/json":
                        request_data = await request.json()
                    else:
                        request_data = await request.post()
                except Exception:
                    pass

            # Validate request if schema is provided
            if endpoint.validation_schema and request_data:
                validation_result = self._validate_request(request_data, endpoint.validation_schema)
                if not validation_result["valid"]:
                    return web.json_response(
                        {"error": "Validation failed", "details": validation_result["errors"]},
                        status=400
                    )

            # Generate dynamic response
            response_data = await self._generate_dynamic_response(
                service, endpoint, request, path_params, request_data
            )

            # Log request
            self._log_request(service.service_id, request, response_data, endpoint.status_code)

            # Return response
            if endpoint.headers.get("Content-Type") == "text/plain":
                return web.Response(text=str(response_data), headers=endpoint.headers)
            else:
                return web.json_response(response_data, status=endpoint.status_code, headers=endpoint.headers)

        return handler

    async def _generate_dynamic_response(
        self,
        service: MockService,
        endpoint: MockEndpoint,
        request,
        path_params: Dict[str, str],
        request_data: Dict[str, Any]
    ) -> Any:
        """Generate dynamic response data based on endpoint and request."""
        response = endpoint.response_data

        if isinstance(response, dict):
            response = response.copy()

            # Replace dynamic values
            for key, value in response.items():
                if value == "dynamic":
                    response[key] = await self._generate_dynamic_value(key, service, endpoint, path_params, request_data)

        elif isinstance(response, list):
            # For list responses, populate with dynamic data
            if endpoint.path.endswith("/tasks") and endpoint.method == "GET":
                response = self._get_tasks_list()
            elif endpoint.path.endswith("/workflows") and endpoint.method == "GET":
                response = self._get_workflows_list()
            elif endpoint.path.endswith("/approvals") and endpoint.method == "GET":
                response = self._get_approvals_list()
            elif endpoint.path.endswith("/artifacts") and endpoint.method == "GET":
                response = self._get_artifacts_list()

        elif isinstance(response, str) and "dynamic" in response:
            # For text responses like metrics
            if endpoint.path == "/metrics":
                response = self._generate_prometheus_metrics(service)

        # Handle specific endpoint logic
        if endpoint.path.startswith("/api/v1/tasks/") and "{task_id}" in endpoint.path:
            task_id = path_params.get("task_id")
            if task_id and endpoint.method == "GET":
                response = self._get_task_details(task_id)

        elif endpoint.path.startswith("/api/v1/workflows/executions/") and endpoint.method == "GET":
            execution_id = path_params.get("execution_id")
            if execution_id:
                response = self._get_execution_status(execution_id)

        # Store data for cross-service consistency
        if endpoint.method == "POST":
            if "task_id" in response:
                self._store_task(response["task_id"], request_data)
            elif "workflow_id" in response:
                self._store_workflow(response["workflow_id"], request_data)
            elif "approval_id" in response:
                self._store_approval(response["approval_id"], request_data)
            elif "artifact_id" in response:
                self._store_artifact(response["artifact_id"], request_data)

        return response

    async def _generate_dynamic_value(
        self,
        key: str,
        service: MockService,
        endpoint: MockEndpoint,
        path_params: Dict[str, str],
        request_data: Dict[str, Any]
    ) -> Any:
        """Generate dynamic values for response fields."""
        if key == "timestamp":
            return datetime.now().isoformat()
        elif key in ["task_id", "workflow_id", "approval_id", "artifact_id", "scan_id", "execution_id", "run_id"]:
            return str(uuid4())
        elif key == "user_id":
            return str(uuid4())
        elif key == "access_token":
            return f"mock_token_{int(time.time())}_{random.randint(1000, 9999)}"
        elif key == "download_url":
            artifact_id = path_params.get("artifact_id", "unknown")
            return f"https://mock-storage.novaforge.com/artifacts/{artifact_id}/download"
        elif key == "expires_at":
            expires = datetime.now() + timedelta(hours=1)
            return expires.isoformat()
        elif key == "active_workflows":
            return len(self.shared_state.get("workflows", {}))
        elif key == "pending_approvals":
            approvals = self.shared_state.get("approvals", {})
            return len([a for a in approvals.values() if a.get("status") == "pending"])
        elif key == "storage_usage":
            return {"used_gb": random.uniform(100, 500), "available_gb": random.uniform(500, 1000)}
        elif key == "progress":
            return random.randint(10, 90)
        elif key == "findings":
            return random.randint(0, 5)
        elif key == "risk_score":
            return round(random.uniform(0.1, 0.9), 2)
        elif key == "approved_by" or key == "rejected_by":
            return "mock_user_" + str(random.randint(1, 100))
        elif key == "cleaned_items":
            return random.randint(1, 20)
        else:
            return f"mock_{key}_{random.randint(1000, 9999)}"

    def _validate_request(self, data: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
        """Simple request validation against schema."""
        errors = []

        if schema.get("type") == "object":
            properties = schema.get("properties", {})
            required = schema.get("required", [])

            # Check required fields
            for field in required:
                if field not in data:
                    errors.append(f"Required field '{field}' is missing")

            # Check field types (basic validation)
            for field, field_schema in properties.items():
                if field in data:
                    value = data[field]
                    expected_type = field_schema.get("type")

                    if expected_type == "string" and not isinstance(value, str):
                        errors.append(f"Field '{field}' must be a string")
                    elif expected_type == "array" and not isinstance(value, list):
                        errors.append(f"Field '{field}' must be an array")
                    elif expected_type == "object" and not isinstance(value, dict):
                        errors.append(f"Field '{field}' must be an object")

        return {"valid": len(errors) == 0, "errors": errors}

    def _get_tasks_list(self) -> List[Dict[str, Any]]:
        """Get list of tasks from shared state."""
        tasks = self.shared_state.get("tasks", {})
        return [
            {
                "task_id": task_id,
                "description": task_data.get("description", "Mock task"),
                "status": task_data.get("status", "pending"),
                "created_at": task_data.get("created_at", datetime.now().isoformat())
            }
            for task_id, task_data in tasks.items()
        ]

    def _get_workflows_list(self) -> List[Dict[str, Any]]:
        """Get list of workflows from shared state."""
        workflows = self.shared_state.get("workflows", {})
        return [
            {
                "workflow_id": workflow_id,
                "name": workflow_data.get("name", "Mock workflow"),
                "status": workflow_data.get("status", "active"),
                "created_at": workflow_data.get("created_at", datetime.now().isoformat())
            }
            for workflow_id, workflow_data in workflows.items()
        ]

    def _get_approvals_list(self) -> List[Dict[str, Any]]:
        """Get list of approvals from shared state."""
        approvals = self.shared_state.get("approvals", {})
        return [
            {
                "approval_id": approval_id,
                "title": approval_data.get("title", "Mock approval"),
                "status": approval_data.get("status", "pending"),
                "created_at": approval_data.get("created_at", datetime.now().isoformat())
            }
            for approval_id, approval_data in approvals.items()
        ]

    def _get_artifacts_list(self) -> List[Dict[str, Any]]:
        """Get list of artifacts from shared state."""
        artifacts = self.shared_state.get("artifacts", {})
        return [
            {
                "artifact_id": artifact_id,
                "name": artifact_data.get("name", "Mock artifact"),
                "size_bytes": artifact_data.get("size_bytes", random.randint(1024, 1048576)),
                "created_at": artifact_data.get("created_at", datetime.now().isoformat())
            }
            for artifact_id, artifact_data in artifacts.items()
        ]

    def _get_task_details(self, task_id: str) -> Dict[str, Any]:
        """Get details for a specific task."""
        tasks = self.shared_state.get("tasks", {})
        task_data = tasks.get(task_id, {})

        return {
            "task_id": task_id,
            "description": task_data.get("description", "Mock task description"),
            "status": task_data.get("status", "pending"),
            "required_capabilities": task_data.get("required_capabilities", []),
            "metadata": task_data.get("metadata", {}),
            "created_at": task_data.get("created_at", datetime.now().isoformat()),
            "updated_at": datetime.now().isoformat()
        }

    def _get_execution_status(self, execution_id: str) -> Dict[str, Any]:
        """Get execution status for a workflow."""
        # Simulate workflow execution progress
        execution_time = int(time.time()) % 300  # 5-minute cycle
        if execution_time < 60:
            status = "running"
            progress = execution_time
        elif execution_time < 240:
            status = "running"
            progress = 60 + (execution_time - 60) // 3
        else:
            status = "completed"
            progress = 100

        return {
            "execution_id": execution_id,
            "status": status,
            "progress": progress,
            "current_step": "processing" if status == "running" else "completed",
            "started_at": (datetime.now() - timedelta(seconds=execution_time)).isoformat(),
            "estimated_completion": (datetime.now() + timedelta(seconds=max(0, 300 - execution_time))).isoformat()
        }

    def _store_task(self, task_id: str, task_data: Dict[str, Any]):
        """Store task data in shared state."""
        if "tasks" not in self.shared_state:
            self.shared_state["tasks"] = {}

        self.shared_state["tasks"][task_id] = {
            **task_data,
            "created_at": datetime.now().isoformat(),
            "status": "pending"
        }

    def _store_workflow(self, workflow_id: str, workflow_data: Dict[str, Any]):
        """Store workflow data in shared state."""
        if "workflows" not in self.shared_state:
            self.shared_state["workflows"] = {}

        self.shared_state["workflows"][workflow_id] = {
            **workflow_data,
            "created_at": datetime.now().isoformat(),
            "status": "active"
        }

    def _store_approval(self, approval_id: str, approval_data: Dict[str, Any]):
        """Store approval data in shared state."""
        if "approvals" not in self.shared_state:
            self.shared_state["approvals"] = {}

        self.shared_state["approvals"][approval_id] = {
            **approval_data,
            "created_at": datetime.now().isoformat(),
            "status": "pending"
        }

    def _store_artifact(self, artifact_id: str, artifact_data: Dict[str, Any]):
        """Store artifact data in shared state."""
        if "artifacts" not in self.shared_state:
            self.shared_state["artifacts"] = {}

        self.shared_state["artifacts"][artifact_id] = {
            **artifact_data,
            "created_at": datetime.now().isoformat(),
            "size_bytes": random.randint(1024, 1048576)
        }

    def _generate_prometheus_metrics(self, service: MockService) -> str:
        """Generate Prometheus-format metrics."""
        service_name = service.service_type.value
        timestamp = int(time.time() * 1000)

        metrics = f'''# HELP {service_name}_requests_total Total number of requests
# TYPE {service_name}_requests_total counter
{service_name}_requests_total{{method="GET",status="200"}} {random.randint(100, 1000)} {timestamp}
{service_name}_requests_total{{method="POST",status="201"}} {random.randint(50, 500)} {timestamp}

# HELP {service_name}_request_duration_seconds Request duration in seconds
# TYPE {service_name}_request_duration_seconds histogram
{service_name}_request_duration_seconds_bucket{{le="0.1"}} {random.randint(50, 200)} {timestamp}
{service_name}_request_duration_seconds_bucket{{le="0.5"}} {random.randint(200, 400)} {timestamp}
{service_name}_request_duration_seconds_bucket{{le="1.0"}} {random.randint(400, 600)} {timestamp}
{service_name}_request_duration_seconds_bucket{{le="+Inf"}} {random.randint(600, 800)} {timestamp}

# HELP {service_name}_memory_usage_bytes Memory usage in bytes
# TYPE {service_name}_memory_usage_bytes gauge
{service_name}_memory_usage_bytes {random.randint(100_000_000, 500_000_000)} {timestamp}

# HELP {service_name}_cpu_usage_percent CPU usage percentage
# TYPE {service_name}_cpu_usage_percent gauge
{service_name}_cpu_usage_percent {random.uniform(10, 80):.2f} {timestamp}
'''
        return metrics

    def _log_request(self, service_id: str, request, response_data: Any, status_code: int):
        """Log request for debugging and analysis."""
        if service_id not in self.request_logs:
            self.request_logs[service_id] = []

        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "method": request.method,
            "path": str(request.path),
            "status_code": status_code,
            "user_agent": request.headers.get("User-Agent", ""),
            "response_size": len(json.dumps(response_data, default=str)) if response_data else 0
        }

        self.request_logs[service_id].append(log_entry)

        # Keep only last 1000 requests per service
        if len(self.request_logs[service_id]) > 1000:
            self.request_logs[service_id] = self.request_logs[service_id][-1000:]

        # Update service stats
        if service_id in self.running_services:
            self.running_services[service_id]["request_count"] += 1
            if status_code >= 400:
                self.running_services[service_id]["error_count"] += 1

    @web.middleware
    async def _cors_middleware(self, request, handler):
        """CORS middleware for handling cross-origin requests."""
        if request.method == "OPTIONS":
            response = web.Response()
        else:
            response = await handler(request)

        response.headers.update({
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Authorization",
            "Access-Control-Max-Age": "86400"
        })

        return response

    @web.middleware
    async def _logging_middleware(self, request, handler):
        """Logging middleware for request/response logging."""
        start_time = time.time()

        try:
            response = await handler(request)
            duration = time.time() - start_time

            self.logger.debug(
                f"{request.method} {request.path} -> {response.status} ({duration:.3f}s)"
            )

            return response
        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(
                f"{request.method} {request.path} -> ERROR: {e} ({duration:.3f}s)"
            )
            raise

    @web.middleware
    async def _auth_middleware(self, request, handler):
        """Authentication middleware for protected endpoints."""
        # Skip auth for health checks and public endpoints
        if request.path in ["/health", "/metrics"] or request.path.startswith("/auth/"):
            return await handler(request)

        # Check for endpoints that require auth
        endpoint = self._find_endpoint_for_request(request)
        if endpoint and endpoint.auth_required:
            auth_header = request.headers.get("Authorization")
            if not auth_header or not auth_header.startswith("Bearer "):
                return web.json_response(
                    {"error": "Authentication required", "message": "Missing or invalid authorization header"},
                    status=401
                )

        return await handler(request)

    @web.middleware
    async def _rate_limit_middleware(self, request, handler):
        """Rate limiting middleware."""
        # Simple rate limiting implementation
        # In a real scenario, this would use Redis or similar for distributed rate limiting
        client_ip = request.remote
        current_time = time.time()

        # Initialize rate limit tracking
        if not hasattr(self, '_rate_limit_tracking'):
            self._rate_limit_tracking = {}

        if client_ip not in self._rate_limit_tracking:
            self._rate_limit_tracking[client_ip] = {"requests": [], "blocked_until": 0}

        tracking = self._rate_limit_tracking[client_ip]

        # Check if client is currently blocked
        if current_time < tracking["blocked_until"]:
            return web.json_response(
                {"error": "Rate limit exceeded", "retry_after": int(tracking["blocked_until"] - current_time)},
                status=429
            )

        # Clean old requests (last minute)
        tracking["requests"] = [req_time for req_time in tracking["requests"] if current_time - req_time < 60]

        # Check rate limit (default: 60 requests per minute)
        rate_limit = 60
        if len(tracking["requests"]) >= rate_limit:
            tracking["blocked_until"] = current_time + 60  # Block for 1 minute
            return web.json_response(
                {"error": "Rate limit exceeded", "retry_after": 60},
                status=429
            )

        # Add current request
        tracking["requests"].append(current_time)

        return await handler(request)

    def _find_endpoint_for_request(self, request) -> Optional[MockEndpoint]:
        """Find the endpoint definition for a request."""
        for service in self.services.values():
            for endpoint in service.endpoints:
                if self._path_matches(endpoint.path, str(request.path)) and endpoint.method == request.method:
                    return endpoint
        return None

    def _path_matches(self, pattern: str, path: str) -> bool:
        """Check if a path matches a pattern with parameters."""
        pattern_parts = pattern.split("/")
        path_parts = path.split("/")

        if len(pattern_parts) != len(path_parts):
            return False

        for pattern_part, path_part in zip(pattern_parts, path_parts):
            if pattern_part.startswith("{") and pattern_part.endswith("}"):
                continue  # Parameter match
            elif pattern_part != path_part:
                return False

        return True

    async def set_service_behavior(self, service_id: str, behavior: MockBehavior):
        """Change the behavior of a running service."""
        if service_id not in self.services:
            raise ValueError(f"Service {service_id} not found")

        service = self.services[service_id]
        service.global_behavior = behavior

        # Update endpoint behaviors
        if behavior == MockBehavior.SLOW:
            for endpoint in service.endpoints:
                endpoint.response_delay = 2.0
        elif behavior == MockBehavior.ERROR:
            for endpoint in service.endpoints:
                endpoint.error_rate = 0.5
        elif behavior == MockBehavior.NORMAL:
            for endpoint in service.endpoints:
                endpoint.response_delay = 0.1
                endpoint.error_rate = 0.0

        self.logger.info(f"Updated service {service_id} behavior to {behavior}")

    def get_service_stats(self, service_id: str) -> Dict[str, Any]:
        """Get statistics for a running service."""
        if service_id not in self.running_services:
            return {"error": "Service not running"}

        service_info = self.running_services[service_id]
        request_logs = self.request_logs.get(service_id, [])

        # Calculate stats
        total_requests = len(request_logs)
        recent_requests = [log for log in request_logs if
                          (datetime.now() - datetime.fromisoformat(log["timestamp"])).seconds < 300]

        error_requests = [log for log in request_logs if log["status_code"] >= 400]

        stats = {
            "service_id": service_id,
            "service_name": service_info["service"].name,
            "status": "running",
            "started_at": service_info["started_at"].isoformat(),
            "uptime_seconds": (datetime.now() - service_info["started_at"]).total_seconds(),
            "total_requests": total_requests,
            "recent_requests_5min": len(recent_requests),
            "error_rate": len(error_requests) / max(total_requests, 1),
            "average_response_size": sum(log["response_size"] for log in request_logs) / max(total_requests, 1)
        }

        return stats

    def get_all_service_stats(self) -> Dict[str, Any]:
        """Get statistics for all running services."""
        return {
            service_id: self.get_service_stats(service_id)
            for service_id in self.running_services.keys()
        }

    def get_shared_state(self) -> Dict[str, Any]:
        """Get the current shared state across all services."""
        return {
            "tasks_count": len(self.shared_state.get("tasks", {})),
            "workflows_count": len(self.shared_state.get("workflows", {})),
            "approvals_count": len(self.shared_state.get("approvals", {})),
            "artifacts_count": len(self.shared_state.get("artifacts", {})),
            "last_updated": datetime.now().isoformat()
        }

    def clear_shared_state(self):
        """Clear shared state across all services."""
        self.shared_state = {
            "tasks": {},
            "workflows": {},
            "approvals": {},
            "artifacts": {},
            "users": {},
            "metrics": {}
        }
        self.logger.info("Cleared shared state")

    def get_available_services(self) -> List[Dict[str, Any]]:
        """Get list of available mock services."""
        return [
            {
                "service_id": service.service_id,
                "service_type": service.service_type.value,
                "name": service.name,
                "port": service.port,
                "endpoints_count": len(service.endpoints),
                "running": service.service_id in self.running_services
            }
            for service in self.services.values()
        ]


# CLI interface for mock service management
async def main():
    """Main entry point for mock service factory."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Mock Service Factory")
    parser.add_argument("--action", choices=["start", "stop", "list", "stats"], required=True)
    parser.add_argument("--service", help="Service ID to operate on")
    parser.add_argument("--behavior", choices=[b.value for b in MockBehavior], default="normal")
    parser.add_argument("--all", action="store_true", help="Apply action to all services")

    args = parser.parse_args()

    factory = MockServiceFactory()

    try:
        if args.action == "list":
            services = factory.get_available_services()
            print("Available Mock Services:")
            for service in services:
                status = "RUNNING" if service["running"] else "STOPPED"
                print(f"  {service['service_id']}: {service['name']} [{status}] (port {service['port']})")

        elif args.action == "start":
            if args.all:
                results = await factory.start_all_services(MockBehavior(args.behavior))
                print("Started all services:")
                for service_id, result in results.items():
                    print(f"  {service_id}: {result['status']}")
            elif args.service:
                await factory.create_mock_service(args.service, MockBehavior(args.behavior))
                await factory.start_mock_service(args.service)
                print(f"Started service: {args.service}")
            else:
                print("Service ID or --all required for start action")

        elif args.action == "stop":
            if args.all:
                await factory.stop_all_services()
                print("Stopped all services")
            elif args.service:
                await factory.stop_mock_service(args.service)
                print(f"Stopped service: {args.service}")
            else:
                print("Service ID or --all required for stop action")

        elif args.action == "stats":
            if args.service:
                stats = factory.get_service_stats(args.service)
                print(f"Statistics for {args.service}:")
                for key, value in stats.items():
                    print(f"  {key}: {value}")
            else:
                stats = factory.get_all_service_stats()
                print("Service Statistics:")
                for service_id, service_stats in stats.items():
                    print(f"  {service_id}:")
                    print(f"    Requests: {service_stats.get('total_requests', 0)}")
                    print(f"    Error Rate: {service_stats.get('error_rate', 0):.2%}")
                    print(f"    Uptime: {service_stats.get('uptime_seconds', 0):.0f}s")

    except Exception as e:
        print(f"Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))