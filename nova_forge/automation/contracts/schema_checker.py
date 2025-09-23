"""
Schema Checker for Nova Forge

Advanced schema validation and analysis tool for API contracts
with support for complex schema relationships and validation rules.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum

import jsonschema
from jsonschema import validate, ValidationError, Draft7Validator
from jsonschema.validators import RefResolver

logger = logging.getLogger(__name__)


class SchemaIssueType(Enum):
    """Types of schema issues."""
    VALIDATION_ERROR = "validation_error"
    CIRCULAR_REFERENCE = "circular_reference"
    MISSING_REFERENCE = "missing_reference"
    INVALID_FORMAT = "invalid_format"
    TYPE_MISMATCH = "type_mismatch"
    CONSTRAINT_VIOLATION = "constraint_violation"
    DEPRECATED_FEATURE = "deprecated_feature"
    PERFORMANCE_CONCERN = "performance_concern"


@dataclass
class SchemaIssue:
    """Represents a schema validation issue."""
    issue_type: SchemaIssueType
    message: str
    schema_path: str
    instance_path: Optional[str] = None
    severity: str = "error"  # error, warning, info
    suggestion: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "issue_type": self.issue_type.value,
            "message": self.message,
            "schema_path": self.schema_path,
            "instance_path": self.instance_path,
            "severity": self.severity,
            "suggestion": self.suggestion,
            "metadata": self.metadata
        }


@dataclass
class SchemaAnalysisResult:
    """Result of schema analysis."""
    is_valid: bool
    schema_name: str
    issues: List[SchemaIssue] = field(default_factory=list)
    statistics: Dict[str, Any] = field(default_factory=dict)
    dependencies: Set[str] = field(default_factory=set)
    depth: int = 0
    complexity_score: float = 0.0

    @property
    def errors(self) -> List[SchemaIssue]:
        """Get error-level issues."""
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> List[SchemaIssue]:
        """Get warning-level issues."""
        return [issue for issue in self.issues if issue.severity == "warning"]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "is_valid": self.is_valid,
            "schema_name": self.schema_name,
            "statistics": self.statistics,
            "dependencies": list(self.dependencies),
            "depth": self.depth,
            "complexity_score": self.complexity_score,
            "summary": {
                "total_issues": len(self.issues),
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "info": len([i for i in self.issues if i.severity == "info"])
            },
            "issues": [issue.to_dict() for issue in self.issues]
        }


class SchemaChecker:
    """
    Advanced schema validation and analysis tool.

    Features:
    - JSON Schema validation (Draft 7)
    - Circular reference detection
    - Schema complexity analysis
    - Performance optimization suggestions
    - Dependency tracking
    - Custom validation rules
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.max_depth = self.config.get("max_depth", 20)
        self.max_properties = self.config.get("max_properties", 100)
        self.performance_mode = self.config.get("performance_mode", False)

        # Schema cache for resolving references
        self.schema_cache: Dict[str, Dict[str, Any]] = {}
        self.ref_resolver_cache: Dict[str, RefResolver] = {}

        # Custom validators
        self.custom_formats = {}
        self.custom_validators = {}

        logger.info("Schema checker initialized")

    async def check_schema(
        self,
        schema: Dict[str, Any],
        schema_name: str = "unnamed",
        instance_data: Optional[Any] = None
    ) -> SchemaAnalysisResult:
        """
        Perform comprehensive schema analysis.

        Args:
            schema: JSON schema to analyze
            schema_name: Name identifier for the schema
            instance_data: Optional data to validate against schema

        Returns:
            SchemaAnalysisResult with validation results and analysis
        """
        result = SchemaAnalysisResult(
            is_valid=True,
            schema_name=schema_name
        )

        try:
            # Basic schema validation
            await self._validate_schema_structure(schema, result)

            # Analyze schema complexity
            await self._analyze_complexity(schema, result)

            # Check for circular references
            await self._check_circular_references(schema, result)

            # Validate against instance data if provided
            if instance_data is not None:
                await self._validate_instance_data(schema, instance_data, result)

            # Perform performance analysis
            await self._analyze_performance(schema, result)

            # Check for best practices
            await self._check_best_practices(schema, result)

            # Set final validation status
            result.is_valid = len(result.errors) == 0

        except Exception as e:
            logger.error(f"Schema analysis failed for {schema_name}: {e}")
            result.issues.append(SchemaIssue(
                issue_type=SchemaIssueType.VALIDATION_ERROR,
                message=f"Schema analysis failed: {str(e)}",
                schema_path="/",
                severity="error"
            ))
            result.is_valid = False

        return result

    async def _validate_schema_structure(self, schema: Dict[str, Any], result: SchemaAnalysisResult) -> None:
        """Validate the basic structure of the schema."""
        try:
            # Check if it's a valid JSON Schema
            Draft7Validator.check_schema(schema)

        except jsonschema.SchemaError as e:
            result.issues.append(SchemaIssue(
                issue_type=SchemaIssueType.VALIDATION_ERROR,
                message=f"Invalid JSON Schema: {e.message}",
                schema_path=".".join(str(p) for p in e.absolute_path),
                severity="error"
            ))

        # Check for required schema properties
        if "$schema" not in schema:
            result.issues.append(SchemaIssue(
                issue_type=SchemaIssueType.VALIDATION_ERROR,
                message="Schema missing $schema declaration",
                schema_path="/$schema",
                severity="warning",
                suggestion="Add $schema field to specify JSON Schema version"
            ))

        # Check for schema metadata
        if "title" not in schema:
            result.issues.append(SchemaIssue(
                issue_type=SchemaIssueType.VALIDATION_ERROR,
                message="Schema missing title",
                schema_path="/title",
                severity="info",
                suggestion="Add title field for better documentation"
            ))

        if "description" not in schema:
            result.issues.append(SchemaIssue(
                issue_type=SchemaIssueType.VALIDATION_ERROR,
                message="Schema missing description",
                schema_path="/description",
                severity="info",
                suggestion="Add description field for better documentation"
            ))

    async def _analyze_complexity(self, schema: Dict[str, Any], result: SchemaAnalysisResult) -> None:
        """Analyze schema complexity and calculate metrics."""
        complexity_metrics = {
            "total_properties": 0,
            "nested_objects": 0,
            "array_items": 0,
            "conditional_schemas": 0,
            "references": 0,
            "max_nesting_depth": 0
        }

        def analyze_node(node: Any, path: str = "/", depth: int = 0) -> None:
            if depth > complexity_metrics["max_nesting_depth"]:
                complexity_metrics["max_nesting_depth"] = depth

            if depth > self.max_depth:
                result.issues.append(SchemaIssue(
                    issue_type=SchemaIssueType.PERFORMANCE_CONCERN,
                    message=f"Schema nesting too deep at path {path} (depth: {depth})",
                    schema_path=path,
                    severity="warning",
                    suggestion="Consider flattening nested schemas"
                ))
                return

            if isinstance(node, dict):
                # Count properties
                if "properties" in node:
                    properties = node["properties"]
                    complexity_metrics["total_properties"] += len(properties)

                    if len(properties) > self.max_properties:
                        result.issues.append(SchemaIssue(
                            issue_type=SchemaIssueType.PERFORMANCE_CONCERN,
                            message=f"Too many properties ({len(properties)}) at {path}",
                            schema_path=path,
                            severity="warning",
                            suggestion="Consider breaking large objects into smaller schemas"
                        ))

                    # Analyze nested properties
                    for prop_name, prop_schema in properties.items():
                        prop_path = f"{path}/properties/{prop_name}"
                        if isinstance(prop_schema, dict) and prop_schema.get("type") == "object":
                            complexity_metrics["nested_objects"] += 1
                        analyze_node(prop_schema, prop_path, depth + 1)

                # Count array items
                if "items" in node:
                    complexity_metrics["array_items"] += 1
                    analyze_node(node["items"], f"{path}/items", depth + 1)

                # Count conditional schemas
                for keyword in ["oneOf", "anyOf", "allOf"]:
                    if keyword in node:
                        complexity_metrics["conditional_schemas"] += len(node[keyword])
                        for i, sub_schema in enumerate(node[keyword]):
                            analyze_node(sub_schema, f"{path}/{keyword}/{i}", depth + 1)

                # Count references
                if "$ref" in node:
                    complexity_metrics["references"] += 1
                    result.dependencies.add(node["$ref"])

                # Check other schema keywords
                for keyword in ["if", "then", "else", "not"]:
                    if keyword in node:
                        analyze_node(node[keyword], f"{path}/{keyword}", depth + 1)

            elif isinstance(node, list):
                for i, item in enumerate(node):
                    analyze_node(item, f"{path}/{i}", depth)

        analyze_node(schema)

        # Calculate complexity score
        result.complexity_score = (
            complexity_metrics["total_properties"] * 0.1 +
            complexity_metrics["nested_objects"] * 0.3 +
            complexity_metrics["array_items"] * 0.2 +
            complexity_metrics["conditional_schemas"] * 0.5 +
            complexity_metrics["references"] * 0.1 +
            complexity_metrics["max_nesting_depth"] * 0.4
        )

        result.depth = complexity_metrics["max_nesting_depth"]
        result.statistics = complexity_metrics

        # Add complexity warnings
        if result.complexity_score > 50:
            result.issues.append(SchemaIssue(
                issue_type=SchemaIssueType.PERFORMANCE_CONCERN,
                message=f"High schema complexity (score: {result.complexity_score:.1f})",
                schema_path="/",
                severity="warning",
                suggestion="Consider simplifying schema structure"
            ))

    async def _check_circular_references(self, schema: Dict[str, Any], result: SchemaAnalysisResult) -> None:
        """Check for circular references in schema."""
        visited_refs = set()
        ref_stack = []

        def check_node(node: Any, path: str = "/") -> None:
            if isinstance(node, dict):
                if "$ref" in node:
                    ref = node["$ref"]
                    if ref in ref_stack:
                        # Found circular reference
                        cycle_path = " -> ".join(ref_stack[ref_stack.index(ref):] + [ref])
                        result.issues.append(SchemaIssue(
                            issue_type=SchemaIssueType.CIRCULAR_REFERENCE,
                            message=f"Circular reference detected: {cycle_path}",
                            schema_path=path,
                            severity="error",
                            suggestion="Break circular reference with conditional schemas or redesign"
                        ))
                        return

                    if ref not in visited_refs:
                        visited_refs.add(ref)
                        ref_stack.append(ref)

                        # Try to resolve and check referenced schema
                        try:
                            resolved_schema = self._resolve_reference(ref, schema)
                            if resolved_schema:
                                check_node(resolved_schema, ref)
                        except Exception as e:
                            result.issues.append(SchemaIssue(
                                issue_type=SchemaIssueType.MISSING_REFERENCE,
                                message=f"Cannot resolve reference {ref}: {str(e)}",
                                schema_path=path,
                                severity="error"
                            ))

                        ref_stack.pop()

                # Check other properties
                for key, value in node.items():
                    if key != "$ref":
                        check_node(value, f"{path}/{key}")

            elif isinstance(node, list):
                for i, item in enumerate(node):
                    check_node(item, f"{path}/{i}")

        check_node(schema)

    def _resolve_reference(self, ref: str, base_schema: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Resolve a JSON Schema reference."""
        try:
            # For internal references starting with #/
            if ref.startswith("#/"):
                parts = ref[2:].split("/")
                current = base_schema
                for part in parts:
                    if isinstance(current, dict) and part in current:
                        current = current[part]
                    else:
                        return None
                return current

            # For external references, would need to implement resolution
            # For now, just cache the reference as dependency
            return None

        except Exception:
            return None

    async def _validate_instance_data(
        self,
        schema: Dict[str, Any],
        instance_data: Any,
        result: SchemaAnalysisResult
    ) -> None:
        """Validate instance data against the schema."""
        try:
            validator = Draft7Validator(schema)
            errors = sorted(validator.iter_errors(instance_data), key=lambda e: e.path)

            for error in errors:
                result.issues.append(SchemaIssue(
                    issue_type=SchemaIssueType.VALIDATION_ERROR,
                    message=error.message,
                    schema_path=".".join(str(p) for p in error.absolute_path),
                    instance_path=".".join(str(p) for p in error.path),
                    severity="error"
                ))

        except Exception as e:
            result.issues.append(SchemaIssue(
                issue_type=SchemaIssueType.VALIDATION_ERROR,
                message=f"Instance validation failed: {str(e)}",
                schema_path="/",
                severity="error"
            ))

    async def _analyze_performance(self, schema: Dict[str, Any], result: SchemaAnalysisResult) -> None:
        """Analyze schema for performance concerns."""
        if not self.performance_mode:
            return

        def check_performance_issues(node: Any, path: str = "/") -> None:
            if isinstance(node, dict):
                # Check for expensive patterns
                if "pattern" in node:
                    pattern = node["pattern"]
                    # Basic regex complexity check
                    if pattern.count("*") > 3 or pattern.count("+") > 3:
                        result.issues.append(SchemaIssue(
                            issue_type=SchemaIssueType.PERFORMANCE_CONCERN,
                            message=f"Complex regex pattern may impact performance: {pattern}",
                            schema_path=f"{path}/pattern",
                            severity="warning",
                            suggestion="Simplify regex pattern or use format validation"
                        ))

                # Check for large enums
                if "enum" in node and isinstance(node["enum"], list):
                    if len(node["enum"]) > 100:
                        result.issues.append(SchemaIssue(
                            issue_type=SchemaIssueType.PERFORMANCE_CONCERN,
                            message=f"Large enum with {len(node['enum'])} values",
                            schema_path=f"{path}/enum",
                            severity="warning",
                            suggestion="Consider using const or splitting large enums"
                        ))

                # Check for deep anyOf/oneOf
                for keyword in ["anyOf", "oneOf"]:
                    if keyword in node and isinstance(node[keyword], list):
                        if len(node[keyword]) > 10:
                            result.issues.append(SchemaIssue(
                                issue_type=SchemaIssueType.PERFORMANCE_CONCERN,
                                message=f"Large {keyword} with {len(node[keyword])} alternatives",
                                schema_path=f"{path}/{keyword}",
                                severity="warning",
                                suggestion=f"Consider reducing {keyword} alternatives"
                            ))

                # Recursively check nested schemas
                for key, value in node.items():
                    check_performance_issues(value, f"{path}/{key}")

            elif isinstance(node, list):
                for i, item in enumerate(node):
                    check_performance_issues(item, f"{path}/{i}")

        check_performance_issues(schema)

    async def _check_best_practices(self, schema: Dict[str, Any], result: SchemaAnalysisResult) -> None:
        """Check schema against best practices."""
        def check_practices(node: Any, path: str = "/") -> None:
            if isinstance(node, dict):
                # Check for missing examples
                if node.get("type") in ["object", "array"] and "example" not in node and "examples" not in node:
                    result.issues.append(SchemaIssue(
                        issue_type=SchemaIssueType.VALIDATION_ERROR,
                        message="Schema missing examples",
                        schema_path=f"{path}/example",
                        severity="info",
                        suggestion="Add examples to improve documentation"
                    ))

                # Check for overly permissive schemas
                if node.get("type") == "object" and "properties" not in node and "additionalProperties" != False:
                    result.issues.append(SchemaIssue(
                        issue_type=SchemaIssueType.VALIDATION_ERROR,
                        message="Object schema without defined properties or restricted additionalProperties",
                        schema_path=path,
                        severity="warning",
                        suggestion="Define properties or set additionalProperties to false"
                    ))

                # Check for missing required fields
                if node.get("type") == "object" and "properties" in node and "required" not in node:
                    result.issues.append(SchemaIssue(
                        issue_type=SchemaIssueType.VALIDATION_ERROR,
                        message="Object schema missing required field specification",
                        schema_path=f"{path}/required",
                        severity="info",
                        suggestion="Consider specifying required properties"
                    ))

                # Check for deprecated features
                if "id" in node:  # Draft 4 syntax
                    result.issues.append(SchemaIssue(
                        issue_type=SchemaIssueType.DEPRECATED_FEATURE,
                        message="Use of deprecated 'id' keyword (use '$id' instead)",
                        schema_path=f"{path}/id",
                        severity="warning",
                        suggestion="Replace 'id' with '$id'"
                    ))

                # Recursively check nested schemas
                for key, value in node.items():
                    check_practices(value, f"{path}/{key}")

            elif isinstance(node, list):
                for i, item in enumerate(node):
                    check_practices(item, f"{path}/{i}")

        check_practices(schema)

    async def batch_check_schemas(
        self,
        schemas: Dict[str, Dict[str, Any]]
    ) -> Dict[str, SchemaAnalysisResult]:
        """Check multiple schemas in batch."""
        results = {}

        for schema_name, schema in schemas.items():
            try:
                result = await self.check_schema(schema, schema_name)
                results[schema_name] = result
            except Exception as e:
                logger.error(f"Failed to check schema {schema_name}: {e}")
                results[schema_name] = SchemaAnalysisResult(
                    is_valid=False,
                    schema_name=schema_name,
                    issues=[SchemaIssue(
                        issue_type=SchemaIssueType.VALIDATION_ERROR,
                        message=f"Schema check failed: {str(e)}",
                        schema_path="/",
                        severity="error"
                    )]
                )

        return results

    def add_custom_format(self, format_name: str, validator_func: callable) -> None:
        """Add custom format validator."""
        self.custom_formats[format_name] = validator_func
        logger.info(f"Added custom format validator: {format_name}")

    def add_custom_validator(self, keyword: str, validator_func: callable) -> None:
        """Add custom keyword validator."""
        self.custom_validators[keyword] = validator_func
        logger.info(f"Added custom keyword validator: {keyword}")

    def get_schema_dependencies(self, schema: Dict[str, Any]) -> Set[str]:
        """Extract all schema dependencies (references)."""
        dependencies = set()

        def extract_refs(node: Any) -> None:
            if isinstance(node, dict):
                if "$ref" in node:
                    dependencies.add(node["$ref"])
                for value in node.values():
                    extract_refs(value)
            elif isinstance(node, list):
                for item in node:
                    extract_refs(item)

        extract_refs(schema)
        return dependencies

    def generate_schema_report(self, results: Dict[str, SchemaAnalysisResult]) -> Dict[str, Any]:
        """Generate comprehensive report from schema analysis results."""
        total_schemas = len(results)
        valid_schemas = sum(1 for r in results.values() if r.is_valid)
        total_issues = sum(len(r.issues) for r in results.values())
        total_errors = sum(len(r.errors) for r in results.values())
        total_warnings = sum(len(r.warnings) for r in results.values())

        # Complexity analysis
        complexity_scores = [r.complexity_score for r in results.values()]
        avg_complexity = sum(complexity_scores) / max(len(complexity_scores), 1)
        max_complexity = max(complexity_scores) if complexity_scores else 0

        # Dependency analysis
        all_dependencies = set()
        for result in results.values():
            all_dependencies.update(result.dependencies)

        # Issue analysis
        issue_types = {}
        for result in results.values():
            for issue in result.issues:
                issue_type = issue.issue_type.value
                issue_types[issue_type] = issue_types.get(issue_type, 0) + 1

        return {
            "summary": {
                "total_schemas": total_schemas,
                "valid_schemas": valid_schemas,
                "invalid_schemas": total_schemas - valid_schemas,
                "validation_rate": valid_schemas / max(total_schemas, 1),
                "total_issues": total_issues,
                "total_errors": total_errors,
                "total_warnings": total_warnings
            },
            "complexity_analysis": {
                "average_complexity": avg_complexity,
                "max_complexity": max_complexity,
                "high_complexity_schemas": [
                    name for name, result in results.items()
                    if result.complexity_score > 30
                ]
            },
            "dependency_analysis": {
                "total_dependencies": len(all_dependencies),
                "unique_references": list(all_dependencies)
            },
            "issue_breakdown": issue_types,
            "detailed_results": {
                name: result.to_dict() for name, result in results.items()
            }
        }