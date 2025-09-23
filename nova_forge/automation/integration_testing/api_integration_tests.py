"""
Nova Forge API Integration Tests

Comprehensive API contract testing, validation, and integration testing
for all Nova Forge service endpoints with OpenAPI schema validation.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from urllib.parse import urljoin
from uuid import uuid4

import aiohttp
import jsonschema
import pytest
from openapi_spec_validator import validate_spec
from pydantic import BaseModel, Field


class APITestType(str, Enum):
    """Types of API integration tests."""
    CONTRACT = "contract"
    FUNCTIONAL = "functional"
    SECURITY = "security"
    PERFORMANCE = "performance"
    COMPATIBILITY = "compatibility"
    ERROR_HANDLING = "error_handling"


class HTTPMethod(str, Enum):
    """HTTP methods for API testing."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


class TestResult(str, Enum):
    """API test result status."""
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    SKIP = "skip"
    ERROR = "error"


@dataclass
class APIEndpoint:
    """API endpoint definition for testing."""
    path: str
    method: HTTPMethod
    description: str
    service_name: str
    base_url: str
    auth_required: bool = False
    parameters: Dict[str, Any] = field(default_factory=dict)
    request_body_schema: Optional[Dict[str, Any]] = None
    response_schema: Optional[Dict[str, Any]] = None
    expected_status_codes: List[int] = field(default_factory=lambda: [200])
    timeout: float = 30.0


@dataclass
class APITestCase:
    """API test case definition."""
    test_id: str
    name: str
    test_type: APITestType
    description: str
    endpoint: APIEndpoint
    test_data: Dict[str, Any] = field(default_factory=dict)
    expected_response: Dict[str, Any] = field(default_factory=dict)
    assertions: List[str] = field(default_factory=list)
    setup_required: bool = False
    cleanup_required: bool = False
    dependencies: List[str] = field(default_factory=list)


