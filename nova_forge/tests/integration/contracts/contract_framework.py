"""
Consumer-Driven Contracts and API Contract Testing Framework for Nova Forge.

This module provides comprehensive contract testing capabilities including
consumer-driven contracts, API schema validation, and contract versioning
with automated compatibility checking.
"""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Callable, Union

import aiofiles
import aiohttp
import jsonschema
import yaml
from pydantic import BaseModel, ValidationError


class ContractType(Enum):
    """Types of contracts."""
    HTTP_API = "http_api"
    MESSAGE_QUEUE = "message_queue"
    DATABASE = "database"
    FILE_SYSTEM = "file_system"
    GRPC = "grpc"


class ContractStatus(Enum):
    """Contract validation status."""
    VALID = "valid"
    INVALID = "invalid"
    DEPRECATED = "deprecated"
    BREAKING_CHANGE = "breaking_change"
    UNKNOWN = "unknown"


class CompatibilityLevel(Enum):
    """Contract compatibility levels."""
    NONE = "none"           # No compatibility guarantees
    BACKWARD = "backward"   # Backward compatible
    FORWARD = "forward"     # Forward compatible
    FULL = "full"          # Fully compatible


@dataclass
class ContractViolation:
    """Represents a contract violation."""
    rule: str
    severity: str  # error, warning, info
    message: str
    path: Optional[str] = None
    expected: Optional[Any] = None
    actual: Optional[Any] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'rule': self.rule,
            'severity': self.severity,
            'message': self.message,
            'path': self.path,
            'expected': self.expected,
            'actual': self.actual,
            'metadata': self.metadata
        }


@dataclass
class ContractValidationResult:
    """Result of contract validation."""
    contract_id: str
    provider: str
    consumer: str
    status: ContractStatus
    violations: List[ContractViolation]
    timestamp: datetime
    execution_time: float
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    @property
    def is_valid(self) -> bool:
        """Check if contract is valid."""
        return self.status == ContractStatus.VALID

    @property
    def has_errors(self) -> bool:
        """Check if there are error-level violations."""
        return any(v.severity == 'error' for v in self.violations)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'contract_id': self.contract_id,
            'provider': self.provider,
            'consumer': self.consumer,
            'status': self.status.value,
            'violations': [v.to_dict() for v in self.violations],
            'timestamp': self.timestamp.isoformat(),
            'execution_time': self.execution_time,
            'metadata': self.metadata,
            'is_valid': self.is_valid,
            'has_errors': self.has_errors
        }


@dataclass
class Contract:
    """Represents a service contract."""
    contract_id: str
    provider: str
    consumer: str
    contract_type: ContractType
    version: str
    specification: Dict[str, Any]
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'contract_id': self.contract_id,
            'provider': self.provider,
            'consumer': self.consumer,
            'contract_type': self.contract_type.value,
            'version': self.version,
            'specification': self.specification,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'metadata': self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Contract':
        """Create from dictionary."""
        return cls(
            contract_id=data['contract_id'],
            provider=data['provider'],
            consumer=data['consumer'],
            contract_type=ContractType(data['contract_type']),
            version=data['version'],
            specification=data['specification'],
            created_at=datetime.fromisoformat(data['created_at']),
            updated_at=datetime.fromisoformat(data['updated_at']),
            metadata=data.get('metadata', {})
        )


class ContractValidator(ABC):
    """Abstract base class for contract validators."""

    @abstractmethod
    async def validate(self, contract: Contract, actual_data: Any) -> ContractValidationResult:
        """Validate contract against actual data."""
        pass

    @abstractmethod
    def check_compatibility(self, old_contract: Contract, new_contract: Contract) -> CompatibilityLevel:
        """Check compatibility between contract versions."""
        pass


