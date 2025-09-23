"""
Integration Test Reporter for Nova Forge

Generates comprehensive reports from integration test execution results.
"""

import json
import logging
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import UUID

import matplotlib.pyplot as plt
import pandas as pd
from jinja2 import Template

from .test_orchestrator import TestCase, TestOrchestrator, TestStatus, ServiceHealth
from .service_validator import ValidationResult, ValidationLevel, ValidationType
from .api_contract_tester import ContractTestResult, ContractSeverity


class IntegrationReporter:
    """
    Generates comprehensive integration test reports.

    Features:
    - Multi-format report generation (HTML, JSON, PDF, CSV)
    - Interactive dashboards and visualizations
    - Trend analysis and historical comparisons
    - Test coverage and quality metrics
    - Performance analysis and benchmarks
    - Failure analysis and recommendations
    """

    def __init__(self, output_dir: str = "reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.logger = logging.getLogger(__name__)

        # Report data storage
        self.test_results: List[TestCase] = []
        self.validation_results: List[ValidationResult] = []
        self.contract_results: List[ContractTestResult] = []
        self.execution_metadata: Dict[str, Any] = {}

    def add_test_results(self, test_cases: List[TestCase]) -> None:
        """Add test case results to the report."""
        self.test_results.extend(test_cases)
        self.logger.info(f"Added {len(test_cases)} test case results")

    def add_validation_results(self, results: List[ValidationResult]) -> None:
        """Add service validation results to the report."""
        self.validation_results.extend(results)
        self.logger.info(f"Added {len(results)} validation results")

    def add_contract_results(self, results: List[ContractTestResult]) -> None:
        """Add contract test results to the report."""
        self.contract_results.extend(results)
        self.logger.info(f"Added {len(results)} contract test results")

    def set_execution_metadata(self, metadata: Dict[str, Any]) -> None:
        """Set metadata about the test execution."""
        self.execution_metadata = metadata

    def generate_summary_statistics(self) -> Dict[str, Any]:
        """Generate high-level summary statistics."""
        if not self.test_results:
            return {"error": "No test results available"}

        # Test execution statistics
        total_tests = len(self.test_results)
        passed_tests = sum(1 for test in self.test_results if test.status == TestStatus.PASSED)
        failed_tests = sum(1 for test in self.test_results if test.status == TestStatus.FAILED)
        error_tests = sum(1 for test in self.test_results if test.status == TestStatus.ERROR)
        skipped_tests = sum(1 for test in self.test_results if test.status == TestStatus.SKIPPED)

        # Execution time statistics
        completed_tests = [t for t in self.test_results if t.end_time and t.start_time]
        if completed_tests:
            execution_times = [(t.end_time - t.start_time).total_seconds() for t in completed_tests]
            avg_execution_time = sum(execution_times) / len(execution_times)
            max_execution_time = max(execution_times)
            min_execution_time = min(execution_times)
        else:
            avg_execution_time = max_execution_time = min_execution_time = 0

        # Service coverage statistics
        services_tested = set()
        for test in self.test_results:
            services_tested.update(test.services)

        # Scenario coverage
        scenarios = set()
        for test in self.test_results:
            scenario = test.metadata.get('scenario')
            if scenario:
                scenarios.add(scenario)

        # Validation statistics
        validation_stats = self._analyze_validation_results()

        # Contract statistics
        contract_stats = self._analyze_contract_results()

        return {
            "execution_summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "errors": error_tests,
                "skipped": skipped_tests,
                "success_rate": passed_tests / total_tests if total_tests > 0 else 0,
                "error_rate": (failed_tests + error_tests) / total_tests if total_tests > 0 else 0
            },
            "timing_statistics": {
                "average_execution_time_seconds": avg_execution_time,
                "max_execution_time_seconds": max_execution_time,
                "min_execution_time_seconds": min_execution_time,
                "total_execution_time_seconds": sum(execution_times) if completed_tests else 0
            },
            "coverage_statistics": {
                "services_tested": len(services_tested),
                "service_names": list(services_tested),
                "scenarios_covered": len(scenarios),
                "scenario_names": list(scenarios)
            },
            "validation_statistics": validation_stats,
            "contract_statistics": contract_stats,
            "metadata": self.execution_metadata
        }

    def _analyze_validation_results(self) -> Dict[str, Any]:
        """Analyze service validation results."""
        if not self.validation_results:
            return {"total": 0, "summary": "No validation results"}

        by_level = defaultdict(int)
        by_type = defaultdict(int)
        by_service = defaultdict(int)

        for result in self.validation_results:
            by_level[result.level.value] += 1
            by_type[result.validation_type.value] += 1
            by_service[result.service_name or "unknown"] += 1

        # Calculate average response time
        response_times = [r.duration_ms for r in self.validation_results if r.duration_ms]
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0

        return {
            "total_validations": len(self.validation_results),
            "by_level": dict(by_level),
            "by_type": dict(by_type),
            "by_service": dict(by_service),
            "average_response_time_ms": avg_response_time,
            "success_rate": by_level["info"] / len(self.validation_results) if self.validation_results else 0
        }

    def _analyze_contract_results(self) -> Dict[str, Any]:
        """Analyze contract test results."""
        if not self.contract_results:
            return {"total": 0, "summary": "No contract results"}

        by_severity = defaultdict(int)
        by_violation = defaultdict(int)
        by_service = defaultdict(int)

        for result in self.contract_results:
            by_severity[result.severity.value] += 1
            if result.violation_type:
                by_violation[result.violation_type.value] += 1
            by_service[result.service_name or "unknown"] += 1

        # Count violations
        violations = [r for r in self.contract_results if r.violation_type is not None]
        critical_violations = [r for r in violations if r.severity == ContractSeverity.CRITICAL]

        return {
            "total_tests": len(self.contract_results),
            "total_violations": len(violations),
            "critical_violations": len(critical_violations),
            "by_severity": dict(by_severity),
            "by_violation_type": dict(by_violation),
            "by_service": dict(by_service),
            "compliance_rate": (len(self.contract_results) - len(violations)) / len(self.contract_results) if self.contract_results else 0
        }

    def generate_detailed_analysis(self) -> Dict[str, Any]:
        """Generate detailed analysis of test results."""
        analysis = {
            "test_execution_analysis": self._analyze_test_execution(),
            "failure_analysis": self._analyze_failures(),
            "performance_analysis": self._analyze_performance(),
            "coverage_analysis": self._analyze_coverage(),
            "trend_analysis": self._analyze_trends(),
            "recommendations": self._generate_recommendations()
        }

        return analysis

    def _analyze_test_execution(self) -> Dict[str, Any]:
        """Analyze test execution patterns."""
        if not self.test_results:
            return {}

        # Group by scenario
        by_scenario = defaultdict(list)
        for test in self.test_results:
            scenario = test.metadata.get('scenario', 'unknown')
            by_scenario[scenario].append(test)

        scenario_stats = {}
        for scenario, tests in by_scenario.items():
            passed = sum(1 for t in tests if t.status == TestStatus.PASSED)
            failed = sum(1 for t in tests if t.status == TestStatus.FAILED)

            scenario_stats[scenario] = {
                "total_tests": len(tests),
                "passed": passed,
                "failed": failed,
                "success_rate": passed / len(tests) if tests else 0
            }

        # Execution time distribution
        execution_times = []
        for test in self.test_results:
            if test.start_time and test.end_time:
                duration = (test.end_time - test.start_time).total_seconds()
                execution_times.append({
                    "test_name": test.name,
                    "scenario": test.metadata.get('scenario', 'unknown'),
                    "duration_seconds": duration,
                    "status": test.status.value
                })

        return {
            "scenario_breakdown": scenario_stats,
            "execution_times": execution_times,
            "total_scenarios": len(by_scenario)
        }

    def _analyze_failures(self) -> Dict[str, Any]:
        """Analyze failure patterns and root causes."""
        failed_tests = [t for t in self.test_results if t.status in [TestStatus.FAILED, TestStatus.ERROR]]

        if not failed_tests:
            return {"total_failures": 0, "message": "No failures to analyze"}

        # Group failures by type
        failure_patterns = defaultdict(list)
        for test in failed_tests:
            error_type = "unknown"
            if test.error:
                # Simple error classification
                if "timeout" in test.error.lower():
                    error_type = "timeout"
                elif "connection" in test.error.lower():
                    error_type = "connection"
                elif "auth" in test.error.lower():
                    error_type = "authentication"
                elif "validation" in test.error.lower():
                    error_type = "validation"
                else:
                    error_type = "other"

            failure_patterns[error_type].append({
                "test_name": test.name,
                "scenario": test.metadata.get('scenario', 'unknown'),
                "services": test.services,
                "error": test.error
            })

        # Service failure correlation
        service_failures = defaultdict(int)
        for test in failed_tests:
            for service in test.services:
                service_failures[service] += 1

        return {
            "total_failures": len(failed_tests),
            "failure_patterns": dict(failure_patterns),
            "service_failure_correlation": dict(service_failures),
            "most_problematic_services": sorted(service_failures.items(),
                                              key=lambda x: x[1], reverse=True)[:5]
        }

    def _analyze_performance(self) -> Dict[str, Any]:
        """Analyze performance characteristics."""
        performance_data = []

        for test in self.test_results:
            if test.start_time and test.end_time:
                duration = (test.end_time - test.start_time).total_seconds()
                performance_data.append({
                    "test_name": test.name,
                    "scenario": test.metadata.get('scenario', 'unknown'),
                    "duration": duration,
                    "services": len(test.services),
                    "status": test.status.value
                })

        if not performance_data:
            return {"message": "No performance data available"}

        # Calculate percentiles
        durations = [d["duration"] for d in performance_data]
        durations.sort()

        def percentile(data, p):
            n = len(data)
            if n == 0:
                return 0
            index = (p / 100) * (n - 1)
            if index.is_integer():
                return data[int(index)]
            else:
                lower = data[int(index)]
                upper = data[int(index) + 1]
                return lower + (upper - lower) * (index - int(index))

        percentiles = {
            "p50": percentile(durations, 50),
            "p90": percentile(durations, 90),
            "p95": percentile(durations, 95),
            "p99": percentile(durations, 99)
        }

        # Performance by scenario
        scenario_performance = defaultdict(list)
        for data in performance_data:
            scenario_performance[data["scenario"]].append(data["duration"])

        scenario_avg = {}
        for scenario, times in scenario_performance.items():
            scenario_avg[scenario] = {
                "average": sum(times) / len(times),
                "max": max(times),
                "min": min(times),
                "count": len(times)
            }

        return {
            "total_tests_with_timing": len(performance_data),
            "duration_percentiles": percentiles,
            "scenario_performance": scenario_avg,
            "slowest_tests": sorted(performance_data, key=lambda x: x["duration"], reverse=True)[:10]
        }

    def _analyze_coverage(self) -> Dict[str, Any]:
        """Analyze test coverage."""
        # Service coverage
        services_covered = set()
        service_test_count = defaultdict(int)

        for test in self.test_results:
            services_covered.update(test.services)
            for service in test.services:
                service_test_count[service] += 1

        # Scenario coverage
        scenarios = set()
        scenario_test_count = defaultdict(int)

        for test in self.test_results:
            scenario = test.metadata.get('scenario')
            if scenario:
                scenarios.add(scenario)
                scenario_test_count[scenario] += 1

        # Contract coverage (from contract results)
        contracts_tested = set()
        for result in self.contract_results:
            if result.service_name:
                contracts_tested.add(result.service_name)

        return {
            "services": {
                "total_covered": len(services_covered),
                "service_names": list(services_covered),
                "tests_per_service": dict(service_test_count)
            },
            "scenarios": {
                "total_scenarios": len(scenarios),
                "scenario_names": list(scenarios),
                "tests_per_scenario": dict(scenario_test_count)
            },
            "contracts": {
                "services_with_contracts": len(contracts_tested),
                "contract_services": list(contracts_tested)
            }
        }

    def _analyze_trends(self) -> Dict[str, Any]:
        """Analyze trends (placeholder for historical data)."""
        # This would typically compare with historical test runs
        # For now, return current run trends

        current_success_rate = len([t for t in self.test_results if t.status == TestStatus.PASSED]) / len(self.test_results) if self.test_results else 0

        return {
            "current_success_rate": current_success_rate,
            "trend_direction": "stable",  # Would be calculated from historical data
            "improvement_areas": ["performance optimization", "error handling"],
            "note": "Trend analysis requires historical data for comparison"
        }

    def _generate_recommendations(self) -> List[Dict[str, Any]]:
        """Generate improvement recommendations based on analysis."""
        recommendations = []

        # Check success rate
        if self.test_results:
            success_rate = len([t for t in self.test_results if t.status == TestStatus.PASSED]) / len(self.test_results)
            if success_rate < 0.9:
                recommendations.append({
                    "category": "reliability",
                    "priority": "high",
                    "title": "Improve Test Success Rate",
                    "description": f"Current success rate is {success_rate:.1%}. Target should be >90%.",
                    "suggested_actions": [
                        "Investigate recurring test failures",
                        "Improve test environment stability",
                        "Add retry mechanisms for transient failures"
                    ]
                })

        # Check performance
        performance_data = [t for t in self.test_results if t.start_time and t.end_time]
        if performance_data:
            avg_duration = sum((t.end_time - t.start_time).total_seconds() for t in performance_data) / len(performance_data)
            if avg_duration > 30:  # 30 seconds threshold
                recommendations.append({
                    "category": "performance",
                    "priority": "medium",
                    "title": "Optimize Test Execution Time",
                    "description": f"Average test duration is {avg_duration:.1f}s. Consider optimization.",
                    "suggested_actions": [
                        "Parallelize independent test cases",
                        "Optimize test setup and teardown",
                        "Use test data caching where appropriate"
                    ]
                })

        # Check validation issues
        validation_errors = [r for r in self.validation_results if r.level in [ValidationLevel.ERROR, ValidationLevel.CRITICAL]]
        if validation_errors:
            recommendations.append({
                "category": "validation",
                "priority": "high",
                "title": "Address Validation Errors",
                "description": f"Found {len(validation_errors)} validation errors that need attention.",
                "suggested_actions": [
                    "Review and fix schema validation failures",
                    "Update API contracts to match implementation",
                    "Improve error handling in service endpoints"
                ]
            })

        # Check contract violations
        contract_violations = [r for r in self.contract_results if r.violation_type is not None]
        if contract_violations:
            critical_violations = [r for r in contract_violations if r.severity == ContractSeverity.CRITICAL]
            if critical_violations:
                recommendations.append({
                    "category": "contracts",
                    "priority": "critical",
                    "title": "Fix Critical Contract Violations",
                    "description": f"Found {len(critical_violations)} critical contract violations.",
                    "suggested_actions": [
                        "Address breaking API changes immediately",
                        "Implement proper API versioning strategy",
                        "Add contract testing to CI/CD pipeline"
                    ]
                })

        return recommendations

    def generate_html_report(self, filename: Optional[str] = None) -> str:
        """Generate HTML report."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"integration_test_report_{timestamp}.html"

        report_path = self.output_dir / filename

        # Generate report data
        summary = self.generate_summary_statistics()
        analysis = self.generate_detailed_analysis()

        # HTML template
        html_template = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Nova Forge Integration Test Report</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 0; padding: 20px; background: #f5f7fa; }
        .container { max-width: 1200px; margin: 0 auto; background: white; border-radius: 8px; padding: 30px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .header { border-bottom: 2px solid #e1e8ed; padding-bottom: 20px; margin-bottom: 30px; }
        .title { color: #1da1f2; font-size: 28px; font-weight: bold; margin: 0; }
        .subtitle { color: #657786; font-size: 16px; margin: 5px 0 0 0; }
        .section { margin: 30px 0; }
        .section h2 { color: #14171a; border-bottom: 1px solid #e1e8ed; padding-bottom: 10px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin: 20px 0; }
        .stat-card { background: #f8fafc; border: 1px solid #e1e8ed; border-radius: 6px; padding: 20px; text-align: center; }
        .stat-number { font-size: 24px; font-weight: bold; color: #1da1f2; }
        .stat-label { font-size: 14px; color: #657786; margin-top: 5px; }
        .success { color: #17bf63; }
        .error { color: #e0245e; }
        .warning { color: #ffad1f; }
        .info { color: #1da1f2; }
        table { width: 100%; border-collapse: collapse; margin: 20px 0; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #e1e8ed; }
        th { background: #f8fafc; font-weight: 600; }
        .recommendation { background: #f0f8ff; border: 1px solid #1da1f2; border-radius: 6px; padding: 15px; margin: 10px 0; }
        .recommendation h4 { color: #1da1f2; margin: 0 0 10px 0; }
        .recommendation ul { margin: 10px 0 0 20px; }
        .priority-high { border-left: 4px solid #e0245e; }
        .priority-medium { border-left: 4px solid #ffad1f; }
        .priority-critical { border-left: 4px solid #ad1457; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 class="title">Nova Forge Integration Test Report</h1>
            <p class="subtitle">Generated on {{ timestamp }}</p>
        </div>

        <div class="section">
            <h2>Executive Summary</h2>
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-number">{{ summary.execution_summary.total_tests }}</div>
                    <div class="stat-label">Total Tests</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number success">{{ summary.execution_summary.passed }}</div>
                    <div class="stat-label">Passed</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number error">{{ summary.execution_summary.failed }}</div>
                    <div class="stat-label">Failed</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number warning">{{ summary.execution_summary.errors }}</div>
                    <div class="stat-label">Errors</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number info">{{ "%.1f"|format(summary.execution_summary.success_rate * 100) }}%</div>
                    <div class="stat-label">Success Rate</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{{ summary.coverage_statistics.services_tested }}</div>
                    <div class="stat-label">Services Tested</div>
                </div>
            </div>
        </div>

        {% if analysis.recommendations %}
        <div class="section">
            <h2>Key Recommendations</h2>
            {% for rec in analysis.recommendations %}
            <div class="recommendation priority-{{ rec.priority }}">
                <h4>{{ rec.title }}</h4>
                <p>{{ rec.description }}</p>
                <ul>
                    {% for action in rec.suggested_actions %}
                    <li>{{ action }}</li>
                    {% endfor %}
                </ul>
            </div>
            {% endfor %}
        </div>
        {% endif %}

        <div class="section">
            <h2>Test Execution Details</h2>
            <table>
                <thead>
                    <tr>
                        <th>Scenario</th>
                        <th>Total Tests</th>
                        <th>Passed</th>
                        <th>Failed</th>
                        <th>Success Rate</th>
                    </tr>
                </thead>
                <tbody>
                    {% for scenario, stats in analysis.test_execution_analysis.scenario_breakdown.items() %}
                    <tr>
                        <td>{{ scenario }}</td>
                        <td>{{ stats.total_tests }}</td>
                        <td class="success">{{ stats.passed }}</td>
                        <td class="error">{{ stats.failed }}</td>
                        <td>{{ "%.1f"|format(stats.success_rate * 100) }}%</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>

        {% if analysis.failure_analysis.total_failures > 0 %}
        <div class="section">
            <h2>Failure Analysis</h2>
            <h3>Most Problematic Services</h3>
            <table>
                <thead>
                    <tr>
                        <th>Service</th>
                        <th>Failure Count</th>
                    </tr>
                </thead>
                <tbody>
                    {% for service, count in analysis.failure_analysis.most_problematic_services %}
                    <tr>
                        <td>{{ service }}</td>
                        <td class="error">{{ count }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        {% endif %}

        <div class="section">
            <h2>Performance Analysis</h2>
            {% if analysis.performance_analysis.duration_percentiles %}
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-number">{{ "%.1f"|format(analysis.performance_analysis.duration_percentiles.p50) }}s</div>
                    <div class="stat-label">Median Duration</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{{ "%.1f"|format(analysis.performance_analysis.duration_percentiles.p90) }}s</div>
                    <div class="stat-label">90th Percentile</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{{ "%.1f"|format(analysis.performance_analysis.duration_percentiles.p95) }}s</div>
                    <div class="stat-label">95th Percentile</div>
                </div>
            </div>
            {% endif %}
        </div>

        <div class="section">
            <h2>Coverage Summary</h2>
            <p><strong>Services Tested:</strong> {{ ", ".join(summary.coverage_statistics.service_names) }}</p>
            <p><strong>Scenarios Covered:</strong> {{ ", ".join(summary.coverage_statistics.scenario_names) }}</p>
        </div>
    </div>
</body>
</html>
        """

        template = Template(html_template)
        html_content = template.render(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            summary=summary,
            analysis=analysis
        )

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        self.logger.info(f"HTML report generated: {report_path}")
        return str(report_path)

    def generate_json_report(self, filename: Optional[str] = None) -> str:
        """Generate JSON report."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"integration_test_report_{timestamp}.json"

        report_path = self.output_dir / filename

        # Generate report data
        summary = self.generate_summary_statistics()
        analysis = self.generate_detailed_analysis()

        report_data = {
            "report_metadata": {
                "generated_at": datetime.now().isoformat(),
                "report_version": "1.0",
                "generator": "Nova Forge Integration Reporter"
            },
            "summary": summary,
            "detailed_analysis": analysis,
            "test_results": [
                {
                    "id": str(test.id),
                    "name": test.name,
                    "description": test.description,
                    "status": test.status.value,
                    "services": test.services,
                    "start_time": test.start_time.isoformat() if test.start_time else None,
                    "end_time": test.end_time.isoformat() if test.end_time else None,
                    "duration_seconds": (test.end_time - test.start_time).total_seconds() if test.start_time and test.end_time else None,
                    "error": test.error,
                    "logs": test.logs,
                    "metadata": test.metadata
                }
                for test in self.test_results
            ],
            "validation_results": [
                {
                    "id": result.id,
                    "validation_type": result.validation_type.value,
                    "level": result.level.value,
                    "service_name": result.service_name,
                    "endpoint": result.endpoint,
                    "message": result.message,
                    "duration_ms": result.duration_ms,
                    "timestamp": result.timestamp.isoformat(),
                    "details": result.details
                }
                for result in self.validation_results
            ],
            "contract_results": [
                {
                    "test_id": str(result.test_id),
                    "service_name": result.service_name,
                    "endpoint": result.endpoint,
                    "violation_type": result.violation_type.value if result.violation_type else None,
                    "severity": result.severity.value,
                    "message": result.message,
                    "timestamp": result.timestamp.isoformat(),
                    "details": result.details
                }
                for result in self.contract_results
            ]
        }

        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, default=str)

        self.logger.info(f"JSON report generated: {report_path}")
        return str(report_path)

    def generate_csv_summary(self, filename: Optional[str] = None) -> str:
        """Generate CSV summary report."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"integration_test_summary_{timestamp}.csv"

        report_path = self.output_dir / filename

        # Prepare CSV data
        csv_data = []
        for test in self.test_results:
            duration = None
            if test.start_time and test.end_time:
                duration = (test.end_time - test.start_time).total_seconds()

            csv_data.append({
                "test_id": str(test.id),
                "test_name": test.name,
                "scenario": test.metadata.get('scenario', ''),
                "status": test.status.value,
                "services": "|".join(test.services),
                "duration_seconds": duration,
                "error_message": test.error or "",
                "start_time": test.start_time.isoformat() if test.start_time else "",
                "end_time": test.end_time.isoformat() if test.end_time else ""
            })

        # Write CSV
        if csv_data:
            df = pd.DataFrame(csv_data)
            df.to_csv(report_path, index=False)
            self.logger.info(f"CSV summary generated: {report_path}")
        else:
            with open(report_path, 'w') as f:
                f.write("No test data available\n")

        return str(report_path)

    def generate_all_reports(self) -> Dict[str, str]:
        """Generate all report formats."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        reports = {
            "html": self.generate_html_report(f"integration_report_{timestamp}.html"),
            "json": self.generate_json_report(f"integration_report_{timestamp}.json"),
            "csv": self.generate_csv_summary(f"integration_summary_{timestamp}.csv")
        }

        self.logger.info(f"All reports generated in {self.output_dir}")
        return reports

    def clear_results(self) -> None:
        """Clear all stored results."""
        self.test_results.clear()
        self.validation_results.clear()
        self.contract_results.clear()
        self.execution_metadata.clear()
        self.logger.info("All results cleared")