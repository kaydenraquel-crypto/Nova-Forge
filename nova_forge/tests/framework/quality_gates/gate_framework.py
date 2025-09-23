"""
Quality Gates Framework for Nova Forge

This module implements a comprehensive quality gates system that enforces
automated quality validation throughout the CI/CD pipeline.
"""

import asyncio
import json
import logging
import yaml
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable

import aiofiles


class GateStatus(Enum):
    """Quality gate execution status."""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    SKIPPED = "skipped"
    ERROR = "error"


class GateSeverity(Enum):
    """Quality gate severity levels."""
    CRITICAL = 1  # Must pass to proceed
    HIGH = 2      # Should pass, warning if failed
    MEDIUM = 3    # Advisory, won't block pipeline
    LOW = 4       # Informational only


@dataclass
class GateResult:
    """Result of a quality gate execution."""
    gate_id: str
    gate_name: str
    status: GateStatus
    severity: GateSeverity
    score: float  # 0.0 to 1.0
    threshold: float
    message: str
    details: Dict[str, Any]
    execution_time: float
    timestamp: datetime
    artifacts: List[str] = None

    def __post_init__(self):
        if self.artifacts is None:
            self.artifacts = []

    @property
    def passed(self) -> bool:
        """Check if gate passed."""
        return self.status == GateStatus.PASSED

    @property
    def blocking(self) -> bool:
        """Check if gate failure should block pipeline."""
        return self.severity in (GateSeverity.CRITICAL, GateSeverity.HIGH) and not self.passed

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'gate_id': self.gate_id,
            'gate_name': self.gate_name,
            'status': self.status.value,
            'severity': self.severity.value,
            'score': self.score,
            'threshold': self.threshold,
            'message': self.message,
            'details': self.details,
            'execution_time': self.execution_time,
            'timestamp': self.timestamp.isoformat(),
            'artifacts': self.artifacts,
            'passed': self.passed,
            'blocking': self.blocking
        }


class QualityGate(ABC):
    """Abstract base class for quality gates."""

    def __init__(self, gate_id: str, name: str, severity: GateSeverity = GateSeverity.HIGH):
        self.gate_id = gate_id
        self.name = name
        self.severity = severity
        self.config: Dict[str, Any] = {}
        self.enabled = True

    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> GateResult:
        """Execute the quality gate check."""
        pass

    def configure(self, config: Dict[str, Any]):
        """Configure the quality gate."""
        self.config.update(config)
        self.enabled = config.get('enabled', True)

    @abstractmethod
    def get_description(self) -> str:
        """Get human-readable description of the gate."""
        pass


