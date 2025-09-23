"""
Nova Forge Security Scanners Module
Specialized security scanners for different components and technologies
"""

from .dependency_scanner import DependencyScanner, DependencyVulnerability
from .code_scanner import CodeScanner, CodeVulnerability
from .container_scanner import ContainerScanner, ContainerVulnerability, ContainerMisconfiguration
from .infrastructure_scanner import InfrastructureScanner, InfrastructureVulnerability

__version__ = "1.0.0"

__all__ = [
    # Scanner classes
    'DependencyScanner',
    'CodeScanner',
    'ContainerScanner',
    'InfrastructureScanner',

    # Vulnerability classes
    'DependencyVulnerability',
    'CodeVulnerability',
    'ContainerVulnerability',
    'ContainerMisconfiguration',
    'InfrastructureVulnerability'
]

# Module metadata
__author__ = "Nova Forge Security Team"
__description__ = "Specialized security scanners for multi-layer security analysis"
__license__ = "MIT"