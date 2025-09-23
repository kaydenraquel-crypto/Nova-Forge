"""
MCP Message Validation System
Provides JSON Schema validation and custom validators for MCP messages
"""

import json
import re
from typing import Dict, Any, List, Optional, Union, Callable
from datetime import datetime
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Validation error exception"""
    def __init__(self, message: str, path: Optional[str] = None, value: Any = None):
        self.message = message
        self.path = path
        self.value = value
        super().__init__(f"Validation error{f' at {path}' if path else ''}: {message}")


@dataclass
class ValidationRule:
    """Defines a validation rule"""
    name: str
    validator: Callable
    error_message: str
    severity: str = "error"  # error, warning, info


@dataclass
class ValidationResult:
    """Result of validation"""
    valid: bool
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)


class Validator:
    """Base validator class"""

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate a value"""
        raise NotImplementedError


class TypeValidator(Validator):
    """Validates data types"""

    TYPE_MAP = {
        "string": str,
        "integer": int,
        "number": (int, float),
        "boolean": bool,
        "array": list,
        "object": dict,
        "null": type(None)
    }

    def __init__(self, expected_type: Union[str, type, List[Union[str, type]]]):
        if isinstance(expected_type, list):
            self.expected_types = [
                self.TYPE_MAP.get(t, t) if isinstance(t, str) else t
                for t in expected_type
            ]
        else:
            if isinstance(expected_type, str):
                expected_type = self.TYPE_MAP.get(expected_type, expected_type)
            self.expected_types = [expected_type]

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate type"""
        result = ValidationResult(valid=True)

        valid = any(isinstance(value, t) for t in self.expected_types)
        if not valid:
            type_names = [t.__name__ if hasattr(t, '__name__') else str(t)
                         for t in self.expected_types]
            result.valid = False
            result.errors.append(
                ValidationError(
                    f"Expected type {'/'.join(type_names)}, got {type(value).__name__}",
                    path,
                    value
                )
            )

        return result


class RangeValidator(Validator):
    """Validates numeric ranges"""

    def __init__(self, minimum: Optional[float] = None, maximum: Optional[float] = None,
                 exclusive_minimum: bool = False, exclusive_maximum: bool = False):
        self.minimum = minimum
        self.maximum = maximum
        self.exclusive_minimum = exclusive_minimum
        self.exclusive_maximum = exclusive_maximum

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate range"""
        result = ValidationResult(valid=True)

        if not isinstance(value, (int, float)):
            result.valid = False
            result.errors.append(
                ValidationError(f"Cannot validate range for non-numeric type", path, value)
            )
            return result

        if self.minimum is not None:
            if self.exclusive_minimum and value <= self.minimum:
                result.valid = False
                result.errors.append(
                    ValidationError(f"Value must be greater than {self.minimum}", path, value)
                )
            elif not self.exclusive_minimum and value < self.minimum:
                result.valid = False
                result.errors.append(
                    ValidationError(f"Value must be at least {self.minimum}", path, value)
                )

        if self.maximum is not None:
            if self.exclusive_maximum and value >= self.maximum:
                result.valid = False
                result.errors.append(
                    ValidationError(f"Value must be less than {self.maximum}", path, value)
                )
            elif not self.exclusive_maximum and value > self.maximum:
                result.valid = False
                result.errors.append(
                    ValidationError(f"Value must be at most {self.maximum}", path, value)
                )

        return result


class LengthValidator(Validator):
    """Validates string/array length"""

    def __init__(self, min_length: Optional[int] = None, max_length: Optional[int] = None):
        self.min_length = min_length
        self.max_length = max_length

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate length"""
        result = ValidationResult(valid=True)

        if not hasattr(value, '__len__'):
            result.valid = False
            result.errors.append(
                ValidationError(f"Cannot validate length for type {type(value).__name__}", path, value)
            )
            return result

        length = len(value)

        if self.min_length is not None and length < self.min_length:
            result.valid = False
            result.errors.append(
                ValidationError(f"Length must be at least {self.min_length}", path, value)
            )

        if self.max_length is not None and length > self.max_length:
            result.valid = False
            result.errors.append(
                ValidationError(f"Length must be at most {self.max_length}", path, value)
            )

        return result


class PatternValidator(Validator):
    """Validates string patterns using regex"""

    def __init__(self, pattern: str):
        self.pattern = re.compile(pattern)

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate pattern"""
        result = ValidationResult(valid=True)

        if not isinstance(value, str):
            result.valid = False
            result.errors.append(
                ValidationError(f"Pattern validation requires string type", path, value)
            )
            return result

        if not self.pattern.match(value):
            result.valid = False
            result.errors.append(
                ValidationError(f"Value does not match pattern {self.pattern.pattern}", path, value)
            )

        return result


