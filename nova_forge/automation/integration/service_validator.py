"""
Service Validator for Nova Forge Integration Testing

Validates service functionality, endpoints, and inter-service communication.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import uuid4

import aiohttp
import jsonschema
from pydantic import BaseModel, ValidationError


class ValidationLevel(str, Enum):
    """Validation severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ValidationType(str, Enum):
    """Types of validations performed."""
    ENDPOINT = "endpoint"
    SCHEMA = "schema"
    AUTHENTICATION = "authentication"
    PERFORMANCE = "performance"
    BUSINESS_LOGIC = "business_logic"
    DATA_CONSISTENCY = "data_consistency"


@dataclass
class ValidationResult:
    """Result of a service validation."""
    id: str = field(default_factory=lambda: str(uuid4()))
    validation_type: ValidationType = ValidationType.ENDPOINT
    level: ValidationLevel = ValidationLevel.INFO
    service_name: str = ""
    endpoint: str = ""
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_ms: Optional[float] = None


@dataclass
class EndpointSpec:
    """Specification for API endpoint validation."""
    path: str
    method: str = "GET"
    headers: Dict[str, str] = field(default_factory=dict)
    params: Dict[str, Any] = field(default_factory=dict)
    json_body: Optional[Dict[str, Any]] = None
    expected_status: int = 200
    response_schema: Optional[Dict[str, Any]] = None
    timeout: float = 30.0
    auth_required: bool = False


