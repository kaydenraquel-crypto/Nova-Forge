"""
Nova Forge Automated Code Review System

This package provides comprehensive automated code review capabilities including:
- Static analysis integration (Bandit, Flake8, MyPy, Pylint, Safety)
- Pattern detection and anti-pattern identification
- Quality gate enforcement
- Multi-format reporting (JSON, Markdown, HTML, SARIF, JUnit)
- Adaptive threshold management

Main Components:
- ReviewEngine: Core orchestration and review execution
- QualityAnalyzer: Integration with static analysis tools
- PatternDetector: Code pattern and anti-pattern detection
- ReviewReporter: Multi-format report generation
- QualityGateController: Gate evaluation and enforcement
- ThresholdManager: Adaptive threshold adjustment

Example Usage:
    from automation.code_review import ReviewEngine

    # Initialize review engine
    engine = ReviewEngine("config.yaml")

    # Review current directory
    report = await engine.review_changes("./")

    # Export report
    engine.export_report(report, "review_report.json", "json")
"""

from .review_engine import (
    ReviewEngine,
    ReviewFinding,
    ReviewReport,
    ReviewSeverity,
    ReviewCategory
)

from .quality_analyzer import QualityAnalyzer

from .pattern_detector import (
    PatternDetector,
    PatternRule,
    PatternType
)

from .review_reporter import ReviewReporter

__version__ = "1.0.0"

__all__ = [
    # Core components
    "ReviewEngine",
    "QualityAnalyzer",
    "PatternDetector",
    "ReviewReporter",

    # Data classes
    "ReviewFinding",
    "ReviewReport",
    "PatternRule",

    # Enums
    "ReviewSeverity",
    "ReviewCategory",
    "PatternType",
]

# Package metadata
__author__ = "Nova Forge Team"
__email__ = "dev@novaforge.com"
__description__ = "Automated code review system for Nova Forge"