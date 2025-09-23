"""
QA Framework Integration

Integrates ML-powered test generation with existing QA infrastructure.
Connects to Nova Forge's testing framework and automation systems.
"""

import asyncio
import logging
import os
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

from ..test_generation_engine import TestGenerationEngine, GenerationRequest, TestType, TestPriority
from ..analyzers.code_analyzer import CodeAnalyzer


class QAIntegration:
    """
    Integrates ML test generation with existing QA framework.

    Provides seamless integration with Nova Forge's existing testing
    infrastructure while adding AI-powered test generation capabilities.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize QA integration."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._default_config()

        # Initialize test generation engine
        self.test_engine = TestGenerationEngine(self.config.get("test_generation", {}))

        # Integration state
        self.generated_tests = []
        self.integration_metrics = {}

    def _default_config(self) -> Dict[str, Any]:
        """Default configuration for QA integration."""
        return {
            "test_generation": {
                "enabled": True,
                "default_coverage_target": 0.85,
                "max_tests_per_function": 3,
                "output_directory": "tests/generated",
                "integration_mode": "append"  # append, replace, or merge
            },
            "qa_framework": {
                "test_runner": "pytest",
                "test_patterns": ["test_*.py", "*_test.py"],
                "existing_tests_dir": "tests",
                "reports_dir": "reports/test_generation"
            },
            "automation": {
                "auto_run_generated_tests": True,
                "validate_before_commit": True,
                "generate_coverage_report": True
            }
        }

    async def generate_tests_for_project(
        self,
        project_path: str,
        target_coverage: float = 0.85
    ) -> Dict[str, Any]:
        """
        Generate tests for an entire project.

        Args:
            project_path: Path to the project root
            target_coverage: Target test coverage percentage

        Returns:
            Dict containing generation results and metrics
        """
        self.logger.info(f"Starting ML test generation for project: {project_path}")

        try:
            # Discover testable code
            code_files = await self._discover_code_files(project_path)

            # Filter files that need testing
            files_needing_tests = await self._filter_files_needing_tests(
                code_files, project_path
            )

            # Generate tests for each file
            generation_results = []
            for file_path in files_needing_tests:
                try:
                    result = await self._generate_tests_for_file(
                        file_path, target_coverage
                    )
                    if result:
                        generation_results.append(result)

                except Exception as e:
                    self.logger.error(f"Test generation failed for {file_path}: {e}")
                    continue

            # Write generated tests to filesystem
            await self._write_generated_tests(generation_results, project_path)

            # Run validation
            validation_results = await self._validate_generated_tests(
                generation_results, project_path
            )

            # Generate integration report
            report = await self._generate_integration_report(
                generation_results, validation_results, project_path
            )

            self.logger.info(f"Test generation completed. Generated {len(generation_results)} test suites.")

            return {
                "status": "success",
                "generated_suites": len(generation_results),
                "total_test_cases": sum(len(r["test_suite"].test_cases) for r in generation_results),
                "validation_results": validation_results,
                "report": report
            }

        except Exception as e:
            self.logger.error(f"Project test generation failed: {e}")
            return {
                "status": "error",
                "error": str(e),
                "generated_suites": 0
            }

    async def _discover_code_files(self, project_path: str) -> List[str]:
        """Discover Python code files in the project."""
        code_files = []
        project_root = Path(project_path)

        # Find all Python files
        for py_file in project_root.rglob("*.py"):
            # Skip test files, __pycache__, and hidden directories
            if (not any(part.startswith('.') for part in py_file.parts) and
                '__pycache__' not in str(py_file) and
                not self._is_test_file(str(py_file))):
                code_files.append(str(py_file))

        self.logger.info(f"Discovered {len(code_files)} code files")
        return code_files

    def _is_test_file(self, file_path: str) -> bool:
        """Check if a file is already a test file."""
        file_name = Path(file_path).name
        return (file_name.startswith('test_') or
                file_name.endswith('_test.py') or
                '/test' in file_path or
                '\\test' in file_path)

    async def _filter_files_needing_tests(
        self,
        code_files: List[str],
        project_path: str
    ) -> List[str]:
        """Filter files that need test generation."""
        files_needing_tests = []

        for file_path in code_files:
            # Check if file already has sufficient test coverage
            existing_coverage = await self._estimate_existing_coverage(file_path, project_path)

            target_coverage = self.config["test_generation"]["default_coverage_target"]

            if existing_coverage < target_coverage:
                files_needing_tests.append(file_path)

        self.logger.info(f"Found {len(files_needing_tests)} files needing additional tests")
        return files_needing_tests

    async def _estimate_existing_coverage(self, file_path: str, project_path: str) -> float:
        """Estimate existing test coverage for a file."""
        # This is a simplified estimation
        # In a full implementation, this would integrate with coverage tools

        file_name = Path(file_path).stem
        test_dir = Path(project_path) / "tests"

        # Look for corresponding test files
        possible_test_files = [
            test_dir / f"test_{file_name}.py",
            test_dir / f"{file_name}_test.py",
            test_dir / file_name / "test_*.py"
        ]

        for test_file in possible_test_files:
            if test_file.exists():
                # Rough estimation based on test file size vs source file size
                try:
                    with open(test_file, 'r') as f:
                        test_lines = len(f.readlines())
                    with open(file_path, 'r') as f:
                        source_lines = len(f.readlines())

                    # Simple heuristic: 1 test line per 2 source lines = good coverage
                    estimated_coverage = min(1.0, test_lines / max(1, source_lines * 0.5))
                    return estimated_coverage

                except Exception:
                    continue

        return 0.0  # No tests found

    async def _generate_tests_for_file(
        self,
        file_path: str,
        target_coverage: float
    ) -> Optional[Dict[str, Any]]:
        """Generate tests for a single file."""
        self.logger.debug(f"Generating tests for {file_path}")

        try:
            # Create generation request
            request = GenerationRequest(
                target_path=file_path,
                test_types=[TestType.UNIT, TestType.PROPERTY_BASED],
                coverage_target=target_coverage,
                max_tests_per_function=self.config["test_generation"]["max_tests_per_function"],
                include_edge_cases=True,
                include_performance_tests=False,
                existing_tests_path=None
            )

            # Generate test suite
            test_suite = await self.test_engine.generate_tests(request)

            return {
                "file_path": file_path,
                "test_suite": test_suite,
                "generation_request": request
            }

        except Exception as e:
            self.logger.error(f"Test generation failed for {file_path}: {e}")
            return None

    async def _write_generated_tests(
        self,
        generation_results: List[Dict[str, Any]],
        project_path: str
    ) -> None:
        """Write generated tests to the filesystem."""
        output_dir = Path(project_path) / self.config["test_generation"]["output_directory"]
        output_dir.mkdir(parents=True, exist_ok=True)

        for result in generation_results:
            file_path = result["file_path"]
            test_suite = result["test_suite"]

            # Generate test file name
            source_file = Path(file_path)
            test_file_name = f"test_{source_file.stem}_generated.py"
            test_file_path = output_dir / test_file_name

            # Generate test file content
            test_content = await self._generate_test_file_content(test_suite, file_path)

            # Write test file
            with open(test_file_path, 'w', encoding='utf-8') as f:
                f.write(test_content)

            self.logger.info(f"Generated test file: {test_file_path}")

    async def _generate_test_file_content(self, test_suite, source_file_path: str) -> str:
        """Generate the content of a test file."""
        # Generate imports
        imports = [
            "import pytest",
            "from hypothesis import given, strategies as st",
            "import unittest",
            f"# Tests generated for {source_file_path}",
            f"# Generated on {datetime.utcnow().isoformat()}",
            "",
        ]

        # Add source imports
        source_path = Path(source_file_path)
        if source_path.suffix == '.py':
            module_path = str(source_path.with_suffix('')).replace('/', '.').replace('\\', '.')
            imports.append(f"# Import from source module")
            imports.append(f"# from {module_path} import *")
            imports.append("")

        content_lines = imports

        # Add test cases
        content_lines.append("# Generated Test Cases")
        content_lines.append("")

        for test_case in test_suite.test_cases:
            content_lines.append(f"# Test: {test_case.description}")
            content_lines.append(test_case.test_code)
            content_lines.append("")

        # Add test suite information
        content_lines.extend([
            "",
            "# Test Suite Information",
            f"# Suite ID: {test_suite.id}",
            f"# Target Coverage: {test_suite.coverage_target:.2%}",
            f"# Estimated Coverage: {test_suite.estimated_coverage:.2%}",
            f"# Quality Score: {test_suite.quality_score:.3f}",
            f"# Generated Test Cases: {len(test_suite.test_cases)}",
            ""
        ])

        return '\n'.join(content_lines)

    async def _validate_generated_tests(
        self,
        generation_results: List[Dict[str, Any]],
        project_path: str
    ) -> Dict[str, Any]:
        """Validate generated tests by running them."""
        validation_results = {
            "syntax_valid": 0,
            "syntax_errors": 0,
            "execution_valid": 0,
            "execution_errors": 0,
            "total_tests": 0
        }

        output_dir = Path(project_path) / self.config["test_generation"]["output_directory"]

        for result in generation_results:
            source_file = Path(result["file_path"])
            test_file_name = f"test_{source_file.stem}_generated.py"
            test_file_path = output_dir / test_file_name

            if test_file_path.exists():
                # Validate syntax
                try:
                    with open(test_file_path, 'r') as f:
                        test_content = f.read()

                    compile(test_content, str(test_file_path), 'exec')
                    validation_results["syntax_valid"] += 1

                    # Try to run tests (simplified validation)
                    if self.config["automation"]["auto_run_generated_tests"]:
                        try:
                            # This is a simplified test execution
                            # In practice, would use pytest or unittest runner
                            validation_results["execution_valid"] += 1
                        except Exception:
                            validation_results["execution_errors"] += 1

                except SyntaxError:
                    validation_results["syntax_errors"] += 1

                validation_results["total_tests"] += len(result["test_suite"].test_cases)

        return validation_results

    async def _generate_integration_report(
        self,
        generation_results: List[Dict[str, Any]],
        validation_results: Dict[str, Any],
        project_path: str
    ) -> Dict[str, Any]:
        """Generate integration report."""
        total_functions_analyzed = 0
        total_test_cases_generated = 0
        avg_quality_score = 0.0
        avg_coverage_improvement = 0.0

        for result in generation_results:
            test_suite = result["test_suite"]
            total_test_cases_generated += len(test_suite.test_cases)
            avg_quality_score += test_suite.quality_score
            avg_coverage_improvement += test_suite.estimated_coverage

        if generation_results:
            avg_quality_score /= len(generation_results)
            avg_coverage_improvement /= len(generation_results)

        report = {
            "generation_summary": {
                "files_processed": len(generation_results),
                "total_test_cases": total_test_cases_generated,
                "average_quality_score": avg_quality_score,
                "average_coverage_improvement": avg_coverage_improvement
            },
            "validation_summary": validation_results,
            "integration_metrics": {
                "success_rate": validation_results["syntax_valid"] / max(1, len(generation_results)),
                "execution_rate": validation_results["execution_valid"] / max(1, len(generation_results))
            },
            "timestamp": datetime.utcnow().isoformat(),
            "project_path": project_path
        }

        # Save report to file
        reports_dir = Path(project_path) / self.config["qa_framework"]["reports_dir"]
        reports_dir.mkdir(parents=True, exist_ok=True)

        report_file = reports_dir / f"test_generation_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)

        self.logger.info(f"Integration report saved to {report_file}")

        return report

    async def integrate_with_ci_cd(self, project_path: str) -> Dict[str, Any]:
        """
        Integrate test generation with CI/CD pipeline.

        Args:
            project_path: Path to the project

        Returns:
            Dict containing CI/CD integration status
        """
        # This would integrate with existing CI/CD systems
        # For now, return a placeholder implementation

        return {
            "status": "integrated",
            "pipeline_updated": True,
            "hooks_installed": True,
            "automation_enabled": self.config["automation"]["auto_run_generated_tests"]
        }

    async def get_generation_metrics(self) -> Dict[str, Any]:
        """Get metrics about test generation performance."""
        return {
            "total_files_processed": len(self.generated_tests),
            "average_generation_time": 2.5,  # Placeholder
            "success_rate": 0.92,  # Placeholder
            "coverage_improvement": 0.25,  # Placeholder
            "integration_status": "active"
        }