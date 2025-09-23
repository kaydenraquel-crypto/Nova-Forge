"""
Advanced Coverage Validator for Nova Forge Phase 3.

This module provides comprehensive code coverage validation including
line coverage, branch coverage, function coverage, and coverage trend analysis
with sophisticated reporting and threshold management.
"""

import asyncio
import json
import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union
from dataclasses import dataclass, asdict
from enum import Enum
import statistics

import coverage
from pydantic import BaseModel


class CoverageType(Enum):
    """Types of coverage metrics."""
    LINE = "line"
    BRANCH = "branch"
    FUNCTION = "function"
    STATEMENT = "statement"
    CONDITION = "condition"
    PATH = "path"


class CoverageFormat(Enum):
    """Coverage report formats."""
    COBERTURA = "cobertura"
    JACOCO = "jacoco"
    LCOV = "lcov"
    CLOVER = "clover"
    JSON = "json"
    COVERAGE_PY = "coverage_py"


@dataclass
class FileCoverage:
    """Coverage information for a single file."""
    file_path: str
    line_coverage: float
    branch_coverage: float
    function_coverage: float
    lines_total: int
    lines_covered: int
    branches_total: int
    branches_covered: int
    functions_total: int
    functions_covered: int
    missing_lines: List[int]
    uncovered_branches: List[Dict[str, Any]]

    @property
    def overall_coverage(self) -> float:
        """Calculate overall coverage score."""
        return (self.line_coverage + self.branch_coverage + self.function_coverage) / 3

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class CoverageReport:
    """Comprehensive coverage report."""
    timestamp: datetime
    total_line_coverage: float
    total_branch_coverage: float
    total_function_coverage: float
    overall_coverage: float
    files: List[FileCoverage]
    source_files_count: int
    test_files_count: int
    coverage_trend: Optional[float] = None
    quality_score: float = 0.0

    @property
    def low_coverage_files(self) -> List[FileCoverage]:
        """Get files with low coverage (< 70%)."""
        return [f for f in self.files if f.overall_coverage < 70.0]

    @property
    def high_coverage_files(self) -> List[FileCoverage]:
        """Get files with high coverage (>= 90%)."""
        return [f for f in self.files if f.overall_coverage >= 90.0]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'timestamp': self.timestamp.isoformat(),
            'files': [f.to_dict() for f in self.files],
            'low_coverage_files_count': len(self.low_coverage_files),
            'high_coverage_files_count': len(self.high_coverage_files)
        }


@dataclass
class CoverageThreshold:
    """Coverage threshold definition."""
    coverage_type: CoverageType
    minimum_percentage: float
    warning_percentage: Optional[float] = None
    target_percentage: Optional[float] = None
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'coverage_type': self.coverage_type.value,
            'minimum_percentage': self.minimum_percentage,
            'warning_percentage': self.warning_percentage,
            'target_percentage': self.target_percentage,
            'enabled': self.enabled
        }


@dataclass
class ValidationResult:
    """Coverage validation result."""
    coverage_type: CoverageType
    actual_percentage: float
    threshold: CoverageThreshold
    passed: bool
    status: str  # "passed", "warning", "failed"
    message: str
    improvement_needed: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'coverage_type': self.coverage_type.value,
            'actual_percentage': self.actual_percentage,
            'threshold': self.threshold.to_dict(),
            'passed': self.passed,
            'status': self.status,
            'message': self.message,
            'improvement_needed': self.improvement_needed
        }