class EnumValidator(Validator):
    """Validates enum values"""

    def __init__(self, allowed_values: List[Any]):
        self.allowed_values = allowed_values

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate enum"""
        result = ValidationResult(valid=True)

        if value not in self.allowed_values:
            result.valid = False
            result.errors.append(
                ValidationError(
                    f"Value must be one of {self.allowed_values}",
                    path,
                    value
                )
            )

        return result


class RequiredFieldsValidator(Validator):
    """Validates required fields in objects"""

    def __init__(self, required_fields: List[str]):
        self.required_fields = required_fields

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate required fields"""
        result = ValidationResult(valid=True)

        if not isinstance(value, dict):
            result.valid = False
            result.errors.append(
                ValidationError(f"Required fields validation requires object type", path, value)
            )
            return result

        for field in self.required_fields:
            if field not in value:
                result.valid = False
                result.errors.append(
                    ValidationError(f"Required field '{field}' is missing", f"{path}.{field}" if path else field)
                )

        return result


class SchemaValidator(Validator):
    """Validates against a JSON Schema-like definition"""

    def __init__(self, schema: Dict[str, Any]):
        self.schema = schema

    def validate(self, value: Any, path: str = "") -> ValidationResult:
        """Validate against schema"""
        return self._validate_schema(value, self.schema, path)

    def _validate_schema(self, value: Any, schema: Dict[str, Any], path: str) -> ValidationResult:
        """Recursively validate against schema"""
        result = ValidationResult(valid=True)

        # Type validation
        if "type" in schema:
            type_result = TypeValidator(schema["type"]).validate(value, path)
            if not type_result.valid:
                result.valid = False
                result.errors.extend(type_result.errors)
                return result  # Stop if type is wrong

        # Required fields
        if "required" in schema and isinstance(value, dict):
            req_result = RequiredFieldsValidator(schema["required"]).validate(value, path)
            if not req_result.valid:
                result.valid = False
                result.errors.extend(req_result.errors)

        # Properties (for objects)
        if "properties" in schema and isinstance(value, dict):
            for prop_name, prop_schema in schema["properties"].items():
                if prop_name in value:
                    prop_path = f"{path}.{prop_name}" if path else prop_name
                    prop_result = self._validate_schema(value[prop_name], prop_schema, prop_path)
                    if not prop_result.valid:
                        result.valid = False
                        result.errors.extend(prop_result.errors)

        # Items (for arrays)
        if "items" in schema and isinstance(value, list):
            item_schema = schema["items"]
            for i, item in enumerate(value):
                item_path = f"{path}[{i}]"
                item_result = self._validate_schema(item, item_schema, item_path)
                if not item_result.valid:
                    result.valid = False
                    result.errors.extend(item_result.errors)

        # Range validation
        if any(k in schema for k in ["minimum", "maximum"]):
            range_result = RangeValidator(
                minimum=schema.get("minimum"),
                maximum=schema.get("maximum"),
                exclusive_minimum=schema.get("exclusiveMinimum", False),
                exclusive_maximum=schema.get("exclusiveMaximum", False)
            ).validate(value, path)
            if not range_result.valid:
                result.valid = False
                result.errors.extend(range_result.errors)

        # Length validation
        if any(k in schema for k in ["minLength", "maxLength", "minItems", "maxItems"]):
            min_len = schema.get("minLength") or schema.get("minItems")
            max_len = schema.get("maxLength") or schema.get("maxItems")
            length_result = LengthValidator(min_len, max_len).validate(value, path)
            if not length_result.valid:
                result.valid = False
                result.errors.extend(length_result.errors)

        # Pattern validation
        if "pattern" in schema:
            pattern_result = PatternValidator(schema["pattern"]).validate(value, path)
            if not pattern_result.valid:
                result.valid = False
                result.errors.extend(pattern_result.errors)

        # Enum validation
        if "enum" in schema:
            enum_result = EnumValidator(schema["enum"]).validate(value, path)
            if not enum_result.valid:
                result.valid = False
                result.errors.extend(enum_result.errors)

        return result