class HTTPAPIContractValidator(ContractValidator):
    """Validator for HTTP API contracts using OpenAPI specifications."""

    def __init__(self):
        self.schema_validators = {}

    async def validate(self, contract: Contract, actual_data: Any) -> ContractValidationResult:
        """Validate HTTP API contract."""
        start_time = asyncio.get_event_loop().time()
        violations = []

        try:
            spec = contract.specification
            if 'openapi' in spec or 'swagger' in spec:
                violations.extend(await self._validate_openapi_contract(contract, actual_data))
            elif 'endpoints' in spec:
                violations.extend(await self._validate_custom_contract(contract, actual_data))
            else:
                violations.append(ContractViolation(
                    rule="contract_format",
                    severity="error",
                    message="Unknown contract specification format",
                    metadata={'specification_keys': list(spec.keys())}
                ))

            # Determine overall status
            status = ContractStatus.VALID
            if any(v.severity == 'error' for v in violations):
                status = ContractStatus.INVALID

            execution_time = asyncio.get_event_loop().time() - start_time

            return ContractValidationResult(
                contract_id=contract.contract_id,
                provider=contract.provider,
                consumer=contract.consumer,
                status=status,
                violations=violations,
                timestamp=datetime.now(timezone.utc),
                execution_time=execution_time
            )

        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            return ContractValidationResult(
                contract_id=contract.contract_id,
                provider=contract.provider,
                consumer=contract.consumer,
                status=ContractStatus.UNKNOWN,
                violations=[ContractViolation(
                    rule="validation_error",
                    severity="error",
                    message=f"Contract validation failed: {str(e)}"
                )],
                timestamp=datetime.now(timezone.utc),
                execution_time=execution_time
            )

    async def _validate_openapi_contract(self, contract: Contract, response_data: Dict[str, Any]) -> List[ContractViolation]:
        """Validate against OpenAPI specification."""
        violations = []
        spec = contract.specification

        try:
            # Validate response status code
            expected_responses = spec.get('paths', {}).get(response_data.get('path', ''), {}).get(response_data.get('method', 'get'), {}).get('responses', {})
            actual_status = response_data.get('status_code')

            if str(actual_status) not in expected_responses and 'default' not in expected_responses:
                violations.append(ContractViolation(
                    rule="response_status",
                    severity="error",
                    message=f"Unexpected response status code",
                    expected=list(expected_responses.keys()),
                    actual=actual_status
                ))

            # Validate response schema
            response_spec = expected_responses.get(str(actual_status), expected_responses.get('default', {}))
            content_spec = response_spec.get('content', {})

            if content_spec and 'application/json' in content_spec:
                schema = content_spec['application/json'].get('schema', {})
                if schema:
                    violations.extend(self._validate_json_schema(schema, response_data.get('json', {})))

            # Validate headers
            headers_spec = response_spec.get('headers', {})
            actual_headers = response_data.get('headers', {})

            for header_name, header_spec in headers_spec.items():
                if header_spec.get('required', False) and header_name not in actual_headers:
                    violations.append(ContractViolation(
                        rule="required_header",
                        severity="error",
                        message=f"Required header '{header_name}' missing",
                        path=f"headers.{header_name}",
                        expected="present",
                        actual="missing"
                    ))

        except Exception as e:
            violations.append(ContractViolation(
                rule="openapi_validation",
                severity="error",
                message=f"OpenAPI validation error: {str(e)}"
            ))

        return violations

    async def _validate_custom_contract(self, contract: Contract, response_data: Dict[str, Any]) -> List[ContractViolation]:
        """Validate against custom contract specification."""
        violations = []
        spec = contract.specification

        try:
            endpoints = spec.get('endpoints', [])
            path = response_data.get('path', '')
            method = response_data.get('method', 'GET').upper()

            # Find matching endpoint
            matching_endpoint = None
            for endpoint in endpoints:
                if endpoint.get('path') == path and endpoint.get('method', 'GET').upper() == method:
                    matching_endpoint = endpoint
                    break

            if not matching_endpoint:
                violations.append(ContractViolation(
                    rule="endpoint_not_found",
                    severity="warning",
                    message=f"Endpoint {method} {path} not defined in contract"
                ))
                return violations

            # Validate response
            expected_status_codes = matching_endpoint.get('response', {}).get('status_codes', [200])
            actual_status = response_data.get('status_code')

            if actual_status not in expected_status_codes:
                violations.append(ContractViolation(
                    rule="response_status",
                    severity="error",
                    message=f"Unexpected response status code",
                    expected=expected_status_codes,
                    actual=actual_status
                ))

            # Validate response schema
            response_schema = matching_endpoint.get('response', {}).get('schema')
            if response_schema:
                violations.extend(self._validate_json_schema(response_schema, response_data.get('json', {})))

        except Exception as e:
            violations.append(ContractViolation(
                rule="custom_validation",
                severity="error",
                message=f"Custom contract validation error: {str(e)}"
            ))

        return violations

    def _validate_json_schema(self, schema: Dict[str, Any], data: Any) -> List[ContractViolation]:
        """Validate data against JSON schema."""
        violations = []

        try:
            jsonschema.validate(data, schema)
        except jsonschema.ValidationError as e:
            violations.append(ContractViolation(
                rule="json_schema",
                severity="error",
                message=e.message,
                path=".".join(str(p) for p in e.absolute_path),
                expected=e.schema,
                actual=e.instance
            ))
        except jsonschema.SchemaError as e:
            violations.append(ContractViolation(
                rule="schema_error",
                severity="error",
                message=f"Invalid schema: {e.message}"
            ))

        return violations

    def check_compatibility(self, old_contract: Contract, new_contract: Contract) -> CompatibilityLevel:
        """Check compatibility between OpenAPI contract versions."""
        if old_contract.contract_type != ContractType.HTTP_API or new_contract.contract_type != ContractType.HTTP_API:
            return CompatibilityLevel.NONE

        old_spec = old_contract.specification
        new_spec = new_contract.specification

        breaking_changes = []

        # Check for removed endpoints
        old_paths = set(old_spec.get('paths', {}).keys())
        new_paths = set(new_spec.get('paths', {}).keys())
        removed_paths = old_paths - new_paths

        if removed_paths:
            breaking_changes.append(f"Removed endpoints: {', '.join(removed_paths)}")

        # Check for removed methods
        for path in old_paths.intersection(new_paths):
            old_methods = set(old_spec['paths'][path].keys())
            new_methods = set(new_spec['paths'][path].keys())
            removed_methods = old_methods - new_methods

            if removed_methods:
                breaking_changes.append(f"Removed methods for {path}: {', '.join(removed_methods)}")

        # Check for changed response schemas (simplified check)
        for path in old_paths.intersection(new_paths):
            for method in old_spec['paths'][path].keys():
                if method in new_spec['paths'][path]:
                    old_responses = old_spec['paths'][path][method].get('responses', {})
                    new_responses = new_spec['paths'][path][method].get('responses', {})

                    for status_code in old_responses.keys():
                        if status_code not in new_responses:
                            breaking_changes.append(f"Removed response {status_code} for {method} {path}")

        if breaking_changes:
            logging.warning(f"Breaking changes detected: {'; '.join(breaking_changes)}")
            return CompatibilityLevel.NONE
        else:
            return CompatibilityLevel.BACKWARD


