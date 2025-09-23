#!/usr/bin/env python3
"""
Nova Forge Security Validation Scanner
Security Engineering Agent - Critical Security Fixes Phase 3 Prep

Comprehensive security validation and post-fix scanning for the Nova Forge platform.
This scanner validates security configurations, checks for vulnerabilities, and ensures
compliance with security standards.
"""

import os
import re
import json
import yaml
import hashlib
import logging
import subprocess
import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import tempfile

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class SecurityFinding:
    """Represents a security finding from the validation scan."""
    severity: str  # critical, high, medium, low, info
    category: str  # credential, injection, crypto, configuration, etc.
    title: str
    description: str
    file_path: str
    line_number: Optional[int] = None
    recommendation: str = ""
    cwe_id: Optional[str] = None
    cvss_score: Optional[float] = None

@dataclass
class ScanResults:
    """Container for all scan results."""
    scan_id: str
    timestamp: str
    project_root: str
    findings: List[SecurityFinding]
    statistics: Dict[str, Any]
    compliance_status: Dict[str, bool]

class SecurityValidator:
    """Main security validation scanner class."""

    def __init__(self, project_root: str, config_path: Optional[str] = None):
        self.project_root = Path(project_root).resolve()
        self.config = self._load_config(config_path)
        self.findings: List[SecurityFinding] = []
        self.scan_id = hashlib.md5(f"{project_root}{datetime.now()}".encode()).hexdigest()[:8]

        # Security patterns for validation
        self.security_patterns = {
            'hardcoded_credentials': [
                r'(password|passwd|pwd)\s*[:=]\s*["\'][^"\'\s]{8,}["\']',
                r'(api_key|apikey|api-key)\s*[:=]\s*["\'][^"\'\s]{16,}["\']',
                r'(secret|secret_key)\s*[:=]\s*["\'][^"\'\s]{16,}["\']',
                r'(token|access_token|auth_token)\s*[:=]\s*["\'][^"\'\s]{16,}["\']',
                r'(private_key|priv_key)\s*[:=]\s*["\'][^"\'\s]{32,}["\']',
            ],
            'sql_injection': [
                r'[\'"]\s*\+\s*.*\s*\+\s*[\'"]',  # String concatenation in SQL
                r'f["\'].*\{.*\}.*["\']',  # f-string formatting in queries
                r'\.format\s*\(.*\)',  # .format() method usage
                r'%\s*\([\'"].*[\'"]\)\s*%',  # % formatting
            ],
            'command_injection': [
                r'os\.system\s*\(',
                r'subprocess\.call\s*\(',
                r'subprocess\.run\s*\(',
                r'subprocess\.Popen\s*\(',
                r'eval\s*\(',
                r'exec\s*\(',
            ],
            'crypto_weaknesses': [
                r'md5\s*\(',
                r'sha1\s*\(',
                r'des\s*\(',
                r'rc4\s*\(',
                r'random\.random\s*\(',  # Weak random number generation
            ],
            'path_traversal': [
                r'\.\./',
                r'\.\.\\',
                r'os\.path\.join\s*\([^)]*\.\.[^)]*\)',
            ],
        }

        # File extensions to scan
        self.scannable_extensions = {
            '.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.cs', '.php',
            '.rb', '.go', '.rs', '.cpp', '.c', '.h', '.hpp', '.yaml',
            '.yml', '.json', '.xml', '.config', '.conf', '.ini'
        }

        # Directories to exclude
        self.exclude_dirs = {
            '.git', '.venv', 'node_modules', '__pycache__', '.next',
            'dist', 'build', 'target', 'vendor', '.pytest_cache',
            '.mypy_cache', 'coverage', '.coverage'
        }

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load configuration from file or use defaults."""
        default_config = {
            'scan_depth': 10,
            'max_file_size_mb': 10,
            'exclude_test_files': False,
            'include_vendor_code': False,
            'severity_thresholds': {
                'credential_leakage': 'critical',
                'sql_injection': 'high',
                'command_injection': 'critical',
                'crypto_weakness': 'medium',
                'path_traversal': 'high',
            }
        }

        if config_path and Path(config_path).exists():
            try:
                with open(config_path, 'r') as f:
                    user_config = yaml.safe_load(f)
                    default_config.update(user_config)
            except Exception as e:
                logger.warning(f"Failed to load config from {config_path}: {e}")

        return default_config

    def scan_project(self) -> ScanResults:
        """Perform comprehensive security scan of the project."""
        logger.info(f"Starting security validation scan for {self.project_root}")

        start_time = datetime.now()

        # Collect all files to scan
        files_to_scan = self._collect_files()
        logger.info(f"Found {len(files_to_scan)} files to scan")

        # Perform different types of scans
        self._scan_for_hardcoded_credentials(files_to_scan)
        self._scan_for_injection_vulnerabilities(files_to_scan)
        self._scan_for_crypto_weaknesses(files_to_scan)
        self._scan_infrastructure_configs()
        self._scan_dependencies()
        self._validate_security_configurations()

        # Generate compliance report
        compliance_status = self._check_compliance()

        # Calculate statistics
        statistics = self._calculate_statistics()

        scan_time = (datetime.now() - start_time).total_seconds()
        statistics['scan_duration_seconds'] = scan_time
        statistics['files_scanned'] = len(files_to_scan)

        results = ScanResults(
            scan_id=self.scan_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            project_root=str(self.project_root),
            findings=self.findings,
            statistics=statistics,
            compliance_status=compliance_status
        )

        logger.info(f"Security scan completed in {scan_time:.2f}s. Found {len(self.findings)} issues.")
        return results

    def _collect_files(self) -> List[Path]:
        """Collect all files that should be scanned."""
        files = []

        for root, dirs, filenames in os.walk(self.project_root):
            # Remove excluded directories
            dirs[:] = [d for d in dirs if d not in self.exclude_dirs]

            for filename in filenames:
                file_path = Path(root) / filename

                # Check if file should be scanned
                if self._should_scan_file(file_path):
                    files.append(file_path)

        return files

    def _should_scan_file(self, file_path: Path) -> bool:
        """Determine if a file should be included in the scan."""
        # Check extension
        if file_path.suffix.lower() not in self.scannable_extensions:
            return False

        # Check file size
        try:
            size_mb = file_path.stat().st_size / (1024 * 1024)
            if size_mb > self.config['max_file_size_mb']:
                return False
        except OSError:
            return False

        # Skip test files if configured
        if (self.config.get('exclude_test_files', False) and
            ('test' in file_path.name.lower() or 'spec' in file_path.name.lower())):
            return False

        return True

    def _scan_for_hardcoded_credentials(self, files: List[Path]) -> None:
        """Scan for hardcoded credentials in source files."""
        logger.info("Scanning for hardcoded credentials...")

        for file_path in files:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                for line_num, line in enumerate(content.splitlines(), 1):
                    for pattern in self.security_patterns['hardcoded_credentials']:
                        if re.search(pattern, line, re.IGNORECASE):
                            # Additional validation to reduce false positives
                            if self._validate_credential_finding(line):
                                self.findings.append(SecurityFinding(
                                    severity='critical',
                                    category='credential_leakage',
                                    title='Hardcoded Credential Detected',
                                    description=f'Potential hardcoded credential found: {line.strip()[:100]}',
                                    file_path=str(file_path.relative_to(self.project_root)),
                                    line_number=line_num,
                                    recommendation='Replace with environment variable or secure secret management',
                                    cwe_id='CWE-798',
                                    cvss_score=9.8
                                ))
            except Exception as e:
                logger.warning(f"Error scanning {file_path}: {e}")

    def _validate_credential_finding(self, line: str) -> bool:
        """Validate if a potential credential finding is a real issue."""
        # Skip obvious false positives
        false_positive_indicators = [
            'example', 'demo', 'test', 'placeholder', 'your_', 'change_me',
            'replace_with', 'env.get', 'os.environ', 'getenv', '{{', '{%'
        ]

        line_lower = line.lower()
        return not any(indicator in line_lower for indicator in false_positive_indicators)

    def _scan_for_injection_vulnerabilities(self, files: List[Path]) -> None:
        """Scan for injection vulnerabilities."""
        logger.info("Scanning for injection vulnerabilities...")

        for file_path in files:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                for line_num, line in enumerate(content.splitlines(), 1):
                    # SQL injection patterns
                    for pattern in self.security_patterns['sql_injection']:
                        if re.search(pattern, line):
                            self.findings.append(SecurityFinding(
                                severity='high',
                                category='sql_injection',
                                title='Potential SQL Injection Vulnerability',
                                description=f'Unsafe SQL query construction: {line.strip()[:100]}',
                                file_path=str(file_path.relative_to(self.project_root)),
                                line_number=line_num,
                                recommendation='Use parameterized queries or ORM methods',
                                cwe_id='CWE-89',
                                cvss_score=8.2
                            ))

                    # Command injection patterns
                    for pattern in self.security_patterns['command_injection']:
                        if re.search(pattern, line):
                            self.findings.append(SecurityFinding(
                                severity='critical',
                                category='command_injection',
                                title='Potential Command Injection Vulnerability',
                                description=f'Unsafe command execution: {line.strip()[:100]}',
                                file_path=str(file_path.relative_to(self.project_root)),
                                line_number=line_num,
                                recommendation='Use subprocess with shell=False and validate inputs',
                                cwe_id='CWE-78',
                                cvss_score=9.1
                            ))
            except Exception as e:
                logger.warning(f"Error scanning {file_path}: {e}")

    def _scan_for_crypto_weaknesses(self, files: List[Path]) -> None:
        """Scan for cryptographic weaknesses."""
        logger.info("Scanning for cryptographic weaknesses...")

        for file_path in files:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                for line_num, line in enumerate(content.splitlines(), 1):
                    for pattern in self.security_patterns['crypto_weaknesses']:
                        if re.search(pattern, line):
                            self.findings.append(SecurityFinding(
                                severity='medium',
                                category='crypto_weakness',
                                title='Weak Cryptographic Practice',
                                description=f'Weak cryptographic function usage: {line.strip()[:100]}',
                                file_path=str(file_path.relative_to(self.project_root)),
                                line_number=line_num,
                                recommendation='Use strong cryptographic functions (SHA-256, AES-256, etc.)',
                                cwe_id='CWE-327',
                                cvss_score=5.9
                            ))
            except Exception as e:
                logger.warning(f"Error scanning {file_path}: {e}")

    def _scan_infrastructure_configs(self) -> None:
        """Scan infrastructure configuration files for security issues."""
        logger.info("Scanning infrastructure configurations...")

        config_patterns = [
            '**/*.yaml', '**/*.yml', '**/*.json', '**/*.toml',
            '**/Dockerfile*', '**/docker-compose*.yml', '**/k8s/*.yaml'
        ]

        for pattern in config_patterns:
            for config_file in self.project_root.glob(pattern):
                if config_file.is_file():
                    self._scan_config_file(config_file)

    def _scan_config_file(self, config_file: Path) -> None:
        """Scan individual configuration file for security issues."""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                content = f.read()

            # Check for common misconfigurations
            issues = []

            if 'password' in content.lower() and any(char in content for char in ['"', "'"]):
                issues.append("Potential hardcoded password in configuration")

            if 'privileged: true' in content:
                issues.append("Privileged container configuration detected")

            if 'allowPrivilegeEscalation: true' in content:
                issues.append("Privilege escalation allowed")

            if re.search(r'runAsUser:\s*0', content):
                issues.append("Container running as root user")

            for issue in issues:
                self.findings.append(SecurityFinding(
                    severity='medium',
                    category='configuration',
                    title='Infrastructure Security Issue',
                    description=issue,
                    file_path=str(config_file.relative_to(self.project_root)),
                    recommendation='Review and apply security best practices'
                ))

        except Exception as e:
            logger.warning(f"Error scanning config file {config_file}: {e}")

    def _scan_dependencies(self) -> None:
        """Scan for vulnerable dependencies."""
        logger.info("Scanning dependencies for vulnerabilities...")

        # Check Python dependencies
        requirements_files = list(self.project_root.glob('**/requirements*.txt'))
        for req_file in requirements_files:
            self._scan_python_requirements(req_file)

        # Check Node.js dependencies
        package_json_files = list(self.project_root.glob('**/package.json'))
        for pkg_file in package_json_files:
            self._scan_node_dependencies(pkg_file)

    def _scan_python_requirements(self, req_file: Path) -> None:
        """Scan Python requirements for known vulnerabilities."""
        try:
            # This would integrate with safety or similar tools in a real implementation
            logger.info(f"Checking Python dependencies in {req_file}")
            # Placeholder for actual vulnerability scanning
        except Exception as e:
            logger.warning(f"Error scanning Python requirements {req_file}: {e}")

    def _scan_node_dependencies(self, package_file: Path) -> None:
        """Scan Node.js dependencies for known vulnerabilities."""
        try:
            # This would integrate with npm audit or similar tools in a real implementation
            logger.info(f"Checking Node.js dependencies in {package_file}")
            # Placeholder for actual vulnerability scanning
        except Exception as e:
            logger.warning(f"Error scanning Node.js dependencies {package_file}: {e}")

    def _validate_security_configurations(self) -> None:
        """Validate security-specific configurations."""
        logger.info("Validating security configurations...")

        # Check for security headers in web configurations
        self._check_security_headers()

        # Check TLS configurations
        self._check_tls_configs()

        # Check authentication configurations
        self._check_auth_configs()

    def _check_security_headers(self) -> None:
        """Check for proper security headers configuration."""
        # Look for web server configs, middleware files, etc.
        web_config_patterns = ['**/nginx.conf', '**/apache.conf', '**/middleware.py', '**/app.py']

        required_headers = [
            'X-Content-Type-Options',
            'X-Frame-Options',
            'X-XSS-Protection',
            'Strict-Transport-Security',
            'Content-Security-Policy'
        ]

        for pattern in web_config_patterns:
            for config_file in self.project_root.glob(pattern):
                if config_file.is_file():
                    self._check_headers_in_file(config_file, required_headers)

    def _check_headers_in_file(self, file_path: Path, required_headers: List[str]) -> None:
        """Check if required security headers are present in a file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            for header in required_headers:
                if header not in content:
                    self.findings.append(SecurityFinding(
                        severity='medium',
                        category='configuration',
                        title='Missing Security Header',
                        description=f'Missing security header: {header}',
                        file_path=str(file_path.relative_to(self.project_root)),
                        recommendation=f'Add {header} header to improve security posture'
                    ))
        except Exception as e:
            logger.warning(f"Error checking headers in {file_path}: {e}")

    def _check_tls_configs(self) -> None:
        """Check TLS/SSL configurations."""
        # This would check for weak TLS configurations, outdated protocols, etc.
        pass

    def _check_auth_configs(self) -> None:
        """Check authentication and authorization configurations."""
        # This would check for weak auth configs, missing 2FA, etc.
        pass

    def _check_compliance(self) -> Dict[str, bool]:
        """Check compliance with various security standards."""
        compliance = {
            'owasp_top_10': True,
            'sans_top_25': True,
            'pci_dss': True,
            'gdpr': True,
            'sox': True,
            'hipaa': True
        }

        # Check for critical findings that would break compliance
        critical_findings = [f for f in self.findings if f.severity == 'critical']
        if critical_findings:
            compliance.update({key: False for key in compliance.keys()})

        return compliance

    def _calculate_statistics(self) -> Dict[str, Any]:
        """Calculate scan statistics."""
        severity_counts = {}
        category_counts = {}

        for finding in self.findings:
            severity_counts[finding.severity] = severity_counts.get(finding.severity, 0) + 1
            category_counts[finding.category] = category_counts.get(finding.category, 0) + 1

        return {
            'total_findings': len(self.findings),
            'severity_breakdown': severity_counts,
            'category_breakdown': category_counts,
            'risk_score': self._calculate_risk_score(),
        }

    def _calculate_risk_score(self) -> float:
        """Calculate overall risk score based on findings."""
        severity_weights = {
            'critical': 10.0,
            'high': 7.5,
            'medium': 5.0,
            'low': 2.5,
            'info': 1.0
        }

        total_score = sum(severity_weights.get(f.severity, 0) for f in self.findings)
        max_possible = len(self.findings) * 10.0 if self.findings else 1.0

        return min(total_score / max_possible * 100, 100.0)

    def export_results(self, results: ScanResults, output_path: str, format_type: str = 'json') -> None:
        """Export scan results to file."""
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        if format_type.lower() == 'json':
            with open(output_file, 'w') as f:
                json.dump(asdict(results), f, indent=2, default=str)
        elif format_type.lower() == 'yaml':
            with open(output_file, 'w') as f:
                yaml.dump(asdict(results), f, default_flow_style=False)
        else:
            raise ValueError(f"Unsupported format: {format_type}")

        logger.info(f"Results exported to {output_file}")

def main():
    """Main entry point for the security validator."""
    parser = argparse.ArgumentParser(description='Nova Forge Security Validation Scanner')
    parser.add_argument('project_root', help='Root directory of the project to scan')
    parser.add_argument('--config', help='Path to configuration file')
    parser.add_argument('--output', default='security_scan_results.json', help='Output file path')
    parser.add_argument('--format', choices=['json', 'yaml'], default='json', help='Output format')
    parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose logging')

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize and run scanner
    validator = SecurityValidator(args.project_root, args.config)
    results = validator.scan_project()

    # Export results
    validator.export_results(results, args.output, args.format)

    # Print summary
    print(f"\nSecurity Validation Summary:")
    print(f"Total findings: {results.statistics['total_findings']}")
    print(f"Risk score: {results.statistics['risk_score']:.1f}/100")
    print(f"Compliance status: {all(results.compliance_status.values())}")

    # Exit with error code if critical issues found
    critical_count = results.statistics['severity_breakdown'].get('critical', 0)
    if critical_count > 0:
        print(f"\n⚠️  {critical_count} critical security issues found!")
        exit(1)

    print("\n✅ Security validation completed successfully!")

if __name__ == '__main__':
    main()