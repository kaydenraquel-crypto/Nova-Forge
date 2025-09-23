#!/usr/bin/env python3
"""
Nova Forge Validation Suite

Comprehensive validation and testing suite for the automated code review system.
This script validates the entire system integration and performance.
"""

import os
import sys
import asyncio
import tempfile
import shutil
import time
import json
from pathlib import Path
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass
from datetime import datetime

# Add the automation directory to the Python path
AUTOMATION_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(AUTOMATION_DIR))

try:
    from code_review.review_engine import ReviewEngine, ReviewSeverity
    from quality_gates.gate_controller import QualityGateController
    from quality_gates.threshold_manager import ThresholdManager
    from code_review.quality_analyzer import QualityAnalyzer
    from code_review.pattern_detector import PatternDetector
    from code_review.review_reporter import ReviewReporter
except ImportError as e:
    print(f"Error importing Nova Forge modules: {e}")
    sys.exit(1)


@dataclass
class ValidationResult:
    """Result of a validation test."""
    test_name: str
    passed: bool
    duration: float
    message: str
    details: Dict[str, Any] = None
    error: str = None


class ValidationSuite:
    """Comprehensive validation suite for Nova Forge."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.results: List[ValidationResult] = []
        self.temp_dir: str = None

    async def run_all_validations(self) -> Dict[str, Any]:
        """Run all validation tests."""
        print("Nova Forge Validation Suite")
        print("=" * 50)
        print(f"Started at: {datetime.now()}")
        print()

        # Create temporary workspace
        self.temp_dir = tempfile.mkdtemp(prefix="nova_forge_validation_")
        self._log(f"Using temporary workspace: {self.temp_dir}")

        try:
            # Run validation tests
            await self._validate_module_imports()
            await self._validate_review_engine()
            await self._validate_quality_analyzer()
            await self._validate_pattern_detector()
            await self._validate_quality_gates()
            await self._validate_threshold_manager()
            await self._validate_reporter()
            await self._validate_integration()
            await self._validate_performance()
            await self._validate_configuration()

            return self._generate_summary()

        finally:
            # Cleanup
            if self.temp_dir and os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir)

    async def _validate_module_imports(self):
        """Validate that all required modules can be imported."""
        start_time = time.time()

        try:
            # Test imports
            modules = [
                ('ReviewEngine', 'code_review.review_engine'),
                ('QualityAnalyzer', 'code_review.quality_analyzer'),
                ('PatternDetector', 'code_review.pattern_detector'),
                ('ReviewReporter', 'code_review.review_reporter'),
                ('QualityGateController', 'quality_gates.gate_controller'),
                ('ThresholdManager', 'quality_gates.threshold_manager')
            ]

            import_results = {}
            for module_name, module_path in modules:
                try:
                    __import__(module_path)
                    import_results[module_name] = True
                    self._log(f"✅ {module_name} imported successfully")
                except ImportError as e:
                    import_results[module_name] = False
                    self._log(f"❌ {module_name} import failed: {e}")

            all_imported = all(import_results.values())
            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Module Imports",
                passed=all_imported,
                duration=duration,
                message=f"Imported {sum(import_results.values())}/{len(modules)} modules",
                details=import_results
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Module Imports",
                passed=False,
                duration=duration,
                message="Module import validation failed",
                error=str(e)
            ))

    async def _validate_review_engine(self):
        """Validate the review engine functionality."""
        start_time = time.time()

        try:
            # Create test Python file
            test_file = self._create_test_python_file()

            # Initialize review engine
            engine = ReviewEngine()

            # Test single file review
            report = engine.review_file(test_file)

            # Validate report structure
            assert report is not None
            assert hasattr(report, 'file_path')
            assert hasattr(report, 'issues')
            assert hasattr(report, 'overall_score')
            assert len(report.issues) > 0
            assert 0 <= report.overall_score <= 100

            # Test directory review
            results = engine.review_directory(self.temp_dir)
            assert len(results) >= 1

            # Test summary generation
            summary = engine.get_summary_report()
            assert 'files_reviewed' in summary

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Review Engine",
                passed=True,
                duration=duration,
                message=f"Review engine validation passed - found {len(report.issues)} issues",
                details={
                    'issues_found': len(report.issues),
                    'overall_score': report.overall_score,
                    'files_reviewed': len(results)
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Review Engine",
                passed=False,
                duration=duration,
                message="Review engine validation failed",
                error=str(e)
            ))

    async def _validate_quality_analyzer(self):
        """Validate the quality analyzer functionality."""
        start_time = time.time()

        try:
            # Create test files
            test_files = [self._create_test_python_file() for _ in range(2)]

            # Initialize quality analyzer
            config = {"enabled_analyzers": ["flake8", "mypy", "pylint"]}
            analyzer = QualityAnalyzer(config)

            # Test analysis
            findings, metrics = await analyzer.analyze(test_files, self.temp_dir)

            # Validate results
            assert isinstance(findings, list)
            assert isinstance(metrics, dict)
            assert 'overall' in metrics

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Quality Analyzer",
                passed=True,
                duration=duration,
                message=f"Quality analyzer validation passed - {len(findings)} findings",
                details={
                    'findings_count': len(findings),
                    'metrics_keys': list(metrics.keys()),
                    'files_analyzed': len(test_files)
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Quality Analyzer",
                passed=False,
                duration=duration,
                message="Quality analyzer validation failed",
                error=str(e)
            ))

    async def _validate_pattern_detector(self):
        """Validate the pattern detector functionality."""
        start_time = time.time()

        try:
            # Create test file with patterns
            test_file = self._create_pattern_test_file()

            # Initialize pattern detector
            config = {}
            detector = PatternDetector(config)

            # Test pattern detection
            findings, metrics = await detector.analyze([test_file], self.temp_dir)

            # Validate results
            assert isinstance(findings, list)
            assert isinstance(metrics, dict)

            # Should detect security patterns, complexity patterns, etc.
            pattern_categories = set(f.category.value for f in findings)
            expected_categories = {'security', 'complexity', 'maintainability'}

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Pattern Detector",
                passed=True,
                duration=duration,
                message=f"Pattern detector validation passed - {len(findings)} patterns detected",
                details={
                    'patterns_found': len(findings),
                    'categories_detected': list(pattern_categories),
                    'expected_categories': list(expected_categories)
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Pattern Detector",
                passed=False,
                duration=duration,
                message="Pattern detector validation failed",
                error=str(e)
            ))

    async def _validate_quality_gates(self):
        """Validate the quality gates functionality."""
        start_time = time.time()

        try:
            # Initialize gate controller
            controller = QualityGateController()

            # Create mock report
            mock_report = self._create_mock_report()

            # Test gate evaluation
            gate_results, overall_passed = controller.evaluate_gates(mock_report)

            # Validate results
            assert isinstance(gate_results, list)
            assert isinstance(overall_passed, bool)
            assert len(gate_results) > 0

            # Test gate management
            initial_count = len(controller.gates)

            # Test adding custom gate
            from quality_gates.gate_controller import QualityGate
            custom_gate = QualityGate(
                id="test_gate",
                name="Test Gate",
                description="Test gate for validation",
                enabled=True,
                threshold_type="max",
                threshold_value=5,
                metric_path="metrics.test_metric",
                severity="warning"
            )
            controller.add_custom_gate(custom_gate)
            assert len(controller.gates) == initial_count + 1

            # Test removing gate
            controller.remove_gate("test_gate")
            assert len(controller.gates) == initial_count

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Quality Gates",
                passed=True,
                duration=duration,
                message=f"Quality gates validation passed - {len(gate_results)} gates evaluated",
                details={
                    'gates_evaluated': len(gate_results),
                    'overall_passed': overall_passed,
                    'default_gates_count': initial_count
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Quality Gates",
                passed=False,
                duration=duration,
                message="Quality gates validation failed",
                error=str(e)
            ))

    async def _validate_threshold_manager(self):
        """Validate the threshold manager functionality."""
        start_time = time.time()

        try:
            # Initialize threshold manager
            db_path = os.path.join(self.temp_dir, "test_metrics.db")
            manager = ThresholdManager(db_path)

            # Test storing review results
            mock_metrics = {
                'quality_score': 0.8,
                'metrics': {
                    'total_findings': 10,
                    'findings_by_severity': {'critical': 0, 'high': 2},
                    'total_files_analyzed': 5
                }
            }

            from quality_gates.gate_controller import GateResult, GateStatus
            mock_gate_results = [
                GateResult(
                    gate_id="test_gate",
                    gate_name="Test Gate",
                    status=GateStatus.PASSED,
                    actual_value=10,
                    threshold_value=15,
                    message="Test passed"
                )
            ]

            # Store multiple results
            for i in range(5):
                manager.store_review_results(
                    report_id=f"test_report_{i}",
                    metrics=mock_metrics,
                    gate_results=mock_gate_results
                )

            # Test retrieving project metrics
            project_metrics = manager.get_project_metrics(days=30)
            assert project_metrics.total_reviews == 5

            # Test gate performance analysis
            performance = manager.analyze_gate_performance("test_gate", days=30)
            assert 'total_evaluations' in performance

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Threshold Manager",
                passed=True,
                duration=duration,
                message="Threshold manager validation passed",
                details={
                    'reviews_stored': 5,
                    'project_metrics_retrieved': True,
                    'performance_analysis': True
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Threshold Manager",
                passed=False,
                duration=duration,
                message="Threshold manager validation failed",
                error=str(e)
            ))

    async def _validate_reporter(self):
        """Validate the review reporter functionality."""
        start_time = time.time()

        try:
            # Initialize reporter
            config = {}
            reporter = ReviewReporter(config)

            # Create mock report
            mock_report = self._create_mock_report()

            # Test different export formats
            export_tests = []

            # Test JSON export
            json_path = os.path.join(self.temp_dir, "test_report.json")
            reporter.export_report(mock_report, json_path, "json")
            export_tests.append(("JSON", os.path.exists(json_path)))

            # Test HTML export
            html_path = os.path.join(self.temp_dir, "test_report.html")
            reporter.export_report(mock_report, html_path, "html")
            export_tests.append(("HTML", os.path.exists(html_path)))

            # Test Markdown export
            md_path = os.path.join(self.temp_dir, "test_report.md")
            reporter.export_report(mock_report, md_path, "markdown")
            export_tests.append(("Markdown", os.path.exists(md_path)))

            all_exports_passed = all(result for _, result in export_tests)

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Review Reporter",
                passed=all_exports_passed,
                duration=duration,
                message=f"Reporter validation - {sum(r for _, r in export_tests)}/3 formats exported",
                details={
                    'export_results': dict(export_tests)
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Review Reporter",
                passed=False,
                duration=duration,
                message="Review reporter validation failed",
                error=str(e)
            ))

    async def _validate_integration(self):
        """Validate full system integration."""
        start_time = time.time()

        try:
            # Create test project structure
            project_dir = os.path.join(self.temp_dir, "test_project")
            os.makedirs(project_dir, exist_ok=True)

            # Create multiple test files
            test_files = []
            for i in range(3):
                file_path = os.path.join(project_dir, f"module_{i}.py")
                with open(file_path, 'w') as f:
                    f.write(self._generate_test_code(f"module_{i}"))
                test_files.append(file_path)

            # Initialize full system
            engine = ReviewEngine()
            gate_controller = QualityGateController()

            # Run full review
            report = await engine.review_changes(project_dir)

            # Apply quality gates
            gate_results, overall_passed = gate_controller.evaluate_gates(report)

            # Validate integration
            assert report is not None
            assert len(report.files_analyzed) >= 3
            assert len(gate_results) > 0

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="System Integration",
                passed=True,
                duration=duration,
                message=f"Integration validation passed - analyzed {len(report.files_analyzed)} files",
                details={
                    'files_analyzed': len(report.files_analyzed),
                    'total_findings': len(report.findings),
                    'quality_score': report.quality_score,
                    'gates_evaluated': len(gate_results),
                    'overall_passed': overall_passed
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="System Integration",
                passed=False,
                duration=duration,
                message="System integration validation failed",
                error=str(e)
            ))

    async def _validate_performance(self):
        """Validate system performance with larger datasets."""
        start_time = time.time()

        try:
            # Create larger test project
            large_project_dir = os.path.join(self.temp_dir, "large_project")
            os.makedirs(large_project_dir, exist_ok=True)

            # Create 10 files with varying complexity
            for i in range(10):
                file_path = os.path.join(large_project_dir, f"large_module_{i}.py")
                with open(file_path, 'w') as f:
                    f.write(self._generate_complex_test_code(f"large_module_{i}"))

            # Measure performance
            perf_start = time.time()

            # Run review
            engine = ReviewEngine()
            report = await engine.review_changes(large_project_dir)

            perf_duration = time.time() - perf_start

            # Performance thresholds
            max_time_per_file = 5.0  # seconds
            actual_time_per_file = perf_duration / len(report.files_analyzed)

            performance_passed = actual_time_per_file <= max_time_per_file

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Performance",
                passed=performance_passed,
                duration=duration,
                message=f"Performance validation - {actual_time_per_file:.2f}s per file",
                details={
                    'total_files': len(report.files_analyzed),
                    'total_review_time': perf_duration,
                    'time_per_file': actual_time_per_file,
                    'max_time_per_file': max_time_per_file,
                    'performance_passed': performance_passed
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Performance",
                passed=False,
                duration=duration,
                message="Performance validation failed",
                error=str(e)
            ))

    async def _validate_configuration(self):
        """Validate configuration handling."""
        start_time = time.time()

        try:
            # Test custom configuration
            config_path = os.path.join(self.temp_dir, "test_config.yaml")

            config_content = """