class MessageQueueContractValidator(ContractValidator):
    """Validator for message queue contracts."""

    async def validate(self, contract: Contract, message_data: Any) -> ContractValidationResult:
        """Validate message queue contract."""
        start_time = asyncio.get_event_loop().time()
        violations = []

        try:
            spec = contract.specification
            message_schema = spec.get('message_schema', {})

            if message_schema:
                violations.extend(self._validate_json_schema(message_schema, message_data))

            # Validate message properties
            required_properties = spec.get('required_properties', [])
            if isinstance(message_data, dict):
                for prop in required_properties:
                    if prop not in message_data:
                        violations.append(ContractViolation(
                            rule="required_property",
                            severity="error",
                            message=f"Required property '{prop}' missing from message",
                            path=prop,
                            expected="present",
                            actual="missing"
                        ))

            status = ContractStatus.VALID if not any(v.severity == 'error' for v in violations) else ContractStatus.INVALID
            execution_time = asyncio.get_event_loop().time() - start_time

            return ContractValidationResult(
                contract_id=contract.contract_id,
                provider=contract.provider,
                consumer=contract.consumer,
                status=status,
                violations=violations,
                timestamp=datetime.now(timezone.utc),
                execution_time=execution_time
            )

        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            return ContractValidationResult(
                contract_id=contract.contract_id,
                provider=contract.provider,
                consumer=contract.consumer,
                status=ContractStatus.UNKNOWN,
                violations=[ContractViolation(
                    rule="validation_error",
                    severity="error",
                    message=f"Message validation failed: {str(e)}"
                )],
                timestamp=datetime.now(timezone.utc),
                execution_time=execution_time
            )

    def _validate_json_schema(self, schema: Dict[str, Any], data: Any) -> List[ContractViolation]:
        """Validate data against JSON schema."""
        violations = []

        try:
            jsonschema.validate(data, schema)
        except jsonschema.ValidationError as e:
            violations.append(ContractViolation(
                rule="json_schema",
                severity="error",
                message=e.message,
                path=".".join(str(p) for p in e.absolute_path),
                expected=e.schema,
                actual=e.instance
            ))

        return violations

    def check_compatibility(self, old_contract: Contract, new_contract: Contract) -> CompatibilityLevel:
        """Check compatibility between message contracts."""
        # Simplified compatibility check
        old_schema = old_contract.specification.get('message_schema', {})
        new_schema = new_contract.specification.get('message_schema', {})

        # Check if all required fields from old schema are still present
        old_required = set(old_schema.get('required', []))
        new_required = set(new_schema.get('required', []))

        if old_required.issubset(new_required):
            return CompatibilityLevel.BACKWARD
        else:
            return CompatibilityLevel.NONE


