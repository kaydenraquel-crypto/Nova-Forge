"""
Nova Forge Quality Gates System

This package provides quality gate management and enforcement for automated
code review, including adaptive threshold management and policy enforcement.

Main Components:
- QualityGateController: Gate definition and evaluation
- ThresholdManager: Adaptive threshold adjustment based on project history
- Gate policies and configuration management

Example Usage:
    from automation.quality_gates import QualityGateController

    # Initialize gate controller
    controller = QualityGateController("gate_policies.yaml")

    # Evaluate gates against review report
    gate_results, overall_passed = controller.evaluate_gates(report)
"""

from .gate_controller import (
    QualityGateController,
    QualityGate,
    GateResult,
    GateStatus
)

from .threshold_manager import (
    ThresholdManager,
    ThresholdAdjustment,
    ProjectMetrics
)

__version__ = "1.0.0"

__all__ = [
    # Controllers
    "QualityGateController",
    "ThresholdManager",

    # Data classes
    "QualityGate",
    "GateResult",
    "ThresholdAdjustment",
    "ProjectMetrics",

    # Enums
    "GateStatus",
]

# Package metadata
__author__ = "Nova Forge Team"
__email__ = "dev@novaforge.com"
__description__ = "Quality gates and policy enforcement for Nova Forge"