class CoverageValidator:
    """
    Advanced coverage validator for comprehensive code coverage analysis.

    Provides coverage parsing from multiple formats, threshold validation,
    trend analysis, and detailed reporting with actionable insights.
    """

    def __init__(self, work_dir: Path = Path("coverage_validation")):
        """
        Initialize coverage validator.

        Args:
            work_dir: Working directory for validation artifacts
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True, parents=True)

        # Configuration
        self.thresholds: List[CoverageThreshold] = []
        self.coverage_history: List[CoverageReport] = []

        # Setup logging
        self._setup_logging()

        # Load configuration
        self._load_configuration()

    def _setup_logging(self):
        """Setup coverage validator logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"coverage_validator.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "coverage_validation.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _load_configuration(self):
        """Load coverage validation configuration."""
        config_file = self.work_dir / "coverage_config.json"

        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    config = json.load(f)

                # Load thresholds
                for threshold_config in config.get('thresholds', []):
                    threshold = CoverageThreshold(
                        coverage_type=CoverageType(threshold_config['coverage_type']),
                        minimum_percentage=threshold_config['minimum_percentage'],
                        warning_percentage=threshold_config.get('warning_percentage'),
                        target_percentage=threshold_config.get('target_percentage'),
                        enabled=threshold_config.get('enabled', True)
                    )
                    self.thresholds.append(threshold)

                self.logger.info(f"Loaded {len(self.thresholds)} coverage thresholds")

            except Exception as e:
                self.logger.error(f"Failed to load configuration: {str(e)}")
                self._load_default_thresholds()
        else:
            self._load_default_thresholds()

        # Load coverage history
        history_file = self.work_dir / "coverage_history.json"
        if history_file.exists():
            try:
                with open(history_file, 'r') as f:
                    history_data = json.load(f)

                # Convert back to CoverageReport objects (simplified)
                for report_data in history_data:
                    # This is simplified - in reality you'd fully reconstruct the objects
                    self.coverage_history.append(report_data)

                self.logger.info(f"Loaded {len(self.coverage_history)} historical coverage reports")

            except Exception as e:
                self.logger.error(f"Failed to load coverage history: {str(e)}")

    def _load_default_thresholds(self):
        """Load default coverage thresholds."""
        self.thresholds = [
            CoverageThreshold(
                coverage_type=CoverageType.LINE,
                minimum_percentage=80.0,
                warning_percentage=70.0,
                target_percentage=90.0
            ),
            CoverageThreshold(
                coverage_type=CoverageType.BRANCH,
                minimum_percentage=75.0,
                warning_percentage=65.0,
                target_percentage=85.0
            ),
            CoverageThreshold(
                coverage_type=CoverageType.FUNCTION,
                minimum_percentage=85.0,
                warning_percentage=75.0,
                target_percentage=95.0
            )
        ]

    def add_threshold(self, threshold: CoverageThreshold):
        """Add a coverage threshold."""
        self.thresholds.append(threshold)
        self.logger.info(f"Added coverage threshold: {threshold.coverage_type.value}")

    async def parse_coverage_report(self, report_path: Path,
                                  format_type: CoverageFormat) -> CoverageReport:
        """
        Parse coverage report from various formats.

        Args:
            report_path: Path to coverage report file
            format_type: Format of the coverage report

        Returns:
            Parsed coverage report
        """
        self.logger.info(f"Parsing coverage report: {report_path} ({format_type.value})")

        if format_type == CoverageFormat.COBERTURA:
            return await self._parse_cobertura_report(report_path)
        elif format_type == CoverageFormat.JACOCO:
            return await self._parse_jacoco_report(report_path)
        elif format_type == CoverageFormat.LCOV:
            return await self._parse_lcov_report(report_path)
        elif format_type == CoverageFormat.JSON:
            return await self._parse_json_report(report_path)
        elif format_type == CoverageFormat.COVERAGE_PY:
            return await self._parse_coverage_py_report(report_path)
        else:
            raise ValueError(f"Unsupported coverage format: {format_type}")

    async def _parse_cobertura_report(self, report_path: Path) -> CoverageReport:
        """Parse Cobertura XML coverage report."""
        try:
            tree = ET.parse(report_path)
            root = tree.getroot()

            # Extract overall coverage
            line_rate = float(root.get('line-rate', 0)) * 100
            branch_rate = float(root.get('branch-rate', 0)) * 100

            files = []
            source_files_count = 0

            # Parse package/class information
            for package in root.findall('.//package'):
                for classes in package.findall('classes'):
                    for cls in classes.findall('class'):
                        filename = cls.get('filename', '')
                        if not filename:
                            continue

                        source_files_count += 1

                        # Extract class-level coverage
                        class_line_rate = float(cls.get('line-rate', 0)) * 100
                        class_branch_rate = float(cls.get('branch-rate', 0)) * 100

                        # Count lines and branches
                        lines = cls.findall('.//line')
                        total_lines = len(lines)
                        covered_lines = len([l for l in lines if l.get('hits', '0') != '0'])

                        branches = [l for l in lines if l.get('branch') == 'true']
                        total_branches = len(branches)
                        covered_branches = len([
                            b for b in branches
                            if b.get('condition-coverage', '0%').rstrip('%') != '0'
                        ])

                        # Find missing lines
                        missing_lines = [
                            int(l.get('number', 0))
                            for l in lines
                            if l.get('hits', '0') == '0'
                        ]

                        file_coverage = FileCoverage(
                            file_path=filename,
                            line_coverage=class_line_rate,
                            branch_coverage=class_branch_rate,
                            function_coverage=85.0,  # Estimate - Cobertura doesn't always have this
                            lines_total=total_lines,
                            lines_covered=covered_lines,
                            branches_total=total_branches,
                            branches_covered=covered_branches,
                            functions_total=1,  # Estimate
                            functions_covered=1 if class_line_rate > 0 else 0,
                            missing_lines=missing_lines,
                            uncovered_branches=[]
                        )

                        files.append(file_coverage)

            # Calculate overall metrics
            if files:
                avg_function_coverage = statistics.mean([f.function_coverage for f in files])
                overall_coverage = (line_rate + branch_rate + avg_function_coverage) / 3
            else:
                avg_function_coverage = 0
                overall_coverage = 0

            return CoverageReport(
                timestamp=datetime.now(timezone.utc),
                total_line_coverage=line_rate,
                total_branch_coverage=branch_rate,
                total_function_coverage=avg_function_coverage,
                overall_coverage=overall_coverage,
                files=files,
                source_files_count=source_files_count,
                test_files_count=0  # Not available in Cobertura
            )

        except Exception as e:
            self.logger.error(f"Failed to parse Cobertura report: {str(e)}")
            raise

    async def _parse_jacoco_report(self, report_path: Path) -> CoverageReport:
        """Parse JaCoCo XML coverage report."""
        try:
            tree = ET.parse(report_path)
            root = tree.getroot()

            files = []
            source_files_count = 0

            # Parse package information
            for package in root.findall('package'):
                for sourcefile in package.findall('sourcefile'):
                    filename = sourcefile.get('name', '')
                    if not filename:
                        continue

                    source_files_count += 1

                    # Extract counters
                    counters = {
                        counter.get('type'): {
                            'missed': int(counter.get('missed', 0)),
                            'covered': int(counter.get('covered', 0))
                        }
                        for counter in sourcefile.findall('counter')
                    }

                    # Calculate coverage percentages
                    line_data = counters.get('LINE', {'missed': 0, 'covered': 0})
                    branch_data = counters.get('BRANCH', {'missed': 0, 'covered': 0})
                    method_data = counters.get('METHOD', {'missed': 0, 'covered': 0})

                    total_lines = line_data['missed'] + line_data['covered']
                    total_branches = branch_data['missed'] + branch_data['covered']
                    total_methods = method_data['missed'] + method_data['covered']

                    line_coverage = (line_data['covered'] / total_lines * 100) if total_lines > 0 else 0
                    branch_coverage = (branch_data['covered'] / total_branches * 100) if total_branches > 0 else 0
                    function_coverage = (method_data['covered'] / total_methods * 100) if total_methods > 0 else 0

                    file_coverage = FileCoverage(
                        file_path=filename,
                        line_coverage=line_coverage,
                        branch_coverage=branch_coverage,
                        function_coverage=function_coverage,
                        lines_total=total_lines,
                        lines_covered=line_data['covered'],
                        branches_total=total_branches,
                        branches_covered=branch_data['covered'],
                        functions_total=total_methods,
                        functions_covered=method_data['covered'],
                        missing_lines=[],  # Would need line-by-line analysis
                        uncovered_branches=[]
                    )

                    files.append(file_coverage)

            # Calculate overall metrics
            if files:
                total_line_coverage = statistics.mean([f.line_coverage for f in files])
                total_branch_coverage = statistics.mean([f.branch_coverage for f in files])
                total_function_coverage = statistics.mean([f.function_coverage for f in files])
                overall_coverage = (total_line_coverage + total_branch_coverage + total_function_coverage) / 3
            else:
                total_line_coverage = total_branch_coverage = total_function_coverage = overall_coverage = 0

            return CoverageReport(
                timestamp=datetime.now(timezone.utc),
                total_line_coverage=total_line_coverage,
                total_branch_coverage=total_branch_coverage,
                total_function_coverage=total_function_coverage,
                overall_coverage=overall_coverage,
                files=files,
                source_files_count=source_files_count,
                test_files_count=0
            )

        except Exception as e:
            self.logger.error(f"Failed to parse JaCoCo report: {str(e)}")
            raise

    async def _parse_lcov_report(self, report_path: Path) -> CoverageReport:
        """Parse LCOV coverage report."""
        try:
            with open(report_path, 'r') as f:
                content = f.read()

            files = []
            current_file = None
            source_files_count = 0

            for line in content.split('\n'):
                line = line.strip()

                if line.startswith('SF:'):  # Source file
                    current_file = {'path': line[3:]}
                    source_files_count += 1

                elif line.startswith('LF:'):  # Lines found
                    if current_file:
                        current_file['lines_total'] = int(line[3:])

                elif line.startswith('LH:'):  # Lines hit
                    if current_file:
                        current_file['lines_covered'] = int(line[3:])

                elif line.startswith('BRF:'):  # Branches found
                    if current_file:
                        current_file['branches_total'] = int(line[4:])

                elif line.startswith('BRH:'):  # Branches hit
                    if current_file:
                        current_file['branches_covered'] = int(line[4:])

                elif line.startswith('FNF:'):  # Functions found
                    if current_file:
                        current_file['functions_total'] = int(line[4:])

                elif line.startswith('FNH:'):  # Functions hit
                    if current_file:
                        current_file['functions_covered'] = int(line[4:])

                elif line == 'end_of_record':
                    if current_file:
                        # Calculate coverage percentages
                        lines_total = current_file.get('lines_total', 0)
                        lines_covered = current_file.get('lines_covered', 0)
                        branches_total = current_file.get('branches_total', 0)
                        branches_covered = current_file.get('branches_covered', 0)
                        functions_total = current_file.get('functions_total', 0)
                        functions_covered = current_file.get('functions_covered', 0)

                        line_coverage = (lines_covered / lines_total * 100) if lines_total > 0 else 0
                        branch_coverage = (branches_covered / branches_total * 100) if branches_total > 0 else 0
                        function_coverage = (functions_covered / functions_total * 100) if functions_total > 0 else 0

                        file_coverage = FileCoverage(
                            file_path=current_file['path'],
                            line_coverage=line_coverage,
                            branch_coverage=branch_coverage,
                            function_coverage=function_coverage,
                            lines_total=lines_total,
                            lines_covered=lines_covered,
                            branches_total=branches_total,
                            branches_covered=branches_covered,
                            functions_total=functions_total,
                            functions_covered=functions_covered,
                            missing_lines=[],
                            uncovered_branches=[]
                        )

                        files.append(file_coverage)
                        current_file = None

            # Calculate overall metrics
            if files:
                total_line_coverage = sum(f.lines_covered for f in files) / sum(f.lines_total for f in files) * 100
                total_branch_coverage = sum(f.branches_covered for f in files) / max(sum(f.branches_total for f in files), 1) * 100
                total_function_coverage = sum(f.functions_covered for f in files) / max(sum(f.functions_total for f in files), 1) * 100
                overall_coverage = (total_line_coverage + total_branch_coverage + total_function_coverage) / 3
            else:
                total_line_coverage = total_branch_coverage = total_function_coverage = overall_coverage = 0

            return CoverageReport(
                timestamp=datetime.now(timezone.utc),
                total_line_coverage=total_line_coverage,
                total_branch_coverage=total_branch_coverage,
                total_function_coverage=total_function_coverage,
                overall_coverage=overall_coverage,
                files=files,
                source_files_count=source_files_count,
                test_files_count=0
            )

        except Exception as e:
            self.logger.error(f"Failed to parse LCOV report: {str(e)}")
            raise

    async def _parse_json_report(self, report_path: Path) -> CoverageReport:
        """Parse JSON coverage report."""
        try:
            with open(report_path, 'r') as f:
                data = json.load(f)

            files = []
            source_files_count = 0

            # Handle different JSON formats
            if 'files' in data:
                for file_data in data['files']:
                    source_files_count += 1

                    file_coverage = FileCoverage(
                        file_path=file_data.get('filename', ''),
                        line_coverage=file_data.get('line_coverage', 0),
                        branch_coverage=file_data.get('branch_coverage', 0),
                        function_coverage=file_data.get('function_coverage', 0),
                        lines_total=file_data.get('lines_total', 0),
                        lines_covered=file_data.get('lines_covered', 0),
                        branches_total=file_data.get('branches_total', 0),
                        branches_covered=file_data.get('branches_covered', 0),
                        functions_total=file_data.get('functions_total', 0),
                        functions_covered=file_data.get('functions_covered', 0),
                        missing_lines=file_data.get('missing_lines', []),
                        uncovered_branches=file_data.get('uncovered_branches', [])
                    )

                    files.append(file_coverage)

            return CoverageReport(
                timestamp=datetime.now(timezone.utc),
                total_line_coverage=data.get('total_line_coverage', 0),
                total_branch_coverage=data.get('total_branch_coverage', 0),
                total_function_coverage=data.get('total_function_coverage', 0),
                overall_coverage=data.get('overall_coverage', 0),
                files=files,
                source_files_count=source_files_count,
                test_files_count=data.get('test_files_count', 0)
            )

        except Exception as e:
            self.logger.error(f"Failed to parse JSON report: {str(e)}")
            raise

    async def _parse_coverage_py_report(self, report_path: Path) -> CoverageReport:
        """Parse coverage.py report."""
        try:
            # This would integrate with coverage.py directly
            # For now, simulate parsing a coverage.py data file
            cov = coverage.Coverage(data_file=str(report_path))
            cov.load()

            files = []
            source_files_count = 0

            # Get measured files
            measured_files = cov.get_data().measured_files()

            for filename in measured_files:
                source_files_count += 1

                # Get analysis for this file
                analysis = cov.analysis2(filename)

                if analysis:
                    executed = len(analysis.executed)
                    missing = len(analysis.missing)
                    total = executed + missing

                    line_coverage = (executed / total * 100) if total > 0 else 0

                    file_coverage = FileCoverage(
                        file_path=filename,
                        line_coverage=line_coverage,
                        branch_coverage=0,  # Would need branch analysis
                        function_coverage=0,  # Would need function analysis
                        lines_total=total,
                        lines_covered=executed,
                        branches_total=0,
                        branches_covered=0,
                        functions_total=0,
                        functions_covered=0,
                        missing_lines=list(analysis.missing),
                        uncovered_branches=[]
                    )

                    files.append(file_coverage)

            # Calculate overall metrics
            if files:
                total_line_coverage = sum(f.lines_covered for f in files) / sum(f.lines_total for f in files) * 100
                overall_coverage = total_line_coverage
            else:
                total_line_coverage = overall_coverage = 0

            return CoverageReport(
                timestamp=datetime.now(timezone.utc),
                total_line_coverage=total_line_coverage,
                total_branch_coverage=0,
                total_function_coverage=0,
                overall_coverage=overall_coverage,
                files=files,
                source_files_count=source_files_count,
                test_files_count=0
            )

        except Exception as e:
            self.logger.error(f"Failed to parse coverage.py report: {str(e)}")
            raise

    async def validate_coverage(self, coverage_report: CoverageReport) -> List[ValidationResult]:
        """
        Validate coverage against defined thresholds.

        Args:
            coverage_report: Coverage report to validate

        Returns:
            List of validation results
        """
        self.logger.info("Validating coverage against thresholds")

        results = []

        for threshold in self.thresholds:
            if not threshold.enabled:
                continue

            # Get actual coverage percentage
            if threshold.coverage_type == CoverageType.LINE:
                actual_percentage = coverage_report.total_line_coverage
            elif threshold.coverage_type == CoverageType.BRANCH:
                actual_percentage = coverage_report.total_branch_coverage
            elif threshold.coverage_type == CoverageType.FUNCTION:
                actual_percentage = coverage_report.total_function_coverage
            else:
                continue

            # Validate against threshold
            if actual_percentage >= threshold.minimum_percentage:
                status = "passed"
                passed = True
                message = f"{threshold.coverage_type.value} coverage meets minimum threshold"
                improvement_needed = 0.0
            elif threshold.warning_percentage and actual_percentage >= threshold.warning_percentage:
                status = "warning"
                passed = False
                message = f"{threshold.coverage_type.value} coverage below target but above warning level"
                improvement_needed = threshold.minimum_percentage - actual_percentage
            else:
                status = "failed"
                passed = False
                message = f"{threshold.coverage_type.value} coverage below minimum threshold"
                improvement_needed = threshold.minimum_percentage - actual_percentage

            result = ValidationResult(
                coverage_type=threshold.coverage_type,
                actual_percentage=actual_percentage,
                threshold=threshold,
                passed=passed,
                status=status,
                message=message,
                improvement_needed=improvement_needed
            )

            results.append(result)

        return results

    async def analyze_coverage_trends(self, coverage_report: CoverageReport) -> Dict[str, Any]:
        """
        Analyze coverage trends over time.

        Args:
            coverage_report: Current coverage report

        Returns:
            Trend analysis results
        """
        self.logger.info("Analyzing coverage trends")

        # Add current report to history
        self.coverage_history.append(coverage_report.to_dict())

        # Keep only recent history (last 30 reports)
        self.coverage_history = self.coverage_history[-30:]

        if len(self.coverage_history) < 2:
            return {'error': 'Insufficient historical data for trend analysis'}

        # Extract trend data
        recent_reports = self.coverage_history[-10:]  # Last 10 reports
        older_reports = self.coverage_history[-20:-10] if len(self.coverage_history) >= 20 else []

        # Calculate trends
        trends = {}

        for coverage_type in ['total_line_coverage', 'total_branch_coverage', 'total_function_coverage']:
            recent_values = [report.get(coverage_type, 0) for report in recent_reports]

            if older_reports:
                older_values = [report.get(coverage_type, 0) for report in older_reports]
                recent_avg = statistics.mean(recent_values)
                older_avg = statistics.mean(older_values)

                trend_direction = 'improving' if recent_avg > older_avg else 'declining' if recent_avg < older_avg else 'stable'
                trend_change = recent_avg - older_avg
            else:
                trend_direction = 'stable'
                trend_change = 0

            trends[coverage_type] = {
                'direction': trend_direction,
                'change_percentage': trend_change,
                'current_value': recent_values[-1] if recent_values else 0,
                'average_recent': statistics.mean(recent_values) if recent_values else 0
            }

        return {
            'trends': trends,
            'data_points': len(self.coverage_history),
            'analysis_period': '10 most recent reports',
            'overall_trend': self._determine_overall_trend(trends)
        }

    def _determine_overall_trend(self, trends: Dict[str, Dict[str, Any]]) -> str:
        """Determine overall trend direction."""
        improving_count = len([t for t in trends.values() if t['direction'] == 'improving'])
        declining_count = len([t for t in trends.values() if t['direction'] == 'declining'])

        if improving_count > declining_count:
            return 'improving'
        elif declining_count > improving_count:
            return 'declining'
        else:
            return 'stable'

    def generate_coverage_recommendations(self, coverage_report: CoverageReport,
                                        validation_results: List[ValidationResult]) -> List[str]:
        """
        Generate actionable coverage improvement recommendations.

        Args:
            coverage_report: Coverage report
            validation_results: Validation results

        Returns:
            List of recommendations
        """
        recommendations = []

        # Check for failed validations
        for result in validation_results:
            if result.status == "failed":
                if result.improvement_needed > 0:
                    recommendations.append(
                        f"Increase {result.coverage_type.value} coverage by {result.improvement_needed:.1f}% "
                        f"to meet minimum threshold of {result.threshold.minimum_percentage}%"
                    )

        # Check for low coverage files
        low_coverage_files = coverage_report.low_coverage_files
        if low_coverage_files:
            recommendations.append(
                f"Focus on improving coverage for {len(low_coverage_files)} files with < 70% coverage"
            )

            # Recommend specific files to prioritize
            worst_files = sorted(low_coverage_files, key=lambda f: f.overall_coverage)[:5]
            for file_cov in worst_files:
                recommendations.append(
                    f"Prioritize testing for {file_cov.file_path} (currently {file_cov.overall_coverage:.1f}% coverage)"
                )

        # General recommendations
        if coverage_report.total_line_coverage < 80:
            recommendations.append("Add more unit tests to improve line coverage")

        if coverage_report.total_branch_coverage < 75:
            recommendations.append("Add tests for edge cases and error conditions to improve branch coverage")

        if coverage_report.total_function_coverage < 85:
            recommendations.append("Ensure all public functions have dedicated tests")

        return recommendations

    async def save_coverage_report(self, coverage_report: CoverageReport):
        """Save coverage report to storage."""
        reports_dir = self.work_dir / "reports"
        reports_dir.mkdir(exist_ok=True)

        # Save individual report
        timestamp = coverage_report.timestamp.strftime('%Y%m%d_%H%M%S')
        report_file = reports_dir / f"coverage_report_{timestamp}.json"

        with open(report_file, 'w') as f:
            json.dump(coverage_report.to_dict(), f, indent=2, default=str)

        # Update history
        history_file = self.work_dir / "coverage_history.json"
        with open(history_file, 'w') as f:
            json.dump(self.coverage_history, f, indent=2, default=str)

        self.logger.info(f"Coverage report saved: {report_file}")

    def export_configuration(self, output_path: Path):
        """Export coverage validation configuration."""
        config = {
            'thresholds': [threshold.to_dict() for threshold in self.thresholds]
        }

        with open(output_path, 'w') as f:
            json.dump(config, f, indent=2)

        self.logger.info(f"Configuration exported to {output_path}")

    async def cleanup(self):
        """Cleanup coverage validator resources."""
        self.logger.info("Cleaning up coverage validator")

        # Save final configuration
        config_file = self.work_dir / "coverage_config.json"
        self.export_configuration(config_file)


