"""
Test automation framework components for Nova Forge.

This package provides advanced test automation capabilities including
enhanced pytest configuration, parallel execution, and smart test selection.
"""

from .enhanced_pytest_config import (
    EnhancedPytestPlugin,
    TestConfiguration,
    create_enhanced_config,
    critical,
    high_priority,
    slow_test,
    parallel_safe,
    requires_database,
    performance_test
)

__version__ = "1.0.0"

__all__ = [
    "EnhancedPytestPlugin",
    "TestConfiguration",
    "create_enhanced_config",
    "critical",
    "high_priority",
    "slow_test",
    "parallel_safe",
    "requires_database",
    "performance_test"
]