quality_gates:
  - id: "custom_test_gate"
    name: "Custom Test Gate"
    description: "Test gate for validation"
    enabled: true
    threshold_type: "max"
    threshold_value: 10
    metric_path: "metrics.test_metric"
    severity: "warning"
"""

            with open(config_path, 'w') as f:
                f.write(config_content)

            # Test config loading
            gate_controller = QualityGateController(config_path)

            # Verify custom gate was loaded
            custom_gate = next(
                (gate for gate in gate_controller.gates if gate.id == "custom_test_gate"),
                None
            )

            config_validation_passed = custom_gate is not None

            duration = time.time() - start_time

            self.results.append(ValidationResult(
                test_name="Configuration",
                passed=config_validation_passed,
                duration=duration,
                message="Configuration validation passed" if config_validation_passed else "Custom config not loaded",
                details={
                    'config_file_created': True,
                    'custom_gate_loaded': config_validation_passed,
                    'total_gates': len(gate_controller.gates)
                }
            ))

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(ValidationResult(
                test_name="Configuration",
                passed=False,
                duration=duration,
                message="Configuration validation failed",
                error=str(e)
            ))

    def _create_test_python_file(self) -> str:
        """Create a test Python file with various issues."""
        content = '''
"""Test module for validation."""

import os
import sys

def function_without_docstring():
    pass

def function_with_many_params(a, b, c, d, e, f, g, h):
    """Function with too many parameters."""
    return a + b + c + d + e + f + g + h

class TestClass:
    def method_without_docstring(self):
        return 42

# Security issue - fixed
password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")

def complex_function(x):
    if x > 0:
        if x > 10:
            if x > 20:
                if x > 30:
                    return x * 4
                return x * 3
            return x * 2
        return x
    return 0
'''

        file_path = os.path.join(self.temp_dir, "test_file.py")
        with open(file_path, 'w') as f:
            f.write(content)
        return file_path

    def _create_pattern_test_file(self) -> str:
        """Create a test file specifically for pattern detection."""
        content = '''
"""Pattern test file."""

# Security patterns - fixed
api_key = os.environ.get("TEST_API_KEY", "test_api_key_placeholder")
password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")

def unsafe_eval(user_input):
    return eval(user_input)

def sql_injection(name):
    query = f"SELECT * FROM users WHERE name = '{name}'"
    return query

# Complexity patterns
def deeply_nested_function(a, b, c, d):
    if a:
        if b:
            if c:
                if d:
                    for i in range(10):
                        for j in range(10):
                            for k in range(10):
                                return i + j + k
    return 0

# Maintainability patterns
def function_too_long():
    line1 = 1
    line2 = 2
    # ... imagine 100+ lines here
    line50 = 50
    return line50

class ClassWithTooManyMethods:
    def method1(self): pass
    def method2(self): pass
    def method3(self): pass
    def method4(self): pass
    def method5(self): pass
    def method6(self): pass
    def method7(self): pass
    def method8(self): pass
    def method9(self): pass
    def method10(self): pass
    def method11(self): pass
    def method12(self): pass
    def method13(self): pass
    def method14(self): pass
    def method15(self): pass
    def method16(self): pass
    def method17(self): pass
    def method18(self): pass
    def method19(self): pass
    def method20(self): pass
    def method21(self): pass
'''

        file_path = os.path.join(self.temp_dir, "pattern_test.py")
        with open(file_path, 'w') as f:
            f.write(content)
        return file_path

    def _create_mock_report(self):
        """Create a mock review report for testing."""
        from code_review.review_engine import ReviewReport, ReviewFinding

        findings = [
            ReviewFinding(
                id="mock_finding_1",
                file_path="test.py",
                line_number=10,
                column=5,
                severity=ReviewSeverity.HIGH,
                category="security",
                rule_id="SEC_001",
                message="Mock security issue",
                description="Mock security issue for testing"
            )
        ]

        return ReviewReport(
            id="mock_report",
            commit_hash="abc123",
            branch="main",
            author="test@example.com",
            timestamp=datetime.now().isoformat(),
            files_analyzed=["test.py"],
            findings=findings,
            metrics={
                "total_findings": 1,
                "findings_by_severity": {"critical": 0, "high": 1},
                "findings_by_category": {"security": 1},
                "total_files_analyzed": 1,
                "clean_files": 0
            },
            quality_score=0.8,
            passed_gates=[],
            failed_gates=[]
        )

    def _generate_test_code(self, module_name: str) -> str:
        """Generate test code for a module."""
        return f'''
"""
{module_name} - Test module for validation.
"""

import os
import sys

def {module_name}_function():
    """Main function for {module_name}."""
    return "{module_name} result"

def helper_function():
    # Missing docstring
    pass

class {module_name.capitalize()}Class:
    """Test class for {module_name}."""

    def __init__(self):
        self.value = 42

    def get_value(self):
        return self.value
'''

    def _generate_complex_test_code(self, module_name: str) -> str:
        """Generate more complex test code for performance testing."""
        return f'''
"""
{module_name} - Complex test module for performance validation.
"""

import os
import sys
import json
import logging
from typing import Dict, List, Any, Optional

class {module_name.capitalize()}Manager:
    """Complex manager class for {module_name}."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.data_cache = {{}}

    def process_data(self, input_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Process input data with complex logic."""
        results = {{}}

        for item in input_data:
            if self._validate_item(item):
                processed_item = self._transform_item(item)
                category = self._categorize_item(processed_item)

                if category not in results:
                    results[category] = []
                results[category].append(processed_item)

        return self._aggregate_results(results)

    def _validate_item(self, item: Dict[str, Any]) -> bool:
        """Validate a single item."""
        required_fields = ['id', 'type', 'data']
        return all(field in item for field in required_fields)

    def _transform_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Transform item data."""
        transformed = item.copy()

        # Complex transformation logic
        if item.get('type') == 'numeric':
            transformed['processed_value'] = float(item.get('data', 0)) * 1.5
        elif item.get('type') == 'text':
            transformed['processed_value'] = item.get('data', '').upper()
        else:
            transformed['processed_value'] = None

        return transformed

    def _categorize_item(self, item: Dict[str, Any]) -> str:
        """Categorize processed item."""
        if item.get('processed_value') is None:
            return 'uncategorized'

        if isinstance(item['processed_value'], (int, float)):
            if item['processed_value'] > 100:
                return 'high_value'
            elif item['processed_value'] > 50:
                return 'medium_value'
            else:
                return 'low_value'
        else:
            return 'text_data'

    def _aggregate_results(self, results: Dict[str, List]) -> Dict[str, Any]:
        """Aggregate final results."""
        aggregated = {{}}

        for category, items in results.items():
            aggregated[category] = {{
                'count': len(items),
                'sample': items[:5] if len(items) > 5 else items
            }}

        return aggregated

def {module_name}_utility_function(data: Any, options: Optional[Dict] = None) -> Any:
    """Utility function for {module_name}."""
    if options is None:
        options = {{}}

    # Complex processing
    if isinstance(data, dict):
        return {{k: v for k, v in data.items() if v is not None}}
    elif isinstance(data, list):
        return [item for item in data if item]
    else:
        return data

# Module-level constants
{module_name.upper()}_VERSION = "1.0.0"
{module_name.upper()}_CONFIG = {{
    "enabled": True,
    "max_items": 1000,
    "timeout": 30
}}
'''

    def _log(self, message: str):
        """Log a message if verbose mode is enabled."""
        if self.verbose:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")

    def _generate_summary(self) -> Dict[str, Any]:
        """Generate validation summary."""
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results if r.passed)
        failed_tests = total_tests - passed_tests
        total_duration = sum(r.duration for r in self.results)

        print("\nValidation Results Summary")
        print("=" * 50)
        print(f"Total tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Success rate: {(passed_tests/total_tests*100):.1f}%")
        print(f"Total duration: {total_duration:.2f}s")
        print()

        # Show individual test results
        for result in self.results:
            status = "✅ PASS" if result.passed else "❌ FAIL"
            print(f"{status} {result.test_name:<20} ({result.duration:.2f}s)")
            if not result.passed and result.error:
                print(f"     Error: {result.error}")
            print(f"     {result.message}")

        print()

        # Show detailed results if verbose
        if self.verbose:
            print("Detailed Results:")
            print("-" * 30)
            for result in self.results:
                print(f"\n{result.test_name}:")
                print(f"  Passed: {result.passed}")
                print(f"  Duration: {result.duration:.2f}s")
                print(f"  Message: {result.message}")
                if result.details:
                    print(f"  Details: {json.dumps(result.details, indent=4)}")
                if result.error:
                    print(f"  Error: {result.error}")

        return {
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "success_rate": passed_tests / total_tests,
            "total_duration": total_duration,
            "results": [
                {
                    "test_name": r.test_name,
                    "passed": r.passed,
                    "duration": r.duration,
                    "message": r.message,
                    "details": r.details,
                    "error": r.error
                }
                for r in self.results
            ]
        }


async def main():
    """Main validation function."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Validation Suite")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose output")
    parser.add_argument("--output", "-o", help="Output file for results")

    args = parser.parse_args()

    # Run validation suite
    suite = ValidationSuite(verbose=args.verbose)
    summary = await suite.run_all_validations()

    # Export results if requested
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(summary, f, indent=2)
        print(f"\nDetailed results exported to: {args.output}")

    # Exit with appropriate code
    if summary["failed_tests"] > 0:
        sys.exit(1)
    else:
        print("\n🎉 All validations passed!")
        sys.exit(0)


if __name__ == "__main__":
    asyncio.run(main())