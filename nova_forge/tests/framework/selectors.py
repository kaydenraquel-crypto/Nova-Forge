"""
Intelligent test selection and optimization components.

Provides smart test selection based on code changes, historical data,
test importance, and execution time optimization.
"""

import ast
import difflib
import hashlib
import json
import math
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass
from enum import Enum

from .core import TestCase, TestResult, TestStatus, TestType, TestPriority


class SelectionStrategy(Enum):
    """Test selection strategies."""
    ALL = "all"
    CHANGED_FILES = "changed_files"
    FAILED_LAST_RUN = "failed_last_run"
    HIGH_PRIORITY = "high_priority"
    FLAKY_TESTS = "flaky_tests"
    SMART_SELECTION = "smart_selection"
    TIME_BASED = "time_based"
    RISK_BASED = "risk_based"


@dataclass
class TestImpact:
    """Impact analysis for a test case."""
    test_id: str
    impact_score: float
    affected_files: Set[str]
    dependencies: Set[str]
    risk_level: str
    estimated_execution_time: float
    last_failure_date: Optional[datetime] = None
    failure_rate: float = 0.0


@dataclass
class SelectionCriteria:
    """Criteria for test selection."""
    strategy: SelectionStrategy
    max_execution_time: Optional[float] = None
    max_test_count: Optional[int] = None
    include_types: Set[TestType] = None
    exclude_types: Set[TestType] = None
    include_priorities: Set[TestPriority] = None
    exclude_priorities: Set[TestPriority] = None
    include_tags: Set[str] = None
    exclude_tags: Set[str] = None
    changed_files: Set[str] = None
    since_datetime: Optional[datetime] = None

    def __post_init__(self):
        if self.include_types is None:
            self.include_types = set()
        if self.exclude_types is None:
            self.exclude_types = set()
        if self.include_priorities is None:
            self.include_priorities = set()
        if self.exclude_priorities is None:
            self.exclude_priorities = set()
        if self.include_tags is None:
            self.include_tags = set()
        if self.exclude_tags is None:
            self.exclude_tags = set()
        if self.changed_files is None:
            self.changed_files = set()


class CodeChangeAnalyzer:
    """Analyzes code changes to determine test impact."""

    def __init__(self, repo_path: Path):
        self.repo_path = repo_path

    def get_changed_files(self,
                         base_commit: str = "HEAD~1",
                         target_commit: str = "HEAD") -> Set[str]:
        """Get list of changed files between commits."""
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", base_commit, target_commit],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                check=True
            )
            return set(result.stdout.strip().split('\n')) if result.stdout.strip() else set()
        except subprocess.CalledProcessError:
            return set()

    def get_file_dependencies(self, filepath: Path) -> Set[str]:
        """Analyze file dependencies through imports."""
        dependencies = set()

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                tree = ast.parse(f.read())

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        dependencies.add(alias.name)
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        dependencies.add(node.module)

        except (SyntaxError, FileNotFoundError):
            pass

        return dependencies

    def calculate_change_impact(self,
                               changed_files: Set[str],
                               all_files: Set[str]) -> Dict[str, float]:
        """Calculate impact scores for files based on changes."""
        impact_scores = {}

        for file in all_files:
            if file in changed_files:
                impact_scores[file] = 1.0  # Direct change
            else:
                # Calculate indirect impact based on dependencies
                filepath = self.repo_path / file
                if filepath.exists():
                    dependencies = self.get_file_dependencies(filepath)
                    indirect_impact = len(dependencies.intersection(changed_files))
                    impact_scores[file] = min(indirect_impact * 0.3, 0.9)
                else:
                    impact_scores[file] = 0.0

        return impact_scores

    def analyze_diff_complexity(self,
                               base_commit: str = "HEAD~1",
                               target_commit: str = "HEAD") -> Dict[str, Dict[str, int]]:
        """Analyze the complexity of changes in files."""
        try:
            result = subprocess.run(
                ["git", "diff", "--numstat", base_commit, target_commit],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                check=True
            )

            complexity = {}
            for line in result.stdout.strip().split('\n'):
                if line:
                    parts = line.split('\t')
                    if len(parts) >= 3:
                        added, deleted, filename = parts[0], parts[1], parts[2]
                        try:
                            complexity[filename] = {
                                'added_lines': int(added) if added != '-' else 0,
                                'deleted_lines': int(deleted) if deleted != '-' else 0,
                                'total_changes': (int(added) if added != '-' else 0) +
                                               (int(deleted) if deleted != '-' else 0)
                            }
                        except ValueError:
                            complexity[filename] = {'added_lines': 0, 'deleted_lines': 0, 'total_changes': 0}

            return complexity

        except subprocess.CalledProcessError:
            return {}


