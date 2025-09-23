"""
API Contract Tester for Nova Forge Integration Testing

Validates API contracts, compatibility, and backward compatibility across services.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from uuid import UUID, uuid4

import aiohttp
import jsonschema
from deepdiff import DeepDiff
from pydantic import BaseModel, ValidationError


class ContractViolation(str, Enum):
    """Types of contract violations."""
    BREAKING_CHANGE = "breaking_change"
    SCHEMA_MISMATCH = "schema_mismatch"
    MISSING_FIELD = "missing_field"
    TYPE_MISMATCH = "type_mismatch"
    ENUM_VIOLATION = "enum_violation"
    FORMAT_VIOLATION = "format_violation"
    CONSTRAINT_VIOLATION = "constraint_violation"


class ContractSeverity(str, Enum):
    """Severity levels for contract violations."""
    CRITICAL = "critical"     # Breaking changes that would cause failures
    HIGH = "high"           # Significant compatibility issues
    MEDIUM = "medium"       # Minor compatibility concerns
    LOW = "low"            # Cosmetic or documentation issues
    INFO = "info"          # Informational changes


@dataclass
class APIContract:
    """Represents an API contract specification."""
    service_name: str
    version: str
    endpoints: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    schemas: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    authentication: Optional[Dict[str, Any]] = None
    rate_limits: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ContractTestResult:
    """Result of a contract compliance test."""
    test_id: UUID = field(default_factory=uuid4)
    service_name: str = ""
    endpoint: str = ""
    violation_type: Optional[ContractViolation] = None
    severity: ContractSeverity = ContractSeverity.INFO
    message: str = ""
    expected: Optional[Any] = None
    actual: Optional[Any] = None
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class CompatibilityReport:
    """Report comparing two API versions for compatibility."""
    old_version: str
    new_version: str
    service_name: str
    breaking_changes: List[ContractTestResult] = field(default_factory=list)
    compatible_changes: List[ContractTestResult] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    is_backward_compatible: bool = True


class APIContractTester:
    """
    Tests API contracts for compliance and compatibility.

    Features:
    - Contract specification validation
    - Live API testing against contracts
    - Backward compatibility analysis
    - Breaking change detection
    - Schema evolution tracking
    """

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.session: Optional[aiohttp.ClientSession] = None

        # Contract storage
        self.contracts: Dict[str, APIContract] = {}
        self.test_results: List[ContractTestResult] = []

        # Compatibility rules
        self.breaking_change_rules = {
            "removed_endpoint",
            "removed_required_field",
            "changed_field_type",
            "removed_enum_value",
            "changed_response_schema",
            "added_required_field",
            "changed_auth_requirements"
        }

    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()

    def register_contract(self, contract: APIContract) -> None:
        """Register an API contract for testing."""
        key = f"{contract.service_name}:{contract.version}"
        self.contracts[key] = contract
        self.logger.info(f"Registered contract: {key}")

    def load_contract_from_openapi(self, service_name: str, version: str,
                                 openapi_spec: Dict[str, Any]) -> APIContract:
        """Load contract from OpenAPI specification."""
        contract = APIContract(
            service_name=service_name,
            version=version
        )

        # Extract endpoints
        for path, path_spec in openapi_spec.get("paths", {}).items():
            for method, method_spec in path_spec.items():
                if method.upper() in ["GET", "POST", "PUT", "DELETE", "PATCH"]:
                    endpoint_key = f"{method.upper()} {path}"
                    contract.endpoints[endpoint_key] = {
                        "path": path,
                        "method": method.upper(),
                        "summary": method_spec.get("summary", ""),
                        "parameters": method_spec.get("parameters", []),
                        "requestBody": method_spec.get("requestBody"),
                        "responses": method_spec.get("responses", {}),
                        "security": method_spec.get("security", [])
                    }

        # Extract schemas
        components = openapi_spec.get("components", {})
        contract.schemas = components.get("schemas", {})

        # Extract security schemes
        security_schemes = components.get("securitySchemes", {})
        if security_schemes:
            contract.authentication = {"schemes": security_schemes}

        return contract

    def register_nova_forge_contracts(self) -> None:
        """Register default Nova Forge API contracts."""

        # Forge Orchestrator Contract
        forge_contract = APIContract(
            service_name="forge_orchestrator",
            version="1.0.0",
            endpoints={
                "GET /health": {
                    "path": "/health",
                    "method": "GET",
                    "summary": "Health check endpoint",
                    "responses": {
                        "200": {
                            "description": "Service is healthy",
                            "schema": {
                                "type": "object",
                                "required": ["status", "timestamp"],
                                "properties": {
                                    "status": {"type": "string", "enum": ["healthy"]},
                                    "timestamp": {"type": "string", "format": "date-time"},
                                    "services": {"type": "object"}
                                }
                            }
                        }
                    }
                },
                "GET /tasks": {
                    "path": "/tasks",
                    "method": "GET",
                    "summary": "List all tasks",
                    "security": ["bearer_auth"],
                    "responses": {
                        "200": {
                            "description": "List of tasks",
                            "schema": {
                                "type": "array",
                                "items": {"$ref": "#/schemas/TaskSummary"}
                            }
                        }
                    }
                },
                "POST /tasks": {
                    "path": "/tasks",
                    "method": "POST",
                    "summary": "Create a new task",
                    "security": ["bearer_auth"],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/schemas/TaskCreate"}
                            }
                        }
                    },
                    "responses": {
                        "201": {
                            "description": "Task created",
                            "schema": {"$ref": "#/schemas/Task"}
                        },
                        "400": {
                            "description": "Invalid task data",
                            "schema": {"$ref": "#/schemas/ErrorResponse"}
                        }
                    }
                }
            },
            schemas={
                "TaskSummary": {
                    "type": "object",
                    "required": ["task_id", "description", "status", "required_capabilities"],
                    "properties": {
                        "task_id": {"type": "string"},
                        "description": {"type": "string"},
                        "status": {"type": "string", "enum": ["pending", "running", "completed", "failed"]},
                        "required_capabilities": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "last_run_id": {"type": ["string", "null"]}
                    }
                },
                "TaskCreate": {
                    "type": "object",
                    "required": ["description", "required_capabilities"],
                    "properties": {
                        "description": {"type": "string", "minLength": 1},
                        "required_capabilities": {
                            "type": "array",
                            "items": {"type": "string"},
                            "minItems": 1
                        }
                    }
                },
                "Task": {
                    "type": "object",
                    "required": ["task_id", "description", "status", "required_capabilities", "created_at"],
                    "properties": {
                        "task_id": {"type": "string"},
                        "description": {"type": "string"},
                        "status": {"type": "string"},
                        "required_capabilities": {"type": "array"},
                        "created_at": {"type": "string", "format": "date-time"},
                        "updated_at": {"type": "string", "format": "date-time"}
                    }
                },
                "ErrorResponse": {
                    "type": "object",
                    "required": ["error", "message"],
                    "properties": {
                        "error": {"type": "string"},
                        "message": {"type": "string"},
                        "details": {"type": "object"}
                    }
                }
            },
            authentication={
                "schemes": {
                    "bearer_auth": {
                        "type": "http",
                        "scheme": "bearer",
                        "bearerFormat": "JWT"
                    }
                }
            }
        )

        self.register_contract(forge_contract)

    async def test_endpoint_contract(self, service_name: str, version: str,
                                   endpoint_key: str, base_url: str,
                                   auth_token: Optional[str] = None) -> List[ContractTestResult]:
        """Test a specific endpoint against its contract."""
        results = []
        contract_key = f"{service_name}:{version}"

        if contract_key not in self.contracts:
            return [ContractTestResult(
                service_name=service_name,
                endpoint=endpoint_key,
                severity=ContractSeverity.CRITICAL,
                message=f"No contract found for {contract_key}"
            )]

        contract = self.contracts[contract_key]
        if endpoint_key not in contract.endpoints:
            return [ContractTestResult(
                service_name=service_name,
                endpoint=endpoint_key,
                severity=ContractSeverity.HIGH,
                message=f"Endpoint {endpoint_key} not found in contract"
            )]

        endpoint_spec = contract.endpoints[endpoint_key]

        try:
            # Prepare request
            url = f"{base_url.rstrip('/')}{endpoint_spec['path']}"
            headers = {"Content-Type": "application/json"}

            # Add authentication if required
            if auth_token and endpoint_spec.get("security"):
                headers["Authorization"] = f"Bearer {auth_token}"

            if not self.session:
                raise RuntimeError("Session not initialized")

            # Make request
            async with self.session.request(
                method=endpoint_spec["method"],
                url=url,
                headers=headers
            ) as response:

                # Test response status codes
                expected_statuses = list(endpoint_spec.get("responses", {}).keys())
                if expected_statuses and str(response.status) not in expected_statuses:
                    results.append(ContractTestResult(
                        service_name=service_name,
                        endpoint=endpoint_key,
                        violation_type=ContractViolation.SCHEMA_MISMATCH,
                        severity=ContractSeverity.HIGH,
                        message=f"Unexpected status code: {response.status}",
                        expected=expected_statuses,
                        actual=response.status
                    ))

                # Test response schema
                if response.status == 200:
                    try:
                        response_data = await response.json()
                        response_spec = endpoint_spec.get("responses", {}).get("200", {})
                        schema = response_spec.get("schema")

                        if schema:
                            # Resolve schema references
                            resolved_schema = self._resolve_schema_refs(schema, contract)
                            schema_result = self._validate_response_schema(
                                response_data, resolved_schema, service_name, endpoint_key
                            )
                            results.append(schema_result)

                    except json.JSONDecodeError:
                        results.append(ContractTestResult(
                            service_name=service_name,
                            endpoint=endpoint_key,
                            violation_type=ContractViolation.FORMAT_VIOLATION,
                            severity=ContractSeverity.MEDIUM,
                            message="Response is not valid JSON"
                        ))

        except Exception as e:
            results.append(ContractTestResult(
                service_name=service_name,
                endpoint=endpoint_key,
                severity=ContractSeverity.CRITICAL,
                message=f"Request failed: {e}",
                details={"error": str(e)}
            ))

        return results

    def _resolve_schema_refs(self, schema: Dict[str, Any], contract: APIContract) -> Dict[str, Any]:
        """Resolve $ref references in schema."""
        if isinstance(schema, dict):
            if "$ref" in schema:
                ref_path = schema["$ref"]
                if ref_path.startswith("#/schemas/"):
                    schema_name = ref_path.replace("#/schemas/", "")
                    if schema_name in contract.schemas:
                        return contract.schemas[schema_name]
                return schema
            else:
                return {k: self._resolve_schema_refs(v, contract) for k, v in schema.items()}
        elif isinstance(schema, list):
            return [self._resolve_schema_refs(item, contract) for item in schema]
        else:
            return schema

    def _validate_response_schema(self, data: Any, schema: Dict[str, Any],
                                service_name: str, endpoint: str) -> ContractTestResult:
        """Validate response data against schema."""
        try:
            jsonschema.validate(data, schema)
            return ContractTestResult(
                service_name=service_name,
                endpoint=endpoint,
                severity=ContractSeverity.INFO,
                message="Response schema validation passed"
            )
        except jsonschema.ValidationError as e:
            return ContractTestResult(
                service_name=service_name,
                endpoint=endpoint,
                violation_type=ContractViolation.SCHEMA_MISMATCH,
                severity=ContractSeverity.HIGH,
                message=f"Schema validation failed: {e.message}",
                details={
                    "validation_path": list(e.absolute_path),
                    "failed_value": e.instance,
                    "expected_schema": e.schema
                }
            )

    async def test_service_contract(self, service_name: str, version: str,
                                  base_url: str, auth_token: Optional[str] = None) -> List[ContractTestResult]:
        """Test all endpoints of a service against its contract."""
        contract_key = f"{service_name}:{version}"

        if contract_key not in self.contracts:
            return [ContractTestResult(
                service_name=service_name,
                severity=ContractSeverity.CRITICAL,
                message=f"No contract found for {contract_key}"
            )]

        contract = self.contracts[contract_key]
        all_results = []

        # Test each endpoint
        for endpoint_key in contract.endpoints:
            results = await self.test_endpoint_contract(
                service_name, version, endpoint_key, base_url, auth_token
            )
            all_results.extend(results)

        self.test_results.extend(all_results)
        return all_results

    def compare_contracts(self, old_contract: APIContract,
                         new_contract: APIContract) -> CompatibilityReport:
        """Compare two contract versions for backward compatibility."""
        report = CompatibilityReport(
            old_version=old_contract.version,
            new_version=new_contract.version,
            service_name=old_contract.service_name
        )

        # Compare endpoints
        old_endpoints = set(old_contract.endpoints.keys())
        new_endpoints = set(new_contract.endpoints.keys())

        # Removed endpoints (breaking change)
        removed_endpoints = old_endpoints - new_endpoints
        for endpoint in removed_endpoints:
            result = ContractTestResult(
                service_name=old_contract.service_name,
                endpoint=endpoint,
                violation_type=ContractViolation.BREAKING_CHANGE,
                severity=ContractSeverity.CRITICAL,
                message=f"Endpoint {endpoint} was removed",
                expected="endpoint exists",
                actual="endpoint removed"
            )
            report.breaking_changes.append(result)

        # Added endpoints (compatible change)
        added_endpoints = new_endpoints - old_endpoints
        for endpoint in added_endpoints:
            result = ContractTestResult(
                service_name=old_contract.service_name,
                endpoint=endpoint,
                severity=ContractSeverity.INFO,
                message=f"New endpoint {endpoint} added"
            )
            report.compatible_changes.append(result)

        # Compare existing endpoints
        common_endpoints = old_endpoints & new_endpoints
        for endpoint in common_endpoints:
            endpoint_changes = self._compare_endpoint_schemas(
                old_contract.endpoints[endpoint],
                new_contract.endpoints[endpoint],
                old_contract.service_name,
                endpoint
            )

            for change in endpoint_changes:
                if change.violation_type in [ContractViolation.BREAKING_CHANGE]:
                    report.breaking_changes.append(change)
                else:
                    report.compatible_changes.append(change)

        # Compare schemas
        schema_changes = self._compare_schemas(old_contract.schemas, new_contract.schemas,
                                             old_contract.service_name)

        for change in schema_changes:
            if change.violation_type == ContractViolation.BREAKING_CHANGE:
                report.breaking_changes.append(change)
            else:
                report.compatible_changes.append(change)

        # Determine backward compatibility
        report.is_backward_compatible = len(report.breaking_changes) == 0

        # Generate summary
        report.summary = {
            "breaking_changes": len(report.breaking_changes),
            "compatible_changes": len(report.compatible_changes),
            "removed_endpoints": len(removed_endpoints),
            "added_endpoints": len(added_endpoints),
            "is_backward_compatible": report.is_backward_compatible
        }

        return report

    def _compare_endpoint_schemas(self, old_endpoint: Dict[str, Any],
                                new_endpoint: Dict[str, Any],
                                service_name: str, endpoint: str) -> List[ContractTestResult]:
        """Compare schemas between endpoint versions."""
        changes = []

        # Compare response schemas
        old_responses = old_endpoint.get("responses", {})
        new_responses = new_endpoint.get("responses", {})

        for status_code in old_responses:
            if status_code not in new_responses:
                changes.append(ContractTestResult(
                    service_name=service_name,
                    endpoint=endpoint,
                    violation_type=ContractViolation.BREAKING_CHANGE,
                    severity=ContractSeverity.CRITICAL,
                    message=f"Response {status_code} schema removed"
                ))
            else:
                # Compare schemas using deepdiff
                old_schema = old_responses[status_code].get("schema", {})
                new_schema = new_responses[status_code].get("schema", {})

                diff = DeepDiff(old_schema, new_schema, ignore_order=True)

                if diff:
                    # Analyze the differences for breaking changes
                    breaking = self._analyze_schema_diff(diff)
                    severity = ContractSeverity.CRITICAL if breaking else ContractSeverity.LOW
                    violation = ContractViolation.BREAKING_CHANGE if breaking else ContractViolation.SCHEMA_MISMATCH

                    changes.append(ContractTestResult(
                        service_name=service_name,
                        endpoint=endpoint,
                        violation_type=violation,
                        severity=severity,
                        message=f"Response {status_code} schema changed",
                        details={"diff": diff}
                    ))

        return changes

    def _compare_schemas(self, old_schemas: Dict[str, Any],
                        new_schemas: Dict[str, Any],
                        service_name: str) -> List[ContractTestResult]:
        """Compare schema definitions between versions."""
        changes = []

        for schema_name in old_schemas:
            if schema_name not in new_schemas:
                changes.append(ContractTestResult(
                    service_name=service_name,
                    violation_type=ContractViolation.BREAKING_CHANGE,
                    severity=ContractSeverity.CRITICAL,
                    message=f"Schema {schema_name} was removed"
                ))
            else:
                diff = DeepDiff(old_schemas[schema_name], new_schemas[schema_name])
                if diff:
                    breaking = self._analyze_schema_diff(diff)
                    severity = ContractSeverity.CRITICAL if breaking else ContractSeverity.LOW
                    violation = ContractViolation.BREAKING_CHANGE if breaking else ContractViolation.SCHEMA_MISMATCH

                    changes.append(ContractTestResult(
                        service_name=service_name,
                        violation_type=violation,
                        severity=severity,
                        message=f"Schema {schema_name} changed",
                        details={"diff": diff}
                    ))

        return changes

    def _analyze_schema_diff(self, diff: DeepDiff) -> bool:
        """Analyze schema differences to determine if they are breaking changes."""
        breaking_indicators = [
            'dictionary_item_removed',  # Removed fields
            'type_changes',             # Type changes
            'values_changed'            # Value constraint changes
        ]

        for indicator in breaking_indicators:
            if indicator in diff:
                return True

        return False

    def get_contract_coverage(self, service_name: str, version: str) -> Dict[str, Any]:
        """Get test coverage statistics for a contract."""
        contract_key = f"{service_name}:{version}"

        if contract_key not in self.contracts:
            return {"error": f"Contract {contract_key} not found"}

        contract = self.contracts[contract_key]
        total_endpoints = len(contract.endpoints)

        # Count tested endpoints
        tested_endpoints = set()
        for result in self.test_results:
            if result.service_name == service_name and result.endpoint:
                tested_endpoints.add(result.endpoint)

        coverage_percentage = len(tested_endpoints) / total_endpoints if total_endpoints > 0 else 0

        return {
            "service_name": service_name,
            "version": version,
            "total_endpoints": total_endpoints,
            "tested_endpoints": len(tested_endpoints),
            "coverage_percentage": coverage_percentage,
            "untested_endpoints": list(set(contract.endpoints.keys()) - tested_endpoints)
        }

    def generate_contract_report(self) -> Dict[str, Any]:
        """Generate comprehensive contract testing report."""
        if not self.test_results:
            return {"message": "No contract tests executed"}

        # Group results by service
        by_service = {}
        for result in self.test_results:
            service = result.service_name
            if service not in by_service:
                by_service[service] = []
            by_service[service].append(result)

        # Generate summary
        total_tests = len(self.test_results)
        violations = [r for r in self.test_results if r.violation_type is not None]
        critical_violations = [r for r in violations if r.severity == ContractSeverity.CRITICAL]

        return {
            "summary": {
                "total_tests": total_tests,
                "total_violations": len(violations),
                "critical_violations": len(critical_violations),
                "services_tested": len(by_service),
                "overall_compliance": (total_tests - len(violations)) / total_tests if total_tests > 0 else 0
            },
            "by_service": {
                service: {
                    "total_tests": len(results),
                    "violations": len([r for r in results if r.violation_type is not None]),
                    "critical": len([r for r in results if r.severity == ContractSeverity.CRITICAL])
                }
                for service, results in by_service.items()
            },
            "violations": [
                {
                    "service": r.service_name,
                    "endpoint": r.endpoint,
                    "type": r.violation_type.value if r.violation_type else None,
                    "severity": r.severity.value,
                    "message": r.message
                }
                for r in violations
            ]
        }