class MessageValidator:
    """Validates MCP protocol messages"""

    def __init__(self):
        self.validators: Dict[str, List[Validator]] = {}
        self.custom_rules: Dict[str, List[ValidationRule]] = {}

    def register_validator(self, message_type: str, validator: Validator):
        """Register a validator for a message type"""
        if message_type not in self.validators:
            self.validators[message_type] = []
        self.validators[message_type].append(validator)

    def register_schema(self, message_type: str, schema: Dict[str, Any]):
        """Register a JSON Schema for a message type"""
        self.register_validator(message_type, SchemaValidator(schema))

    def register_custom_rule(self, message_type: str, rule: ValidationRule):
        """Register a custom validation rule"""
        if message_type not in self.custom_rules:
            self.custom_rules[message_type] = []
        self.custom_rules[message_type].append(rule)

    def validate(self, message_type: str, message: Dict[str, Any]) -> ValidationResult:
        """Validate a message"""
        result = ValidationResult(valid=True)

        # Apply registered validators
        if message_type in self.validators:
            for validator in self.validators[message_type]:
                val_result = validator.validate(message)
                if not val_result.valid:
                    result.valid = False
                    result.errors.extend(val_result.errors)
                result.warnings.extend(val_result.warnings)

        # Apply custom rules
        if message_type in self.custom_rules:
            for rule in self.custom_rules[message_type]:
                try:
                    if not rule.validator(message):
                        if rule.severity == "error":
                            result.valid = False
                            result.errors.append(
                                ValidationError(rule.error_message, rule.name, message)
                            )
                        elif rule.severity == "warning":
                            result.warnings.append(f"{rule.name}: {rule.error_message}")
                except Exception as e:
                    logger.error(f"Error in custom rule {rule.name}: {e}")
                    result.valid = False
                    result.errors.append(
                        ValidationError(f"Rule {rule.name} failed: {str(e)}", rule.name)
                    )

        return result


# Default message validator instance
default_validator = MessageValidator()


# Helper functions
def validate_json_rpc_request(request: Dict[str, Any]) -> ValidationResult:
    """Validate a JSON-RPC 2.0 request"""
    schema = {
        "type": "object",
        "required": ["jsonrpc", "method"],
        "properties": {
            "jsonrpc": {"type": "string", "enum": ["2.0"]},
            "method": {"type": "string", "minLength": 1},
            "params": {"type": ["object", "array"]},
            "id": {"type": ["string", "number", "null"]}
        }
    }
    return SchemaValidator(schema).validate(request)


def validate_json_rpc_response(response: Dict[str, Any]) -> ValidationResult:
    """Validate a JSON-RPC 2.0 response"""
    result = ValidationResult(valid=True)

    # Basic structure
    schema = {
        "type": "object",
        "required": ["jsonrpc", "id"],
        "properties": {
            "jsonrpc": {"type": "string", "enum": ["2.0"]},
            "id": {"type": ["string", "number", "null"]}
        }
    }
    struct_result = SchemaValidator(schema).validate(response)
    if not struct_result.valid:
        result.valid = False
        result.errors.extend(struct_result.errors)

    # Must have either result or error, not both
    has_result = "result" in response
    has_error = "error" in response

    if not (has_result ^ has_error):  # XOR
        result.valid = False
        result.errors.append(
            ValidationError("Response must have either 'result' or 'error', not both or neither")
        )

    # Validate error structure if present
    if has_error:
        error_schema = {
            "type": "object",
            "required": ["code", "message"],
            "properties": {
                "code": {"type": "integer"},
                "message": {"type": "string"},
                "data": {}  # Any type
            }
        }
        error_result = SchemaValidator(error_schema).validate(response["error"], "error")
        if not error_result.valid:
            result.valid = False
            result.errors.extend(error_result.errors)

    return result


def validate_mcp_capability(capability: Dict[str, Any]) -> ValidationResult:
    """Validate an MCP capability definition"""
    schema = {
        "type": "object",
        "required": ["name", "version", "methods"],
        "properties": {
            "name": {"type": "string", "minLength": 1},
            "version": {"type": "string", "pattern": r"^\d+\.\d+(\.\d+)?$"},
            "methods": {
                "type": "array",
                "minItems": 1,
                "items": {"type": "string", "minLength": 1}
            },
            "description": {"type": "string"}
        }
    }
    return SchemaValidator(schema).validate(capability)


# Example custom validators
def validate_timestamp(value: Any) -> bool:
    """Validate ISO format timestamp"""
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
        return True
    except (ValueError, AttributeError):
        return False


def validate_uuid(value: Any) -> bool:
    """Validate UUID format"""
    if not isinstance(value, str):
        return False
    uuid_pattern = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
        re.IGNORECASE
    )
    return bool(uuid_pattern.match(value))


# Register common validation rules
default_validator.register_custom_rule(
    "*",  # Apply to all message types
    ValidationRule(
        name="timestamp_format",
        validator=lambda msg: "timestamp" not in msg or validate_timestamp(msg["timestamp"]),
        error_message="Timestamp must be in ISO format"
    )
)

default_validator.register_custom_rule(
    "*",  # Apply to all message types
    ValidationRule(
        name="id_format",
        validator=lambda msg: "id" not in msg or validate_uuid(msg.get("id", "")) or isinstance(msg.get("id"), (int, type(None))),
        error_message="ID must be a valid UUID, integer, or null",
        severity="warning"
    )
)