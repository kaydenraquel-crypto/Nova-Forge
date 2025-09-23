"""
Nova Forge Security Module
Enhanced security vulnerability scanning with automated remediation suggestions
"""

from .vulnerability_scanner import VulnerabilityScanner, ScanConfig, ScanResults, VulnerabilityFinding
from .remediation_engine import RemediationEngine, RemediationSuggestion, RemediationResult
from .security_rules import SecurityRuleEngine, SecurityRule, RuleViolation
from .threat_analyzer import ThreatAnalyzer, ThreatIndicator, AttackChain
from .security_reporter import SecurityReporter, SecurityMetric, SecurityReport

__version__ = "1.0.0"

__all__ = [
    # Main scanner classes
    'VulnerabilityScanner',
    'RemediationEngine',
    'SecurityRuleEngine',
    'ThreatAnalyzer',
    'SecurityReporter',

    # Configuration and result classes
    'ScanConfig',
    'ScanResults',
    'VulnerabilityFinding',
    'RemediationSuggestion',
    'RemediationResult',
    'SecurityRule',
    'RuleViolation',
    'ThreatIndicator',
    'AttackChain',
    'SecurityMetric',
    'SecurityReport'
]

# Module metadata
__author__ = "Nova Forge Security Team"
__description__ = "Comprehensive security vulnerability scanning and remediation system"
__license__ = "MIT"