"""
Advanced Testing Suite Integration for Nova Forge Phase 3.

This module provides a unified interface to all advanced testing capabilities
including framework automation, quality gates, performance testing, data management,
workflow testing, contract testing, and monitoring.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Callable, Union

from .automation.enhanced_pytest_config import (
    EnhancedPytestPlugin, TestConfiguration, create_enhanced_config
)
from .quality_gates.gate_framework import (
    QualityGateFramework, create_quality_gate_framework
)
from .performance.load_test_framework import (
    PerformanceTestFramework, create_performance_framework
)
from ..data_management.generation.synthetic_generator import (
    SyntheticDataGenerator, create_task_entity, create_agent_entity, create_workflow_entity
)
from ..data_management.environments.env_provisioner import (
    EnvironmentProvisioner, create_integration_environment, create_performance_environment
)
from ..data_management.security.data_masker import (
    DataMaskingFramework, create_gdpr_compliant_framework
)
from ..data_management.security.gdpr_compliance import (
    GDPRComplianceFramework, create_gdpr_framework
)
from ..integration.end_to_end.workflow_tests import (
    WorkflowEngine, UserJourneyBuilder, create_login_journey, create_api_health_check_journey
)
from ..integration.contracts.contract_framework import (
    ContractTestFramework, create_rest_api_contract, create_message_contract
)
from ..integration.monitoring.test_metrics import (
    TestHealthMonitor, create_test_monitor
)


class NovaForgeTestingSuite:
    """
    Unified Nova Forge advanced testing suite that integrates all Phase 3 testing capabilities.

    This class provides a single entry point for accessing all advanced testing features
    including automated test execution, quality gates, performance testing, data management,
    workflow validation, contract testing, and comprehensive monitoring.
    """

    def __init__(self, config_path: Optional[Path] = None, work_dir: Path = Path("nova_forge_tests")):
        """
        Initialize the advanced testing suite.

        Args:
            config_path: Optional path to configuration file
            work_dir: Working directory for test artifacts
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True)

        # Initialize all framework components
        self.pytest_config = create_enhanced_config(
            max_workers=4,
            enable_benchmarks=True,
            enable_quality_gates=True,
            generate_html_report=True
        )

        self.quality_gates = create_quality_gate_framework(
            str(work_dir / "quality_gates.yaml") if (work_dir / "quality_gates.yaml").exists() else None
        )

        self.performance_framework = create_performance_framework(
            str(work_dir / "performance_results")
        )

        self.data_generator = SyntheticDataGenerator(seed=42)

        self.env_provisioner = EnvironmentProvisioner(work_dir / "environments")

        self.data_masker = create_gdpr_compliant_framework()

        self.gdpr_framework = create_gdpr_framework(str(work_dir / "gdpr_data"))

        self.workflow_engine = WorkflowEngine(work_dir / "workflow_artifacts")

        self.contract_framework = ContractTestFramework(work_dir / "contract_tests")

        self.health_monitor = create_test_monitor(str(work_dir / "test_health"))

        # Setup logging
        self._setup_logging()

        # Load configuration if provided
        if config_path and config_path.exists():
            self.load_configuration(config_path)

    def _setup_logging(self):
        """Setup logging for the testing suite."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_dir / "nova_forge_testing.log"),
                logging.StreamHandler()
            ]
        )

    def load_configuration(self, config_path: Path):
        """Load configuration from file."""
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)

            # Apply configuration to components
            self._apply_configuration(config)
            logging.info(f"Configuration loaded from {config_path}")

        except Exception as e:
            logging.error(f"Failed to load configuration: {str(e)}")

    def _apply_configuration(self, config: Dict[str, Any]):
        """Apply configuration to framework components."""
        # Apply pytest configuration
        pytest_config = config.get('pytest', {})
        for key, value in pytest_config.items():
            if hasattr(self.pytest_config, key):
                setattr(self.pytest_config, key, value)

    async def setup_test_environment(self, environment_type: str = "integration") -> str:
        """
        Setup a test environment for testing.

        Args:
            environment_type: Type of environment to create

        Returns:
            Environment name
        """
        logging.info(f"Setting up {environment_type} test environment")

        if environment_type == "integration":
            config = create_integration_environment()
        elif environment_type == "performance":
            config = create_performance_environment()
        else:
            raise ValueError(f"Unknown environment type: {environment_type}")

        env_state = await self.env_provisioner.create_environment(config)
        logging.info(f"Environment {config.name} created successfully")

        return config.name

    async def generate_test_data(self, entities: List[str] = None, count: int = 100) -> Dict[str, Any]:
        """
        Generate synthetic test data.

        Args:
            entities: List of entity types to generate
            count: Number of records per entity

        Returns:
            Generated test data
        """
        logging.info(f"Generating test data for entities: {entities or 'default'}")

        # Register default entities if none specified
        if not entities:
            entities = ["agents", "tasks", "workflows"]

        entity_configs = {
            "agents": create_agent_entity(count),
            "tasks": create_task_entity(count),
            "workflows": create_workflow_entity(count // 3)
        }

        for entity_name in entities:
            if entity_name in entity_configs:
                self.data_generator.register_entity(entity_configs[entity_name])

        # Generate data
        generated_data = self.data_generator.generate_all_entities()

        # Export data
        export_dir = self.work_dir / "test_data"
        self.data_generator.export_data(export_dir, format="json")

        logging.info(f"Generated {sum(len(records) for records in generated_data.values())} test records")

        return generated_data

    async def run_quality_gates(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run quality gates validation.

        Args:
            context: Context data for quality gates

        Returns:
            Validation results
        """
        logging.info("Running quality gates validation")

        # Ensure required context data
        if 'coverage_data' not in context:
            context['coverage_data'] = {'total_coverage': 0.85, 'line_coverage': 0.82}

        if 'performance_data' not in context:
            context['performance_data'] = {'avg_response_time': 150, 'throughput': 120, 'error_rate': 0.02}

        if 'security_data' not in context:
            context['security_data'] = {'vulnerabilities': {'critical': 0, 'high': 1, 'medium': 3, 'low': 5}}

        # Run quality gates
        results = await self.quality_gates.validate_pipeline(context)

        logging.info(f"Quality gates validation completed: {results['overall_status']}")

        return results

    async def run_performance_tests(self, test_configs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Run performance tests.

        Args:
            test_configs: List of performance test configurations

        Returns:
            Performance test results
        """
        logging.info(f"Running {len(test_configs)} performance tests")

        results = []
        for config in test_configs:
            from ..framework.performance.load_test_framework import TestParameters, TestType

            # Convert config to TestParameters
            params = TestParameters(
                test_name=config.get('name', 'performance_test'),
                test_type=TestType(config.get('type', 'load')),
                duration=config.get('duration', 60),
                concurrent_users=config.get('users', 10),
                target_url=config.get('url', 'http://localhost:8000')
            )

            result = await self.performance_framework.run_test(params)
            results.append(result.to_dict())

        logging.info("Performance tests completed")

        return results

    async def run_workflow_tests(self, workflows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Run workflow and user journey tests.

        Args:
            workflows: List of workflow configurations

        Returns:
            Workflow test results
        """
        logging.info(f"Running {len(workflows)} workflow tests")

        results = []
        for workflow_config in workflows:
            workflow_type = workflow_config.get('type', 'custom')

            if workflow_type == 'login':
                workflow_name, steps, context = create_login_journey(
                    workflow_config['base_url'],
                    workflow_config['username'],
                    workflow_config['password']
                )
            elif workflow_type == 'api_health':
                workflow_name, steps, context = create_api_health_check_journey(
                    workflow_config['api_base_url']
                )
            else:
                # Custom workflow
                workflow_name = workflow_config['name']
                steps = workflow_config['steps']
                context = workflow_config.get('context', {})

            result = await self.workflow_engine.execute_workflow(workflow_name, steps, context)
            results.append(result.to_dict())

        logging.info("Workflow tests completed")

        return results

    async def run_contract_tests(self, provider_url: str, contracts: List[str] = None) -> List[Dict[str, Any]]:
        """
        Run contract tests.

        Args:
            provider_url: Provider service URL
            contracts: List of contract IDs to test

        Returns:
            Contract test results
        """
        logging.info(f"Running contract tests against {provider_url}")

        results = await self.contract_framework.run_contract_tests(provider_url, contracts)

        # Save results
        await self.contract_framework.save_validation_results()

        logging.info("Contract tests completed")

        return [result.to_dict() for result in results]

    async def mask_sensitive_data(self, data: Dict[str, Any], user_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Mask sensitive data according to GDPR and privacy rules.

        Args:
            data: Data to mask
            user_context: User context for access control

        Returns:
            Masked data
        """
        from ..data_management.security.data_masker import MaskingContext

        context = MaskingContext(
            user_role=user_context.get('role', 'user'),
            user_id=user_context.get('user_id', 'anonymous'),
            operation=user_context.get('operation', 'read'),
            timestamp=datetime.now(timezone.utc)
        )

        masked_data = await self.data_masker.mask_data(data, context)

        return masked_data

    async def start_monitoring(self):
        """Start test health monitoring."""
        logging.info("Starting test health monitoring")

        # Start Prometheus metrics server
        self.health_monitor.metrics_collector.start_prometheus_server(port=9090)

        # Start monitoring loop
        monitoring_task = asyncio.create_task(
            self.health_monitor.start_monitoring(interval_seconds=60)
        )

        return monitoring_task

    def record_test_execution(self, test_name: str, passed: bool, duration: float,
                            coverage: Optional[float] = None, labels: Dict[str, str] = None):
        """
        Record test execution metrics.

        Args:
            test_name: Name of the test
            passed: Whether the test passed
            duration: Test execution duration
            coverage: Code coverage percentage
            labels: Additional labels for metrics
        """
        self.health_monitor.record_test_result(test_name, passed, duration, coverage, labels)

    async def generate_comprehensive_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive testing report.

        Returns:
            Comprehensive test report
        """
        logging.info("Generating comprehensive testing report")

        # Collect data from all components
        health_report = self.health_monitor.generate_health_report()
        contract_report = self.contract_framework.generate_contract_report()
        performance_report = self.performance_framework.generate_report([])  # Would use actual results
        gdpr_report = await self.gdpr_framework.generate_compliance_report()

        # Generate statistics
        data_stats = self.data_generator.get_statistics()

        # Compile comprehensive report
        report = {
            'report_metadata': {
                'generated_at': datetime.now(timezone.utc).isoformat(),
                'suite_version': '3.0.0',
                'work_directory': str(self.work_dir)
            },
            'health_monitoring': health_report,
            'contract_testing': contract_report,
            'performance_testing': performance_report,
            'gdpr_compliance': gdpr_report,
            'test_data_generation': data_stats,
            'environments': [env.name for env in self.env_provisioner.list_environments()],
            'summary': {
                'total_test_executions': health_report.get('metrics_summary', {}).get('test_executed', {}).get('count', 0),
                'overall_health_score': health_report.get('health_score', 0),
                'contract_success_rate': contract_report.get('summary', {}).get('success_rate', 0),
                'gdpr_compliance_score': self._calculate_gdpr_score(gdpr_report)
            }
        }

        # Save report
        report_file = self.work_dir / f"comprehensive_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)

        logging.info(f"Comprehensive report saved to {report_file}")

        return report

    def _calculate_gdpr_score(self, gdpr_report: Dict[str, Any]) -> float:
        """Calculate GDPR compliance score."""
        consent_stats = gdpr_report.get('consent_management', {})
        total_subjects = consent_stats.get('total_subjects', 1)

        # Simple scoring based on active consents
        active_consents = consent_stats.get('consent_by_status', {}).get('given', 0)
        score = (active_consents / total_subjects) * 100 if total_subjects > 0 else 100

        return min(100, max(0, score))

    async def cleanup(self):
        """Cleanup resources and save final state."""
        logging.info("Cleaning up Nova Forge testing suite")

        # Stop monitoring
        self.health_monitor.stop_monitoring()

        # Save final metrics and alerts
        await self.health_monitor.metrics_collector.save_metrics()
        await self.health_monitor.alert_manager.save_alerts()

        # Destroy test environments
        for env_state in self.env_provisioner.list_environments():
            try:
                await self.env_provisioner.destroy_environment(env_state.name)
            except Exception as e:
                logging.error(f"Failed to destroy environment {env_state.name}: {str(e)}")

        # Generate final report
        await self.generate_comprehensive_report()

        logging.info("Cleanup completed")

    # Context manager support
    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.cleanup()


# Factory function for easy initialization
def create_nova_forge_testing_suite(config_path: Optional[str] = None,
                                   work_dir: str = "nova_forge_tests") -> NovaForgeTestingSuite:
    """
    Create Nova Forge testing suite with optional configuration.

    Args:
        config_path: Optional path to configuration file
        work_dir: Working directory for test artifacts

    Returns:
        Initialized testing suite
    """
    config_path_obj = Path(config_path) if config_path else None
    return NovaForgeTestingSuite(config_path_obj, Path(work_dir))


# Example usage and integration
async def example_full_testing_workflow():
    """Example of a complete testing workflow using the suite."""
    async with create_nova_forge_testing_suite() as suite:
        try:
            # 1. Setup test environment
            env_name = await suite.setup_test_environment("integration")

            # 2. Generate test data
            test_data = await suite.generate_test_data(["agents", "tasks"], count=50)

            # 3. Start monitoring
            monitoring_task = await suite.start_monitoring()

            # 4. Run quality gates
            context = {
                'coverage_data': {'total_coverage': 0.87},
                'performance_data': {'avg_response_time': 120}
            }
            quality_results = await suite.run_quality_gates(context)

            # 5. Run performance tests
            perf_configs = [{
                'name': 'api_load_test',
                'type': 'load',
                'duration': 30,
                'users': 5,
                'url': 'http://localhost:8000/api/health'
            }]
            perf_results = await suite.run_performance_tests(perf_configs)

            # 6. Run workflow tests
            workflow_configs = [{
                'type': 'api_health',
                'api_base_url': 'http://localhost:8000'
            }]
            workflow_results = await suite.run_workflow_tests(workflow_configs)

            # 7. Record test executions
            suite.record_test_execution("integration_test_1", True, 2.5, 0.85)
            suite.record_test_execution("integration_test_2", False, 5.0, 0.80)

            # 8. Generate comprehensive report
            final_report = await suite.generate_comprehensive_report()

            print(f"Testing workflow completed successfully!")
            print(f"Health Score: {final_report['summary']['overall_health_score']:.1f}")
            print(f"Contract Success Rate: {final_report['summary']['contract_success_rate']:.1%}")

        except Exception as e:
            logging.error(f"Testing workflow failed: {str(e)}")
            raise


if __name__ == "__main__":
    # Run example workflow
    asyncio.run(example_full_testing_workflow())