"""
Compatibility Tester for Nova Forge

Advanced API compatibility testing framework that performs comprehensive
backward compatibility analysis between API contract versions.
"""

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class CompatibilityType(Enum):
    """Types of compatibility changes."""
    BREAKING = "breaking"
    NON_BREAKING = "non_breaking"
    BACKWARD_COMPATIBLE = "backward_compatible"
    FORWARD_COMPATIBLE = "forward_compatible"


class ChangeType(Enum):
    """Types of changes between API versions."""
    ENDPOINT_ADDED = "endpoint_added"
    ENDPOINT_REMOVED = "endpoint_removed"
    ENDPOINT_DEPRECATED = "endpoint_deprecated"
    PARAMETER_ADDED = "parameter_added"
    PARAMETER_REMOVED = "parameter_removed"
    PARAMETER_REQUIRED = "parameter_required"
    PARAMETER_OPTIONAL = "parameter_optional"
    RESPONSE_SCHEMA_CHANGED = "response_schema_changed"
    REQUEST_SCHEMA_CHANGED = "request_schema_changed"
    STATUS_CODE_ADDED = "status_code_added"
    STATUS_CODE_REMOVED = "status_code_removed"
    SECURITY_REQUIREMENT_ADDED = "security_requirement_added"
    SECURITY_REQUIREMENT_REMOVED = "security_requirement_removed"
    MEDIA_TYPE_ADDED = "media_type_added"
    MEDIA_TYPE_REMOVED = "media_type_removed"
    PROPERTY_ADDED = "property_added"
    PROPERTY_REMOVED = "property_removed"
    PROPERTY_TYPE_CHANGED = "property_type_changed"
    ENUM_VALUE_ADDED = "enum_value_added"
    ENUM_VALUE_REMOVED = "enum_value_removed"


@dataclass
class CompatibilityChange:
    """Represents a compatibility change between API versions."""
    change_type: ChangeType
    compatibility: CompatibilityType
    path: str
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    description: str = ""
    impact: str = "low"  # low, medium, high, critical
    breaking_for_clients: bool = False
    breaking_for_servers: bool = False
    mitigation: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "change_type": self.change_type.value,
            "compatibility": self.compatibility.value,
            "path": self.path,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "description": self.description,
            "impact": self.impact,
            "breaking_for_clients": self.breaking_for_clients,
            "breaking_for_servers": self.breaking_for_servers,
            "mitigation": self.mitigation,
            "metadata": self.metadata
        }


@dataclass
class CompatibilityTestResult:
    """Result of compatibility testing between two API versions."""
    is_backward_compatible: bool
    is_forward_compatible: bool
    overall_compatibility: CompatibilityType
    old_version: Optional[str] = None
    new_version: Optional[str] = None
    changes: List[CompatibilityChange] = field(default_factory=list)
    breaking_changes: List[CompatibilityChange] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    migration_notes: List[str] = field(default_factory=list)
    test_timestamp: Optional[datetime] = None

    def __post_init__(self):
        """Process changes after initialization."""
        self.breaking_changes = [
            change for change in self.changes
            if change.compatibility == CompatibilityType.BREAKING
        ]

    @property
    def change_summary(self) -> Dict[str, int]:
        """Get summary of changes by type."""
        summary = {}
        for change in self.changes:
            change_type = change.change_type.value
            summary[change_type] = summary.get(change_type, 0) + 1
        return summary

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "is_backward_compatible": self.is_backward_compatible,
            "is_forward_compatible": self.is_forward_compatible,
            "overall_compatibility": self.overall_compatibility.value,
            "old_version": self.old_version,
            "new_version": self.new_version,
            "test_timestamp": self.test_timestamp.isoformat() if self.test_timestamp else None,
            "summary": {
                "total_changes": len(self.changes),
                "breaking_changes": len(self.breaking_changes),
                "non_breaking_changes": len(self.changes) - len(self.breaking_changes),
                "change_breakdown": self.change_summary
            },
            "changes": [change.to_dict() for change in self.changes],
            "breaking_changes": [change.to_dict() for change in self.breaking_changes],
            "recommendations": self.recommendations,
            "migration_notes": self.migration_notes
        }