class ContractRegistry:
    """Registry for managing contracts."""

    def __init__(self, storage_path: Path = Path("contracts")):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.contracts: Dict[str, Contract] = {}
        self.validators: Dict[ContractType, ContractValidator] = {
            ContractType.HTTP_API: HTTPAPIContractValidator(),
            ContractType.MESSAGE_QUEUE: MessageQueueContractValidator()
        }
        self.load_contracts()

    def load_contracts(self):
        """Load contracts from storage."""
        contracts_file = self.storage_path / "contracts.json"
        if contracts_file.exists():
            try:
                with open(contracts_file, 'r') as f:
                    data = json.load(f)

                for contract_data in data.get('contracts', []):
                    contract = Contract.from_dict(contract_data)
                    self.contracts[contract.contract_id] = contract

            except Exception as e:
                logging.error(f"Failed to load contracts: {str(e)}")

    def save_contracts(self):
        """Save contracts to storage."""
        contracts_file = self.storage_path / "contracts.json"

        data = {
            'contracts': [contract.to_dict() for contract in self.contracts.values()],
            'updated_at': datetime.now(timezone.utc).isoformat()
        }

        with open(contracts_file, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def register_contract(self, contract: Contract):
        """Register a new contract."""
        self.contracts[contract.contract_id] = contract
        self.save_contracts()

    def get_contract(self, contract_id: str) -> Optional[Contract]:
        """Get contract by ID."""
        return self.contracts.get(contract_id)

    def get_contracts_by_provider(self, provider: str) -> List[Contract]:
        """Get contracts by provider."""
        return [c for c in self.contracts.values() if c.provider == provider]

    def get_contracts_by_consumer(self, consumer: str) -> List[Contract]:
        """Get contracts by consumer."""
        return [c for c in self.contracts.values() if c.consumer == consumer]

    def remove_contract(self, contract_id: str):
        """Remove contract."""
        if contract_id in self.contracts:
            del self.contracts[contract_id]
            self.save_contracts()

    async def validate_contract(self, contract_id: str, actual_data: Any) -> Optional[ContractValidationResult]:
        """Validate data against contract."""
        contract = self.get_contract(contract_id)
        if not contract:
            return None

        validator = self.validators.get(contract.contract_type)
        if not validator:
            return ContractValidationResult(
                contract_id=contract_id,
                provider=contract.provider,
                consumer=contract.consumer,
                status=ContractStatus.UNKNOWN,
                violations=[ContractViolation(
                    rule="no_validator",
                    severity="error",
                    message=f"No validator available for contract type {contract.contract_type.value}"
                )],
                timestamp=datetime.now(timezone.utc),
                execution_time=0.0
            )

        return await validator.validate(contract, actual_data)

    def check_compatibility(self, old_contract_id: str, new_contract_id: str) -> Optional[CompatibilityLevel]:
        """Check compatibility between contract versions."""
        old_contract = self.get_contract(old_contract_id)
        new_contract = self.get_contract(new_contract_id)

        if not old_contract or not new_contract:
            return None

        if old_contract.contract_type != new_contract.contract_type:
            return CompatibilityLevel.NONE

        validator = self.validators.get(old_contract.contract_type)
        if not validator:
            return CompatibilityLevel.NONE

        return validator.check_compatibility(old_contract, new_contract)


class ContractTestFramework:
    """Main framework for contract testing."""

    def __init__(self, storage_path: Path = Path("contract_tests")):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.registry = ContractRegistry(storage_path / "registry")
        self.validation_results: List[ContractValidationResult] = []

    async def register_http_api_contract(self, contract_id: str, provider: str, consumer: str,
                                       openapi_spec: Dict[str, Any], version: str = "1.0.0") -> Contract:
        """Register HTTP API contract with OpenAPI specification."""
        contract = Contract(
            contract_id=contract_id,
            provider=provider,
            consumer=consumer,
            contract_type=ContractType.HTTP_API,
            version=version,
            specification=openapi_spec,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )

        self.registry.register_contract(contract)
        return contract

    async def register_message_contract(self, contract_id: str, provider: str, consumer: str,
                                      message_schema: Dict[str, Any], version: str = "1.0.0") -> Contract:
        """Register message queue contract."""
        contract = Contract(
            contract_id=contract_id,
            provider=provider,
            consumer=consumer,
            contract_type=ContractType.MESSAGE_QUEUE,
            version=version,
            specification={'message_schema': message_schema},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )

        self.registry.register_contract(contract)
        return contract

    async def validate_api_response(self, contract_id: str, method: str, path: str,
                                  status_code: int, headers: Dict[str, str],
                                  response_body: Any) -> ContractValidationResult:
        """Validate API response against contract."""
        response_data = {
            'method': method,
            'path': path,
            'status_code': status_code,
            'headers': headers,
            'json': response_body if isinstance(response_body, (dict, list)) else None,
            'body': response_body if isinstance(response_body, str) else None
        }

        result = await self.registry.validate_contract(contract_id, response_data)
        if result:
            self.validation_results.append(result)
        return result

    async def validate_message(self, contract_id: str, message_data: Any) -> ContractValidationResult:
        """Validate message against contract."""
        result = await self.registry.validate_contract(contract_id, message_data)
        if result:
            self.validation_results.append(result)
        return result

    async def run_contract_tests(self, provider_base_url: str, contracts: List[str] = None) -> List[ContractValidationResult]:
        """Run automated contract tests against a provider."""
        results = []

        if contracts is None:
            contracts = list(self.registry.contracts.keys())

        for contract_id in contracts:
            contract = self.registry.get_contract(contract_id)
            if not contract or contract.contract_type != ContractType.HTTP_API:
                continue

            # Execute tests for each endpoint
            spec = contract.specification
            for path, path_spec in spec.get('paths', {}).items():
                for method, method_spec in path_spec.items():
                    if method.lower() in ['get', 'post', 'put', 'patch', 'delete']:
                        try:
                            result = await self._test_api_endpoint(
                                contract_id, provider_base_url, path, method.upper()
                            )
                            results.append(result)
                        except Exception as e:
                            logging.error(f"Error testing {method} {path}: {str(e)}")

        return results

    async def _test_api_endpoint(self, contract_id: str, base_url: str, path: str, method: str) -> ContractValidationResult:
        """Test a single API endpoint."""
        url = f"{base_url.rstrip('/')}{path}"

        async with aiohttp.ClientSession() as session:
            try:
                async with session.request(method, url) as response:
                    headers = dict(response.headers)
                    body = await response.text()

                    try:
                        json_body = await response.json()
                    except:
                        json_body = None

                    return await self.validate_api_response(
                        contract_id, method, path, response.status, headers, json_body or body
                    )

            except Exception as e:
                # Create error result
                contract = self.registry.get_contract(contract_id)
                return ContractValidationResult(
                    contract_id=contract_id,
                    provider=contract.provider if contract else "unknown",
                    consumer=contract.consumer if contract else "unknown",
                    status=ContractStatus.UNKNOWN,
                    violations=[ContractViolation(
                        rule="endpoint_test",
                        severity="error",
                        message=f"Failed to test endpoint: {str(e)}"
                    )],
                    timestamp=datetime.now(timezone.utc),
                    execution_time=0.0
                )

    def generate_contract_report(self) -> Dict[str, Any]:
        """Generate comprehensive contract testing report."""
        total_validations = len(self.validation_results)
        valid_contracts = len([r for r in self.validation_results if r.is_valid])
        invalid_contracts = len([r for r in self.validation_results if not r.is_valid])

        # Group by contract
        contracts_summary = {}
        for result in self.validation_results:
            if result.contract_id not in contracts_summary:
                contracts_summary[result.contract_id] = {
                    'total_validations': 0,
                    'valid_validations': 0,
                    'invalid_validations': 0,
                    'provider': result.provider,
                    'consumer': result.consumer
                }

            summary = contracts_summary[result.contract_id]
            summary['total_validations'] += 1

            if result.is_valid:
                summary['valid_validations'] += 1
            else:
                summary['invalid_validations'] += 1

        # Violation analysis
        violation_stats = {}
        for result in self.validation_results:
            for violation in result.violations:
                rule = violation.rule
                if rule not in violation_stats:
                    violation_stats[rule] = {'error': 0, 'warning': 0, 'info': 0}
                violation_stats[rule][violation.severity] += 1

        return {
            'summary': {
                'total_validations': total_validations,
                'valid_contracts': valid_contracts,
                'invalid_contracts': invalid_contracts,
                'success_rate': valid_contracts / total_validations if total_validations > 0 else 0,
                'total_contracts': len(self.registry.contracts)
            },
            'contracts': contracts_summary,
            'violations': violation_stats,
            'generated_at': datetime.now(timezone.utc).isoformat()
        }

    async def save_validation_results(self):
        """Save validation results to file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = self.storage_path / f"validation_results_{timestamp}.json"

        data = {
            'results': [result.to_dict() for result in self.validation_results],
            'report': self.generate_contract_report()
        }

        async with aiofiles.open(results_file, 'w') as f:
            await f.write(json.dumps(data, indent=2, default=str))


# Factory functions for common contract patterns
def create_rest_api_contract(contract_id: str, provider: str, consumer: str,
                           base_path: str = "/api/v1") -> Dict[str, Any]:
    """Create a standard REST API contract specification."""
    return {
        "openapi": "3.0.0",
        "info": {
            "title": f"{provider} API",
            "version": "1.0.0",
            "description": f"API contract between {provider} and {consumer}"
        },
        "servers": [
            {"url": base_path}
        ],
        "paths": {
            "/health": {
                "get": {
                    "summary": "Health check",
                    "responses": {
                        "200": {
                            "description": "Service is healthy",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "status": {"type": "string", "enum": ["healthy"]},
                                            "timestamp": {"type": "string", "format": "date-time"}
                                        },
                                        "required": ["status"]
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }


def create_message_contract(schema_properties: Dict[str, Any], required_fields: List[str] = None) -> Dict[str, Any]:
    """Create a message queue contract specification."""
    return {
        "type": "object",
        "properties": schema_properties,
        "required": required_fields or [],
        "additionalProperties": False
    }


# Pytest integration
class ContractTest:
    """Pytest-compatible contract test wrapper."""

    def __init__(self, framework: ContractTestFramework, contract_id: str):
        self.framework = framework
        self.contract_id = contract_id

    async def test_contract_compliance(self, provider_url: str):
        """Test contract compliance."""
        results = await self.framework.run_contract_tests(provider_url, [self.contract_id])

        assert results, f"No test results for contract {self.contract_id}"

        failed_results = [r for r in results if not r.is_valid]
        if failed_results:
            failure_details = []
            for result in failed_results:
                for violation in result.violations:
                    if violation.severity == 'error':
                        failure_details.append(f"{violation.rule}: {violation.message}")

            assert False, f"Contract violations found:\n" + "\n".join(failure_details)