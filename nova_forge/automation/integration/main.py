"""
Main Integration Test Runner for Nova Forge

Orchestrates comprehensive integration testing across all Nova Forge services.
"""

import asyncio
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .test_orchestrator import TestOrchestrator, ServiceEndpoint
from .service_validator import ServiceValidator
from .api_contract_tester import APIContractTester
from .integration_reporter import IntegrationReporter
from .scenarios.multi_agent_scenarios import MultiAgentScenarios
from .scenarios.workflow_scenarios import WorkflowScenarios
from .scenarios.failure_scenarios import FailureScenarios


class NovaForgeIntegrationTestRunner:
    """
    Main integration test runner for Nova Forge.

    Coordinates all aspects of integration testing:
    - Service health checking and validation
    - API contract compliance testing
    - Multi-agent workflow scenarios
    - Failure scenario testing
    - Comprehensive reporting
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._get_default_config()
        self.logger = self._setup_logging()

        # Initialize core components
        self.orchestrator = TestOrchestrator(
            max_workers=self.config.get('max_workers', 10),
            default_timeout=self.config.get('default_timeout', 300.0)
        )
        self.reporter = IntegrationReporter(
            output_dir=self.config.get('output_dir', 'reports')
        )

        # Initialize scenario generators
        self.multi_agent_scenarios = MultiAgentScenarios(self.orchestrator)
        self.workflow_scenarios = WorkflowScenarios(self.orchestrator)
        self.failure_scenarios = FailureScenarios(self.orchestrator)

        # Service URLs
        self.service_urls = self.config.get('service_urls', self._get_default_service_urls())

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            'max_workers': 10,
            'default_timeout': 300.0,
            'output_dir': 'reports',
            'enable_scenarios': {
                'multi_agent': True,
                'workflow': True,
                'failure': False  # Disabled by default as it may be disruptive
            },
            'enable_contract_testing': True,
            'enable_service_validation': True,
            'parallel_execution': True,
            'retry_failed_tests': True,
            'retry_count': 3
        }

    def _get_default_service_urls(self) -> Dict[str, str]:
        """Get default service URLs."""
        return {
            'forge_orchestrator': 'http://localhost:8100',
            'ui_frontend': 'http://localhost:3000',
            'connector_registry': 'http://localhost:8200',
            'task_queue': 'http://localhost:6379'
        }

    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler('integration_tests.log')
            ]
        )
        return logging.getLogger(__name__)

    async def setup_services(self) -> None:
        """Register and configure services for testing."""
        self.logger.info("Setting up services for integration testing...")

        # Register services with orchestrator
        for service_name, base_url in self.service_urls.items():
            endpoint = ServiceEndpoint(
                name=service_name,
                base_url=base_url,
                health_path="/health" if service_name != "task_queue" else "/ping",
                auth_required=service_name != "ui_frontend",
                timeout=30.0
            )
            self.orchestrator.register_service(endpoint)

        # Register default services if not already done
        if not hasattr(self.orchestrator, '_default_services_registered'):
            self.orchestrator.register_default_services()
            self.orchestrator._default_services_registered = True

        self.logger.info(f"Registered {len(self.service_urls)} services for testing")

    async def run_health_checks(self) -> Dict[str, Any]:
        """Run comprehensive health checks on all services."""
        self.logger.info("Running service health checks...")

        async with self.orchestrator:
            health_results = await self.orchestrator.check_all_services()

        health_summary = {
            'total_services': len(health_results),
            'healthy_services': sum(1 for h in health_results.values() if h.value == 'healthy'),
            'unhealthy_services': sum(1 for h in health_results.values() if h.value == 'unhealthy'),
            'degraded_services': sum(1 for h in health_results.values() if h.value == 'degraded'),
            'service_status': {name: status.value for name, status in health_results.items()}
        }

        self.logger.info(f"Health check completed: {health_summary['healthy_services']}/{health_summary['total_services']} services healthy")

        return health_summary

    async def run_service_validation(self) -> List[Dict[str, Any]]:
        """Run service validation tests."""
        if not self.config.get('enable_service_validation', True):
            self.logger.info("Service validation disabled in configuration")
            return []

        self.logger.info("Running service validation tests...")

        validation_results = []

        async with ServiceValidator() as validator:
            # Register default service specifications
            validator.register_default_specs()

            # Validate each service
            for service_name, base_url in self.service_urls.items():
                if service_name in ['forge_orchestrator', 'ui_frontend']:  # Only validate services with specs
                    try:
                        results = await validator.validate_service(service_name, base_url)
                        validation_results.extend(results)
                        self.reporter.add_validation_results(results)

                        self.logger.info(f"Validated {service_name}: {len(results)} validation results")
                    except Exception as e:
                        self.logger.error(f"Service validation failed for {service_name}: {e}")

        self.logger.info(f"Service validation completed: {len(validation_results)} total validation results")
        return validation_results

    async def run_contract_testing(self) -> List[Dict[str, Any]]:
        """Run API contract compliance testing."""
        if not self.config.get('enable_contract_testing', True):
            self.logger.info("Contract testing disabled in configuration")
            return []

        self.logger.info("Running API contract testing...")

        contract_results = []

        async with APIContractTester() as tester:
            # Register Nova Forge contracts
            tester.register_nova_forge_contracts()

            # Test each service contract
            for service_name, base_url in self.service_urls.items():
                if service_name == 'forge_orchestrator':  # Only test services with registered contracts
                    try:
                        results = await tester.test_service_contract(service_name, "1.0.0", base_url)
                        contract_results.extend(results)
                        self.reporter.add_contract_results(results)

                        self.logger.info(f"Contract tested {service_name}: {len(results)} test results")
                    except Exception as e:
                        self.logger.error(f"Contract testing failed for {service_name}: {e}")

        self.logger.info(f"Contract testing completed: {len(contract_results)} total contract results")
        return contract_results

    async def run_integration_scenarios(self) -> Dict[str, Any]:
        """Run integration testing scenarios."""
        self.logger.info("Running integration scenarios...")

        scenario_results = {}
        enabled_scenarios = self.config.get('enable_scenarios', {})

        try:
            # Multi-agent scenarios
            if enabled_scenarios.get('multi_agent', True):
                self.logger.info("Setting up multi-agent scenarios...")
                await self.multi_agent_scenarios.register_all_scenarios()

            # Workflow scenarios
            if enabled_scenarios.get('workflow', True):
                self.logger.info("Setting up workflow scenarios...")
                await self.workflow_scenarios.register_all_scenarios()

            # Failure scenarios (optional)
            if enabled_scenarios.get('failure', False):
                self.logger.info("Setting up failure scenarios...")
                await self.failure_scenarios.register_all_scenarios()

            # Execute all registered test suites
            async with self.orchestrator:
                execution_results = await self.orchestrator.execute_all_tests()
                scenario_results = execution_results

                # Add test results to reporter
                all_test_cases = []
                for suite_id, suite in self.orchestrator.test_suites.items():
                    all_test_cases.extend(suite.test_cases)

                self.reporter.add_test_results(all_test_cases)

        except Exception as e:
            self.logger.error(f"Integration scenario execution failed: {e}")
            scenario_results = {"error": str(e)}

        self.logger.info("Integration scenarios completed")
        return scenario_results

    async def run_full_test_suite(self) -> Dict[str, Any]:
        """Run the complete integration test suite."""
        self.logger.info("Starting Nova Forge Integration Test Suite")

        start_time = asyncio.get_event_loop().time()
        overall_results = {
            'execution_metadata': {
                'start_time': start_time,
                'config': self.config,
                'service_urls': self.service_urls
            }
        }

        try:
            # Setup
            await self.setup_services()

            # Health checks
            health_results = await self.run_health_checks()
            overall_results['health_checks'] = health_results

            # Service validation
            validation_results = await self.run_service_validation()
            overall_results['service_validation'] = {
                'total_validations': len(validation_results),
                'results': validation_results
            }

            # Contract testing
            contract_results = await self.run_contract_testing()
            overall_results['contract_testing'] = {
                'total_tests': len(contract_results),
                'results': contract_results
            }

            # Integration scenarios
            scenario_results = await self.run_integration_scenarios()
            overall_results['integration_scenarios'] = scenario_results

            # Calculate overall success
            end_time = asyncio.get_event_loop().time()
            overall_results['execution_metadata']['end_time'] = end_time
            overall_results['execution_metadata']['duration_seconds'] = end_time - start_time

            # Set metadata for reporting
            self.reporter.set_execution_metadata(overall_results['execution_metadata'])

            # Determine overall success
            healthy_services = health_results.get('healthy_services', 0)
            total_services = health_results.get('total_services', 1)
            service_health_ok = healthy_services / total_services >= 0.8  # 80% healthy threshold

            scenario_success = scenario_results.get('summary', {}).get('status') == 'PASSED'

            overall_results['overall_success'] = service_health_ok and scenario_success
            overall_results['summary'] = {
                'total_duration_seconds': end_time - start_time,
                'services_healthy_percentage': (healthy_services / total_services) * 100 if total_services > 0 else 0,
                'integration_tests_passed': scenario_success
            }

        except Exception as e:
            self.logger.error(f"Integration test suite failed: {e}")
            overall_results['error'] = str(e)
            overall_results['overall_success'] = False

        self.logger.info(f"Integration test suite completed. Success: {overall_results.get('overall_success', False)}")
        return overall_results

    async def generate_reports(self) -> Dict[str, str]:
        """Generate comprehensive test reports."""
        self.logger.info("Generating integration test reports...")

        try:
            reports = self.reporter.generate_all_reports()
            self.logger.info(f"Reports generated: {', '.join(reports.keys())}")
            return reports
        except Exception as e:
            self.logger.error(f"Report generation failed: {e}")
            return {"error": str(e)}

    def get_execution_summary(self) -> Dict[str, Any]:
        """Get a summary of the current execution state."""
        summary = self.reporter.generate_summary_statistics()
        orchestrator_status = self.orchestrator.get_execution_status()

        return {
            'reporter_summary': summary,
            'orchestrator_status': orchestrator_status,
            'configuration': self.config
        }


async def main():
    """Main entry point for integration testing."""
    print("Nova Forge Integration Test Suite")
    print("=" * 50)

    # Create test runner with default configuration
    runner = NovaForgeIntegrationTestRunner()

    try:
        # Run full test suite
        results = await runner.run_full_test_suite()

        # Generate reports
        reports = await runner.generate_reports()

        # Print summary
        print("\nTest Execution Summary:")
        print(f"Overall Success: {results.get('overall_success', False)}")
        print(f"Duration: {results.get('summary', {}).get('total_duration_seconds', 0):.1f} seconds")
        print(f"Services Health: {results.get('summary', {}).get('services_healthy_percentage', 0):.1f}%")

        if 'integration_scenarios' in results:
            scenario_summary = results['integration_scenarios'].get('summary', {})
            print(f"Integration Tests: {scenario_summary.get('total_tests', 0)} total, {scenario_summary.get('passed', 0)} passed")

        print(f"\nReports generated:")
        for report_type, path in reports.items():
            print(f"  {report_type.upper()}: {path}")

        # Exit with appropriate code
        exit_code = 0 if results.get('overall_success', False) else 1
        sys.exit(exit_code)

    except Exception as e:
        print(f"Integration testing failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())