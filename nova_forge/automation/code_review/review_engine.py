"""
Automated Code Review Engine for Nova Forge

This module provides the core engine for automated code review, integrating
multiple analysis tools and quality checks to provide comprehensive feedback
on code changes.
"""

import asyncio
import logging
import subprocess
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum

import yaml


class ReviewSeverity(Enum):
    """Severity levels for review findings."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ReviewCategory(Enum):
    """Categories of review findings."""
    SECURITY = "security"
    PERFORMANCE = "performance"
    MAINTAINABILITY = "maintainability"
    RELIABILITY = "reliability"
    STYLE = "style"
    DOCUMENTATION = "documentation"
    TESTING = "testing"
    ARCHITECTURE = "architecture"


@dataclass
class ReviewFinding:
    """Represents a single finding from code review."""
    id: str
    file_path: str
    line_number: int
    column: Optional[int]
    severity: ReviewSeverity
    category: ReviewCategory
    rule_id: str
    message: str
    description: str
    suggestion: Optional[str] = None
    confidence: float = 1.0
    tool: str = "review_engine"
    timestamp: str = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow().isoformat()


@dataclass
class ReviewReport:
    """Complete review report for a code change."""
    id: str
    commit_hash: Optional[str]
    branch: Optional[str]
    author: Optional[str]
    timestamp: str
    files_analyzed: List[str]
    findings: List[ReviewFinding]
    metrics: Dict[str, Any]
    quality_score: float
    passed_gates: List[str]
    failed_gates: List[str]

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow().isoformat()


class ReviewEngine:
    """
    Core automated code review engine.

    Orchestrates multiple code analysis tools and applies quality gates
    to provide comprehensive code review feedback.
    """

    def __init__(self, config_path: Optional[str] = None):
        """Initialize the review engine with configuration."""
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        self.analyzers = {}
        self._initialize_analyzers()

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load review engine configuration."""
        default_config = {
            "enabled_analyzers": [
                "bandit",    # Security analysis
                "flake8",    # Style and quality
                "mypy",      # Type checking
                "pylint",    # Code quality
                "safety",    # Dependency security
            ],
            "file_patterns": {
                "python": ["*.py"],
                "javascript": ["*.js", "*.jsx", "*.ts", "*.tsx"],
                "yaml": ["*.yml", "*.yaml"],
                "json": ["*.json"],
            },
            "quality_gates": {
                "max_critical_findings": 0,
                "max_high_findings": 5,
                "min_quality_score": 0.8,
                "required_test_coverage": 0.8,
            },
            "output_formats": ["json", "markdown", "html"],
            "ignore_patterns": [
                "*/migrations/*",
                "*/venv/*",
                "*/.venv/*",
                "*/node_modules/*",
                "*/__pycache__/*",
                "*.pyc",
            ]
        }

        if config_path and os.path.exists(config_path):
            with open(config_path, 'r') as f:
                user_config = yaml.safe_load(f)
                default_config.update(user_config)

        return default_config

    def _initialize_analyzers(self):
        """Initialize available code analyzers."""
        from .quality_analyzer import QualityAnalyzer
        from .pattern_detector import PatternDetector

        self.analyzers = {
            "quality": QualityAnalyzer(self.config),
            "patterns": PatternDetector(self.config),
        }

    async def review_changes(
        self,
        target_path: str,
        commit_hash: Optional[str] = None,
        changed_files: Optional[List[str]] = None
    ) -> ReviewReport:
        """
        Perform comprehensive code review on changes.

        Args:
            target_path: Path to the code repository or directory
            commit_hash: Optional commit hash for git-based analysis
            changed_files: Optional list of specific files to analyze

        Returns:
            ReviewReport: Complete review report with findings and metrics
        """
        review_id = f"review_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        self.logger.info(f"Starting code review {review_id} for {target_path}")

        try:
            # Determine files to analyze
            if changed_files:
                files_to_analyze = [
                    os.path.join(target_path, f) for f in changed_files
                    if os.path.exists(os.path.join(target_path, f))
                ]
            else:
                files_to_analyze = self._discover_files(target_path)

            # Filter out ignored files
            files_to_analyze = self._filter_files(files_to_analyze)

            self.logger.info(f"Analyzing {len(files_to_analyze)} files")

            # Run analysis
            all_findings = []
            metrics = {}

            for analyzer_name, analyzer in self.analyzers.items():
                self.logger.info(f"Running {analyzer_name} analyzer")
                findings, analyzer_metrics = await analyzer.analyze(
                    files_to_analyze, target_path
                )
                all_findings.extend(findings)
                metrics[analyzer_name] = analyzer_metrics

            # Calculate overall metrics
            overall_metrics = self._calculate_metrics(all_findings, files_to_analyze)
            metrics.update(overall_metrics)

            # Apply quality gates
            quality_score = self._calculate_quality_score(all_findings, metrics)
            passed_gates, failed_gates = self._apply_quality_gates(
                all_findings, metrics, quality_score
            )

            # Get git information if available
            git_info = self._get_git_info(target_path, commit_hash)

            # Create report
            report = ReviewReport(
                id=review_id,
                commit_hash=git_info.get("commit_hash"),
                branch=git_info.get("branch"),
                author=git_info.get("author"),
                timestamp=datetime.utcnow().isoformat(),
                files_analyzed=files_to_analyze,
                findings=all_findings,
                metrics=metrics,
                quality_score=quality_score,
                passed_gates=passed_gates,
                failed_gates=failed_gates
            )

            self.logger.info(
                f"Review {review_id} completed: {len(all_findings)} findings, "
                f"quality score: {quality_score:.2f}"
            )

            return report

        except Exception as e:
            self.logger.error(f"Error during code review: {e}")
            raise

    def _discover_files(self, target_path: str) -> List[str]:
        """Discover all relevant files for analysis."""
        files = []
        target_path = Path(target_path)

        for pattern_type, patterns in self.config["file_patterns"].items():
            for pattern in patterns:
                files.extend(target_path.rglob(pattern))

        return [str(f) for f in files if f.is_file()]

    def _filter_files(self, files: List[str]) -> List[str]:
        """Filter out ignored files based on patterns."""
        ignore_patterns = self.config.get("ignore_patterns", [])
        filtered_files = []

        for file_path in files:
            should_ignore = False
            for pattern in ignore_patterns:
                if self._matches_pattern(file_path, pattern):
                    should_ignore = True
                    break

            if not should_ignore:
                filtered_files.append(file_path)

        return filtered_files

    def _matches_pattern(self, file_path: str, pattern: str) -> bool:
        """Check if file path matches ignore pattern."""
        import fnmatch
        # Normalize paths for comparison
        file_path = file_path.replace(os.sep, '/')
        pattern = pattern.replace(os.sep, '/')
        return fnmatch.fnmatch(file_path, pattern)

    def _calculate_metrics(
        self, findings: List[ReviewFinding], files: List[str]
    ) -> Dict[str, Any]:
        """Calculate overall code quality metrics."""
        if not findings:
            return {
                "total_findings": 0,
                "findings_by_severity": {},
                "findings_by_category": {},
                "files_with_issues": 0,
                "clean_files": len(files)
            }

        # Count findings by severity
        severity_counts = {}
        for severity in ReviewSeverity:
            severity_counts[severity.value] = sum(
                1 for f in findings if f.severity == severity
            )

        # Count findings by category
        category_counts = {}
        for category in ReviewCategory:
            category_counts[category.value] = sum(
                1 for f in findings if f.category == category
            )

        # Count files with issues
        files_with_issues = len(set(f.file_path for f in findings))

        return {
            "total_findings": len(findings),
            "findings_by_severity": severity_counts,
            "findings_by_category": category_counts,
            "files_with_issues": files_with_issues,
            "clean_files": len(files) - files_with_issues,
            "average_findings_per_file": len(findings) / len(files) if files else 0
        }

    def _calculate_quality_score(
        self, findings: List[ReviewFinding], metrics: Dict[str, Any]
    ) -> float:
        """Calculate overall quality score (0-1)."""
        if not findings:
            return 1.0

        # Weight findings by severity
        severity_weights = {
            ReviewSeverity.CRITICAL: 1.0,
            ReviewSeverity.HIGH: 0.8,
            ReviewSeverity.MEDIUM: 0.5,
            ReviewSeverity.LOW: 0.3,
            ReviewSeverity.INFO: 0.1
        }

        total_weight = sum(
            severity_weights.get(finding.severity, 0.5) for finding in findings
        )

        # Calculate base score (more findings = lower score)
        max_acceptable_weight = 10.0  # Threshold for perfect score
        base_score = max(0.0, 1.0 - (total_weight / max_acceptable_weight))

        # Apply additional penalties for critical issues
        critical_findings = sum(
            1 for f in findings if f.severity == ReviewSeverity.CRITICAL
        )
        if critical_findings > 0:
            base_score *= 0.5  # Significant penalty for critical issues

        return round(base_score, 3)

    def _apply_quality_gates(
        self,
        findings: List[ReviewFinding],
        metrics: Dict[str, Any],
        quality_score: float
    ) -> Tuple[List[str], List[str]]:
        """Apply quality gates and return passed/failed gate names."""
        gates = self.config.get("quality_gates", {})
        passed_gates = []
        failed_gates = []

        # Critical findings gate
        critical_count = metrics["findings_by_severity"].get("critical", 0)
        max_critical = gates.get("max_critical_findings", 0)
        gate_name = f"max_critical_findings_<={max_critical}"
        if critical_count <= max_critical:
            passed_gates.append(gate_name)
        else:
            failed_gates.append(gate_name)

        # High findings gate
        high_count = metrics["findings_by_severity"].get("high", 0)
        max_high = gates.get("max_high_findings", 5)
        gate_name = f"max_high_findings_<={max_high}"
        if high_count <= max_high:
            passed_gates.append(gate_name)
        else:
            failed_gates.append(gate_name)

        # Quality score gate
        min_quality = gates.get("min_quality_score", 0.8)
        gate_name = f"min_quality_score_>={min_quality}"
        if quality_score >= min_quality:
            passed_gates.append(gate_name)
        else:
            failed_gates.append(gate_name)

        return passed_gates, failed_gates

    def _get_git_info(self, target_path: str, commit_hash: Optional[str]) -> Dict[str, str]:
        """Extract git repository information."""
        git_info = {}

        try:
            # Change to target directory
            original_cwd = os.getcwd()
            os.chdir(target_path)

            # Get current commit hash
            if not commit_hash:
                result = subprocess.run(
                    ["git", "rev-parse", "HEAD"],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    git_info["commit_hash"] = result.stdout.strip()
            else:
                git_info["commit_hash"] = commit_hash

            # Get current branch
            result = subprocess.run(
                ["git", "branch", "--show-current"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                git_info["branch"] = result.stdout.strip()

            # Get author of current commit
            if git_info.get("commit_hash"):
                result = subprocess.run(
                    ["git", "show", "-s", "--format=%an <%ae>", git_info["commit_hash"]],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    git_info["author"] = result.stdout.strip()

        except Exception as e:
            self.logger.debug(f"Could not extract git info: {e}")

        finally:
            os.chdir(original_cwd)

        return git_info

    def export_report(
        self,
        report: ReviewReport,
        output_path: str,
        format: str = "json"
    ) -> None:
        """Export review report to file."""
        from .review_reporter import ReviewReporter

        reporter = ReviewReporter(self.config)
        reporter.export_report(report, output_path, format)

    async def review_git_diff(
        self,
        repo_path: str,
        base_ref: str = "HEAD~1",
        target_ref: str = "HEAD"
    ) -> ReviewReport:
        """Review changes in a git diff."""
        self.logger.info(f"Reviewing git diff {base_ref}..{target_ref}")

        try:
            # Get changed files
            original_cwd = os.getcwd()
            os.chdir(repo_path)

            result = subprocess.run(
                ["git", "diff", "--name-only", f"{base_ref}..{target_ref}"],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                raise RuntimeError(f"Git diff failed: {result.stderr}")

            changed_files = result.stdout.strip().split('\n') if result.stdout.strip() else []

            # Get target commit hash
            result = subprocess.run(
                ["git", "rev-parse", target_ref],
                capture_output=True,
                text=True,
                timeout=10
            )

            commit_hash = result.stdout.strip() if result.returncode == 0 else None

            os.chdir(original_cwd)

            # Review the changed files
            return await self.review_changes(
                repo_path,
                commit_hash=commit_hash,
                changed_files=changed_files
            )

        except Exception as e:
            self.logger.error(f"Error reviewing git diff: {e}")
            raise
        finally:
            os.chdir(original_cwd)


# Example usage and CLI interface
if __name__ == "__main__":
    import argparse
    import sys

    async def main():
        parser = argparse.ArgumentParser(description="Nova Forge Code Review Engine")
        parser.add_argument("target", help="Target directory or repository path")
        parser.add_argument("--config", help="Configuration file path")
        parser.add_argument("--output", help="Output file path")
        parser.add_argument("--format", choices=["json", "markdown", "html"],
                          default="json", help="Output format")
        parser.add_argument("--git-diff", help="Review git diff (base_ref..target_ref)")
        parser.add_argument("--commit", help="Specific commit hash to review")
        parser.add_argument("--verbose", "-v", action="store_true",
                          help="Enable verbose logging")

        args = parser.parse_args()

        # Setup logging
        logging.basicConfig(
            level=logging.DEBUG if args.verbose else logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

        # Initialize review engine
        engine = ReviewEngine(args.config)

        try:
            # Perform review
            if args.git_diff:
                base_ref, target_ref = args.git_diff.split("..")
                report = await engine.review_git_diff(args.target, base_ref, target_ref)
            else:
                report = await engine.review_changes(args.target, commit_hash=args.commit)

            # Output results
            if args.output:
                engine.export_report(report, args.output, args.format)
                print(f"Review report exported to {args.output}")
            else:
                if args.format == "json":
                    print(json.dumps(asdict(report), indent=2, default=str))
                else:
                    print(f"Quality Score: {report.quality_score}")
                    print(f"Total Findings: {len(report.findings)}")
                    print(f"Failed Gates: {report.failed_gates}")

            # Exit with error code if quality gates failed
            sys.exit(len(report.failed_gates))

        except Exception as e:
            logging.error(f"Review failed: {e}")
            sys.exit(1)

    asyncio.run(main())