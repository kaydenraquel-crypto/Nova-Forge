"""
Nova Forge Security Scanning Module

This module provides comprehensive security scanning capabilities including:
- Static Application Security Testing (SAST)
- Dynamic Application Security Testing (DAST)
- Container Security Scanning
- Security Metrics Collection and Tracking
- Compliance Framework Integration

Main Components:
- SecurityOrchestrator: Coordinates all security scanning activities
- SonarQubeIntegration: Advanced SAST with SonarQube
- SemgrepIntegration: Custom rule-based SAST scanning
- BanditIntegration: Python-focused security scanning
- ZAPIntegration: Web application dynamic testing
- ContainerSecurityScanner: Container and Dockerfile security
- SecurityMetricsCollector: Metrics tracking and reporting
"""

from .security_orchestrator import SecurityOrchestrator, ScanConfiguration, SecurityScanResult
from .sonarqube_integration import SonarQubeIntegration, SonarQubeConfig, SonarQubeFinding
from .semgrep_integration import SemgrepIntegration, SemgrepRule, SemgrepFinding
from .bandit_integration import BanditIntegration, BanditProfile, BanditFinding
from .dast_integration import ZAPIntegration, ZAPConfig, ScanProfile as DastScanProfile, ZAPFinding
from .container_security import (
    ContainerSecurityScanner,
    ContainerSecurityConfig,
    ContainerVulnerability,
    DockerfileIssue,
    ContainerScanResult
)
from .security_metrics import (
    SecurityMetricsCollector,
    SecurityIssue,
    SecurityMetric,
    SecurityReport,
    SeverityLevel,
    IssueStatus,
    SecurityMetricType
)

__version__ = "1.0.0"

__all__ = [
    # Main orchestrator
    "SecurityOrchestrator",
    "ScanConfiguration",
    "SecurityScanResult",

    # SAST components
    "SonarQubeIntegration",
    "SonarQubeConfig",
    "SonarQubeFinding",
    "SemgrepIntegration",
    "SemgrepRule",
    "SemgrepFinding",
    "BanditIntegration",
    "BanditProfile",
    "BanditFinding",

    # DAST components
    "ZAPIntegration",
    "ZAPConfig",
    "DastScanProfile",
    "ZAPFinding",

    # Container security
    "ContainerSecurityScanner",
    "ContainerSecurityConfig",
    "ContainerVulnerability",
    "DockerfileIssue",
    "ContainerScanResult",

    # Metrics and tracking
    "SecurityMetricsCollector",
    "SecurityIssue",
    "SecurityMetric",
    "SecurityReport",
    "SeverityLevel",
    "IssueStatus",
    "SecurityMetricType",
]


# Module-level convenience functions
async def quick_scan(target_path: str, **kwargs) -> SecurityScanResult:
    """
    Perform a quick security scan with default settings.

    Args:
        target_path: Path to scan
        **kwargs: Additional configuration options

    Returns:
        SecurityScanResult with findings
    """
    config = ScanConfiguration(
        enable_sast=True,
        enable_dast=False,
        enable_container_security=True,
        sast_tools=["bandit", "semgrep"],
        semgrep_rule_sets=["nova_forge_security"],
        bandit_profile="nova_forge_critical",
        severity_threshold=SeverityLevel.MEDIUM,
        **kwargs
    )

    orchestrator = SecurityOrchestrator()
    return await orchestrator.scan_project(target_path, config)


async def comprehensive_scan(target_path: str, **kwargs) -> SecurityScanResult:
    """
    Perform a comprehensive security scan with all features enabled.

    Args:
        target_path: Path to scan
        **kwargs: Additional configuration options

    Returns:
        SecurityScanResult with findings
    """
    config = ScanConfiguration(
        enable_sast=True,
        enable_dast=kwargs.get('dast_target_url') is not None,
        enable_container_security=True,
        sast_tools=["bandit", "semgrep"],
        semgrep_rule_sets=["nova_forge_security", "compliance_sox", "compliance_gdpr"],
        bandit_profile="nova_forge_comprehensive",
        severity_threshold=SeverityLevel.LOW,
        compliance_frameworks=["SOX", "GDPR", "HIPAA", "PCI_DSS", "OWASP_TOP10"],
        **kwargs
    )

    orchestrator = SecurityOrchestrator()
    return await orchestrator.scan_project(target_path, config)


async def compliance_scan(
    target_path: str,
    frameworks: list[str],
    **kwargs
) -> SecurityScanResult:
    """
    Perform a compliance-focused security scan.

    Args:
        target_path: Path to scan
        frameworks: List of compliance frameworks to check
        **kwargs: Additional configuration options

    Returns:
        SecurityScanResult with compliance findings
    """
    # Map frameworks to rule sets
    framework_rules = {
        "SOX": ["compliance_sox"],
        "GDPR": ["compliance_gdpr"],
        "HIPAA": ["compliance_hipaa"],
        "PCI_DSS": ["compliance_pci"],
        "OWASP_TOP10": ["compliance_owasp_top10"]
    }

    rule_sets = ["nova_forge_security"]
    for framework in frameworks:
        if framework in framework_rules:
            rule_sets.extend(framework_rules[framework])

    config = ScanConfiguration(
        enable_sast=True,
        enable_dast=False,
        enable_container_security=True,
        sast_tools=["bandit", "semgrep"],
        semgrep_rule_sets=rule_sets,
        bandit_profile=f"compliance_{frameworks[0].lower()}" if frameworks else "nova_forge_comprehensive",
        compliance_frameworks=frameworks,
        severity_threshold=SeverityLevel.MEDIUM,
        **kwargs
    )

    orchestrator = SecurityOrchestrator()
    return await orchestrator.scan_project(target_path, config)


def get_available_profiles() -> dict[str, list[str]]:
    """
    Get available security scanning profiles.

    Returns:
        Dictionary mapping scanner types to available profiles
    """
    bandit_scanner = BanditIntegration()
    semgrep_scanner = SemgrepIntegration()
    import os
    zap_scanner = ZAPIntegration(ZAPConfig(api_key=os.environ.get("ZAP_API_KEY", "dummy_placeholder")))

    return {
        "bandit": bandit_scanner.get_available_profiles(),
        "semgrep": semgrep_scanner.get_available_rule_sets(),
        "dast": zap_scanner.get_available_profiles()
    }


def get_compliance_frameworks() -> list[str]:
    """
    Get list of supported compliance frameworks.

    Returns:
        List of compliance framework names
    """
    return [
        "SOX",      # Sarbanes-Oxley Act
        "GDPR",     # General Data Protection Regulation
        "HIPAA",    # Health Insurance Portability and Accountability Act
        "PCI_DSS",  # Payment Card Industry Data Security Standard
        "ISO_27001", # Information Security Management
        "NIST_SP_800_190", # Container Security Guidelines
        "CIS_DOCKER",      # CIS Docker Benchmark
        "OWASP_TOP10"      # OWASP Top 10
    ]


# Package metadata
__author__ = "Nova Forge Security Team"
__description__ = "Comprehensive security scanning and compliance framework for Nova Forge"
__license__ = "MIT"