class ServiceValidator:
    """
    Validates Nova Forge services for integration testing.

    Features:
    - API endpoint validation
    - Response schema validation
    - Authentication flow testing
    - Performance threshold validation
    - Cross-service data consistency checks
    """

    def __init__(self, base_timeout: float = 30.0):
        self.base_timeout = base_timeout
        self.logger = logging.getLogger(__name__)
        self.session: Optional[aiohttp.ClientSession] = None

        # Validation results
        self.results: List[ValidationResult] = []

        # Service schemas and specifications
        self.service_specs: Dict[str, Dict[str, EndpointSpec]] = {}
        self.auth_tokens: Dict[str, str] = {}

    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.base_timeout)
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()

    def register_service_spec(self, service_name: str, specs: Dict[str, EndpointSpec]) -> None:
        """Register endpoint specifications for a service."""
        self.service_specs[service_name] = specs
        self.logger.info(f"Registered {len(specs)} endpoint specs for {service_name}")

    def register_default_specs(self) -> None:
        """Register default Nova Forge service specifications."""

        # Forge Orchestrator API specs
        forge_specs = {
            "health": EndpointSpec(
                path="/health",
                method="GET",
                expected_status=200,
                response_schema={
                    "type": "object",
                    "properties": {
                        "status": {"type": "string", "enum": ["healthy"]},
                        "timestamp": {"type": "string"},
                        "services": {"type": "object"}
                    },
                    "required": ["status", "timestamp"]
                }
            ),
            "tasks_list": EndpointSpec(
                path="/tasks",
                method="GET",
                expected_status=200,
                auth_required=True,
                response_schema={
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "task_id": {"type": "string"},
                            "description": {"type": "string"},
                            "status": {"type": "string"},
                            "required_capabilities": {"type": "array"}
                        },
                        "required": ["task_id", "description", "status"]
                    }
                }
            ),
            "connectors_list": EndpointSpec(
                path="/connectors",
                method="GET",
                expected_status=200,
                auth_required=True,
                response_schema={
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "capabilities": {"type": "array"},
                            "mode": {"type": "string"},
                            "timeout_seconds": {"type": "number"}
                        },
                        "required": ["name", "capabilities"]
                    }
                }
            ),
            "metrics": EndpointSpec(
                path="/metrics",
                method="GET",
                expected_status=200,
                headers={"Accept": "text/plain"}
            )
        }

        # UI Frontend specs
        ui_specs = {
            "health": EndpointSpec(
                path="/api/health",
                method="GET",
                expected_status=200,
                response_schema={
                    "type": "object",
                    "properties": {
                        "status": {"type": "string"},
                        "version": {"type": "string"}
                    },
                    "required": ["status"]
                }
            ),
            "auth_status": EndpointSpec(
                path="/api/auth/status",
                method="GET",
                expected_status=200,
                response_schema={
                    "type": "object",
                    "properties": {
                        "authenticated": {"type": "boolean"},
                        "user": {"type": ["object", "null"]}
                    },
                    "required": ["authenticated"]
                }
            )
        }

        self.register_service_spec("forge_orchestrator", forge_specs)
        self.register_service_spec("ui_frontend", ui_specs)

    async def authenticate_service(self, service_name: str, base_url: str,
                                 username: str = "test_user",
                                 password: str = "test_password") -> bool:
        """Authenticate with a service and store the token."""
        try:
            auth_endpoint = f"{base_url}/auth/login"

            if not self.session:
                raise RuntimeError("Session not initialized")

            async with self.session.post(
                auth_endpoint,
                json={"username": username, "password": password}
            ) as response:

                if response.status == 200:
                    auth_data = await response.json()
                    token = auth_data.get("access_token")
                    if token:
                        self.auth_tokens[service_name] = token
                        self.logger.info(f"Authenticated with {service_name}")
                        return True

                self.logger.warning(f"Authentication failed for {service_name}: {response.status}")
                return False

        except Exception as e:
            self.logger.error(f"Authentication error for {service_name}: {e}")
            return False

    async def validate_endpoint(self, service_name: str, base_url: str,
                              spec: EndpointSpec) -> ValidationResult:
        """Validate a specific endpoint against its specification."""
        start_time = datetime.utcnow()

        try:
            if not self.session:
                raise RuntimeError("Session not initialized")

            # Prepare request
            url = f"{base_url.rstrip('/')}{spec.path}"
            headers = dict(spec.headers)

            # Add authentication if required
            if spec.auth_required and service_name in self.auth_tokens:
                headers["Authorization"] = f"Bearer {self.auth_tokens[service_name]}"

            # Make request
            async with self.session.request(
                method=spec.method,
                url=url,
                headers=headers,
                params=spec.params,
                json=spec.json_body,
                timeout=aiohttp.ClientTimeout(total=spec.timeout)
            ) as response:

                duration = (datetime.utcnow() - start_time).total_seconds() * 1000

                # Validate status code
                if response.status != spec.expected_status:
                    return ValidationResult(
                        validation_type=ValidationType.ENDPOINT,
                        level=ValidationLevel.ERROR,
                        service_name=service_name,
                        endpoint=spec.path,
                        message=f"Unexpected status code: {response.status}, expected: {spec.expected_status}",
                        details={
                            "actual_status": response.status,
                            "expected_status": spec.expected_status,
                            "response_headers": dict(response.headers)
                        },
                        duration_ms=duration
                    )

                # Validate response schema if provided
                if spec.response_schema:
                    try:
                        response_data = await response.json()
                        jsonschema.validate(response_data, spec.response_schema)

                        return ValidationResult(
                            validation_type=ValidationType.SCHEMA,
                            level=ValidationLevel.INFO,
                            service_name=service_name,
                            endpoint=spec.path,
                            message="Endpoint validation successful",
                            details={
                                "status_code": response.status,
                                "response_size": len(json.dumps(response_data)),
                                "schema_valid": True
                            },
                            duration_ms=duration
                        )

                    except (json.JSONDecodeError, jsonschema.ValidationError) as e:
                        return ValidationResult(
                            validation_type=ValidationType.SCHEMA,
                            level=ValidationLevel.ERROR,
                            service_name=service_name,
                            endpoint=spec.path,
                            message=f"Schema validation failed: {e}",
                            details={"schema_error": str(e)},
                            duration_ms=duration
                        )
                else:
                    return ValidationResult(
                        validation_type=ValidationType.ENDPOINT,
                        level=ValidationLevel.INFO,
                        service_name=service_name,
                        endpoint=spec.path,
                        message="Endpoint validation successful",
                        details={"status_code": response.status},
                        duration_ms=duration
                    )

        except asyncio.TimeoutError:
            return ValidationResult(
                validation_type=ValidationType.PERFORMANCE,
                level=ValidationLevel.ERROR,
                service_name=service_name,
                endpoint=spec.path,
                message=f"Request timeout after {spec.timeout}s",
                details={"timeout_seconds": spec.timeout},
                duration_ms=(datetime.utcnow() - start_time).total_seconds() * 1000
            )

        except Exception as e:
            return ValidationResult(
                validation_type=ValidationType.ENDPOINT,
                level=ValidationLevel.CRITICAL,
                service_name=service_name,
                endpoint=spec.path,
                message=f"Request failed: {e}",
                details={"error": str(e), "error_type": type(e).__name__},
                duration_ms=(datetime.utcnow() - start_time).total_seconds() * 1000
            )

    async def validate_service(self, service_name: str, base_url: str,
                             authenticate: bool = True) -> List[ValidationResult]:
        """Validate all endpoints for a service."""
        results = []

        if service_name not in self.service_specs:
            result = ValidationResult(
                validation_type=ValidationType.ENDPOINT,
                level=ValidationLevel.WARNING,
                service_name=service_name,
                message=f"No specifications found for service: {service_name}"
            )
            results.append(result)
            return results

        # Authenticate if needed
        auth_required = any(spec.auth_required for spec in self.service_specs[service_name].values())
        if authenticate and auth_required:
            auth_success = await self.authenticate_service(service_name, base_url)
            if not auth_success:
                result = ValidationResult(
                    validation_type=ValidationType.AUTHENTICATION,
                    level=ValidationLevel.ERROR,
                    service_name=service_name,
                    message="Service authentication failed"
                )
                results.append(result)
                # Continue with non-authenticated tests

        # Validate each endpoint
        specs = self.service_specs[service_name]
        for endpoint_name, spec in specs.items():
            result = await self.validate_endpoint(service_name, base_url, spec)
            results.append(result)

        return results

    async def validate_all_services(self, service_urls: Dict[str, str]) -> List[ValidationResult]:
        """Validate all registered services."""
        all_results = []

        for service_name, base_url in service_urls.items():
            try:
                service_results = await self.validate_service(service_name, base_url)
                all_results.extend(service_results)
            except Exception as e:
                result = ValidationResult(
                    validation_type=ValidationType.ENDPOINT,
                    level=ValidationLevel.CRITICAL,
                    service_name=service_name,
                    message=f"Service validation failed: {e}",
                    details={"error": str(e)}
                )
                all_results.append(result)

        self.results.extend(all_results)
        return all_results

    async def validate_cross_service_workflow(self, workflow_name: str,
                                            steps: List[Tuple[str, str, EndpointSpec]]) -> List[ValidationResult]:
        """
        Validate a cross-service workflow by executing a sequence of API calls.

        Args:
            workflow_name: Name of the workflow being tested
            steps: List of (service_name, base_url, endpoint_spec) tuples
        """
        results = []
        workflow_context = {}

        for i, (service_name, base_url, spec) in enumerate(steps):
            step_name = f"{workflow_name}_step_{i+1}"

            try:
                # Execute the step
                result = await self.validate_endpoint(service_name, base_url, spec)

                # Update workflow context with response data
                if result.level == ValidationLevel.INFO and result.details:
                    workflow_context[step_name] = result.details

                # Add workflow context to result
                result.details["workflow_step"] = i + 1
                result.details["workflow_name"] = workflow_name
                result.details["workflow_context"] = workflow_context

                results.append(result)

                # Break on critical failures
                if result.level == ValidationLevel.CRITICAL:
                    break

            except Exception as e:
                result = ValidationResult(
                    validation_type=ValidationType.BUSINESS_LOGIC,
                    level=ValidationLevel.ERROR,
                    service_name=service_name,
                    endpoint=spec.path,
                    message=f"Workflow step {i+1} failed: {e}",
                    details={
                        "workflow_step": i + 1,
                        "workflow_name": workflow_name,
                        "error": str(e)
                    }
                )
                results.append(result)
                break

        return results

    def get_validation_summary(self) -> Dict[str, Any]:
        """Get summary of all validation results."""
        if not self.results:
            return {"total": 0, "summary": "No validations performed"}

        summary = {
            "total": len(self.results),
            "by_level": {},
            "by_type": {},
            "by_service": {},
            "success_rate": 0,
            "average_response_time": 0
        }

        # Count by level
        for level in ValidationLevel:
            summary["by_level"][level.value] = sum(
                1 for r in self.results if r.level == level
            )

        # Count by type
        for val_type in ValidationType:
            summary["by_type"][val_type.value] = sum(
                1 for r in self.results if r.validation_type == val_type
            )

        # Count by service
        for result in self.results:
            service = result.service_name or "unknown"
            summary["by_service"][service] = summary["by_service"].get(service, 0) + 1

        # Calculate success rate
        successful = summary["by_level"].get("info", 0)
        summary["success_rate"] = successful / len(self.results) if self.results else 0

        # Calculate average response time
        response_times = [r.duration_ms for r in self.results if r.duration_ms is not None]
        summary["average_response_time"] = sum(response_times) / len(response_times) if response_times else 0

        return summary

    def clear_results(self) -> None:
        """Clear all validation results."""
        self.results.clear()
        self.logger.info("Validation results cleared")