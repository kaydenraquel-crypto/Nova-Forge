"""
Quality Gates Framework for Nova Forge.

This package provides comprehensive quality gate validation capabilities
for automated quality assurance in CI/CD pipelines.
"""

from .gate_framework import (
    QualityGate,
    QualityGateFramework,
    GateResult,
    GateStatus,
    GateSeverity,
    CoverageGate,
    PerformanceGate,
    SecurityGate,
    FlakinesGate,
    create_quality_gate_framework
)

__version__ = "1.0.0"

__all__ = [
    "QualityGate",
    "QualityGateFramework",
    "GateResult",
    "GateStatus",
    "GateSeverity",
    "CoverageGate",
    "PerformanceGate",
    "SecurityGate",
    "FlakinesGate",
    "create_quality_gate_framework"
]