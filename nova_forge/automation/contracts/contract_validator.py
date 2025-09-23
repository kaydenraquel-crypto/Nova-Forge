"""
API Contract Validator for Nova Forge

Automated API contract validation and compatibility checking system
that ensures API contracts are consistent, valid, and backward compatible.
"""

import asyncio
import json
import logging
import yaml
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Union
from dataclasses import dataclass, field
from enum import Enum

import jsonschema
from jsonschema import validate, ValidationError
import openapi_spec_validator
from openapi_spec_validator import validate_spec
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Severity levels for validation issues."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class CompatibilityLevel(Enum):
    """API compatibility levels."""
    BREAKING = "breaking"
    NON_BREAKING = "non_breaking"
    BACKWARD_COMPATIBLE = "backward_compatible"


@dataclass
class ValidationIssue:
    """Represents a validation issue."""
    severity: ValidationSeverity
    rule: str
    message: str
    path: str
    line_number: Optional[int] = None
    suggestion: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "severity": self.severity.value,
            "rule": self.rule,
            "message": self.message,
            "path": self.path,
            "line_number": self.line_number,
            "suggestion": self.suggestion,
            "metadata": self.metadata
        }


@dataclass
class ValidationResult:
    """Result of contract validation."""
    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    warnings: List[ValidationIssue] = field(default_factory=list)
    errors: List[ValidationIssue] = field(default_factory=list)
    contract_path: Optional[str] = None
    validation_time: Optional[datetime] = None

    def __post_init__(self):
        """Categorize issues by severity."""
        self.errors = [issue for issue in self.issues if issue.severity == ValidationSeverity.ERROR]
        self.warnings = [issue for issue in self.issues if issue.severity == ValidationSeverity.WARNING]

    @property
    def has_errors(self) -> bool:
        """Check if there are any errors."""
        return len(self.errors) > 0

    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return len(self.warnings) > 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "is_valid": self.is_valid,
            "contract_path": self.contract_path,
            "validation_time": self.validation_time.isoformat() if self.validation_time else None,
            "summary": {
                "total_issues": len(self.issues),
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "info": len([i for i in self.issues if i.severity == ValidationSeverity.INFO])
            },
            "issues": [issue.to_dict() for issue in self.issues]
        }


@dataclass
class CompatibilityResult:
    """Result of compatibility checking."""
    is_compatible: bool
    compatibility_level: CompatibilityLevel
    breaking_changes: List[ValidationIssue] = field(default_factory=list)
    changes: List[ValidationIssue] = field(default_factory=list)
    old_version: Optional[str] = None
    new_version: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "is_compatible": self.is_compatible,
            "compatibility_level": self.compatibility_level.value,
            "old_version": self.old_version,
            "new_version": self.new_version,
            "summary": {
                "breaking_changes": len(self.breaking_changes),
                "total_changes": len(self.changes)
            },
            "breaking_changes": [change.to_dict() for change in self.breaking_changes],
            "changes": [change.to_dict() for change in self.changes]
        }