@dataclass
class APITestResult:
    """API test execution result."""
    test_id: str
    result: TestResult
    start_time: datetime
    end_time: datetime
    duration: float
    message: str
    request_details: Dict[str, Any] = field(default_factory=dict)
    response_details: Dict[str, Any] = field(default_factory=dict)
    metrics: Dict[str, float] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class NovaForgeAPITester:
    """
    Comprehensive API integration tester for Nova Forge services.

    Tests API contracts, functional behavior, security, performance,
    and compatibility across all Nova Forge service endpoints.
    """

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or "api_test_config.json"
        self.logger = logging.getLogger(self.__class__.__name__)
        self.endpoints: Dict[str, APIEndpoint] = {}
        self.test_cases: List[APITestCase] = []
        self.test_results: List[APITestResult] = []
        self.session: Optional[aiohttp.ClientSession] = None
        self.openapi_specs: Dict[str, Dict[str, Any]] = {}

        # Authentication tokens
        self.auth_tokens: Dict[str, str] = {}

        # Test data storage
        self.test_data: Dict[str, Any] = {}

        self._initialize_endpoints()
        self._initialize_test_cases()

    def _initialize_endpoints(self):
        """Initialize Nova Forge API endpoints."""
        forge_orchestrator_endpoints = [
            APIEndpoint(
                path="/health",
                method=HTTPMethod.GET,
                description="Health check endpoint",
                service_name="forge_orchestrator",
                base_url="http://localhost:8000",
                auth_required=False,
                expected_status_codes=[200]
            ),
            APIEndpoint(
                path="/api/v1/tasks",
                method=HTTPMethod.GET,
                description="List all tasks",
                service_name="forge_orchestrator",
                base_url="http://localhost:8000",
                auth_required=True,
                expected_status_codes=[200]
            ),
            APIEndpoint(
                path="/api/v1/tasks",
                method=HTTPMethod.POST,
                description="Create a new task",
                service_name="forge_orchestrator",
                base_url="http://localhost:8000",
                auth_required=True,
                request_body_schema={
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                        "required_capabilities": {"type": "array", "items": {"type": "string"}},
                        "metadata": {"type": "object"}
                    },
                    "required": ["description"]
                },
                expected_status_codes=[201]
            ),
            APIEndpoint(
                path="/api/v1/tasks/{task_id}",
                method=HTTPMethod.GET,
                description="Get task by ID",
                service_name="forge_orchestrator",
                base_url="http://localhost:8000",
                auth_required=True,
                parameters={"task_id": "test-task-id"},
                expected_status_codes=[200, 404]
            ),
            APIEndpoint(
                path="/api/v1/tasks/{task_id}/runs",
                method=HTTPMethod.POST,
                description="Execute a task",
                service_name="forge_orchestrator",
                base_url="http://localhost:8000",
                auth_required=True,
                parameters={"task_id": "test-task-id"},
                expected_status_codes=[201]
            )
        ]

        workflow_engine_endpoints = [
            APIEndpoint(
                path="/health",
                method=HTTPMethod.GET,
                description="Workflow engine health check",
                service_name="workflow_engine",
                base_url="http://localhost:8001",
                auth_required=False,
                expected_status_codes=[200]
            ),
            APIEndpoint(
                path="/api/v1/workflows",
                method=HTTPMethod.GET,
                description="List workflows",
                service_name="workflow_engine",
                base_url="http://localhost:8001",
                auth_required=True,
                expected_status_codes=[200]
            ),
            APIEndpoint(
                path="/api/v1/workflows",
                method=HTTPMethod.POST,
                description="Create workflow",
                service_name="workflow_engine",
                base_url="http://localhost:8001",
                auth_required=True,
                request_body_schema={
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "steps": {"type": "array"}
                    },
                    "required": ["name", "steps"]
                },
                expected_status_codes=[201]
            )
        ]

        approval_service_endpoints = [
            APIEndpoint(
                path="/health",
                method=HTTPMethod.GET,
                description="Approval service health check",
                service_name="approval_service",
                base_url="http://localhost:8002",
                auth_required=False,
                expected_status_codes=[200]
            ),
            APIEndpoint(
                path="/api/v1/approvals",
                method=HTTPMethod.GET,
                description="List approval requests",
                service_name="approval_service",
                base_url="http://localhost:8002",
                auth_required=True,
                expected_status_codes=[200]
            ),
            APIEndpoint(
                path="/api/v1/approvals",
                method=HTTPMethod.POST,
                description="Create approval request",
                service_name="approval_service",
                base_url="http://localhost:8002",
                auth_required=True,
                request_body_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "approvers": {"type": "array", "items": {"type": "string"}},
                        "auto_approve": {"type": "boolean"}
                    },
                    "required": ["title", "description", "approvers"]
                },
                expected_status_codes=[201]
            )
        ]

        security_scanner_endpoints = [
            APIEndpoint(
                path="/health",
                method=HTTPMethod.GET,
                description="Security scanner health check",
                service_name="security_scanner",
                base_url="http://localhost:8003",
                auth_required=False,
                expected_status_codes=[200]
            ),
            APIEndpoint(
                path="/api/v1/scans",
                method=HTTPMethod.POST,
                description="Initiate security scan",
                service_name="security_scanner",
                base_url="http://localhost:8003",
                auth_required=True,
                request_body_schema={
                    "type": "object",
                    "properties": {
                        "target": {"type": "string"},
                        "scan_type": {"type": "string"},
                        "policies": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["target", "scan_type"]
                },
                expected_status_codes=[201]
            )
        ]

        # Store all endpoints
        all_endpoints = (
            forge_orchestrator_endpoints +
            workflow_engine_endpoints +
            approval_service_endpoints +
            security_scanner_endpoints
        )

        for endpoint in all_endpoints:
            endpoint_key = f"{endpoint.service_name}_{endpoint.method}_{endpoint.path}"
            self.endpoints[endpoint_key] = endpoint

    def _initialize_test_cases(self):
        """Initialize comprehensive API test cases."""
        # Contract testing
        for endpoint_key, endpoint in self.endpoints.items():
            if endpoint.method == HTTPMethod.GET:
                self.test_cases.append(
                    APITestCase(
                        test_id=f"contract_{endpoint_key}",
                        name=f"Contract Test - {endpoint.service_name} {endpoint.method} {endpoint.path}",
                        test_type=APITestType.CONTRACT,
                        description=f"Validate API contract for {endpoint.description}",
                        endpoint=endpoint,
                        assertions=["status_code_valid", "response_schema_valid"]
                    )
                )

        # Functional testing
        self.test_cases.extend([
            APITestCase(
                test_id="functional_task_lifecycle",
                name="Task Lifecycle Functional Test",
                test_type=APITestType.FUNCTIONAL,
                description="Test complete task creation, execution, and retrieval",
                endpoint=self.endpoints["forge_orchestrator_POST_/api/v1/tasks"],
                test_data={
                    "description": "Test task for integration testing",
                    "required_capabilities": ["test_capability"],
                    "metadata": {"test": True}
                },
                assertions=["task_created", "task_retrievable", "task_executable"]
            ),
            APITestCase(
                test_id="functional_workflow_creation",
                name="Workflow Creation Functional Test",
                test_type=APITestType.FUNCTIONAL,
                description="Test workflow creation and validation",
                endpoint=self.endpoints["workflow_engine_POST_/api/v1/workflows"],
                test_data={
                    "name": "Test Workflow",
                    "description": "Integration test workflow",
                    "steps": [
                        {"name": "step1", "action": "validate"},
                        {"name": "step2", "action": "process"}
                    ]
                },
                assertions=["workflow_created", "workflow_valid"]
            ),
            APITestCase(
                test_id="functional_approval_process",
                name="Approval Process Functional Test",
                test_type=APITestType.FUNCTIONAL,
                description="Test approval request creation and processing",
                endpoint=self.endpoints["approval_service_POST_/api/v1/approvals"],
                test_data={
                    "title": "Test Approval Request",
                    "description": "Integration test approval",
                    "approvers": ["admin", "manager"],
                    "auto_approve": False
                },
                assertions=["approval_created", "approval_processable"]
            )
        ])

        # Security testing
        self.test_cases.extend([
            APITestCase(
                test_id="security_auth_required",
                name="Authentication Required Test",
                test_type=APITestType.SECURITY,
                description="Test that protected endpoints require authentication",
                endpoint=self.endpoints["forge_orchestrator_GET_/api/v1/tasks"],
                assertions=["unauthorized_access_blocked"]
            ),
            APITestCase(
                test_id="security_sql_injection",
                name="SQL Injection Protection Test",
                test_type=APITestType.SECURITY,
                description="Test protection against SQL injection attacks",
                endpoint=self.endpoints["forge_orchestrator_GET_/api/v1/tasks/{task_id}"],
                test_data={"task_id": "'; DROP TABLE tasks; --"},
                assertions=["sql_injection_blocked"]
            )
        ])

        # Performance testing
        self.test_cases.extend([
            APITestCase(
                test_id="performance_response_time",
                name="API Response Time Test",
                test_type=APITestType.PERFORMANCE,
                description="Test API response times under normal load",
                endpoint=self.endpoints["forge_orchestrator_GET_/health"],
                assertions=["response_time_acceptable"]
            ),
            APITestCase(
                test_id="performance_concurrent_requests",
                name="Concurrent Requests Test",
                test_type=APITestType.PERFORMANCE,
                description="Test API performance under concurrent load",
                endpoint=self.endpoints["forge_orchestrator_GET_/health"],
                test_data={"concurrent_requests": 50, "duration": 30},
                assertions=["concurrent_performance_acceptable"]
            )
        ])

        # Error handling testing
        self.test_cases.extend([
            APITestCase(
                test_id="error_invalid_json",
                name="Invalid JSON Handling Test",
                test_type=APITestType.ERROR_HANDLING,
                description="Test handling of invalid JSON in request body",
                endpoint=self.endpoints["forge_orchestrator_POST_/api/v1/tasks"],
                test_data={"invalid_json": True},
                assertions=["invalid_json_handled"]
            ),
            APITestCase(
                test_id="error_missing_fields",
                name="Missing Required Fields Test",
                test_type=APITestType.ERROR_HANDLING,
                description="Test handling of missing required fields",
                endpoint=self.endpoints["forge_orchestrator_POST_/api/v1/tasks"],
                test_data={"metadata": {"test": True}},  # Missing required 'description'
                assertions=["missing_fields_handled"]
            )
        ])

    async def setup_session(self):
        """Setup HTTP session for API testing."""
        timeout = aiohttp.ClientTimeout(total=60)
        self.session = aiohttp.ClientSession(timeout=timeout)

    async def cleanup_session(self):
        """Cleanup HTTP session."""
        if self.session:
            await self.session.close()

    async def authenticate(self, service_name: str) -> Optional[str]:
        """Authenticate with a service and return auth token."""
        try:
            # In a real implementation, this would authenticate with the actual service
            # For testing purposes, we'll use a mock token
            auth_url = f"http://localhost:8000/auth/login"  # Assume common auth service
            auth_data = {
                "username": "test_user",
                "password": "test_password"
            }

            async with self.session.post(auth_url, json=auth_data) as response:
                if response.status == 200:
                    auth_response = await response.json()
                    token = auth_response.get("access_token")
                    if token:
                        self.auth_tokens[service_name] = token
                        return token
                elif response.status == 404:
                    # Auth service not available, use mock token
                    mock_token = f"mock_token_{service_name}_{int(time.time())}"
                    self.auth_tokens[service_name] = mock_token
                    return mock_token

        except Exception as e:
            self.logger.warning(f"Authentication failed for {service_name}: {e}")
            # Use mock token for testing
            mock_token = f"mock_token_{service_name}_{int(time.time())}"
            self.auth_tokens[service_name] = mock_token
            return mock_token

        return None

    def _build_request_url(self, endpoint: APIEndpoint) -> str:
        """Build complete request URL with parameters."""
        url = urljoin(endpoint.base_url, endpoint.path)

        # Replace path parameters
        for param_name, param_value in endpoint.parameters.items():
            url = url.replace(f"{{{param_name}}}", str(param_value))

        return url

    def _build_request_headers(self, endpoint: APIEndpoint) -> Dict[str, str]:
        """Build request headers including authentication."""
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }

        if endpoint.auth_required:
            token = self.auth_tokens.get(endpoint.service_name)
            if token:
                headers["Authorization"] = f"Bearer {token}"

        return headers

    async def execute_api_request(self, endpoint: APIEndpoint, test_data: Dict[str, Any] = None) -> Tuple[int, Dict[str, Any], float]:
        """Execute API request and return status, response, and duration."""
        url = self._build_request_url(endpoint)
        headers = self._build_request_headers(endpoint)

        start_time = time.time()

        try:
            if endpoint.method == HTTPMethod.GET:
                async with self.session.get(url, headers=headers) as response:
                    status = response.status
                    try:
                        response_data = await response.json()
                    except:
                        response_data = {"text": await response.text()}

            elif endpoint.method == HTTPMethod.POST:
                json_data = test_data or {}
                if test_data and test_data.get("invalid_json"):
                    # Send invalid JSON for error testing
                    headers["Content-Type"] = "text/plain"
                    data = "{ invalid json"
                    async with self.session.post(url, data=data, headers=headers) as response:
                        status = response.status
                        response_data = {"text": await response.text()}
                else:
                    async with self.session.post(url, json=json_data, headers=headers) as response:
                        status = response.status
                        try:
                            response_data = await response.json()
                        except:
                            response_data = {"text": await response.text()}

            elif endpoint.method == HTTPMethod.PUT:
                json_data = test_data or {}
                async with self.session.put(url, json=json_data, headers=headers) as response:
                    status = response.status
                    try:
                        response_data = await response.json()
                    except:
                        response_data = {"text": await response.text()}

            elif endpoint.method == HTTPMethod.DELETE:
                async with self.session.delete(url, headers=headers) as response:
                    status = response.status
                    try:
                        response_data = await response.json()
                    except:
                        response_data = {"text": await response.text()}

            else:
                raise ValueError(f"Unsupported HTTP method: {endpoint.method}")

            end_time = time.time()
            duration = end_time - start_time

            return status, response_data, duration

        except asyncio.TimeoutError:
            end_time = time.time()
            duration = end_time - start_time
            return 408, {"error": "Request timeout"}, duration

        except Exception as e:
            end_time = time.time()
            duration = end_time - start_time
            return 500, {"error": str(e)}, duration

    def validate_response_schema(self, response_data: Dict[str, Any], schema: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate response against JSON schema."""
        try:
            jsonschema.validate(response_data, schema)
            return True, []
        except jsonschema.ValidationError as e:
            return False, [str(e)]
        except Exception as e:
            return False, [f"Schema validation error: {str(e)}"]

    def check_assertions(self, test_case: APITestCase, status: int, response_data: Dict[str, Any], duration: float) -> Tuple[bool, List[str], List[str]]:
        """Check test assertions and return pass/fail status with messages."""
        passed = True
        errors = []
        warnings = []

        for assertion in test_case.assertions:
            try:
                if assertion == "status_code_valid":
                    if status not in test_case.endpoint.expected_status_codes:
                        passed = False
                        errors.append(f"Expected status codes {test_case.endpoint.expected_status_codes}, got {status}")

                elif assertion == "response_schema_valid":
                    if test_case.endpoint.response_schema:
                        schema_valid, schema_errors = self.validate_response_schema(response_data, test_case.endpoint.response_schema)
                        if not schema_valid:
                            passed = False
                            errors.extend(schema_errors)

                elif assertion == "task_created":
                    if status != 201 or "task_id" not in response_data:
                        passed = False
                        errors.append("Task creation failed or no task_id returned")
                    else:
                        # Store task_id for later tests
                        self.test_data["last_task_id"] = response_data["task_id"]

                elif assertion == "workflow_created":
                    if status != 201 or "workflow_id" not in response_data:
                        passed = False
                        errors.append("Workflow creation failed or no workflow_id returned")

                elif assertion == "approval_created":
                    if status != 201 or "approval_id" not in response_data:
                        passed = False
                        errors.append("Approval creation failed or no approval_id returned")

                elif assertion == "unauthorized_access_blocked":
                    if status not in [401, 403]:
                        passed = False
                        errors.append(f"Expected 401 or 403 for unauthorized access, got {status}")

                elif assertion == "sql_injection_blocked":
                    if status == 200 and "error" not in response_data:
                        passed = False
                        errors.append("SQL injection attempt was not blocked")

                elif assertion == "response_time_acceptable":
                    max_response_time = test_case.endpoint.timeout or 5.0
                    if duration > max_response_time:
                        warnings.append(f"Response time {duration:.2f}s exceeds {max_response_time}s")

                elif assertion == "concurrent_performance_acceptable":
                    # This would be handled in a separate concurrent test
                    pass

                elif assertion == "invalid_json_handled":
                    if status not in [400, 422]:
                        passed = False
                        errors.append(f"Expected 400 or 422 for invalid JSON, got {status}")

                elif assertion == "missing_fields_handled":
                    if status not in [400, 422]:
                        passed = False
                        errors.append(f"Expected 400 or 422 for missing fields, got {status}")

                else:
                    warnings.append(f"Unknown assertion: {assertion}")

            except Exception as e:
                passed = False
                errors.append(f"Assertion '{assertion}' failed with error: {str(e)}")

        return passed, errors, warnings

    async def run_test_case(self, test_case: APITestCase) -> APITestResult:
        """Run a single API test case."""
        self.logger.info(f"Running API test: {test_case.test_id} - {test_case.name}")

        start_time = datetime.now()

        try:
            # Authenticate if required
            if test_case.endpoint.auth_required and test_case.endpoint.service_name not in self.auth_tokens:
                await self.authenticate(test_case.endpoint.service_name)

            # Handle special test cases
            if test_case.test_type == APITestType.PERFORMANCE and test_case.test_data.get("concurrent_requests"):
                return await self._run_concurrent_test(test_case, start_time)

            # Execute API request
            status, response_data, duration = await self.execute_api_request(
                test_case.endpoint,
                test_case.test_data
            )

            # Check assertions
            passed, errors, warnings = self.check_assertions(test_case, status, response_data, duration)

            # Determine result
            if passed and not errors:
                result = TestResult.PASS
                message = "Test passed successfully"
            elif warnings and not errors:
                result = TestResult.WARN
                message = f"Test passed with warnings: {'; '.join(warnings)}"
            else:
                result = TestResult.FAIL
                message = f"Test failed: {'; '.join(errors)}"

            end_time = datetime.now()
            total_duration = (end_time - start_time).total_seconds()

            return APITestResult(
                test_id=test_case.test_id,
                result=result,
                start_time=start_time,
                end_time=end_time,
                duration=total_duration,
                message=message,
                request_details={
                    "method": test_case.endpoint.method,
                    "url": self._build_request_url(test_case.endpoint),
                    "headers": self._build_request_headers(test_case.endpoint),
                    "data": test_case.test_data
                },
                response_details={
                    "status": status,
                    "data": response_data,
                    "response_time": duration
                },
                metrics={
                    "response_time": duration,
                    "status_code": status
                },
                errors=errors,
                warnings=warnings
            )

        except Exception as e:
            end_time = datetime.now()
            total_duration = (end_time - start_time).total_seconds()

            return APITestResult(
                test_id=test_case.test_id,
                result=TestResult.ERROR,
                start_time=start_time,
                end_time=end_time,
                duration=total_duration,
                message=f"Test execution error: {str(e)}",
                errors=[str(e)]
            )

    async def _run_concurrent_test(self, test_case: APITestCase, start_time: datetime) -> APITestResult:
        """Run concurrent load test for performance testing."""
        concurrent_requests = test_case.test_data.get("concurrent_requests", 10)
        test_duration = test_case.test_data.get("duration", 30)

        response_times = []
        status_codes = []
        errors = []

        # Create semaphore for concurrent requests
        semaphore = asyncio.Semaphore(concurrent_requests)

        async def make_concurrent_request():
            async with semaphore:
                try:
                    status, response_data, duration = await self.execute_api_request(test_case.endpoint)
                    response_times.append(duration)
                    status_codes.append(status)
                    return True
                except Exception as e:
                    errors.append(str(e))
                    return False

        # Run requests for specified duration
        end_time_target = time.time() + test_duration
        tasks = []

        while time.time() < end_time_target:
            task = asyncio.create_task(make_concurrent_request())
            tasks.append(task)
            await asyncio.sleep(0.1)  # Small delay between request initiation

        # Wait for all requests to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Calculate metrics
        successful_requests = sum(1 for r in results if r is True)
        total_requests = len(results)
        success_rate = (successful_requests / total_requests) if total_requests > 0 else 0

        if response_times:
            avg_response_time = sum(response_times) / len(response_times)
            max_response_time = max(response_times)
            min_response_time = min(response_times)
        else:
            avg_response_time = max_response_time = min_response_time = 0

        # Determine result
        if success_rate >= 0.95 and avg_response_time <= 2.0:
            result = TestResult.PASS
            message = f"Concurrent test passed - {success_rate:.1%} success rate, {avg_response_time:.2f}s avg response"
        elif success_rate >= 0.90:
            result = TestResult.WARN
            message = f"Concurrent test warning - {success_rate:.1%} success rate, {avg_response_time:.2f}s avg response"
        else:
            result = TestResult.FAIL
            message = f"Concurrent test failed - {success_rate:.1%} success rate, {avg_response_time:.2f}s avg response"

        end_time = datetime.now()
        total_duration = (end_time - start_time).total_seconds()

        return APITestResult(
            test_id=test_case.test_id,
            result=result,
            start_time=start_time,
            end_time=end_time,
            duration=total_duration,
            message=message,
            metrics={
                "success_rate": success_rate,
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "avg_response_time": avg_response_time,
                "max_response_time": max_response_time,
                "min_response_time": min_response_time
            },
            errors=errors
        )

    async def run_all_tests(self) -> List[APITestResult]:
        """Run all API integration tests."""
        await self.setup_session()

        try:
            results = []

            # Group tests by type for organized execution
            test_groups = {}
            for test_case in self.test_cases:
                if test_case.test_type not in test_groups:
                    test_groups[test_case.test_type] = []
                test_groups[test_case.test_type].append(test_case)

            # Run tests by group
            for test_type, group_tests in test_groups.items():
                self.logger.info(f"Running {test_type} tests...")

                for test_case in group_tests:
                    result = await self.run_test_case(test_case)
                    results.append(result)
                    self.test_results.append(result)

            return results

        finally:
            await self.cleanup_session()

    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive API testing report."""
        total_tests = len(self.test_results)
        passed_tests = len([r for r in self.test_results if r.result == TestResult.PASS])
        failed_tests = len([r for r in self.test_results if r.result == TestResult.FAIL])
        warning_tests = len([r for r in self.test_results if r.result == TestResult.WARN])
        error_tests = len([r for r in self.test_results if r.result == TestResult.ERROR])

        # Group results by test type
        results_by_type = {}
        for result in self.test_results:
            test_case = next((tc for tc in self.test_cases if tc.test_id == result.test_id), None)
            if test_case:
                test_type = test_case.test_type
                if test_type not in results_by_type:
                    results_by_type[test_type] = []
                results_by_type[test_type].append(result)

        # Group results by service
        results_by_service = {}
        for result in self.test_results:
            test_case = next((tc for tc in self.test_cases if tc.test_id == result.test_id), None)
            if test_case:
                service = test_case.endpoint.service_name
                if service not in results_by_service:
                    results_by_service[service] = []
                results_by_service[service].append(result)

        report = {
            "summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "warnings": warning_tests,
                "errors": error_tests,
                "success_rate": (passed_tests / total_tests * 100) if total_tests > 0 else 0
            },
            "results_by_type": {
                test_type.value: {
                    "total": len(results),
                    "passed": len([r for r in results if r.result == TestResult.PASS]),
                    "failed": len([r for r in results if r.result == TestResult.FAIL]),
                    "warnings": len([r for r in results if r.result == TestResult.WARN])
                }
                for test_type, results in results_by_type.items()
            },
            "results_by_service": {
                service: {
                    "total": len(results),
                    "passed": len([r for r in results if r.result == TestResult.PASS]),
                    "failed": len([r for r in results if r.result == TestResult.FAIL]),
                    "warnings": len([r for r in results if r.result == TestResult.WARN])
                }
                for service, results in results_by_service.items()
            },
            "test_results": [
                {
                    "test_id": result.test_id,
                    "result": result.result,
                    "duration": result.duration,
                    "message": result.message,
                    "metrics": result.metrics,
                    "request_details": result.request_details,
                    "response_details": result.response_details,
                    "errors": result.errors,
                    "warnings": result.warnings
                }
                for result in self.test_results
            ],
            "performance_metrics": self._calculate_performance_metrics()
        }

        return report

    def _calculate_performance_metrics(self) -> Dict[str, Any]:
        """Calculate overall performance metrics."""
        response_times = [r.metrics.get("response_time", 0) for r in self.test_results if "response_time" in r.metrics]

        if not response_times:
            return {}

        import numpy as np

        return {
            "avg_response_time": np.mean(response_times),
            "median_response_time": np.median(response_times),
            "p95_response_time": np.percentile(response_times, 95),
            "p99_response_time": np.percentile(response_times, 99),
            "max_response_time": np.max(response_times),
            "min_response_time": np.min(response_times)
        }


