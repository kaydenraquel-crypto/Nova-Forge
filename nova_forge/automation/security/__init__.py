"""
Security Automation Package for Nova Forge

This package provides comprehensive security analysis and vulnerability scanning
capabilities with automated remediation suggestions and multi-layer security testing.
"""

from .vulnerability_scanner import (
    VulnerabilityScanner,
    Vulnerability,
    ScanResult,
    VulnerabilitySeverity,
    ScanType
)

from .dependency_checker import (
    DependencyChecker,
    VulnerablePackage,
    OutdatedPackage,
    DependencyReport,
    DependencyRisk,
    LicenseCategory
)

from .code_security_analyzer import (
    CodeSecurityAnalyzer,
    CodeIssue,
    AnalysisResult,
    CodeIssueType,
    SecurityDomain
)

from .remediation_advisor import (
    RemediationAdvisor,
    RemediationPlan,
    RemediationAction,
    RemediationType,
    RemediationPriority
)

from .scanners import (
    SASTScanner,
    SASTFinding,
    DASTScanner,
    DASTFinding,
    ContainerScanner,
    ContainerFinding
)

__version__ = "1.0.0"

__all__ = [
    # Core vulnerability scanning
    "VulnerabilityScanner",
    "Vulnerability",
    "ScanResult",
    "VulnerabilitySeverity",
    "ScanType",

    # Dependency security
    "DependencyChecker",
    "VulnerablePackage",
    "OutdatedPackage",
    "DependencyReport",
    "DependencyRisk",
    "LicenseCategory",

    # Code security analysis
    "CodeSecurityAnalyzer",
    "CodeIssue",
    "AnalysisResult",
    "CodeIssueType",
    "SecurityDomain",

    # Remediation advisory
    "RemediationAdvisor",
    "RemediationPlan",
    "RemediationAction",
    "RemediationType",
    "RemediationPriority",

    # Specialized scanners
    "SASTScanner",
    "SASTFinding",
    "DASTScanner",
    "DASTFinding",
    "ContainerScanner",
    "ContainerFinding",
]

# Package metadata
__author__ = "Nova Forge Security Team"
__email__ = "security@novaforge.com"
__description__ = "Enhanced security vulnerability scanning with automated remediation suggestions"
__license__ = "MIT"

# Security notice
__security_notice__ = """
This package provides security scanning capabilities and should be used
responsibly. Only scan systems you own or have explicit permission to test.
"""