class CoverageGate(QualityGate):
    """Code coverage quality gate."""

    def __init__(self):
        super().__init__("coverage", "Code Coverage Gate", GateSeverity.CRITICAL)
        self.min_coverage = 0.80
        self.min_line_coverage = 0.75
        self.min_branch_coverage = 0.70

    async def execute(self, context: Dict[str, Any]) -> GateResult:
        """Execute coverage validation."""
        start_time = asyncio.get_event_loop().time()

        try:
            coverage_data = context.get('coverage_data', {})

            if not coverage_data:
                # Try to load from coverage files
                coverage_data = await self._load_coverage_data(context)

            total_coverage = coverage_data.get('total_coverage', 0.0)
            line_coverage = coverage_data.get('line_coverage', 0.0)
            branch_coverage = coverage_data.get('branch_coverage', 0.0)

            # Calculate score (weighted average)
            score = (total_coverage * 0.5 + line_coverage * 0.3 + branch_coverage * 0.2)

            status = GateStatus.PASSED if score >= self.min_coverage else GateStatus.FAILED

            message = f"Coverage: {total_coverage:.1%} (threshold: {self.min_coverage:.1%})"

            details = {
                'total_coverage': total_coverage,
                'line_coverage': line_coverage,
                'branch_coverage': branch_coverage,
                'min_coverage': self.min_coverage,
                'min_line_coverage': self.min_line_coverage,
                'min_branch_coverage': self.min_branch_coverage,
                'uncovered_files': coverage_data.get('uncovered_files', []),
                'low_coverage_files': [
                    f for f, cov in coverage_data.get('file_coverage', {}).items()
                    if cov < self.min_coverage
                ]
            }

            execution_time = asyncio.get_event_loop().time() - start_time

            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=status,
                severity=self.severity,
                score=score,
                threshold=self.min_coverage,
                message=message,
                details=details,
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=GateStatus.ERROR,
                severity=self.severity,
                score=0.0,
                threshold=self.min_coverage,
                message=f"Coverage gate error: {str(e)}",
                details={'error': str(e)},
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

    async def _load_coverage_data(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Load coverage data from files."""
        coverage_file = Path(context.get('coverage_file', 'coverage.json'))

        if coverage_file.exists():
            async with aiofiles.open(coverage_file, 'r') as f:
                content = await f.read()
                return json.loads(content)

        return {}

    def get_description(self) -> str:
        """Get gate description."""
        return f"Validates code coverage meets minimum threshold of {self.min_coverage:.1%}"


class PerformanceGate(QualityGate):
    """Performance benchmarks quality gate."""

    def __init__(self):
        super().__init__("performance", "Performance Gate", GateSeverity.HIGH)
        self.max_response_time = 2000  # ms
        self.min_throughput = 100  # requests/sec
        self.max_error_rate = 0.05  # 5%
        self.regression_threshold = 0.15  # 15%

    async def execute(self, context: Dict[str, Any]) -> GateResult:
        """Execute performance validation."""
        start_time = asyncio.get_event_loop().time()

        try:
            perf_data = context.get('performance_data', {})
            baseline_data = context.get('performance_baseline', {})

            if not perf_data:
                perf_data = await self._load_performance_data(context)

            # Check current metrics against thresholds
            response_time = perf_data.get('avg_response_time', 0)
            throughput = perf_data.get('throughput', 0)
            error_rate = perf_data.get('error_rate', 1.0)

            # Check for regressions if baseline exists
            regression_score = 0.0
            if baseline_data:
                regression_score = self._calculate_regression(perf_data, baseline_data)

            # Calculate overall score
            response_score = max(0, 1 - (response_time / self.max_response_time))
            throughput_score = min(1, throughput / self.min_throughput)
            error_score = max(0, 1 - (error_rate / self.max_error_rate))
            regression_penalty = max(0, 1 - regression_score)

            score = (response_score * 0.3 + throughput_score * 0.3 +
                    error_score * 0.2 + regression_penalty * 0.2)

            # Determine status
            status = GateStatus.PASSED
            if (response_time > self.max_response_time or
                throughput < self.min_throughput or
                error_rate > self.max_error_rate or
                regression_score > self.regression_threshold):
                status = GateStatus.FAILED

            message = f"Performance: {score:.1%} (response: {response_time}ms, throughput: {throughput:.1f}rps)"

            details = {
                'response_time': response_time,
                'max_response_time': self.max_response_time,
                'throughput': throughput,
                'min_throughput': self.min_throughput,
                'error_rate': error_rate,
                'max_error_rate': self.max_error_rate,
                'regression_score': regression_score,
                'regression_threshold': self.regression_threshold,
                'baseline_comparison': baseline_data is not None,
                'performance_metrics': perf_data
            }

            execution_time = asyncio.get_event_loop().time() - start_time

            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=status,
                severity=self.severity,
                score=score,
                threshold=0.8,  # 80% overall performance score required
                message=message,
                details=details,
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=GateStatus.ERROR,
                severity=self.severity,
                score=0.0,
                threshold=0.8,
                message=f"Performance gate error: {str(e)}",
                details={'error': str(e)},
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

    def _calculate_regression(self, current: Dict[str, Any], baseline: Dict[str, Any]) -> float:
        """Calculate performance regression score."""
        metrics = ['avg_response_time', 'throughput', 'error_rate']
        regressions = []

        for metric in metrics:
            if metric in current and metric in baseline:
                current_val = current[metric]
                baseline_val = baseline[metric]

                if baseline_val > 0:
                    if metric == 'avg_response_time' or metric == 'error_rate':
                        # Lower is better
                        regression = (current_val - baseline_val) / baseline_val
                    else:
                        # Higher is better
                        regression = (baseline_val - current_val) / baseline_val

                    regressions.append(max(0, regression))

        return sum(regressions) / len(regressions) if regressions else 0.0

    async def _load_performance_data(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Load performance data from files."""
        perf_file = Path(context.get('performance_file', 'performance_results.json'))

        if perf_file.exists():
            async with aiofiles.open(perf_file, 'r') as f:
                content = await f.read()
                return json.loads(content)

        return {}

    def get_description(self) -> str:
        """Get gate description."""
        return (f"Validates performance metrics: response time <{self.max_response_time}ms, "
                f"throughput >{self.min_throughput}rps, error rate <{self.max_error_rate:.1%}")


class SecurityGate(QualityGate):
    """Security scanning quality gate."""

    def __init__(self):
        super().__init__("security", "Security Gate", GateSeverity.CRITICAL)
        self.max_critical_vulnerabilities = 0
        self.max_high_vulnerabilities = 2
        self.max_medium_vulnerabilities = 10

    async def execute(self, context: Dict[str, Any]) -> GateResult:
        """Execute security validation."""
        start_time = asyncio.get_event_loop().time()

        try:
            security_data = context.get('security_data', {})

            if not security_data:
                security_data = await self._load_security_data(context)

            vulnerabilities = security_data.get('vulnerabilities', {})
            critical_count = vulnerabilities.get('critical', 0)
            high_count = vulnerabilities.get('high', 0)
            medium_count = vulnerabilities.get('medium', 0)
            low_count = vulnerabilities.get('low', 0)

            # Calculate score based on vulnerability counts
            score = 1.0
            if critical_count > self.max_critical_vulnerabilities:
                score = 0.0  # Critical vulnerabilities = immediate fail
            elif high_count > self.max_high_vulnerabilities:
                score = max(0.0, 1.0 - (high_count - self.max_high_vulnerabilities) * 0.2)
            elif medium_count > self.max_medium_vulnerabilities:
                score = max(0.6, 1.0 - (medium_count - self.max_medium_vulnerabilities) * 0.05)

            # Determine status
            status = GateStatus.PASSED
            if (critical_count > self.max_critical_vulnerabilities or
                high_count > self.max_high_vulnerabilities):
                status = GateStatus.FAILED
            elif medium_count > self.max_medium_vulnerabilities:
                status = GateStatus.WARNING

            total_vulns = critical_count + high_count + medium_count + low_count
            message = f"Security: {total_vulns} vulnerabilities (Critical: {critical_count}, High: {high_count})"

            details = {
                'vulnerabilities': vulnerabilities,
                'critical_count': critical_count,
                'high_count': high_count,
                'medium_count': medium_count,
                'low_count': low_count,
                'total_count': total_vulns,
                'max_critical': self.max_critical_vulnerabilities,
                'max_high': self.max_high_vulnerabilities,
                'max_medium': self.max_medium_vulnerabilities,
                'security_findings': security_data.get('findings', [])
            }

            execution_time = asyncio.get_event_loop().time() - start_time

            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=status,
                severity=self.severity,
                score=score,
                threshold=0.8,
                message=message,
                details=details,
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=GateStatus.ERROR,
                severity=self.severity,
                score=0.0,
                threshold=0.8,
                message=f"Security gate error: {str(e)}",
                details={'error': str(e)},
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

    async def _load_security_data(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Load security scan data from files."""
        security_file = Path(context.get('security_file', 'security_scan.json'))

        if security_file.exists():
            async with aiofiles.open(security_file, 'r') as f:
                content = await f.read()
                return json.loads(content)

        return {}

    def get_description(self) -> str:
        """Get gate description."""
        return (f"Validates security scan results: max {self.max_critical_vulnerabilities} critical, "
                f"{self.max_high_vulnerabilities} high vulnerabilities")


class FlakinesGate(QualityGate):
    """Test flakiness quality gate."""

    def __init__(self):
        super().__init__("flakiness", "Flakiness Gate", GateSeverity.MEDIUM)
        self.max_flaky_tests = 5
        self.max_flakiness_rate = 0.10  # 10%

    async def execute(self, context: Dict[str, Any]) -> GateResult:
        """Execute flakiness validation."""
        start_time = asyncio.get_event_loop().time()

        try:
            test_results = context.get('test_results', [])
            flaky_tests = context.get('flaky_tests', [])

            if not flaky_tests:
                flaky_tests = await self._analyze_flaky_tests(test_results)

            flaky_count = len(flaky_tests)
            total_tests = len(test_results)
            flakiness_rate = flaky_count / total_tests if total_tests > 0 else 0.0

            # Calculate score
            count_score = max(0, 1 - (flaky_count / max(1, self.max_flaky_tests)))
            rate_score = max(0, 1 - (flakiness_rate / self.max_flakiness_rate))
            score = (count_score + rate_score) / 2

            # Determine status
            status = GateStatus.PASSED
            if flaky_count > self.max_flaky_tests or flakiness_rate > self.max_flakiness_rate:
                status = GateStatus.WARNING  # Flakiness is usually not blocking

            message = f"Flakiness: {flaky_count} flaky tests ({flakiness_rate:.1%} rate)"

            details = {
                'flaky_tests': flaky_tests,
                'flaky_count': flaky_count,
                'total_tests': total_tests,
                'flakiness_rate': flakiness_rate,
                'max_flaky_tests': self.max_flaky_tests,
                'max_flakiness_rate': self.max_flakiness_rate
            }

            execution_time = asyncio.get_event_loop().time() - start_time

            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=status,
                severity=self.severity,
                score=score,
                threshold=0.7,
                message=message,
                details=details,
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            return GateResult(
                gate_id=self.gate_id,
                gate_name=self.name,
                status=GateStatus.ERROR,
                severity=self.severity,
                score=0.0,
                threshold=0.7,
                message=f"Flakiness gate error: {str(e)}",
                details={'error': str(e)},
                execution_time=execution_time,
                timestamp=datetime.now(timezone.utc)
            )

    async def _analyze_flaky_tests(self, test_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Analyze test results to identify flaky tests."""
        # This would analyze historical test data to identify flaky patterns
        # For now, return empty list as placeholder
        return []

    def get_description(self) -> str:
        """Get gate description."""
        return f"Validates test stability: max {self.max_flaky_tests} flaky tests, <{self.max_flakiness_rate:.1%} flakiness rate"


class QualityGateFramework:
    """Main quality gates framework orchestrator."""

    def __init__(self, config_file: Optional[Path] = None):
        self.gates: Dict[str, QualityGate] = {}
        self.config = {}
        self.results_storage = Path("quality_gate_results")
        self.results_storage.mkdir(exist_ok=True)

        # Register default gates
        self._register_default_gates()

        # Load configuration if provided
        if config_file and config_file.exists():
            self.load_config(config_file)

    def _register_default_gates(self):
        """Register default quality gates."""
        self.register_gate(CoverageGate())
        self.register_gate(PerformanceGate())
        self.register_gate(SecurityGate())
        self.register_gate(FlakinesGate())

    def register_gate(self, gate: QualityGate):
        """Register a quality gate."""
        self.gates[gate.gate_id] = gate

    def unregister_gate(self, gate_id: str):
        """Unregister a quality gate."""
        if gate_id in self.gates:
            del self.gates[gate_id]

    def load_config(self, config_file: Path):
        """Load configuration from file."""
        if config_file.suffix.lower() == '.yaml' or config_file.suffix.lower() == '.yml':
            with open(config_file, 'r') as f:
                self.config = yaml.safe_load(f)
        else:
            with open(config_file, 'r') as f:
                self.config = json.load(f)

        # Apply configuration to gates
        for gate_id, gate_config in self.config.get('gates', {}).items():
            if gate_id in self.gates:
                self.gates[gate_id].configure(gate_config)

    async def execute_gates(self,
                          context: Dict[str, Any],
                          gate_ids: Optional[List[str]] = None) -> List[GateResult]:
        """Execute quality gates."""
        if gate_ids is None:
            gate_ids = list(self.gates.keys())

        results = []

        # Execute gates in parallel
        tasks = []
        for gate_id in gate_ids:
            if gate_id in self.gates and self.gates[gate_id].enabled:
                tasks.append(self.gates[gate_id].execute(context))

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Handle exceptions
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    gate_id = gate_ids[i]
                    gate = self.gates[gate_id]
                    results[i] = GateResult(
                        gate_id=gate_id,
                        gate_name=gate.name,
                        status=GateStatus.ERROR,
                        severity=gate.severity,
                        score=0.0,
                        threshold=0.0,
                        message=f"Gate execution error: {str(result)}",
                        details={'error': str(result)},
                        execution_time=0.0,
                        timestamp=datetime.now(timezone.utc)
                    )

        return results

    async def validate_pipeline(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Validate entire pipeline through quality gates."""
        results = await self.execute_gates(context)

        # Analyze results
        passed_gates = [r for r in results if r.passed]
        failed_gates = [r for r in results if not r.passed]
        blocking_failures = [r for r in results if r.blocking]

        overall_status = "PASSED"
        if blocking_failures:
            overall_status = "FAILED"
        elif failed_gates:
            overall_status = "WARNING"

        overall_score = sum(r.score for r in results) / len(results) if results else 0.0

        validation_result = {
            'overall_status': overall_status,
            'overall_score': overall_score,
            'total_gates': len(results),
            'passed_gates': len(passed_gates),
            'failed_gates': len(failed_gates),
            'blocking_failures': len(blocking_failures),
            'can_proceed': len(blocking_failures) == 0,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'gate_results': [r.to_dict() for r in results]
        }

        # Save results
        await self._save_validation_results(validation_result)

        return validation_result

    async def _save_validation_results(self, results: Dict[str, Any]):
        """Save validation results to file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = self.results_storage / f"quality_gates_{timestamp}.json"

        async with aiofiles.open(results_file, 'w') as f:
            await f.write(json.dumps(results, indent=2, default=str))

    def get_gate_info(self) -> Dict[str, Any]:
        """Get information about registered gates."""
        return {
            gate_id: {
                'name': gate.name,
                'severity': gate.severity.name,
                'enabled': gate.enabled,
                'description': gate.get_description()
            }
            for gate_id, gate in self.gates.items()
        }


# Factory function for easy framework creation
def create_quality_gate_framework(config_file: Optional[str] = None) -> QualityGateFramework:
    """Create and configure quality gate framework."""
    config_path = Path(config_file) if config_file else None
    return QualityGateFramework(config_path)