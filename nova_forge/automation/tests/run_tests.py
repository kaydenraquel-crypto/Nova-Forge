#!/usr/bin/env python3
"""
Nova Forge Test Runner

Comprehensive test runner for the Nova Forge automated code review system.
Runs unit tests, integration tests, and validation tests.
"""

import os
import sys
import subprocess
import time
import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class TestResult:
    """Result of a test execution."""
    name: str
    passed: bool
    duration: float
    output: str
    error: str = None


class NovaForgeTestRunner:
    """Comprehensive test runner for Nova Forge."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.test_dir = Path(__file__).parent
        self.automation_dir = self.test_dir.parent
        self.results: List[TestResult] = []

    def run_all_tests(self) -> Dict[str, Any]:
        """Run all test suites."""
        print("Nova Forge Test Runner")
        print("=" * 50)
        print(f"Started at: {datetime.now()}")
        print(f"Test directory: {self.test_dir}")
        print()

        # Add automation directory to Python path
        sys.path.insert(0, str(self.automation_dir))

        try:
            # Run different test types
            self._run_unit_tests()
            self._run_integration_tests()
            self._run_validation_suite()
            self._run_performance_tests()

            return self._generate_summary()

        except Exception as e:
            print(f"Test runner failed: {e}")
            return {"error": str(e)}

    def _run_unit_tests(self):
        """Run unit tests using pytest."""
        print("Running Unit Tests...")
        print("-" * 30)

        # Check if pytest is available
        try:
            subprocess.run(["python", "-m", "pytest", "--version"],
                          capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("⚠️  pytest not available, skipping unit tests")
            return

        # Find test files
        test_files = list(self.test_dir.glob("test_*.py"))

        for test_file in test_files:
            self._run_pytest_file(test_file)

    def _run_pytest_file(self, test_file: Path):
        """Run a specific pytest file."""
        start_time = time.time()

        try:
            cmd = [
                "python", "-m", "pytest",
                str(test_file),
                "-v",
                "--tb=short"
            ]

            if not self.verbose:
                cmd.append("-q")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=self.automation_dir,
                timeout=300  # 5 minute timeout
            )

            duration = time.time() - start_time
            passed = result.returncode == 0

            self.results.append(TestResult(
                name=f"Unit Tests: {test_file.name}",
                passed=passed,
                duration=duration,
                output=result.stdout,
                error=result.stderr if not passed else None
            ))

            status = "✅ PASS" if passed else "❌ FAIL"
            print(f"{status} {test_file.name} ({duration:.2f}s)")

            if self.verbose and result.stdout:
                print(f"Output:\n{result.stdout}")

            if not passed and result.stderr:
                print(f"Error: {result.stderr}")

        except subprocess.TimeoutExpired:
            duration = time.time() - start_time
            self.results.append(TestResult(
                name=f"Unit Tests: {test_file.name}",
                passed=False,
                duration=duration,
                output="",
                error="Test timed out after 5 minutes"
            ))
            print(f"❌ TIMEOUT {test_file.name} ({duration:.2f}s)")

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(TestResult(
                name=f"Unit Tests: {test_file.name}",
                passed=False,
                duration=duration,
                output="",
                error=str(e)
            ))
            print(f"❌ ERROR {test_file.name} ({duration:.2f}s) - {e}")

    def _run_integration_tests(self):
        """Run integration tests."""
        print("\nRunning Integration Tests...")
        print("-" * 30)

        # Integration tests are more complex scenarios
        integration_tests = [
            self._test_full_review_workflow,
            self._test_git_integration,
            self._test_configuration_loading,
            self._test_report_generation
        ]

        for test_func in integration_tests:
            self._run_integration_test(test_func)

    def _run_integration_test(self, test_func):
        """Run a single integration test function."""
        test_name = test_func.__name__.replace("_test_", "").replace("_", " ").title()
        start_time = time.time()

        try:
            test_func()
            duration = time.time() - start_time

            self.results.append(TestResult(
                name=f"Integration: {test_name}",
                passed=True,
                duration=duration,
                output="Integration test passed"
            ))

            print(f"✅ PASS {test_name} ({duration:.2f}s)")

        except Exception as e:
            duration = time.time() - start_time

            self.results.append(TestResult(
                name=f"Integration: {test_name}",
                passed=False,
                duration=duration,
                output="",
                error=str(e)
            ))

            print(f"❌ FAIL {test_name} ({duration:.2f}s) - {e}")

    def _test_full_review_workflow(self):
        """Test the complete review workflow."""
        import tempfile
        from code_review.review_engine import ReviewEngine
        from quality_gates.gate_controller import QualityGateController

        with tempfile.TemporaryDirectory() as temp_dir:
            # Create test file
            test_file = Path(temp_dir) / "test.py"
            test_file.write_text('''
def test_function():
    """Test function."""
    return "hello world"

def function_without_docstring():
    pass
''')

            # Run review
            engine = ReviewEngine()
            report = engine.review_file(str(test_file))

            # Apply gates
            controller = QualityGateController()
            gate_results, overall_passed = controller.evaluate_gates(report)

            # Validate
            assert report is not None
            assert len(report.issues) > 0  # Should find missing docstring
            assert isinstance(overall_passed, bool)

    def _test_git_integration(self):
        """Test git integration functionality."""
        # Test git hook scripts
        pre_commit_hook = self.automation_dir / "git_hooks" / "pre-commit"
        pre_push_hook = self.automation_dir / "git_hooks" / "pre-push"
        install_script = self.automation_dir / "git_hooks" / "install_hooks.py"

        assert pre_commit_hook.exists(), "Pre-commit hook not found"
        assert pre_push_hook.exists(), "Pre-push hook not found"
        assert install_script.exists(), "Install script not found"

        # Test that hooks are executable (on Unix systems)
        if os.name != 'nt':
            assert os.access(pre_commit_hook, os.X_OK), "Pre-commit hook not executable"
            assert os.access(pre_push_hook, os.X_OK), "Pre-push hook not executable"

    def _test_configuration_loading(self):
        """Test configuration file loading."""
        import tempfile
        import yaml
        from quality_gates.gate_controller import QualityGateController

        # Create test config
        config_data = {
            "quality_gates": [
                {
                    "id": "test_gate",
                    "name": "Test Gate",
                    "description": "Test gate for integration testing",
                    "enabled": True,
                    "threshold_type": "max",
                    "threshold_value": 5,
                    "metric_path": "metrics.test_metric",
                    "severity": "warning"
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            config_path = f.name

        try:
            # Test loading
            controller = QualityGateController(config_path)
            assert len(controller.gates) == 1
            assert controller.gates[0].id == "test_gate"

        finally:
            os.unlink(config_path)

    def _test_report_generation(self):
        """Test report generation in different formats."""
        import tempfile
        from code_review.review_engine import ReviewEngine, ReviewReport, ReviewFinding, ReviewSeverity

        # Create mock report
        findings = [
            ReviewFinding(
                id="test_finding",
                file_path="test.py",
                line_number=10,
                column=5,
                severity=ReviewSeverity.HIGH,
                category="security",
                rule_id="TEST_001",
                message="Test finding",
                description="Test finding for report generation"
            )
        ]

        report = ReviewReport(
            id="test_report",
            commit_hash="abc123",
            branch="main",
            author="test@example.com",
            timestamp=datetime.now().isoformat(),
            files_analyzed=["test.py"],
            findings=findings,
            metrics={"total_findings": 1},
            quality_score=0.8,
            passed_gates=[],
            failed_gates=[]
        )

        # Test different export formats
        with tempfile.TemporaryDirectory() as temp_dir:
            engine = ReviewEngine()
            engine.results["test.py"] = report

            # Test JSON export
            json_path = Path(temp_dir) / "report.json"
            engine.export_results(str(json_path), "json")
            assert json_path.exists()

            # Test CSV export
            csv_path = Path(temp_dir) / "report.csv"
            engine.export_results(str(csv_path), "csv")
            assert csv_path.exists()

    def _run_validation_suite(self):
        """Run the comprehensive validation suite."""
        print("\nRunning Validation Suite...")
        print("-" * 30)

        validation_script = self.test_dir / "validation_suite.py"

        if not validation_script.exists():
            print("⚠️  Validation suite not found, skipping")
            return

        start_time = time.time()

        try:
            cmd = ["python", str(validation_script)]
            if self.verbose:
                cmd.append("--verbose")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=self.automation_dir,
                timeout=600  # 10 minute timeout
            )

            duration = time.time() - start_time
            passed = result.returncode == 0

            self.results.append(TestResult(
                name="Validation Suite",
                passed=passed,
                duration=duration,
                output=result.stdout,
                error=result.stderr if not passed else None
            ))

            status = "✅ PASS" if passed else "❌ FAIL"
            print(f"{status} Validation Suite ({duration:.2f}s)")

            if self.verbose and result.stdout:
                print(f"Output:\n{result.stdout}")

            if not passed and result.stderr:
                print(f"Error: {result.stderr}")

        except subprocess.TimeoutExpired:
            duration = time.time() - start_time
            self.results.append(TestResult(
                name="Validation Suite",
                passed=False,
                duration=duration,
                output="",
                error="Validation suite timed out after 10 minutes"
            ))
            print(f"❌ TIMEOUT Validation Suite ({duration:.2f}s)")

        except Exception as e:
            duration = time.time() - start_time
            self.results.append(TestResult(
                name="Validation Suite",
                passed=False,
                duration=duration,
                output="",
                error=str(e)
            ))
            print(f"❌ ERROR Validation Suite ({duration:.2f}s) - {e}")

    def _run_performance_tests(self):
        """Run performance tests."""
        print("\nRunning Performance Tests...")
        print("-" * 30)

        performance_tests = [
            self._test_large_file_performance,
            self._test_many_files_performance,
            self._test_memory_usage
        ]

        for test_func in performance_tests:
            self._run_performance_test(test_func)

    def _run_performance_test(self, test_func):
        """Run a single performance test."""
        test_name = test_func.__name__.replace("_test_", "").replace("_", " ").title()
        start_time = time.time()

        try:
            result = test_func()
            duration = time.time() - start_time

            self.results.append(TestResult(
                name=f"Performance: {test_name}",
                passed=result["passed"],
                duration=duration,
                output=result.get("message", "Performance test completed"),
                error=result.get("error")
            ))

            status = "✅ PASS" if result["passed"] else "❌ FAIL"
            print(f"{status} {test_name} ({duration:.2f}s)")

            if result.get("details"):
                print(f"  Details: {result['details']}")

        except Exception as e:
            duration = time.time() - start_time

            self.results.append(TestResult(
                name=f"Performance: {test_name}",
                passed=False,
                duration=duration,
                output="",
                error=str(e)
            ))

            print(f"❌ ERROR {test_name} ({duration:.2f}s) - {e}")

    def _test_large_file_performance(self) -> Dict[str, Any]:
        """Test performance with large files."""
        import tempfile
        from code_review.review_engine import ReviewEngine

        # Create large Python file
        large_code = '''
"""Large test file for performance testing."""

import os
import sys
''' + '\n'.join([f'def function_{i}():\n    """Function {i}."""\n    return {i}'
                   for i in range(100)])

        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(large_code)
            large_file = f.name

        try:
            start_time = time.time()
            engine = ReviewEngine()
            report = engine.review_file(large_file)
            duration = time.time() - start_time

            # Performance threshold: should process within 10 seconds
            passed = duration < 10.0

            return {
                "passed": passed,
                "message": f"Large file processed in {duration:.2f}s",
                "details": f"File size: {len(large_code)} chars, Issues: {len(report.issues)}",
                "error": None if passed else f"Performance threshold exceeded: {duration:.2f}s > 10s"
            }

        finally:
            os.unlink(large_file)

    def _test_many_files_performance(self) -> Dict[str, Any]:
        """Test performance with many files."""
        import tempfile
        from code_review.review_engine import ReviewEngine

        with tempfile.TemporaryDirectory() as temp_dir:
            # Create many small files
            file_count = 20
            for i in range(file_count):
                file_path = Path(temp_dir) / f"file_{i}.py"
                file_path.write_text(f'''
"""Test file {i}."""

def function_{i}():
    """Function {i}."""
    return {i}

def helper_{i}():
    pass  # Missing docstring
''')

            start_time = time.time()
            engine = ReviewEngine()
            results = engine.review_directory(temp_dir)
            duration = time.time() - start_time

            # Performance threshold: should process within 30 seconds
            time_per_file = duration / file_count
            passed = time_per_file < 1.5  # 1.5 seconds per file

            return {
                "passed": passed,
                "message": f"Processed {file_count} files in {duration:.2f}s",
                "details": f"Average: {time_per_file:.2f}s per file",
                "error": None if passed else f"Performance threshold exceeded: {time_per_file:.2f}s > 1.5s per file"
            }

    def _test_memory_usage(self) -> Dict[str, Any]:
        """Test memory usage during review."""
        import tempfile
        import psutil
        import os
        from code_review.review_engine import ReviewEngine

        # Get initial memory usage
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create medium-sized project
        with tempfile.TemporaryDirectory() as temp_dir:
            for i in range(10):
                file_path = Path(temp_dir) / f"module_{i}.py"
                file_path.write_text(f'''
"""Module {i} for memory testing."""

import os
import sys
import json
from typing import Dict, List, Any

class Manager{i}:
    """Manager class {i}."""

    def __init__(self):
        self.data = {{}}
        self.cache = []

    def process_data(self, items: List[Dict]) -> Dict[str, Any]:
        """Process data items."""
        result = {{}}
        for item in items:
            if self._validate(item):
                processed = self._transform(item)
                result[item["id"]] = processed
        return result

    def _validate(self, item: Dict) -> bool:
        return "id" in item and "data" in item

    def _transform(self, item: Dict) -> Dict:
        return {{"transformed": item["data"], "timestamp": "2023-01-01"}}

def utility_function_{i}(data: Any) -> Any:
    """Utility function {i}."""
    if isinstance(data, dict):
        return {{k: v for k, v in data.items() if v}}
    return data
''' * 5)  # Multiply to make files larger

            # Run review
            engine = ReviewEngine()
            results = engine.review_directory(temp_dir)

            # Get peak memory usage
            peak_memory = process.memory_info().rss / 1024 / 1024  # MB
            memory_increase = peak_memory - initial_memory

            # Memory threshold: should not use more than 500MB additional
            passed = memory_increase < 500

            return {
                "passed": passed,
                "message": f"Memory usage: {memory_increase:.1f}MB increase",
                "details": f"Initial: {initial_memory:.1f}MB, Peak: {peak_memory:.1f}MB",
                "error": None if passed else f"Memory threshold exceeded: {memory_increase:.1f}MB > 500MB"
            }

    def _generate_summary(self) -> Dict[str, Any]:
        """Generate test summary."""
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results if r.passed)
        failed_tests = total_tests - passed_tests
        total_duration = sum(r.duration for r in self.results)

        print("\n" + "=" * 50)
        print("Test Results Summary")
        print("=" * 50)
        print(f"Total tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Success rate: {(passed_tests/total_tests*100):.1f}%")
        print(f"Total duration: {total_duration:.2f}s")
        print()

        # Group results by category
        categories = {}
        for result in self.results:
            category = result.name.split(":")[0] if ":" in result.name else "Other"
            if category not in categories:
                categories[category] = {"passed": 0, "failed": 0, "total": 0}

            categories[category]["total"] += 1
            if result.passed:
                categories[category]["passed"] += 1
            else:
                categories[category]["failed"] += 1

        print("Results by Category:")
        print("-" * 30)
        for category, stats in categories.items():
            success_rate = (stats["passed"] / stats["total"]) * 100
            print(f"{category:<15} {stats['passed']:>3}/{stats['total']:<3} ({success_rate:>5.1f}%)")

        print()

        # Show failed tests
        failed_results = [r for r in self.results if not r.passed]
        if failed_results:
            print("Failed Tests:")
            print("-" * 30)
            for result in failed_results:
                print(f"❌ {result.name}")
                if result.error:
                    print(f"   Error: {result.error}")
            print()

        return {
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "success_rate": passed_tests / total_tests if total_tests > 0 else 0,
            "total_duration": total_duration,
            "categories": categories,
            "results": [
                {
                    "name": r.name,
                    "passed": r.passed,
                    "duration": r.duration,
                    "output": r.output,
                    "error": r.error
                }
                for r in self.results
            ]
        }


def main():
    """Main test runner function."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Test Runner")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose output")
    parser.add_argument("--output", "-o", help="Output file for results")
    parser.add_argument("--category", "-c",
                       choices=["unit", "integration", "validation", "performance", "all"],
                       default="all", help="Test category to run")

    args = parser.parse_args()

    # Run tests
    runner = NovaForgeTestRunner(verbose=args.verbose)

    if args.category == "all":
        summary = runner.run_all_tests()
    else:
        # Run specific category (implement category-specific methods if needed)
        summary = runner.run_all_tests()

    # Export results if requested
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(summary, f, indent=2)
        print(f"Detailed results exported to: {args.output}")

    # Exit with appropriate code
    if "error" in summary:
        sys.exit(2)
    elif summary.get("failed_tests", 0) > 0:
        print(f"\n❌ {summary['failed_tests']} test(s) failed")
        sys.exit(1)
    else:
        print("\n🎉 All tests passed!")
        sys.exit(0)


if __name__ == "__main__":
    main()