class TestDependencyMapper:
    """Maps tests to code dependencies."""

    def __init__(self):
        self.test_file_mapping: Dict[str, Set[str]] = {}
        self.code_test_mapping: Dict[str, Set[str]] = {}

    def build_mapping(self, test_cases: List[TestCase], source_files: Set[str]):
        """Build mapping between tests and source files."""
        for test_case in test_cases:
            test_id = test_case.metadata.test_id

            # Extract module name from test ID
            module_parts = test_id.split('.')
            if len(module_parts) > 1:
                test_module = '.'.join(module_parts[:-1])

                # Find corresponding source files
                related_files = self._find_related_files(test_module, source_files)
                self.test_file_mapping[test_id] = related_files

                # Reverse mapping
                for file in related_files:
                    if file not in self.code_test_mapping:
                        self.code_test_mapping[file] = set()
                    self.code_test_mapping[file].add(test_id)

    def _find_related_files(self, test_module: str, source_files: Set[str]) -> Set[str]:
        """Find source files related to a test module."""
        related = set()

        # Direct module mapping (e.g., test_module.py -> module.py)
        if test_module.startswith('test_'):
            source_module = test_module[5:]  # Remove 'test_' prefix
        else:
            source_module = test_module

        for source_file in source_files:
            source_path = Path(source_file)
            if source_path.stem == source_module:
                related.add(source_file)
            elif source_module in source_file:
                related.add(source_file)

        return related

    def get_tests_for_files(self, files: Set[str]) -> Set[str]:
        """Get all tests that might be affected by changes to files."""
        affected_tests = set()

        for file in files:
            if file in self.code_test_mapping:
                affected_tests.update(self.code_test_mapping[file])

        return affected_tests

    def get_files_for_test(self, test_id: str) -> Set[str]:
        """Get all files that a test depends on."""
        return self.test_file_mapping.get(test_id, set())