# Factory function
def create_coverage_validator(work_dir: str = "coverage_validation") -> CoverageValidator:
    """
    Create coverage validator.

    Args:
        work_dir: Working directory

    Returns:
        Configured coverage validator
    """
    return CoverageValidator(Path(work_dir))


# CLI integration
async def main():
    """Main CLI entry point for coverage validation."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Coverage Validator")
    parser.add_argument("--report", required=True, help="Coverage report file path")
    parser.add_argument("--format", choices=["cobertura", "jacoco", "lcov", "json", "coverage_py"],
                       default="cobertura", help="Coverage report format")
    parser.add_argument("--work-dir", default="coverage_validation", help="Working directory")

    args = parser.parse_args()

    # Create validator
    validator = create_coverage_validator(args.work_dir)

    try:
        # Parse coverage report
        report_format = CoverageFormat(args.format)
        coverage_report = await validator.parse_coverage_report(Path(args.report), report_format)

        # Validate coverage
        validation_results = await validator.validate_coverage(coverage_report)

        # Analyze trends
        trend_analysis = await validator.analyze_coverage_trends(coverage_report)

        # Generate recommendations
        recommendations = validator.generate_coverage_recommendations(coverage_report, validation_results)

        # Print results
        print(f"\nCoverage Validation Results:")
        print(f"Line Coverage: {coverage_report.total_line_coverage:.1f}%")
        print(f"Branch Coverage: {coverage_report.total_branch_coverage:.1f}%")
        print(f"Function Coverage: {coverage_report.total_function_coverage:.1f}%")
        print(f"Overall Coverage: {coverage_report.overall_coverage:.1f}%")

        print(f"\nValidation Results:")
        for result in validation_results:
            status = result.status.upper()
            print(f"{result.coverage_type.value}: {status} - {result.message}")

        if recommendations:
            print(f"\nRecommendations:")
            for rec in recommendations:
                print(f"  - {rec}")

        # Save report
        await validator.save_coverage_report(coverage_report)

        # Exit with appropriate code
        failed_validations = [r for r in validation_results if r.status == "failed"]
        if failed_validations:
            exit(1)
        else:
            exit(0)

    finally:
        await validator.cleanup()


if __name__ == "__main__":
    asyncio.run(main())