class CompatibilityTester:
    """
    Advanced compatibility testing framework for API contracts.

    Features:
    - Comprehensive backward/forward compatibility analysis
    - Breaking change detection
    - Impact assessment
    - Migration guidance
    - Custom compatibility rules
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.compatibility_rules = self._load_compatibility_rules()
        self.custom_rules = {}

        # Testing configuration
        self.strict_mode = self.config.get("strict_mode", False)
        self.ignore_additions = self.config.get("ignore_additions", False)
        self.check_examples = self.config.get("check_examples", True)

        logger.info("Compatibility tester initialized")

    def _load_compatibility_rules(self) -> Dict[str, Any]:
        """Load compatibility rules configuration."""
        return {
            "endpoint_removal": {
                "compatibility": CompatibilityType.BREAKING,
                "impact": "critical",
                "breaking_for_clients": True,
                "breaking_for_servers": False
            },
            "required_parameter_addition": {
                "compatibility": CompatibilityType.BREAKING,
                "impact": "high",
                "breaking_for_clients": True,
                "breaking_for_servers": False
            },
            "optional_parameter_addition": {
                "compatibility": CompatibilityType.BACKWARD_COMPATIBLE,
                "impact": "low",
                "breaking_for_clients": False,
                "breaking_for_servers": True
            },
            "parameter_removal": {
                "compatibility": CompatibilityType.BREAKING,
                "impact": "high",
                "breaking_for_clients": True,
                "breaking_for_servers": False
            },
            "response_property_removal": {
                "compatibility": CompatibilityType.BREAKING,
                "impact": "high",
                "breaking_for_clients": True,
                "breaking_for_servers": False
            },
            "response_property_addition": {
                "compatibility": CompatibilityType.BACKWARD_COMPATIBLE,
                "impact": "low",
                "breaking_for_clients": False,
                "breaking_for_servers": True
            },
            "enum_value_removal": {
                "compatibility": CompatibilityType.BREAKING,
                "impact": "medium",
                "breaking_for_clients": True,
                "breaking_for_servers": False
            },
            "enum_value_addition": {
                "compatibility": CompatibilityType.BACKWARD_COMPATIBLE,
                "impact": "low",
                "breaking_for_clients": False,
                "breaking_for_servers": True
            }
        }

    async def test_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any]
    ) -> CompatibilityTestResult:
        """
        Test compatibility between two API contract versions.

        Args:
            old_contract: Previous API contract version
            new_contract: New API contract version

        Returns:
            CompatibilityTestResult with detailed analysis
        """
        result = CompatibilityTestResult(
            is_backward_compatible=True,
            is_forward_compatible=True,
            overall_compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
            old_version=old_contract.get("info", {}).get("version"),
            new_version=new_contract.get("info", {}).get("version"),
            test_timestamp=datetime.now()
        )

        try:
            # Test different aspects of compatibility
            await self._test_endpoint_compatibility(old_contract, new_contract, result)
            await self._test_schema_compatibility(old_contract, new_contract, result)
            await self._test_security_compatibility(old_contract, new_contract, result)
            await self._test_media_type_compatibility(old_contract, new_contract, result)

            # Determine overall compatibility
            self._determine_overall_compatibility(result)

            # Generate recommendations and migration notes
            await self._generate_recommendations(result)

        except Exception as e:
            logger.error(f"Compatibility testing failed: {e}")
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.ENDPOINT_REMOVED,  # Use as generic error type
                compatibility=CompatibilityType.BREAKING,
                path="/",
                description=f"Compatibility test failed: {str(e)}",
                impact="critical"
            ))
            result.is_backward_compatible = False
            result.is_forward_compatible = False

        return result

    async def _test_endpoint_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test endpoint-level compatibility."""
        old_paths = old_contract.get("paths", {})
        new_paths = new_contract.get("paths", {})

        # Check for removed endpoints
        removed_paths = set(old_paths.keys()) - set(new_paths.keys())
        for path in removed_paths:
            rule = self.compatibility_rules["endpoint_removal"]
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.ENDPOINT_REMOVED,
                compatibility=CompatibilityType.BREAKING,
                path=f"/paths{path}",
                old_value=path,
                description=f"Endpoint {path} was removed",
                impact=rule["impact"],
                breaking_for_clients=rule["breaking_for_clients"],
                breaking_for_servers=rule["breaking_for_servers"],
                mitigation="Provide deprecation notice before removal"
            ))

        # Check for added endpoints (usually non-breaking)
        added_paths = set(new_paths.keys()) - set(old_paths.keys())
        for path in added_paths:
            if not self.ignore_additions:
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.ENDPOINT_ADDED,
                    compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                    path=f"/paths{path}",
                    new_value=path,
                    description=f"Endpoint {path} was added",
                    impact="low",
                    breaking_for_clients=False,
                    breaking_for_servers=True
                ))

        # Check existing endpoints for operation changes
        common_paths = set(old_paths.keys()) & set(new_paths.keys())
        for path in common_paths:
            await self._test_operation_compatibility(
                path,
                old_paths[path],
                new_paths[path],
                result
            )

    async def _test_operation_compatibility(
        self,
        path: str,
        old_path_item: Dict[str, Any],
        new_path_item: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test compatibility of operations within a path."""
        http_methods = ["get", "post", "put", "delete", "patch", "head", "options"]

        old_operations = {
            method: op for method, op in old_path_item.items()
            if method.lower() in http_methods and isinstance(op, dict)
        }
        new_operations = {
            method: op for method, op in new_path_item.items()
            if method.lower() in http_methods and isinstance(op, dict)
        }

        # Check for removed operations
        removed_operations = set(old_operations.keys()) - set(new_operations.keys())
        for method in removed_operations:
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.ENDPOINT_REMOVED,
                compatibility=CompatibilityType.BREAKING,
                path=f"/paths{path}/{method.lower()}",
                old_value=f"{method.upper()} {path}",
                description=f"Operation {method.upper()} was removed from {path}",
                impact="critical",
                breaking_for_clients=True,
                breaking_for_servers=False,
                mitigation="Provide deprecation notice and alternative endpoint"
            ))

        # Check for added operations
        added_operations = set(new_operations.keys()) - set(old_operations.keys())
        for method in added_operations:
            if not self.ignore_additions:
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.ENDPOINT_ADDED,
                    compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                    path=f"/paths{path}/{method.lower()}",
                    new_value=f"{method.upper()} {path}",
                    description=f"Operation {method.upper()} was added to {path}",
                    impact="low",
                    breaking_for_clients=False,
                    breaking_for_servers=True
                ))

        # Check existing operations for parameter and response changes
        common_operations = set(old_operations.keys()) & set(new_operations.keys())
        for method in common_operations:
            await self._test_parameter_compatibility(
                f"{path}/{method.lower()}",
                old_operations[method],
                new_operations[method],
                result
            )
            await self._test_response_compatibility(
                f"{path}/{method.lower()}",
                old_operations[method],
                new_operations[method],
                result
            )

    async def _test_parameter_compatibility(
        self,
        operation_path: str,
        old_operation: Dict[str, Any],
        new_operation: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test parameter compatibility for an operation."""
        old_params = {
            f"{p.get('name', '')}_{p.get('in', '')}": p
            for p in old_operation.get("parameters", [])
        }
        new_params = {
            f"{p.get('name', '')}_{p.get('in', '')}": p
            for p in new_operation.get("parameters", [])
        }

        # Check for removed parameters
        removed_params = set(old_params.keys()) - set(new_params.keys())
        for param_key in removed_params:
            param = old_params[param_key]
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.PARAMETER_REMOVED,
                compatibility=CompatibilityType.BREAKING,
                path=f"/paths/{operation_path}/parameters",
                old_value=param.get("name"),
                description=f"Parameter '{param.get('name')}' was removed",
                impact="high",
                breaking_for_clients=True,
                breaking_for_servers=False,
                mitigation="Make parameter optional before removal"
            ))

        # Check for added parameters
        added_params = set(new_params.keys()) - set(old_params.keys())
        for param_key in added_params:
            param = new_params[param_key]
            is_required = param.get("required", False)

            if is_required:
                rule = self.compatibility_rules["required_parameter_addition"]
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.PARAMETER_ADDED,
                    compatibility=CompatibilityType.BREAKING,
                    path=f"/paths/{operation_path}/parameters",
                    new_value=param.get("name"),
                    description=f"Required parameter '{param.get('name')}' was added",
                    impact=rule["impact"],
                    breaking_for_clients=rule["breaking_for_clients"],
                    breaking_for_servers=rule["breaking_for_servers"],
                    mitigation="Add parameter as optional first"
                ))
            else:
                rule = self.compatibility_rules["optional_parameter_addition"]
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.PARAMETER_ADDED,
                    compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                    path=f"/paths/{operation_path}/parameters",
                    new_value=param.get("name"),
                    description=f"Optional parameter '{param.get('name')}' was added",
                    impact=rule["impact"],
                    breaking_for_clients=rule["breaking_for_clients"],
                    breaking_for_servers=rule["breaking_for_servers"]
                ))

        # Check existing parameters for requirement changes
        common_params = set(old_params.keys()) & set(new_params.keys())
        for param_key in common_params:
            old_param = old_params[param_key]
            new_param = new_params[param_key]

            old_required = old_param.get("required", False)
            new_required = new_param.get("required", False)

            if not old_required and new_required:
                # Parameter became required (breaking)
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.PARAMETER_REQUIRED,
                    compatibility=CompatibilityType.BREAKING,
                    path=f"/paths/{operation_path}/parameters",
                    old_value=f"{old_param.get('name')} (optional)",
                    new_value=f"{new_param.get('name')} (required)",
                    description=f"Parameter '{old_param.get('name')}' became required",
                    impact="high",
                    breaking_for_clients=True,
                    breaking_for_servers=False,
                    mitigation="Provide default value or make change gradually"
                ))
            elif old_required and not new_required:
                # Parameter became optional (non-breaking)
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.PARAMETER_OPTIONAL,
                    compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                    path=f"/paths/{operation_path}/parameters",
                    old_value=f"{old_param.get('name')} (required)",
                    new_value=f"{new_param.get('name')} (optional)",
                    description=f"Parameter '{old_param.get('name')}' became optional",
                    impact="low",
                    breaking_for_clients=False,
                    breaking_for_servers=False
                ))

    async def _test_response_compatibility(
        self,
        operation_path: str,
        old_operation: Dict[str, Any],
        new_operation: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test response compatibility for an operation."""
        old_responses = old_operation.get("responses", {})
        new_responses = new_operation.get("responses", {})

        # Check for removed status codes
        removed_status_codes = set(old_responses.keys()) - set(new_responses.keys())
        for status_code in removed_status_codes:
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.STATUS_CODE_REMOVED,
                compatibility=CompatibilityType.BREAKING,
                path=f"/paths/{operation_path}/responses/{status_code}",
                old_value=status_code,
                description=f"Response status code {status_code} was removed",
                impact="medium",
                breaking_for_clients=True,
                breaking_for_servers=False,
                mitigation="Ensure clients handle new error responses"
            ))

        # Check for added status codes
        added_status_codes = set(new_responses.keys()) - set(old_responses.keys())
        for status_code in added_status_codes:
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.STATUS_CODE_ADDED,
                compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                path=f"/paths/{operation_path}/responses/{status_code}",
                new_value=status_code,
                description=f"Response status code {status_code} was added",
                impact="low",
                breaking_for_clients=False,
                breaking_for_servers=True
            ))

        # Check existing responses for schema changes
        common_status_codes = set(old_responses.keys()) & set(new_responses.keys())
        for status_code in common_status_codes:
            await self._test_response_schema_compatibility(
                f"{operation_path}/responses/{status_code}",
                old_responses[status_code],
                new_responses[status_code],
                result
            )

    async def _test_response_schema_compatibility(
        self,
        response_path: str,
        old_response: Dict[str, Any],
        new_response: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test response schema compatibility."""
        old_content = old_response.get("content", {})
        new_content = new_response.get("content", {})

        # Check for removed media types
        removed_media_types = set(old_content.keys()) - set(new_content.keys())
        for media_type in removed_media_types:
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.MEDIA_TYPE_REMOVED,
                compatibility=CompatibilityType.BREAKING,
                path=f"/paths/{response_path}/content/{media_type}",
                old_value=media_type,
                description=f"Media type {media_type} was removed from response",
                impact="medium",
                breaking_for_clients=True,
                breaking_for_servers=False
            ))

        # Check for added media types
        added_media_types = set(new_content.keys()) - set(old_content.keys())
        for media_type in added_media_types:
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.MEDIA_TYPE_ADDED,
                compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                path=f"/paths/{response_path}/content/{media_type}",
                new_value=media_type,
                description=f"Media type {media_type} was added to response",
                impact="low",
                breaking_for_clients=False,
                breaking_for_servers=True
            ))

        # Check existing media types for schema changes
        common_media_types = set(old_content.keys()) & set(new_content.keys())
        for media_type in common_media_types:
            old_schema = old_content[media_type].get("schema", {})
            new_schema = new_content[media_type].get("schema", {})

            if old_schema or new_schema:
                await self._compare_schemas(
                    f"{response_path}/content/{media_type}/schema",
                    old_schema,
                    new_schema,
                    result,
                    is_response_schema=True
                )

    async def _test_schema_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test schema compatibility between contracts."""
        old_schemas = old_contract.get("components", {}).get("schemas", {})
        new_schemas = new_contract.get("components", {}).get("schemas", {})

        # Check for removed schemas
        removed_schemas = set(old_schemas.keys()) - set(new_schemas.keys())
        for schema_name in removed_schemas:
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.RESPONSE_SCHEMA_CHANGED,
                compatibility=CompatibilityType.BREAKING,
                path=f"/components/schemas/{schema_name}",
                old_value=schema_name,
                description=f"Schema '{schema_name}' was removed",
                impact="high",
                breaking_for_clients=True,
                breaking_for_servers=False,
                mitigation="Deprecate schema before removal"
            ))

        # Check existing schemas for changes
        common_schemas = set(old_schemas.keys()) & set(new_schemas.keys())
        for schema_name in common_schemas:
            await self._compare_schemas(
                f"/components/schemas/{schema_name}",
                old_schemas[schema_name],
                new_schemas[schema_name],
                result
            )

    async def _compare_schemas(
        self,
        schema_path: str,
        old_schema: Dict[str, Any],
        new_schema: Dict[str, Any],
        result: CompatibilityTestResult,
        is_response_schema: bool = False
    ) -> None:
        """Compare two schemas for compatibility."""
        # Check for property changes
        old_properties = old_schema.get("properties", {})
        new_properties = new_schema.get("properties", {})

        # Check for removed properties
        removed_properties = set(old_properties.keys()) - set(new_properties.keys())
        for prop_name in removed_properties:
            rule = self.compatibility_rules["response_property_removal"]
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.PROPERTY_REMOVED,
                compatibility=CompatibilityType.BREAKING if is_response_schema else CompatibilityType.BACKWARD_COMPATIBLE,
                path=f"{schema_path}/properties/{prop_name}",
                old_value=prop_name,
                description=f"Property '{prop_name}' was removed",
                impact=rule["impact"] if is_response_schema else "low",
                breaking_for_clients=is_response_schema,
                breaking_for_servers=not is_response_schema
            ))

        # Check for added properties
        added_properties = set(new_properties.keys()) - set(old_properties.keys())
        for prop_name in added_properties:
            rule = self.compatibility_rules["response_property_addition"]
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.PROPERTY_ADDED,
                compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                path=f"{schema_path}/properties/{prop_name}",
                new_value=prop_name,
                description=f"Property '{prop_name}' was added",
                impact=rule["impact"],
                breaking_for_clients=rule["breaking_for_clients"],
                breaking_for_servers=rule["breaking_for_servers"]
            ))

        # Check for required field changes
        old_required = set(old_schema.get("required", []))
        new_required = set(new_schema.get("required", []))

        # New required fields (breaking for request schemas)
        added_required = new_required - old_required
        for field in added_required:
            is_breaking = not is_response_schema  # Breaking for request schemas
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.PARAMETER_REQUIRED,
                compatibility=CompatibilityType.BREAKING if is_breaking else CompatibilityType.BACKWARD_COMPATIBLE,
                path=f"{schema_path}/required",
                new_value=field,
                description=f"Field '{field}' became required",
                impact="high" if is_breaking else "low",
                breaking_for_clients=is_breaking,
                breaking_for_servers=not is_breaking
            ))

        # Check enum changes
        if "enum" in old_schema or "enum" in new_schema:
            old_enum = set(old_schema.get("enum", []))
            new_enum = set(new_schema.get("enum", []))

            removed_enum_values = old_enum - new_enum
            for value in removed_enum_values:
                rule = self.compatibility_rules["enum_value_removal"]
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.ENUM_VALUE_REMOVED,
                    compatibility=CompatibilityType.BREAKING,
                    path=f"{schema_path}/enum",
                    old_value=value,
                    description=f"Enum value '{value}' was removed",
                    impact=rule["impact"],
                    breaking_for_clients=rule["breaking_for_clients"],
                    breaking_for_servers=rule["breaking_for_servers"]
                ))

            added_enum_values = new_enum - old_enum
            for value in added_enum_values:
                rule = self.compatibility_rules["enum_value_addition"]
                result.changes.append(CompatibilityChange(
                    change_type=ChangeType.ENUM_VALUE_ADDED,
                    compatibility=CompatibilityType.BACKWARD_COMPATIBLE,
                    path=f"{schema_path}/enum",
                    new_value=value,
                    description=f"Enum value '{value}' was added",
                    impact=rule["impact"],
                    breaking_for_clients=rule["breaking_for_clients"],
                    breaking_for_servers=rule["breaking_for_servers"]
                ))

    async def _test_security_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test security requirement compatibility."""
        old_security = old_contract.get("security", [])
        new_security = new_contract.get("security", [])

        # Simplified security compatibility check
        # In practice, this would be more sophisticated
        if len(new_security) > len(old_security):
            result.changes.append(CompatibilityChange(
                change_type=ChangeType.SECURITY_REQUIREMENT_ADDED,
                compatibility=CompatibilityType.BREAKING,
                path="/security",
                description="Additional security requirements added",
                impact="high",
                breaking_for_clients=True,
                breaking_for_servers=False,
                mitigation="Ensure backward compatibility for existing authentication"
            ))

    async def _test_media_type_compatibility(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        result: CompatibilityTestResult
    ) -> None:
        """Test media type compatibility across the contract."""
        # This would analyze all request/response media types
        # Implementation depends on specific requirements
        pass

    def _determine_overall_compatibility(self, result: CompatibilityTestResult) -> None:
        """Determine overall compatibility based on individual changes."""
        has_breaking_changes = any(
            change.compatibility == CompatibilityType.BREAKING
            for change in result.changes
        )

        has_forward_breaking_changes = any(
            change.breaking_for_servers for change in result.changes
        )

        if has_breaking_changes:
            result.is_backward_compatible = False
            result.overall_compatibility = CompatibilityType.BREAKING
        else:
            result.is_backward_compatible = True
            result.overall_compatibility = CompatibilityType.BACKWARD_COMPATIBLE

        result.is_forward_compatible = not has_forward_breaking_changes

    async def _generate_recommendations(self, result: CompatibilityTestResult) -> None:
        """Generate recommendations based on compatibility analysis."""
        if result.breaking_changes:
            result.recommendations.extend([
                "Consider implementing API versioning to maintain backward compatibility",
                "Provide deprecation notices before removing features",
                "Document breaking changes clearly in release notes"
            ])

            # Generate specific migration notes
            for change in result.breaking_changes:
                if change.change_type == ChangeType.ENDPOINT_REMOVED:
                    result.migration_notes.append(
                        f"Migrate from removed endpoint {change.old_value} to alternative implementation"
                    )
                elif change.change_type == ChangeType.PARAMETER_REMOVED:
                    result.migration_notes.append(
                        f"Remove usage of parameter '{change.old_value}' from client code"
                    )
                elif change.change_type == ChangeType.PROPERTY_REMOVED:
                    result.migration_notes.append(
                        f"Update code to handle missing property '{change.old_value}' in responses"
                    )

        if not result.is_forward_compatible:
            result.recommendations.append(
                "Server implementations need updates to handle new client features"
            )

        if len(result.changes) > 50:
            result.recommendations.append(
                "Consider breaking large API changes into multiple smaller releases"
            )

    def add_custom_rule(self, rule_name: str, rule_config: Dict[str, Any]) -> None:
        """Add custom compatibility rule."""
        self.custom_rules[rule_name] = rule_config
        logger.info(f"Added custom compatibility rule: {rule_name}")

    def generate_compatibility_report(
        self,
        results: List[CompatibilityTestResult]
    ) -> Dict[str, Any]:
        """Generate comprehensive compatibility report from multiple test results."""
        total_tests = len(results)
        backward_compatible = sum(1 for r in results if r.is_backward_compatible)
        forward_compatible = sum(1 for r in results if r.is_forward_compatible)

        all_changes = []
        all_breaking_changes = []
        for result in results:
            all_changes.extend(result.changes)
            all_breaking_changes.extend(result.breaking_changes)

        # Change type analysis
        change_types = {}
        for change in all_changes:
            change_type = change.change_type.value
            change_types[change_type] = change_types.get(change_type, 0) + 1

        return {
            "summary": {
                "total_tests": total_tests,
                "backward_compatible": backward_compatible,
                "forward_compatible": forward_compatible,
                "backward_compatibility_rate": backward_compatible / max(total_tests, 1),
                "forward_compatibility_rate": forward_compatible / max(total_tests, 1),
                "total_changes": len(all_changes),
                "breaking_changes": len(all_breaking_changes)
            },
            "change_analysis": {
                "change_types": change_types,
                "most_common_changes": sorted(
                    change_types.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10]
            },
            "detailed_results": [result.to_dict() for result in results]
        }