class ContractValidator:
    """
    Main API contract validator with support for OpenAPI specifications.

    Features:
    - OpenAPI 3.0/3.1 validation
    - Custom validation rules
    - Backward compatibility checking
    - Contract diff analysis
    - Automated suggestions
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.validation_rules = self._load_validation_rules()
        self.custom_validators = {}

        # Validation settings
        self.strict_mode = self.config.get("strict_mode", False)
        self.allow_deprecated = self.config.get("allow_deprecated", True)
        self.max_path_depth = self.config.get("max_path_depth", 10)
        self.required_headers = self.config.get("required_headers", [])

        logger.info("Contract validator initialized")

    def _load_validation_rules(self) -> Dict[str, Any]:
        """Load validation rules configuration."""
        default_rules = {
            "enforce_version": True,
            "require_description": True,
            "max_path_parameters": 5,
            "require_examples": False,
            "enforce_naming_convention": True,
            "check_response_schemas": True,
            "validate_security_schemes": True,
            "check_parameter_consistency": True,
            "require_error_responses": True,
            "validate_media_types": True
        }

        # Override with config if provided
        config_rules = self.config.get("validation_rules", {})
        return {**default_rules, **config_rules}

    async def validate_contract(self, contract_path: Union[str, Path]) -> ValidationResult:
        """
        Validate an API contract file.

        Args:
            contract_path: Path to the contract file (JSON/YAML)

        Returns:
            ValidationResult with validation issues and status
        """
        contract_path = Path(contract_path)
        result = ValidationResult(
            is_valid=True,
            contract_path=str(contract_path),
            validation_time=datetime.now()
        )

        try:
            # Load contract content
            contract_data = await self._load_contract(contract_path)
            if not contract_data:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    rule="file_loading",
                    message="Failed to load contract file",
                    path=str(contract_path)
                ))
                result.is_valid = False
                return result

            # Perform various validation checks
            await self._validate_openapi_spec(contract_data, result)
            await self._validate_custom_rules(contract_data, result)
            await self._validate_security(contract_data, result)
            await self._validate_documentation(contract_data, result)
            await self._validate_examples(contract_data, result)

            # Set final validation status
            result.is_valid = not result.has_errors

        except Exception as e:
            logger.error(f"Validation error for {contract_path}: {e}")
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="validation_exception",
                message=f"Validation failed: {str(e)}",
                path=str(contract_path)
            ))
            result.is_valid = False

        return result

    async def _load_contract(self, contract_path: Path) -> Optional[Dict[str, Any]]:
        """Load contract from file (JSON or YAML)."""
        if not contract_path.exists():
            return None

        try:
            content = contract_path.read_text(encoding='utf-8')

            if contract_path.suffix.lower() in ['.yaml', '.yml']:
                return yaml.safe_load(content)
            elif contract_path.suffix.lower() == '.json':
                return json.loads(content)
            else:
                # Try to detect format
                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    return yaml.safe_load(content)

        except Exception as e:
            logger.error(f"Error loading contract {contract_path}: {e}")
            return None

    async def _validate_openapi_spec(self, contract_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate OpenAPI specification format."""
        try:
            # Check if it's an OpenAPI spec
            if 'openapi' not in contract_data and 'swagger' not in contract_data:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    rule="openapi_version",
                    message="Contract doesn't specify OpenAPI or Swagger version",
                    path="/"
                ))
                return

            # Validate using openapi-spec-validator
            validate_spec(contract_data)

        except OpenAPIValidationError as e:
            for error in e.args:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    rule="openapi_validation",
                    message=str(error),
                    path="/"
                ))

        except Exception as e:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="openapi_validation",
                message=f"OpenAPI validation failed: {str(e)}",
                path="/"
            ))

    async def _validate_custom_rules(self, contract_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate custom business rules."""

        # Check version requirement
        if self.validation_rules.get("enforce_version"):
            if 'info' not in contract_data or 'version' not in contract_data.get('info', {}):
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    rule="require_version",
                    message="API version is required in info section",
                    path="/info/version",
                    suggestion="Add version field to info section"
                ))

        # Check description requirement
        if self.validation_rules.get("require_description"):
            if 'info' not in contract_data or not contract_data.get('info', {}).get('description', '').strip():
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    rule="require_description",
                    message="API description is missing or empty",
                    path="/info/description",
                    suggestion="Add a meaningful description to the info section"
                ))

        # Validate paths
        await self._validate_paths(contract_data, result)

        # Validate components
        await self._validate_components(contract_data, result)

    async def _validate_paths(self, contract_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate API paths and operations."""
        paths = contract_data.get('paths', {})

        for path, path_item in paths.items():
            # Check path depth
            path_segments = [seg for seg in path.split('/') if seg]
            if len(path_segments) > self.max_path_depth:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    rule="max_path_depth",
                    message=f"Path depth ({len(path_segments)}) exceeds maximum ({self.max_path_depth})",
                    path=f"/paths{path}",
                    suggestion="Consider restructuring deeply nested paths"
                ))

            # Check path parameters
            path_params = [seg for seg in path_segments if seg.startswith('{') and seg.endswith('}')]
            if len(path_params) > self.validation_rules.get("max_path_parameters", 5):
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    rule="max_path_parameters",
                    message=f"Too many path parameters ({len(path_params)})",
                    path=f"/paths{path}",
                    suggestion="Consider reducing the number of path parameters"
                ))

            # Validate operations
            if isinstance(path_item, dict):
                for method, operation in path_item.items():
                    if method.lower() in ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']:
                        await self._validate_operation(path, method, operation, result)

    async def _validate_operation(self, path: str, method: str, operation: Dict[str, Any], result: ValidationResult) -> None:
        """Validate individual operation."""
        operation_path = f"/paths{path}/{method.lower()}"

        # Check operation description
        if self.validation_rules.get("require_description") and not operation.get('description', '').strip():
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                rule="operation_description",
                message=f"Operation {method.upper()} {path} missing description",
                path=f"{operation_path}/description",
                suggestion="Add operation description"
            ))

        # Check response schemas
        if self.validation_rules.get("check_response_schemas"):
            responses = operation.get('responses', {})
            for status_code, response in responses.items():
                if isinstance(response, dict) and 'content' in response:
                    for media_type, media_schema in response['content'].items():
                        if 'schema' not in media_schema:
                            result.issues.append(ValidationIssue(
                                severity=ValidationSeverity.WARNING,
                                rule="response_schema",
                                message=f"Response {status_code} missing schema for {media_type}",
                                path=f"{operation_path}/responses/{status_code}/content/{media_type}/schema",
                                suggestion="Add response schema definition"
                            ))

        # Check error responses
        if self.validation_rules.get("require_error_responses"):
            responses = operation.get('responses', {})
            has_error_response = any(code for code in responses.keys() if str(code).startswith(('4', '5')))
            if not has_error_response:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    rule="error_responses",
                    message=f"Operation {method.upper()} {path} has no error response definitions",
                    path=f"{operation_path}/responses",
                    suggestion="Consider adding 4xx and 5xx error responses"
                ))

    async def _validate_components(self, contract_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate components section."""
        components = contract_data.get('components', {})

        # Validate schemas
        schemas = components.get('schemas', {})
        for schema_name, schema_def in schemas.items():
            await self._validate_schema(schema_name, schema_def, result)

        # Validate security schemes
        if self.validation_rules.get("validate_security_schemes"):
            security_schemes = components.get('securitySchemes', {})
            for scheme_name, scheme_def in security_schemes.items():
                await self._validate_security_scheme(scheme_name, scheme_def, result)

    async def _validate_schema(self, schema_name: str, schema_def: Dict[str, Any], result: ValidationResult) -> None:
        """Validate individual schema definition."""
        schema_path = f"/components/schemas/{schema_name}"

        # Check for description
        if self.validation_rules.get("require_description") and not schema_def.get('description', '').strip():
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="schema_description",
                message=f"Schema '{schema_name}' missing description",
                path=f"{schema_path}/description",
                suggestion="Add schema description"
            ))

        # Check for examples
        if self.validation_rules.get("require_examples") and 'example' not in schema_def and 'examples' not in schema_def:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="schema_examples",
                message=f"Schema '{schema_name}' missing examples",
                path=f"{schema_path}/example",
                suggestion="Add schema examples"
            ))

    async def _validate_security_scheme(self, scheme_name: str, scheme_def: Dict[str, Any], result: ValidationResult) -> None:
        """Validate security scheme definition."""
        scheme_path = f"/components/securitySchemes/{scheme_name}"
        scheme_type = scheme_def.get('type')

        if not scheme_type:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="security_scheme_type",
                message=f"Security scheme '{scheme_name}' missing type",
                path=f"{scheme_path}/type"
            ))
            return

        # Validate based on type
        if scheme_type == 'apiKey':
            if 'name' not in scheme_def:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    rule="api_key_name",
                    message=f"API key security scheme '{scheme_name}' missing name",
                    path=f"{scheme_path}/name"
                ))
            if 'in' not in scheme_def:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    rule="api_key_location",
                    message=f"API key security scheme '{scheme_name}' missing 'in' field",
                    path=f"{scheme_path}/in"
                ))

        elif scheme_type == 'oauth2':
            if 'flows' not in scheme_def:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    rule="oauth2_flows",
                    message=f"OAuth2 security scheme '{scheme_name}' missing flows",
                    path=f"{scheme_path}/flows"
                ))

    async def _validate_security(self, contract_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate security configurations."""
        # Check global security
        if 'security' not in contract_data:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="global_security",
                message="No global security requirements defined",
                path="/security",
                suggestion="Consider adding global security requirements"
            ))

        # Check for HTTPS enforcement
        servers = contract_data.get('servers', [])
        for i, server in enumerate(servers):
            if isinstance(server, dict) and 'url' in server:
                if server['url'].startswith('http://'):
                    result.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        rule="https_enforcement",
                        message=f"Server {i} uses HTTP instead of HTTPS",
                        path=f"/servers/{i}/url",
                        suggestion="Use HTTPS for security"
                    ))

    async def _validate_documentation(self, contract_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate documentation completeness."""
        info = contract_data.get('info', {})

        # Check for contact information
        if 'contact' not in info:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="contact_info",
                message="Contact information missing",
                path="/info/contact",
                suggestion="Add contact information for API support"
            ))

        # Check for license
        if 'license' not in info:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="license_info",
                message="License information missing",
                path="/info/license",
                suggestion="Add license information"
            ))

        # Check for external documentation
        if 'externalDocs' not in contract_data:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="external_docs",
                message="External documentation not specified",
                path="/externalDocs",
                suggestion="Add links to external documentation"
            ))

    async def _validate_examples(self, contract_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate examples in the contract."""
        if not self.validation_rules.get("require_examples"):
            return

        # Check for examples in request/response bodies
        paths = contract_data.get('paths', {})
        for path, path_item in paths.items():
            if isinstance(path_item, dict):
                for method, operation in path_item.items():
                    if method.lower() in ['post', 'put', 'patch'] and isinstance(operation, dict):
                        # Check request body examples
                        request_body = operation.get('requestBody', {})
                        if 'content' in request_body:
                            for media_type, media_schema in request_body['content'].items():
                                if 'example' not in media_schema and 'examples' not in media_schema:
                                    result.issues.append(ValidationIssue(
                                        severity=ValidationSeverity.INFO,
                                        rule="request_examples",
                                        message=f"Request body missing examples for {method.upper()} {path}",
                                        path=f"/paths{path}/{method}/requestBody/content/{media_type}",
                                        suggestion="Add request body examples"
                                    ))

    async def check_compatibility(
        self,
        old_contract_path: Union[str, Path],
        new_contract_path: Union[str, Path]
    ) -> CompatibilityResult:
        """
        Check backward compatibility between two contract versions.

        Args:
            old_contract_path: Path to the old contract version
            new_contract_path: Path to the new contract version

        Returns:
            CompatibilityResult with compatibility analysis
        """
        try:
            # Load both contracts
            old_contract = await self._load_contract(Path(old_contract_path))
            new_contract = await self._load_contract(Path(new_contract_path))

            if not old_contract or not new_contract:
                return CompatibilityResult(
                    is_compatible=False,
                    compatibility_level=CompatibilityLevel.BREAKING,
                    breaking_changes=[ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        rule="contract_loading",
                        message="Failed to load one or both contracts",
                        path="/"
                    )]
                )

            # Extract versions
            old_version = old_contract.get('info', {}).get('version')
            new_version = new_contract.get('info', {}).get('version')

            result = CompatibilityResult(
                is_compatible=True,
                compatibility_level=CompatibilityLevel.BACKWARD_COMPATIBLE,
                old_version=old_version,
                new_version=new_version
            )

            # Perform compatibility checks
            await self._check_path_compatibility(old_contract, new_contract, result)
            await self._check_schema_compatibility(old_contract, new_contract, result)
            await self._check_security_compatibility(old_contract, new_contract, result)

            # Determine overall compatibility
            if result.breaking_changes:
                result.is_compatible = False
                result.compatibility_level = CompatibilityLevel.BREAKING
            elif result.changes:
                result.compatibility_level = CompatibilityLevel.NON_BREAKING

            return result

        except Exception as e:
            logger.error(f"Compatibility check failed: {e}")
            return CompatibilityResult(
                is_compatible=False,
                compatibility_level=CompatibilityLevel.BREAKING,
                breaking_changes=[ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    rule="compatibility_check",
                    message=f"Compatibility check failed: {str(e)}",
                    path="/"
                )]
            )

    async def _check_path_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        result: CompatibilityResult
    ) -> None:
        """Check path compatibility between contracts."""
        old_paths = set(old_contract.get('paths', {}).keys())
        new_paths = set(new_contract.get('paths', {}).keys())

        # Check for removed paths
        removed_paths = old_paths - new_paths
        for path in removed_paths:
            result.breaking_changes.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="path_removed",
                message=f"Path '{path}' was removed",
                path=f"/paths{path}"
            ))

        # Check for added paths (non-breaking)
        added_paths = new_paths - old_paths
        for path in added_paths:
            result.changes.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="path_added",
                message=f"Path '{path}' was added",
                path=f"/paths{path}"
            ))

        # Check existing paths for operation changes
        common_paths = old_paths & new_paths
        for path in common_paths:
            await self._check_operation_compatibility(
                path,
                old_contract['paths'][path],
                new_contract['paths'][path],
                result
            )

    async def _check_operation_compatibility(
        self,
        path: str,
        old_path_item: Dict[str, Any],
        new_path_item: Dict[str, Any],
        result: CompatibilityResult
    ) -> None:
        """Check operation compatibility for a specific path."""
        http_methods = ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']

        old_operations = {method: op for method, op in old_path_item.items() if method.lower() in http_methods}
        new_operations = {method: op for method, op in new_path_item.items() if method.lower() in http_methods}

        # Check for removed operations
        removed_operations = set(old_operations.keys()) - set(new_operations.keys())
        for method in removed_operations:
            result.breaking_changes.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="operation_removed",
                message=f"Operation {method.upper()} was removed from {path}",
                path=f"/paths{path}/{method.lower()}"
            ))

        # Check for added operations (non-breaking)
        added_operations = set(new_operations.keys()) - set(old_operations.keys())
        for method in added_operations:
            result.changes.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                rule="operation_added",
                message=f"Operation {method.upper()} was added to {path}",
                path=f"/paths{path}/{method.lower()}"
            ))

    async def _check_schema_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        result: CompatibilityResult
    ) -> None:
        """Check schema compatibility between contracts."""
        old_schemas = old_contract.get('components', {}).get('schemas', {})
        new_schemas = new_contract.get('components', {}).get('schemas', {})

        # Check for removed schemas
        removed_schemas = set(old_schemas.keys()) - set(new_schemas.keys())
        for schema_name in removed_schemas:
            result.breaking_changes.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="schema_removed",
                message=f"Schema '{schema_name}' was removed",
                path=f"/components/schemas/{schema_name}"
            ))

        # Check existing schemas for breaking changes
        common_schemas = set(old_schemas.keys()) & set(new_schemas.keys())
        for schema_name in common_schemas:
            await self._check_individual_schema_compatibility(
                schema_name,
                old_schemas[schema_name],
                new_schemas[schema_name],
                result
            )

    async def _check_individual_schema_compatibility(
        self,
        schema_name: str,
        old_schema: Dict[str, Any],
        new_schema: Dict[str, Any],
        result: CompatibilityResult
    ) -> None:
        """Check compatibility of individual schema."""
        schema_path = f"/components/schemas/{schema_name}"

        # Check for removed required properties
        old_required = set(old_schema.get('required', []))
        new_required = set(new_schema.get('required', []))

        # Adding required properties is breaking
        added_required = new_required - old_required
        for prop in added_required:
            result.breaking_changes.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="required_property_added",
                message=f"Required property '{prop}' added to schema '{schema_name}'",
                path=f"{schema_path}/required"
            ))

        # Check for removed properties
        old_properties = set(old_schema.get('properties', {}).keys())
        new_properties = set(new_schema.get('properties', {}).keys())

        removed_properties = old_properties - new_properties
        for prop in removed_properties:
            result.breaking_changes.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="property_removed",
                message=f"Property '{prop}' removed from schema '{schema_name}'",
                path=f"{schema_path}/properties/{prop}"
            ))

    async def _check_security_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        result: CompatibilityResult
    ) -> None:
        """Check security compatibility between contracts."""
        old_security_schemes = old_contract.get('components', {}).get('securitySchemes', {})
        new_security_schemes = new_contract.get('components', {}).get('securitySchemes', {})

        # Check for removed security schemes
        removed_schemes = set(old_security_schemes.keys()) - set(new_security_schemes.keys())
        for scheme_name in removed_schemes:
            result.breaking_changes.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                rule="security_scheme_removed",
                message=f"Security scheme '{scheme_name}' was removed",
                path=f"/components/securitySchemes/{scheme_name}"
            ))

    def add_custom_validator(self, name: str, validator_func: callable) -> None:
        """Add a custom validation function."""
        self.custom_validators[name] = validator_func
        logger.info(f"Added custom validator: {name}")

    def get_validation_summary(self, results: List[ValidationResult]) -> Dict[str, Any]:
        """Get summary statistics from multiple validation results."""
        total_contracts = len(results)
        valid_contracts = sum(1 for r in results if r.is_valid)
        total_issues = sum(len(r.issues) for r in results)
        total_errors = sum(len(r.errors) for r in results)
        total_warnings = sum(len(r.warnings) for r in results)

        return {
            "total_contracts": total_contracts,
            "valid_contracts": valid_contracts,
            "invalid_contracts": total_contracts - valid_contracts,
            "validation_rate": valid_contracts / max(total_contracts, 1),
            "total_issues": total_issues,
            "total_errors": total_errors,
            "total_warnings": total_warnings,
            "avg_issues_per_contract": total_issues / max(total_contracts, 1)
        }