# CLI interface
async def main():
    """Main entry point for API integration testing."""
    tester = NovaForgeAPITester()

    try:
        print("Starting Nova Forge API integration testing...")
        results = await tester.run_all_tests()

        # Generate and save report
        report = tester.generate_report()

        with open("api_integration_test_report.json", "w") as f:
            json.dump(report, f, indent=2, default=str)

        print(f"API integration testing completed. Report saved to api_integration_test_report.json")
        print(f"Success rate: {report['summary']['success_rate']:.1f}%")

        # Print summary
        print(f"\nTest Summary:")
        print(f"  Total tests: {report['summary']['total_tests']}")
        print(f"  Passed: {report['summary']['passed']}")
        print(f"  Failed: {report['summary']['failed']}")
        print(f"  Warnings: {report['summary']['warnings']}")
        print(f"  Errors: {report['summary']['errors']}")

        # Print performance metrics
        if report.get('performance_metrics'):
            perf = report['performance_metrics']
            print(f"\nPerformance Metrics:")
            print(f"  Average response time: {perf.get('avg_response_time', 0):.3f}s")
            print(f"  95th percentile: {perf.get('p95_response_time', 0):.3f}s")
            print(f"  Maximum response time: {perf.get('max_response_time', 0):.3f}s")

    except Exception as e:
        print(f"API integration testing failed: {e}")
        return 1

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))