class IntelligentTestSelector:
    """Intelligent test selection engine."""

    def __init__(self, repo_path: Path = None):
        self.repo_path = repo_path or Path.cwd()
        self.change_analyzer = CodeChangeAnalyzer(self.repo_path)
        self.dependency_mapper = TestDependencyMapper()
        self.execution_history: Dict[str, List[TestResult]] = {}
        self.test_importance_cache: Dict[str, float] = {}

    def load_execution_history(self, results: List[TestResult]):
        """Load historical test execution results."""
        for result in results:
            test_id = result.test_id.split('_')[0]  # Remove execution ID suffix
            if test_id not in self.execution_history:
                self.execution_history[test_id] = []
            self.execution_history[test_id].append(result)

    def calculate_test_importance(self, test_case: TestCase) -> float:
        """Calculate importance score for a test case."""
        test_id = test_case.metadata.test_id

        if test_id in self.test_importance_cache:
            return self.test_importance_cache[test_id]

        importance = 0.0

        # Priority weight (30%)
        priority_weights = {
            TestPriority.CRITICAL: 1.0,
            TestPriority.HIGH: 0.8,
            TestPriority.MEDIUM: 0.5,
            TestPriority.LOW: 0.2
        }
        importance += priority_weights.get(test_case.metadata.priority, 0.5) * 0.3

        # Test type weight (20%)
        type_weights = {
            TestType.UNIT: 0.6,
            TestType.INTEGRATION: 0.8,
            TestType.E2E: 1.0,
            TestType.API: 0.7,
            TestType.PERFORMANCE: 0.9,
            TestType.SECURITY: 1.0
        }
        importance += type_weights.get(test_case.metadata.test_type, 0.5) * 0.2

        # Historical failure rate (25%)
        failure_rate = self._calculate_failure_rate(test_id)
        importance += (1.0 - failure_rate) * 0.25  # Higher importance for stable tests

        # Execution frequency (15%)
        execution_frequency = self._calculate_execution_frequency(test_id)
        importance += min(execution_frequency / 10.0, 1.0) * 0.15

        # Dependencies and impact (10%)
        dependency_count = len(test_case.metadata.dependencies)
        importance += min(dependency_count / 5.0, 1.0) * 0.1

        self.test_importance_cache[test_id] = importance
        return importance

    def _calculate_failure_rate(self, test_id: str) -> float:
        """Calculate historical failure rate for a test."""
        if test_id not in self.execution_history:
            return 0.0

        recent_results = self.execution_history[test_id][-20:]  # Last 20 runs
        if not recent_results:
            return 0.0

        failures = sum(1 for r in recent_results if r.status == TestStatus.FAILED)
        return failures / len(recent_results)

    def _calculate_execution_frequency(self, test_id: str) -> float:
        """Calculate how frequently a test is executed."""
        if test_id not in self.execution_history:
            return 0.0

        # Count executions in the last 30 days
        cutoff_date = datetime.now() - timedelta(days=30)
        recent_executions = [
            r for r in self.execution_history[test_id]
            if r.start_time >= cutoff_date
        ]

        return len(recent_executions)

    def analyze_test_impact(self,
                           test_cases: List[TestCase],
                           changed_files: Set[str] = None) -> List[TestImpact]:
        """Analyze impact of tests based on code changes."""
        if changed_files is None:
            changed_files = self.change_analyzer.get_changed_files()

        # Build dependency mapping
        source_files = {f for f in changed_files if f.endswith('.py')}
        self.dependency_mapper.build_mapping(test_cases, source_files)

        impacts = []
        file_impact_scores = self.change_analyzer.calculate_change_impact(
            changed_files, source_files
        )

        for test_case in test_cases:
            test_id = test_case.metadata.test_id
            related_files = self.dependency_mapper.get_files_for_test(test_id)

            # Calculate impact score
            impact_score = 0.0
            if related_files:
                file_scores = [file_impact_scores.get(f, 0.0) for f in related_files]
                impact_score = max(file_scores) if file_scores else 0.0

            # Determine risk level
            failure_rate = self._calculate_failure_rate(test_id)
            if failure_rate > 0.3:
                risk_level = "HIGH"
            elif failure_rate > 0.1:
                risk_level = "MEDIUM"
            else:
                risk_level = "LOW"

            # Get last failure date
            last_failure = None
            if test_id in self.execution_history:
                failed_runs = [r for r in self.execution_history[test_id]
                              if r.status == TestStatus.FAILED]
                if failed_runs:
                    last_failure = max(r.start_time for r in failed_runs)

            impact = TestImpact(
                test_id=test_id,
                impact_score=impact_score,
                affected_files=related_files,
                dependencies=set(test_case.metadata.dependencies),
                risk_level=risk_level,
                estimated_execution_time=test_case.metadata.estimated_duration,
                last_failure_date=last_failure,
                failure_rate=failure_rate
            )
            impacts.append(impact)

        return impacts

    def select_tests(self,
                    test_cases: List[TestCase],
                    criteria: SelectionCriteria) -> List[TestCase]:
        """Select tests based on criteria."""
        if criteria.strategy == SelectionStrategy.ALL:
            selected = test_cases
        elif criteria.strategy == SelectionStrategy.CHANGED_FILES:
            selected = self._select_by_changed_files(test_cases, criteria)
        elif criteria.strategy == SelectionStrategy.FAILED_LAST_RUN:
            selected = self._select_failed_tests(test_cases)
        elif criteria.strategy == SelectionStrategy.HIGH_PRIORITY:
            selected = self._select_by_priority(test_cases)
        elif criteria.strategy == SelectionStrategy.FLAKY_TESTS:
            selected = self._select_flaky_tests(test_cases)
        elif criteria.strategy == SelectionStrategy.SMART_SELECTION:
            selected = self._smart_select(test_cases, criteria)
        elif criteria.strategy == SelectionStrategy.TIME_BASED:
            selected = self._select_by_time(test_cases, criteria)
        elif criteria.strategy == SelectionStrategy.RISK_BASED:
            selected = self._select_by_risk(test_cases, criteria)
        else:
            selected = test_cases

        # Apply additional filters
        selected = self._apply_filters(selected, criteria)

        # Apply limits
        selected = self._apply_limits(selected, criteria)

        return selected

    def _select_by_changed_files(self,
                                test_cases: List[TestCase],
                                criteria: SelectionCriteria) -> List[TestCase]:
        """Select tests affected by changed files."""
        changed_files = criteria.changed_files or self.change_analyzer.get_changed_files()

        if not changed_files:
            return []

        source_files = {f for f in changed_files if f.endswith('.py')}
        self.dependency_mapper.build_mapping(test_cases, source_files)

        affected_test_ids = self.dependency_mapper.get_tests_for_files(source_files)
        return [tc for tc in test_cases if tc.metadata.test_id in affected_test_ids]

    def _select_failed_tests(self, test_cases: List[TestCase]) -> List[TestCase]:
        """Select tests that failed in the last run."""
        failed_test_ids = set()

        for test_id, results in self.execution_history.items():
            if results and results[-1].status == TestStatus.FAILED:
                failed_test_ids.add(test_id)

        return [tc for tc in test_cases if tc.metadata.test_id in failed_test_ids]

    def _select_by_priority(self, test_cases: List[TestCase]) -> List[TestCase]:
        """Select high and critical priority tests."""
        return [tc for tc in test_cases
                if tc.metadata.priority in [TestPriority.CRITICAL, TestPriority.HIGH]]

    def _select_flaky_tests(self, test_cases: List[TestCase]) -> List[TestCase]:
        """Select tests with high flakiness scores."""
        flaky_tests = []
        for test_case in test_cases:
            failure_rate = self._calculate_failure_rate(test_case.metadata.test_id)
            if failure_rate > 0.1:  # More than 10% failure rate
                flaky_tests.append(test_case)

        return flaky_tests

    def _smart_select(self,
                     test_cases: List[TestCase],
                     criteria: SelectionCriteria) -> List[TestCase]:
        """Intelligent test selection using multiple factors."""
        # Calculate importance scores
        test_scores = []
        for test_case in test_cases:
            importance = self.calculate_test_importance(test_case)
            test_scores.append((test_case, importance))

        # Sort by importance
        test_scores.sort(key=lambda x: x[1], reverse=True)

        # Select based on importance and time constraints
        selected = []
        total_time = 0.0
        max_time = criteria.max_execution_time or float('inf')

        for test_case, importance in test_scores:
            estimated_time = test_case.metadata.estimated_duration
            if total_time + estimated_time <= max_time:
                selected.append(test_case)
                total_time += estimated_time
            elif importance > 0.8:  # Always include very important tests
                selected.append(test_case)

        return selected

    def _select_by_time(self,
                       test_cases: List[TestCase],
                       criteria: SelectionCriteria) -> List[TestCase]:
        """Select tests based on execution time constraints."""
        if not criteria.max_execution_time:
            return test_cases

        # Sort by execution time (fastest first)
        sorted_tests = sorted(test_cases,
                            key=lambda tc: tc.metadata.estimated_duration)

        selected = []
        total_time = 0.0

        for test_case in sorted_tests:
            if total_time + test_case.metadata.estimated_duration <= criteria.max_execution_time:
                selected.append(test_case)
                total_time += test_case.metadata.estimated_duration

        return selected

    def _select_by_risk(self,
                       test_cases: List[TestCase],
                       criteria: SelectionCriteria) -> List[TestCase]:
        """Select tests based on risk analysis."""
        impacts = self.analyze_test_impact(test_cases, criteria.changed_files)
        high_risk_tests = [impact.test_id for impact in impacts
                          if impact.risk_level == "HIGH" or impact.impact_score > 0.7]

        return [tc for tc in test_cases if tc.metadata.test_id in high_risk_tests]

    def _apply_filters(self,
                      test_cases: List[TestCase],
                      criteria: SelectionCriteria) -> List[TestCase]:
        """Apply type, priority, and tag filters."""
        filtered = test_cases

        # Type filters
        if criteria.include_types:
            filtered = [tc for tc in filtered if tc.metadata.test_type in criteria.include_types]
        if criteria.exclude_types:
            filtered = [tc for tc in filtered if tc.metadata.test_type not in criteria.exclude_types]

        # Priority filters
        if criteria.include_priorities:
            filtered = [tc for tc in filtered if tc.metadata.priority in criteria.include_priorities]
        if criteria.exclude_priorities:
            filtered = [tc for tc in filtered if tc.metadata.priority not in criteria.exclude_priorities]

        # Tag filters
        if criteria.include_tags:
            filtered = [tc for tc in filtered
                       if criteria.include_tags.intersection(tc.metadata.tags)]
        if criteria.exclude_tags:
            filtered = [tc for tc in filtered
                       if not criteria.exclude_tags.intersection(tc.metadata.tags)]

        return filtered

    def _apply_limits(self,
                     test_cases: List[TestCase],
                     criteria: SelectionCriteria) -> List[TestCase]:
        """Apply count and time limits."""
        limited = test_cases

        # Count limit
        if criteria.max_test_count and len(limited) > criteria.max_test_count:
            # Select highest priority tests
            limited = sorted(limited,
                           key=lambda tc: (tc.metadata.priority.value, tc.metadata.test_id))
            limited = limited[:criteria.max_test_count]

        return limited

    def optimize_execution_order(self, test_cases: List[TestCase]) -> List[TestCase]:
        """Optimize test execution order for efficiency."""
        # Group by type and dependencies
        groups = {
            'unit': [],
            'integration': [],
            'e2e': [],
            'performance': []
        }

        for test_case in test_cases:
            test_type = test_case.metadata.test_type.value
            if test_type in groups:
                groups[test_type].append(test_case)
            else:
                groups['integration'].append(test_case)

        # Order: fastest first, then by dependencies
        optimized = []

        # Unit tests first (usually fastest)
        optimized.extend(sorted(groups['unit'],
                              key=lambda tc: tc.metadata.estimated_duration))

        # Integration tests
        optimized.extend(sorted(groups['integration'],
                              key=lambda tc: tc.metadata.estimated_duration))

        # E2E tests
        optimized.extend(sorted(groups['e2e'],
                              key=lambda tc: tc.metadata.estimated_duration))

        # Performance tests last (usually slowest)
        optimized.extend(sorted(groups['performance'],
                              key=lambda tc: tc.metadata.estimated_duration))

        return optimized