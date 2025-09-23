"""
Nova Forge ML Engineering Package

Machine Learning systems for predictive analytics, anomaly detection,
and automated optimization across all Phase 3 systems.

Package Structure:
- test_generation/: Intelligent test generation systems
- predictive_failure/: Failure detection and prediction
- policy_optimization/: Policy and governance optimization
- performance_optimization/: Performance analysis and optimization
- security_intelligence/: Security ML models and threat detection
- lifecycle_management/: MLOps and model lifecycle management
"""

__version__ = "1.0.0"
__author__ = "Nova Forge ML Engineering Team"

# Core ML imports
from .test_generation import TestGenerationEngine
from .predictive_failure import FailurePredictionEngine
from .lifecycle_management import MLOpsManager

__all__ = [
    "TestGenerationEngine",
    "FailurePredictionEngine",
    "MLOpsManager"
]