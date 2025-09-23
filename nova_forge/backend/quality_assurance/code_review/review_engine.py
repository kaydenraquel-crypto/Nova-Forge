"""
Core Code Review Engine for Nova Forge Quality Assurance System.

This module provides the main engine for automated code reviews, integrating
with rule engines, quality gates, and metrics collection to provide comprehensive
code quality analysis.
"""

from __future__ import annotations

import ast
import logging
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

import esprima  # For JavaScript/TypeScript parsing
from pydantic import BaseModel, Field


class CodeLanguage(str, Enum):
    """Supported programming languages for code review."""
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JSON = "json"
    YAML = "yaml"
    MARKDOWN = "markdown"


class IssueSeverity(str, Enum):
    """Severity levels for code review issues."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class IssueCategory(str, Enum):
    """Categories for code review issues."""
    CODE_QUALITY = "code_quality"
    SECURITY = "security"
    PERFORMANCE = "performance"
    MAINTAINABILITY = "maintainability"
    BEST_PRACTICES = "best_practices"
    DOCUMENTATION = "documentation"
    TESTING = "testing"
    ACCESSIBILITY = "accessibility"


@dataclass
class CodeFile:
    """Represents a code file for review."""
    file_path: str
    content: str
    language: CodeLanguage
    size_bytes: int
    line_count: int
    modified_at: Optional[datetime] = None
    encoding: str = "utf-8"

    @classmethod
    def from_path(cls, file_path: Union[str, Path]) -> CodeFile:
        """Create CodeFile from file path."""
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Determine language
        language = cls._detect_language(path)

        # Read file content
        try:
            content = path.read_text(encoding='utf-8')
            encoding = 'utf-8'
        except UnicodeDecodeError:
            content = path.read_text(encoding='latin-1')
            encoding = 'latin-1'

        return cls(
            file_path=str(path),
            content=content,
            language=language,
            size_bytes=path.stat().st_size,
            line_count=len(content.splitlines()),
            modified_at=datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc),
            encoding=encoding
        )

    @staticmethod
    def _detect_language(path: Path) -> CodeLanguage:
        """Detect programming language from file extension."""
        suffix = path.suffix.lower()

        language_map = {
            '.py': CodeLanguage.PYTHON,
            '.js': CodeLanguage.JAVASCRIPT,
            '.jsx': CodeLanguage.JAVASCRIPT,
            '.ts': CodeLanguage.TYPESCRIPT,
            '.tsx': CodeLanguage.TYPESCRIPT,
            '.json': CodeLanguage.JSON,
            '.yaml': CodeLanguage.YAML,
            '.yml': CodeLanguage.YAML,
            '.md': CodeLanguage.MARKDOWN,
        }

        return language_map.get(suffix, CodeLanguage.PYTHON)


class ReviewIssue(BaseModel):
    """Represents a code review issue."""
    id: str = Field(..., description="Unique identifier for the issue")
    file_path: str = Field(..., description="Path to the file containing the issue")
    line: int = Field(..., description="Line number where issue occurs")
    column: Optional[int] = Field(None, description="Column number where issue occurs")
    severity: IssueSeverity = Field(..., description="Issue severity level")
    category: IssueCategory = Field(..., description="Issue category")
    rule_id: str = Field(..., description="ID of the rule that triggered this issue")
    message: str = Field(..., description="Human-readable issue description")
    description: str = Field(..., description="Detailed issue explanation")
    suggestion: Optional[str] = Field(None, description="Suggested fix for the issue")
    code_snippet: Optional[str] = Field(None, description="Code snippet showing the issue")
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")

    # Metadata
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    confidence: float = Field(1.0, description="Confidence score (0.0 to 1.0)")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ReviewResult(BaseModel):
    """Results of a code review."""
    review_id: str = Field(..., description="Unique identifier for this review")
    files_reviewed: List[str] = Field(..., description="List of reviewed file paths")
    issues: List[ReviewIssue] = Field(..., description="List of identified issues")

    # Summary statistics
    total_files: int = Field(..., description="Total number of files reviewed")
    total_lines: int = Field(..., description="Total lines of code reviewed")
    total_issues: int = Field(..., description="Total number of issues found")

    # Issue breakdown by severity
    critical_issues: int = Field(0, description="Number of critical issues")
    error_issues: int = Field(0, description="Number of error issues")
    warning_issues: int = Field(0, description="Number of warning issues")
    info_issues: int = Field(0, description="Number of info issues")

    # Quality metrics
    quality_score: float = Field(0.0, description="Overall quality score (0.0 to 100.0)")
    maintainability_index: float = Field(0.0, description="Maintainability index")
    complexity_score: float = Field(0.0, description="Complexity score")

    # Review metadata
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None

    # Configuration used
    rules_applied: List[str] = Field(default_factory=list)
    language_support: List[str] = Field(default_factory=list)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

    def calculate_summary(self):
        """Calculate summary statistics from issues."""
        self.total_issues = len(self.issues)

        severity_counts = {
            IssueSeverity.CRITICAL: 0,
            IssueSeverity.ERROR: 0,
            IssueSeverity.WARNING: 0,
            IssueSeverity.INFO: 0
        }

        for issue in self.issues:
            severity_counts[issue.severity] += 1

        self.critical_issues = severity_counts[IssueSeverity.CRITICAL]
        self.error_issues = severity_counts[IssueSeverity.ERROR]
        self.warning_issues = severity_counts[IssueSeverity.WARNING]
        self.info_issues = severity_counts[IssueSeverity.INFO]

        # Calculate quality score (simplified algorithm)
        if self.total_lines > 0:
            issue_density = self.total_issues / self.total_lines * 1000  # Issues per 1000 lines

            # Weighted penalty based on severity
            weighted_issues = (
                self.critical_issues * 10 +
                self.error_issues * 5 +
                self.warning_issues * 2 +
                self.info_issues * 1
            )

            # Quality score decreases with issue density
            penalty = min(100, weighted_issues / self.total_lines * 1000 * 5)
            self.quality_score = max(0, 100 - penalty)
        else:
            self.quality_score = 100.0


class ReviewEngine:
    """Main code review engine that orchestrates the review process."""

    def __init__(
        self,
        rule_engine=None,
        quality_gates=None,
        metrics_collector=None,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize the review engine with its components."""
        self._logger = logger or logging.getLogger("nova_forge.qa.review_engine")

        # Import components (circular import prevention)
        from .rule_engine import RuleEngine
        from .quality_gates import QualityGates
        from .metrics_collector import MetricsCollector

        self._rule_engine = rule_engine or RuleEngine()
        self._quality_gates = quality_gates or QualityGates()
        self._metrics_collector = metrics_collector or MetricsCollector()

        # Configuration
        self._max_file_size = 10 * 1024 * 1024  # 10MB
        self._excluded_patterns = [
            r'\.git/',
            r'node_modules/',
            r'__pycache__/',
            r'\.pyc$',
            r'\.venv/',
            r'venv/',
            r'\.env',
            r'build/',
            r'dist/',
            r'coverage/',
            r'\.pytest_cache/'
        ]

        # Supported file extensions
        self._supported_extensions = {
            '.py', '.js', '.jsx', '.ts', '.tsx', '.json', '.yaml', '.yml'
        }

    def review_files(
        self,
        file_paths: List[Union[str, Path]],
        rules: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None
    ) -> ReviewResult:
        """Review a list of files."""
        self._logger.info(f"Starting review of {len(file_paths)} files")

        review_id = self._generate_review_id()
        result = ReviewResult(
            review_id=review_id,
            files_reviewed=[],
            issues=[],
            total_files=0,
            total_lines=0
        )

        try:
            # Filter and validate files
            valid_files = self._filter_files(file_paths, exclude_patterns)
            result.total_files = len(valid_files)

            if not valid_files:
                self._logger.warning("No valid files found for review")
                result.completed_at = datetime.now(timezone.utc)
                return result

            # Load files
            code_files = []
            for file_path in valid_files:
                try:
                    code_file = CodeFile.from_path(file_path)
                    code_files.append(code_file)
                    result.files_reviewed.append(str(file_path))
                    result.total_lines += code_file.line_count
                except Exception as e:
                    self._logger.error(f"Error loading file {file_path}: {e}")
                    # Create an issue for the file load error
                    issue = ReviewIssue(
                        id=f"file_error_{len(result.issues)}",
                        file_path=str(file_path),
                        line=1,
                        severity=IssueSeverity.ERROR,
                        category=IssueCategory.CODE_QUALITY,
                        rule_id="file_loading",
                        message=f"Failed to load file: {e}",
                        description=f"The file could not be loaded for review: {e}"
                    )
                    result.issues.append(issue)

            # Run rules on each file
            for code_file in code_files:
                try:
                    file_issues = self._review_file(code_file, rules)
                    result.issues.extend(file_issues)

                    # Collect metrics
                    self._metrics_collector.collect_file_metrics(code_file, file_issues)

                except Exception as e:
                    self._logger.error(f"Error reviewing file {code_file.file_path}: {e}")
                    # Add error as an issue
                    issue = ReviewIssue(
                        id=f"review_error_{len(result.issues)}",
                        file_path=code_file.file_path,
                        line=1,
                        severity=IssueSeverity.ERROR,
                        category=IssueCategory.CODE_QUALITY,
                        rule_id="review_error",
                        message=f"Review error: {e}",
                        description=f"An error occurred while reviewing this file: {e}"
                    )
                    result.issues.append(issue)

            # Calculate summary statistics
            result.calculate_summary()

            # Apply quality gates
            gate_results = self._quality_gates.evaluate(result)
            if not gate_results.passed:
                self._logger.warning(f"Quality gates failed: {gate_results.failed_gates}")

            # Collect overall metrics
            result.complexity_score = self._metrics_collector.calculate_complexity_score(code_files)
            result.maintainability_index = self._metrics_collector.calculate_maintainability_index(code_files)

            # Set completion time
            result.completed_at = datetime.now(timezone.utc)
            if result.completed_at and result.started_at:
                result.duration_seconds = (result.completed_at - result.started_at).total_seconds()

            self._logger.info(
                f"Review completed. Found {result.total_issues} issues "
                f"in {result.total_files} files ({result.total_lines} lines)"
            )

            return result

        except Exception as e:
            self._logger.error(f"Critical error during review: {e}")
            result.completed_at = datetime.now(timezone.utc)

            # Add critical error as an issue
            issue = ReviewIssue(
                id=f"critical_error_{len(result.issues)}",
                file_path="<unknown>",
                line=1,
                severity=IssueSeverity.CRITICAL,
                category=IssueCategory.CODE_QUALITY,
                rule_id="critical_error",
                message=f"Critical review error: {e}",
                description=f"A critical error occurred during the review process: {e}"
            )
            result.issues.append(issue)
            result.calculate_summary()

            return result

    def review_directory(
        self,
        directory_path: Union[str, Path],
        recursive: bool = True,
        rules: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None
    ) -> ReviewResult:
        """Review all supported files in a directory."""
        directory_path = Path(directory_path)

        if not directory_path.exists():
            raise FileNotFoundError(f"Directory not found: {directory_path}")

        if not directory_path.is_dir():
            raise ValueError(f"Path is not a directory: {directory_path}")

        # Find all supported files
        files = []
        if recursive:
            for ext in self._supported_extensions:
                files.extend(directory_path.rglob(f"*{ext}"))
        else:
            for ext in self._supported_extensions:
                files.extend(directory_path.glob(f"*{ext}"))

        self._logger.info(f"Found {len(files)} files in directory {directory_path}")

        return self.review_files(files, rules, exclude_patterns)

    def review_git_changes(
        self,
        repository_path: Union[str, Path],
        base_branch: str = "main",
        target_branch: str = "HEAD",
        rules: Optional[List[str]] = None
    ) -> ReviewResult:
        """Review only files that have changed in git."""
        repository_path = Path(repository_path)

        try:
            # Get list of changed files
            result = subprocess.run(
                ["git", "diff", "--name-only", f"{base_branch}...{target_branch}"],
                cwd=repository_path,
                capture_output=True,
                text=True,
                check=True
            )

            changed_files = [
                repository_path / line.strip()
                for line in result.stdout.splitlines()
                if line.strip()
            ]

            # Filter for supported file types
            supported_files = [
                f for f in changed_files
                if f.suffix.lower() in self._supported_extensions and f.exists()
            ]

            self._logger.info(
                f"Found {len(supported_files)} changed files "
                f"(out of {len(changed_files)} total changes)"
            )

            return self.review_files(supported_files, rules)

        except subprocess.CalledProcessError as e:
            self._logger.error(f"Git command failed: {e}")
            raise RuntimeError(f"Failed to get git changes: {e}")
        except FileNotFoundError:
            raise RuntimeError("Git command not found. Please install git.")

    def _filter_files(
        self,
        file_paths: List[Union[str, Path]],
        additional_excludes: Optional[List[str]] = None
    ) -> List[Path]:
        """Filter files based on size, extension, and exclude patterns."""
        valid_files = []
        exclude_patterns = self._excluded_patterns.copy()

        if additional_excludes:
            exclude_patterns.extend(additional_excludes)

        compiled_patterns = [re.compile(pattern) for pattern in exclude_patterns]

        for file_path in file_paths:
            path = Path(file_path)

            # Check if file exists
            if not path.exists():
                self._logger.warning(f"File not found: {path}")
                continue

            # Check if it's a file (not directory)
            if not path.is_file():
                continue

            # Check file extension
            if path.suffix.lower() not in self._supported_extensions:
                continue

            # Check exclude patterns
            path_str = str(path)
            if any(pattern.search(path_str) for pattern in compiled_patterns):
                self._logger.debug(f"Excluding file due to pattern: {path}")
                continue

            # Check file size
            try:
                if path.stat().st_size > self._max_file_size:
                    self._logger.warning(f"File too large, skipping: {path}")
                    continue
            except OSError:
                self._logger.warning(f"Cannot access file: {path}")
                continue

            valid_files.append(path)

        return valid_files

    def _review_file(self, code_file: CodeFile, rules: Optional[List[str]] = None) -> List[ReviewIssue]:
        """Review a single file using the rule engine."""
        self._logger.debug(f"Reviewing file: {code_file.file_path}")

        try:
            issues = self._rule_engine.apply_rules(code_file, rules)

            # Add syntax validation for supported languages
            syntax_issues = self._validate_syntax(code_file)
            issues.extend(syntax_issues)

            return issues

        except Exception as e:
            self._logger.error(f"Error applying rules to {code_file.file_path}: {e}")
            return [
                ReviewIssue(
                    id=f"rule_error_{code_file.file_path}",
                    file_path=code_file.file_path,
                    line=1,
                    severity=IssueSeverity.ERROR,
                    category=IssueCategory.CODE_QUALITY,
                    rule_id="rule_application_error",
                    message=f"Rule application error: {e}",
                    description=f"An error occurred while applying rules: {e}"
                )
            ]

    def _validate_syntax(self, code_file: CodeFile) -> List[ReviewIssue]:
        """Validate syntax for supported languages."""
        issues = []

        try:
            if code_file.language == CodeLanguage.PYTHON:
                issues.extend(self._validate_python_syntax(code_file))
            elif code_file.language in [CodeLanguage.JAVASCRIPT, CodeLanguage.TYPESCRIPT]:
                issues.extend(self._validate_javascript_syntax(code_file))

        except Exception as e:
            self._logger.error(f"Syntax validation error for {code_file.file_path}: {e}")
            issues.append(
                ReviewIssue(
                    id=f"syntax_error_{code_file.file_path}",
                    file_path=code_file.file_path,
                    line=1,
                    severity=IssueSeverity.ERROR,
                    category=IssueCategory.CODE_QUALITY,
                    rule_id="syntax_validation_error",
                    message=f"Syntax validation error: {e}",
                    description=f"An error occurred during syntax validation: {e}"
                )
            )

        return issues

    def _validate_python_syntax(self, code_file: CodeFile) -> List[ReviewIssue]:
        """Validate Python syntax using AST."""
        issues = []

        try:
            ast.parse(code_file.content)
        except SyntaxError as e:
            issues.append(
                ReviewIssue(
                    id=f"python_syntax_{code_file.file_path}_{e.lineno}",
                    file_path=code_file.file_path,
                    line=e.lineno or 1,
                    column=e.offset,
                    severity=IssueSeverity.ERROR,
                    category=IssueCategory.CODE_QUALITY,
                    rule_id="python_syntax_error",
                    message=f"Python syntax error: {e.msg}",
                    description=f"Invalid Python syntax detected: {e.msg}",
                    code_snippet=self._extract_code_snippet(code_file.content, e.lineno or 1)
                )
            )

        return issues

    def _validate_javascript_syntax(self, code_file: CodeFile) -> List[ReviewIssue]:
        """Validate JavaScript/TypeScript syntax using esprima."""
        issues = []

        try:
            # Use esprima for JavaScript syntax validation
            esprima.parseScript(code_file.content, tolerant=True)
        except Exception as e:
            # Extract line number if available
            line_number = 1
            if hasattr(e, 'lineNumber'):
                line_number = e.lineNumber

            issues.append(
                ReviewIssue(
                    id=f"js_syntax_{code_file.file_path}_{line_number}",
                    file_path=code_file.file_path,
                    line=line_number,
                    severity=IssueSeverity.ERROR,
                    category=IssueCategory.CODE_QUALITY,
                    rule_id="javascript_syntax_error",
                    message=f"JavaScript syntax error: {str(e)}",
                    description=f"Invalid JavaScript syntax detected: {str(e)}",
                    code_snippet=self._extract_code_snippet(code_file.content, line_number)
                )
            )

        return issues

    def _extract_code_snippet(self, content: str, line_number: int, context_lines: int = 2) -> str:
        """Extract a code snippet around the specified line."""
        lines = content.splitlines()

        start = max(0, line_number - context_lines - 1)
        end = min(len(lines), line_number + context_lines)

        snippet_lines = []
        for i in range(start, end):
            marker = ">>> " if i == line_number - 1 else "    "
            snippet_lines.append(f"{marker}{i + 1:4d}: {lines[i]}")

        return "\n".join(snippet_lines)

    def _generate_review_id(self) -> str:
        """Generate a unique review ID."""
        from uuid import uuid4
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid4())[:8]
        return f"review_{timestamp}_{unique_id}"


__all__ = [
    "ReviewEngine",
    "CodeFile",
    "ReviewIssue",
    "ReviewResult",
    "CodeLanguage",
    "IssueSeverity",
    "IssueCategory"
]