"""
Nova Forge Advanced Test Automation Framework

This package provides a comprehensive test automation framework with:
- Test case management and metadata
- AI-driven test generation and optimization
- Intelligent test selection and execution
- Test data management and factories
- Flakiness detection and mitigation
- Analytics and reporting
"""

from .core import TestManager, TestFramework
from .generators import AITestGenerator, TestDataFactory
from .selectors import IntelligentTestSelector
from .analytics import TestAnalytics, FlakeDetector
from .orchestration import TestOrchestrator

__version__ = "1.0.0"

__all__ = [
    "TestManager",
    "TestFramework",
    "AITestGenerator",
    "TestDataFactory",
    "IntelligentTestSelector",
    "TestAnalytics",
    "FlakeDetector",
    "TestOrchestrator"
]