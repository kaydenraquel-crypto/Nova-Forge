"""
Nova Forge Integration Testing Framework

Comprehensive cross-service integration testing with orchestration,
validation, contract testing, and detailed reporting.
"""

from .test_orchestrator import TestOrchestrator, TestCase, TestStatus, ServiceEndpoint, ServiceHealth
from .service_validator import ServiceValidator, ValidationResult, ValidationLevel, ValidationType
from .api_contract_tester import APIContractTester, ContractTestResult, ContractSeverity, APIContract
from .integration_reporter import IntegrationReporter
from .scenarios.multi_agent_scenarios import MultiAgentScenarios
from .scenarios.workflow_scenarios import WorkflowScenarios, WorkflowPattern
from .scenarios.failure_scenarios import FailureScenarios, FailureType

__version__ = "1.0.0"
__all__ = [
    "TestOrchestrator",
    "TestCase",
    "TestStatus",
    "ServiceEndpoint",
    "ServiceHealth",
    "ServiceValidator",
    "ValidationResult",
    "ValidationLevel",
    "ValidationType",
    "APIContractTester",
    "ContractTestResult",
    "ContractSeverity",
    "APIContract",
    "IntegrationReporter",
    "MultiAgentScenarios",
    "WorkflowScenarios",
    "WorkflowPattern",
    "FailureScenarios",
    "FailureType"
]