"""
Contract Automation Package for Nova Forge

Comprehensive API contract validation, compatibility testing, and automation tools.
"""

from .contract_validator import ContractValidator, ValidationResult, ValidationIssue, CompatibilityResult
from .schema_checker import SchemaChecker, SchemaAnalysisResult, SchemaIssue
from .compatibility_tester import CompatibilityTester, CompatibilityTestResult, CompatibilityChange
from .contract_reporter import ContractReporter, ReportConfig, ReportFormat, ReportType

# Import generators
from .generators import (
    OpenAPIGenerator,
    OpenAPIConfig,
    EndpointInfo,
    TestGenerator,
    TestConfig,
    TestCase,
    TestType,
    TestFramework,
    MockGenerator,
    MockConfig,
    MockResponse,
    MockEndpoint,
    MockType,
    MockFormat
)

__all__ = [
    # Core validation and testing
    "ContractValidator",
    "ValidationResult",
    "ValidationIssue",
    "CompatibilityResult",
    "SchemaChecker",
    "SchemaAnalysisResult",
    "SchemaIssue",
    "CompatibilityTester",
    "CompatibilityTestResult",
    "CompatibilityChange",
    "ContractReporter",
    "ReportConfig",
    "ReportFormat",
    "ReportType",

    # Generators
    "OpenAPIGenerator",
    "OpenAPIConfig",
    "EndpointInfo",
    "TestGenerator",
    "TestConfig",
    "TestCase",
    "TestType",
    "TestFramework",
    "MockGenerator",
    "MockConfig",
    "MockResponse",
    "MockEndpoint",
    "MockType",
    "MockFormat"
]