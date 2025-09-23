"""
Advanced Bandit Integration for Nova Forge Security Scanning

This module provides comprehensive Bandit integration with custom profiles,
advanced configuration, and Nova Forge specific security policies.
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
import yaml
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
import configparser


@dataclass
class BanditProfile:
    """Represents a Bandit security profile."""
    name: str
    description: str
    tests: List[str]  # Test IDs to include
    skips: List[str]  # Test IDs to skip
    severity: List[str]  # Severity levels to include
    confidence: List[str]  # Confidence levels to include
    exclude_paths: List[str] = None
    include_paths: List[str] = None

    def __post_init__(self):
        if self.exclude_paths is None:
            self.exclude_paths = []
        if self.include_paths is None:
            self.include_paths = []


@dataclass
class BanditFinding:
    """Represents a Bandit security finding."""
    test_id: str
    test_name: str
    filename: str
    line_number: int
    line_range: List[int]
    col_offset: int
    issue_severity: str
    issue_confidence: str
    issue_text: str
    issue_cwe: Optional[Dict[str, Any]]
    more_info: str
    code: str

    # Additional metadata
    fingerprint: str = ""
    rank: int = 0

    @classmethod
    def from_bandit_result(cls, result: Dict[str, Any]) -> "BanditFinding":
        """Create BanditFinding from Bandit JSON result."""
        return cls(
            test_id=result.get("test_id", ""),
            test_name=result.get("test_name", ""),
            filename=result.get("filename", ""),
            line_number=result.get("line_number", 0),
            line_range=result.get("line_range", []),
            col_offset=result.get("col_offset", 0),
            issue_severity=result.get("issue_severity", "UNDEFINED"),
            issue_confidence=result.get("issue_confidence", "UNDEFINED"),
            issue_text=result.get("issue_text", ""),
            issue_cwe=result.get("issue_cwe"),
            more_info=result.get("more_info", ""),
            code=result.get("code", ""),
            fingerprint=result.get("fingerprint", ""),
            rank=result.get("rank", 0)
        )


class BanditIntegration:
    """
    Advanced Bandit integration for Nova Forge security scanning.

    Provides custom profiles, advanced configuration, and integration
    with Nova Forge security policies and compliance frameworks.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Bandit integration."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Security profiles for different use cases
        self.profiles = {
            "nova_forge_comprehensive": self._get_nova_forge_comprehensive_profile(),
            "nova_forge_critical": self._get_nova_forge_critical_profile(),
            "compliance_sox": self._get_compliance_sox_profile(),
            "compliance_gdpr": self._get_compliance_gdpr_profile(),
            "compliance_hipaa": self._get_compliance_hipaa_profile(),
            "compliance_pci": self._get_compliance_pci_profile(),
            "web_security": self._get_web_security_profile(),
            "crypto_security": self._get_crypto_security_profile(),
            "injection_security": self._get_injection_security_profile(),
        }

        # Custom test definitions
        self.custom_tests = self._get_custom_tests()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default Bandit configuration."""
        return {
            "timeout": 1800,  # 30 minutes
            "aggregate": "file",
            "recursive": True,
            "baseline_format": "json",
            "format": "json",
            "number_of_processes": 4,
            "exclude_dirs": [
                "test*",
                "*test*",
                "tests",
                "__pycache__",
                ".git",
                ".venv",
                "venv",
                "env",
                "node_modules"
            ],
            "include_dirs": [],
            "severity_levels": ["HIGH", "MEDIUM", "LOW"],
            "confidence_levels": ["HIGH", "MEDIUM", "LOW"],
            "enable_plugins": True,
            "generate_baseline": True,
            "progressive_scan": True
        }

    def _get_nova_forge_comprehensive_profile(self) -> BanditProfile:
        """Get comprehensive Nova Forge security profile."""
        return BanditProfile(
            name="nova_forge_comprehensive",
            description="Comprehensive security testing for Nova Forge",
            tests=[
                "B101", "B102", "B103", "B104", "B105", "B106", "B107", "B108", "B109", "B110",
                "B201", "B202", "B301", "B302", "B303", "B304", "B305", "B306", "B307", "B308",
                "B309", "B310", "B311", "B312", "B313", "B314", "B315", "B316", "B317", "B318",
                "B319", "B320", "B321", "B322", "B323", "B324", "B325", "B401", "B402", "B403",
                "B404", "B405", "B406", "B407", "B408", "B409", "B410", "B411", "B412", "B413",
                "B501", "B502", "B503", "B504", "B505", "B506", "B507", "B601", "B602", "B603",
                "B604", "B605", "B606", "B607", "B608", "B609", "B610", "B611", "B701", "B702",
                "B703"
            ],
            skips=[],
            severity=["HIGH", "MEDIUM", "LOW"],
            confidence=["HIGH", "MEDIUM", "LOW"],
            exclude_paths=["*/tests/*", "test_*.py", "*_test.py"]
        )

    def _get_nova_forge_critical_profile(self) -> BanditProfile:
        """Get critical issues only profile for Nova Forge."""
        return BanditProfile(
            name="nova_forge_critical",
            description="Critical security issues only for Nova Forge",
            tests=[
                "B102",  # exec_used
                "B301",  # pickle
                "B302",  # marshal
                "B303",  # md5
                "B304",  # des
                "B305",  # cipher
                "B306",  # mktemp_q
                "B307",  # eval
                "B308",  # mark_safe
                "B309",  # httpsconnection
                "B310",  # urllib_urlopen
                "B312",  # telnetlib
                "B313",  # xml_bad_cElementTree
                "B314",  # xml_bad_ElementTree
                "B315",  # xml_bad_expatreader
                "B316",  # xml_bad_expatbuilder
                "B317",  # xml_bad_sax
                "B318",  # xml_bad_minidom
                "B319",  # xml_bad_pulldom
                "B320",  # xml_bad_etree
                "B321",  # ftplib
                "B322",  # input
                "B323",  # unverified_context
                "B324",  # hashlib_new_insecure_functions
                "B325",  # tempnam
                "B501",  # request_with_no_cert_validation
                "B502",  # ssl_with_bad_version
                "B503",  # ssl_with_bad_defaults
                "B504",  # ssl_with_no_version
                "B505",  # weak_cryptographic_key
                "B506",  # yaml_load
                "B507",  # ssh_no_host_key_verification
                "B601",  # paramiko_calls
                "B602",  # subprocess_popen_with_shell_equals_true
                "B603",  # subprocess_without_shell_equals_false
                "B604",  # any_other_function_with_shell_equals_true
                "B605",  # start_process_with_a_shell
                "B606",  # start_process_with_no_shell
                "B607",  # start_process_with_partial_path
                "B608",  # hardcoded_sql_expressions
                "B609",  # linux_commands_wildcard_injection
                "B610",  # django_extra_used
                "B611",  # django_rawsql_used
                "B701",  # jinja2_autoescape_false
                "B702",  # use_of_mako_templates
                "B703"   # django_mark_safe
            ],
            skips=[],
            severity=["HIGH"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*", "test_*.py", "*_test.py"]
        )

    def _get_compliance_sox_profile(self) -> BanditProfile:
        """Get SOX compliance specific profile."""
        return BanditProfile(
            name="compliance_sox",
            description="SOX compliance security testing",
            tests=[
                "B102",  # exec_used
                "B201",  # flask_debug_true
                "B202",  # tarfile_unsafe_members
                "B307",  # eval
                "B308",  # mark_safe
                "B506",  # yaml_load
                "B608",  # hardcoded_sql_expressions
                "B609",  # linux_commands_wildcard_injection
                "B610",  # django_extra_used
                "B611",  # django_rawsql_used
            ],
            skips=[],
            severity=["HIGH", "MEDIUM"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*"]
        )

    def _get_compliance_gdpr_profile(self) -> BanditProfile:
        """Get GDPR compliance specific profile."""
        return BanditProfile(
            name="compliance_gdpr",
            description="GDPR compliance security testing",
            tests=[
                "B303",  # md5
                "B304",  # des
                "B305",  # cipher
                "B324",  # hashlib_new_insecure_functions
                "B501",  # request_with_no_cert_validation
                "B502",  # ssl_with_bad_version
                "B503",  # ssl_with_bad_defaults
                "B504",  # ssl_with_no_version
                "B505",  # weak_cryptographic_key
                "B506",  # yaml_load
                "B608",  # hardcoded_sql_expressions
            ],
            skips=[],
            severity=["HIGH", "MEDIUM"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*"]
        )

    def _get_compliance_hipaa_profile(self) -> BanditProfile:
        """Get HIPAA compliance specific profile."""
        return BanditProfile(
            name="compliance_hipaa",
            description="HIPAA compliance security testing",
            tests=[
                "B303",  # md5
                "B304",  # des
                "B305",  # cipher
                "B308",  # mark_safe
                "B324",  # hashlib_new_insecure_functions
                "B501",  # request_with_no_cert_validation
                "B502",  # ssl_with_bad_version
                "B503",  # ssl_with_bad_defaults
                "B504",  # ssl_with_no_version
                "B505",  # weak_cryptographic_key
                "B506",  # yaml_load
                "B608",  # hardcoded_sql_expressions
                "B701",  # jinja2_autoescape_false
                "B702",  # use_of_mako_templates
            ],
            skips=[],
            severity=["HIGH", "MEDIUM"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*"]
        )

    def _get_compliance_pci_profile(self) -> BanditProfile:
        """Get PCI DSS compliance specific profile."""
        return BanditProfile(
            name="compliance_pci",
            description="PCI DSS compliance security testing",
            tests=[
                "B303",  # md5
                "B304",  # des
                "B305",  # cipher
                "B324",  # hashlib_new_insecure_functions
                "B501",  # request_with_no_cert_validation
                "B502",  # ssl_with_bad_version
                "B503",  # ssl_with_bad_defaults
                "B504",  # ssl_with_no_version
                "B505",  # weak_cryptographic_key
                "B608",  # hardcoded_sql_expressions
            ],
            skips=[],
            severity=["HIGH", "MEDIUM"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*"]
        )

    def _get_web_security_profile(self) -> BanditProfile:
        """Get web security specific profile."""
        return BanditProfile(
            name="web_security",
            description="Web application security testing",
            tests=[
                "B201",  # flask_debug_true
                "B308",  # mark_safe
                "B501",  # request_with_no_cert_validation
                "B608",  # hardcoded_sql_expressions
                "B701",  # jinja2_autoescape_false
                "B702",  # use_of_mako_templates
                "B703",  # django_mark_safe
            ],
            skips=[],
            severity=["HIGH", "MEDIUM"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*"]
        )

    def _get_crypto_security_profile(self) -> BanditProfile:
        """Get cryptography security specific profile."""
        return BanditProfile(
            name="crypto_security",
            description="Cryptography security testing",
            tests=[
                "B303",  # md5
                "B304",  # des
                "B305",  # cipher
                "B324",  # hashlib_new_insecure_functions
                "B502",  # ssl_with_bad_version
                "B503",  # ssl_with_bad_defaults
                "B504",  # ssl_with_no_version
                "B505",  # weak_cryptographic_key
                "B506",  # yaml_load
                "B507",  # ssh_no_host_key_verification
            ],
            skips=[],
            severity=["HIGH", "MEDIUM"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*"]
        )

    def _get_injection_security_profile(self) -> BanditProfile:
        """Get injection security specific profile."""
        return BanditProfile(
            name="injection_security",
            description="Injection vulnerability testing",
            tests=[
                "B102",  # exec_used
                "B307",  # eval
                "B602",  # subprocess_popen_with_shell_equals_true
                "B603",  # subprocess_without_shell_equals_false
                "B604",  # any_other_function_with_shell_equals_true
                "B605",  # start_process_with_a_shell
                "B606",  # start_process_with_no_shell
                "B607",  # start_process_with_partial_path
                "B608",  # hardcoded_sql_expressions
                "B609",  # linux_commands_wildcard_injection
                "B610",  # django_extra_used
                "B611",  # django_rawsql_used
            ],
            skips=[],
            severity=["HIGH", "MEDIUM"],
            confidence=["HIGH", "MEDIUM"],
            exclude_paths=["*/tests/*"]
        )

    def _get_custom_tests(self) -> Dict[str, Dict[str, Any]]:
        """Get custom Bandit test definitions."""
        return {
            "nova_forge_api_key_exposure": {
                "description": "Detects Nova Forge API key exposure",
                "pattern": r"(nova_forge_api_key|NOVA_FORGE_API_KEY)\s*=\s*['\"][^'\"]*['\"]",
                "severity": "HIGH",
                "confidence": "HIGH",
                "cwe": "CWE-798"
            },
            "nova_forge_database_creds": {
                "description": "Detects hardcoded database credentials",
                "pattern": r"(db_password|database_password|DB_PASSWORD)\s*=\s*['\"][^'\"]*['\"]",
                "severity": "HIGH",
                "confidence": "HIGH",
                "cwe": "CWE-798"
            },
            "nova_forge_debug_mode": {
                "description": "Detects debug mode enabled in production",
                "pattern": r"DEBUG\s*=\s*True",
                "severity": "MEDIUM",
                "confidence": "HIGH",
                "cwe": "CWE-489"
            }
        }

    async def scan_project(
        self,
        target_path: Union[str, Path],
        profile_name: Optional[str] = None,
        custom_config_path: Optional[Path] = None,
        scan_options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive Bandit scan with custom profiles.

        Args:
            target_path: Path to scan
            profile_name: Security profile to use
            custom_config_path: Path to custom Bandit configuration
            scan_options: Additional scan options

        Returns:
            Dictionary containing scan results
        """
        target_path = Path(target_path)
        scan_options = scan_options or {}
        profile_name = profile_name or "nova_forge_comprehensive"

        self.logger.info(f"Starting Bandit scan of {target_path} with profile {profile_name}")

        try:
            # Prepare configuration
            config_file = await self._prepare_configuration(
                profile_name, custom_config_path, scan_options
            )

            # Execute scan
            scan_result = await self._execute_scan(target_path, config_file, scan_options)

            # Process results
            processed_results = await self._process_scan_results(scan_result)

            # Generate baseline if enabled
            baseline_data = None
            if self.config.get("generate_baseline", True):
                baseline_data = await self._generate_baseline(processed_results)

            return {
                "success": True,
                "scan_timestamp": datetime.now(timezone.utc).isoformat(),
                "target_path": str(target_path),
                "profile_used": profile_name,
                "findings": processed_results["findings"],
                "metrics": processed_results["metrics"],
                "summary": processed_results["summary"],
                "baseline": baseline_data
            }

        except Exception as e:
            self.logger.error(f"Bandit scan failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "findings": []
            }

    async def _prepare_configuration(
        self,
        profile_name: str,
        custom_config_path: Optional[Path],
        scan_options: Dict[str, Any]
    ) -> Path:
        """Prepare Bandit configuration file."""
        if custom_config_path and custom_config_path.exists():
            return custom_config_path

        if profile_name not in self.profiles:
            raise ValueError(f"Unknown profile: {profile_name}")

        profile = self.profiles[profile_name]

        # Create configuration
        config = configparser.ConfigParser()

        # Bandit settings
        config["bandit"] = {
            "exclude_dirs": ",".join(self.config["exclude_dirs"] + profile.exclude_paths),
            "tests": ",".join(profile.tests) if profile.tests else "",
            "skips": ",".join(profile.skips) if profile.skips else "",
        }

        # Add custom tests section
        if self.custom_tests:
            for test_name, test_config in self.custom_tests.items():
                section_name = f"bandit.{test_name}"
                config[section_name] = test_config

        # Write to temporary file
        temp_file = Path(tempfile.mktemp(suffix=".conf"))
        with open(temp_file, 'w') as f:
            config.write(f)

        return temp_file

    async def _execute_scan(
        self,
        target_path: Path,
        config_file: Path,
        scan_options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute Bandit scan."""
        # Build command
        cmd = ["python", "-m", "bandit"]

        # Add configuration file
        cmd.extend(["-c", str(config_file)])

        # Add format
        cmd.extend(["-f", self.config.get("format", "json")])

        # Add aggregation
        if self.config.get("aggregate"):
            cmd.extend(["-a", self.config["aggregate"]])

        # Add severity levels
        severity_levels = scan_options.get("severity", self.config.get("severity_levels", []))
        if severity_levels:
            cmd.extend(["-l", ",".join(severity_levels)])

        # Add confidence levels
        confidence_levels = scan_options.get("confidence", self.config.get("confidence_levels", []))
        if confidence_levels:
            cmd.extend(["-i", ",".join(confidence_levels)])

        # Add number of processes
        if self.config.get("number_of_processes"):
            cmd.extend(["--number", str(self.config["number_of_processes"])])

        # Add recursive flag
        if self.config.get("recursive", True):
            cmd.append("-r")

        # Add verbose flag if requested
        if scan_options.get("verbose", False):
            cmd.append("-v")

        # Add include/exclude paths
        for exclude in self.config.get("exclude_dirs", []):
            cmd.extend(["--exclude", exclude])

        for include in self.config.get("include_dirs", []):
            cmd.extend(["--include", include])

        # Target path
        cmd.append(str(target_path))

        try:
            # Execute command
            self.logger.debug(f"Running Bandit: {' '.join(cmd)}")

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=target_path.parent
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.config.get("timeout", 1800)
            )

            # Parse results
            stderr_text = stderr.decode('utf-8')

            if process.returncode in [0, 1]:  # 0 = no issues, 1 = issues found
                try:
                    if stdout:
                        results = json.loads(stdout.decode('utf-8'))
                        return {
                            "success": True,
                            "results": results,
                            "stderr": stderr_text,
                            "return_code": process.returncode
                        }
                    else:
                        return {
                            "success": True,
                            "results": {"results": [], "metrics": {}},
                            "stderr": stderr_text,
                            "return_code": process.returncode
                        }
                except json.JSONDecodeError as e:
                    return {
                        "success": False,
                        "error": f"Failed to parse Bandit output: {e}",
                        "stdout": stdout.decode('utf-8'),
                        "stderr": stderr_text
                    }
            else:
                return {
                    "success": False,
                    "error": f"Bandit failed with exit code {process.returncode}",
                    "stdout": stdout.decode('utf-8'),
                    "stderr": stderr_text
                }

        except asyncio.TimeoutError:
            return {
                "success": False,
                "error": f"Bandit scan timed out after {self.config.get('timeout', 1800)} seconds"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to execute Bandit: {e}"
            }
        finally:
            # Clean up temporary config file
            try:
                config_file.unlink()
            except:
                pass

    async def _process_scan_results(self, scan_result: Dict[str, Any]) -> Dict[str, Any]:
        """Process and enrich Bandit scan results."""
        if not scan_result.get("success"):
            return {
                "findings": [],
                "metrics": {},
                "summary": {"total_findings": 0}
            }

        results = scan_result["results"]
        findings = []

        # Process each result
        for result in results.get("results", []):
            finding = BanditFinding.from_bandit_result(result)
            finding_dict = asdict(finding)

            # Add enrichment data
            finding_dict["compliance_frameworks"] = self._get_compliance_frameworks(finding)
            finding_dict["remediation_suggestions"] = self._get_remediation_suggestions(finding)
            finding_dict["business_impact"] = self._assess_business_impact(finding)

            findings.append(finding_dict)

        # Generate metrics
        metrics = self._generate_metrics(findings, results)

        # Generate summary
        summary = self._generate_summary(findings, results)

        return {
            "findings": findings,
            "metrics": metrics,
            "summary": summary
        }

    def _get_compliance_frameworks(self, finding: BanditFinding) -> List[str]:
        """Get applicable compliance frameworks for a finding."""
        frameworks = []

        # Map test IDs to compliance frameworks
        framework_mapping = {
            # SOX
            "B102": ["SOX"],  # exec_used
            "B201": ["SOX"],  # flask_debug_true
            "B307": ["SOX"],  # eval
            "B608": ["SOX"],  # hardcoded_sql_expressions

            # GDPR
            "B303": ["GDPR"],  # md5
            "B304": ["GDPR"],  # des
            "B305": ["GDPR"],  # cipher
            "B501": ["GDPR"],  # request_with_no_cert_validation
            "B502": ["GDPR"],  # ssl_with_bad_version

            # HIPAA
            "B303": ["HIPAA"],  # md5
            "B304": ["HIPAA"],  # des
            "B305": ["HIPAA"],  # cipher
            "B501": ["HIPAA"],  # request_with_no_cert_validation
            "B502": ["HIPAA"],  # ssl_with_bad_version

            # PCI DSS
            "B303": ["PCI_DSS"],  # md5
            "B304": ["PCI_DSS"],  # des
            "B305": ["PCI_DSS"],  # cipher
            "B501": ["PCI_DSS"],  # request_with_no_cert_validation
            "B502": ["PCI_DSS"],  # ssl_with_bad_version
            "B608": ["PCI_DSS"],  # hardcoded_sql_expressions
        }

        test_frameworks = framework_mapping.get(finding.test_id, [])
        frameworks.extend(test_frameworks)

        return list(set(frameworks))

    def _get_remediation_suggestions(self, finding: BanditFinding) -> List[str]:
        """Get remediation suggestions for a finding."""
        suggestions = []

        remediation_mapping = {
            "B102": ["Replace exec() with safer alternatives", "Use importlib for dynamic imports"],
            "B201": ["Disable debug mode in production", "Use environment variables for debug settings"],
            "B301": ["Use safer serialization formats like JSON", "Validate pickle data sources"],
            "B303": ["Use SHA-256 or stronger hash algorithms", "Implement proper salt for password hashing"],
            "B304": ["Use AES encryption instead of DES", "Implement proper key management"],
            "B305": ["Use modern cipher modes (GCM, CBC)", "Implement proper IV generation"],
            "B307": ["Replace eval() with ast.literal_eval()", "Use safer parsing methods"],
            "B308": ["Use Django's escape() function", "Implement proper output encoding"],
            "B501": ["Enable SSL certificate verification", "Use proper SSL context"],
            "B502": ["Use TLS 1.2 or higher", "Update SSL configuration"],
            "B506": ["Use yaml.safe_load() instead of yaml.load()", "Implement input validation"],
            "B608": ["Use parameterized queries", "Implement proper input sanitization"],
            "B701": ["Enable Jinja2 autoescape", "Use Django's safe template rendering"],
        }

        test_suggestions = remediation_mapping.get(finding.test_id, [])
        suggestions.extend(test_suggestions)

        # Add generic suggestions based on severity
        if finding.issue_severity == "HIGH":
            suggestions.append("This is a high-severity issue that should be fixed immediately")
        elif finding.issue_severity == "MEDIUM":
            suggestions.append("This issue should be reviewed and addressed in the next release")

        return suggestions

    def _assess_business_impact(self, finding: BanditFinding) -> str:
        """Assess business impact of a finding."""
        high_impact_tests = [
            "B102",  # exec_used
            "B301",  # pickle
            "B307",  # eval
            "B501",  # request_with_no_cert_validation
            "B502",  # ssl_with_bad_version
            "B608",  # hardcoded_sql_expressions
        ]

        medium_impact_tests = [
            "B201",  # flask_debug_true
            "B303",  # md5
            "B304",  # des
            "B305",  # cipher
            "B506",  # yaml_load
        ]

        if finding.test_id in high_impact_tests:
            return "HIGH - Could lead to data breach or system compromise"
        elif finding.test_id in medium_impact_tests:
            return "MEDIUM - Could lead to information disclosure or service disruption"
        else:
            return "LOW - Potential security weakness"

    def _generate_metrics(
        self,
        findings: List[Dict[str, Any]],
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate scan metrics."""
        metrics = {
            "total_findings": len(findings),
            "files_scanned": len(results.get("metrics", {}).get("files", [])),
            "lines_scanned": results.get("metrics", {}).get("lines_of_code", 0),
        }

        # Count by severity
        severity_counts = {}
        for finding in findings:
            severity = finding.get("issue_severity", "UNDEFINED")
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        metrics["severity_counts"] = severity_counts

        # Count by confidence
        confidence_counts = {}
        for finding in findings:
            confidence = finding.get("issue_confidence", "UNDEFINED")
            confidence_counts[confidence] = confidence_counts.get(confidence, 0) + 1

        metrics["confidence_counts"] = confidence_counts

        # Count by test category
        test_counts = {}
        for finding in findings:
            test_id = finding.get("test_id", "UNKNOWN")
            test_counts[test_id] = test_counts.get(test_id, 0) + 1

        metrics["test_counts"] = test_counts

        # Count by compliance framework
        compliance_counts = {}
        for finding in findings:
            frameworks = finding.get("compliance_frameworks", [])
            for framework in frameworks:
                compliance_counts[framework] = compliance_counts.get(framework, 0) + 1

        metrics["compliance_counts"] = compliance_counts

        return metrics

    def _generate_summary(
        self,
        findings: List[Dict[str, Any]],
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate scan summary."""
        high_findings = [f for f in findings if f.get("issue_severity") == "HIGH"]
        medium_findings = [f for f in findings if f.get("issue_severity") == "MEDIUM"]

        return {
            "total_findings": len(findings),
            "high_severity": len(high_findings),
            "medium_severity": len(medium_findings),
            "files_with_issues": len(set(f.get("filename", "") for f in findings)),
            "most_common_issues": self._get_most_common_issues(findings),
            "compliance_summary": self._get_compliance_summary(findings)
        }

    def _get_most_common_issues(self, findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Get most common issue types."""
        test_counts = {}
        for finding in findings:
            test_id = finding.get("test_id", "UNKNOWN")
            test_name = finding.get("test_name", "Unknown Test")

            if test_id not in test_counts:
                test_counts[test_id] = {"test_id": test_id, "test_name": test_name, "count": 0}
            test_counts[test_id]["count"] += 1

        return sorted(test_counts.values(), key=lambda x: x["count"], reverse=True)[:5]

    def _get_compliance_summary(self, findings: List[Dict[str, Any]]) -> Dict[str, int]:
        """Get compliance framework summary."""
        compliance_counts = {}
        for finding in findings:
            frameworks = finding.get("compliance_frameworks", [])
            for framework in frameworks:
                compliance_counts[framework] = compliance_counts.get(framework, 0) + 1

        return compliance_counts

    async def _generate_baseline(self, processed_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate baseline data for progressive scanning."""
        findings = processed_results["findings"]

        # Create baseline with fingerprints
        baseline = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_findings": len(findings),
            "fingerprints": [],
            "file_hashes": {}
        }

        for finding in findings:
            fingerprint = {
                "test_id": finding.get("test_id"),
                "filename": finding.get("filename"),
                "line_number": finding.get("line_number"),
                "issue_text": finding.get("issue_text"),
                "hash": finding.get("fingerprint", "")
            }
            baseline["fingerprints"].append(fingerprint)

        return baseline

    def get_available_profiles(self) -> List[str]:
        """Get list of available security profiles."""
        return list(self.profiles.keys())

    def get_profile_info(self, profile_name: str) -> Dict[str, Any]:
        """Get information about a specific profile."""
        if profile_name not in self.profiles:
            return {}

        profile = self.profiles[profile_name]
        return {
            "name": profile.name,
            "description": profile.description,
            "test_count": len(profile.tests),
            "tests": profile.tests,
            "skips": profile.skips,
            "severity": profile.severity,
            "confidence": profile.confidence
        }


# CLI Interface
async def main():
    """Main CLI interface for Bandit integration."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Bandit Integration")
    parser.add_argument("target", help="Path to scan")
    parser.add_argument("--profile", default="nova_forge_comprehensive",
                       help="Security profile to use")
    parser.add_argument("--config", help="Path to custom Bandit configuration")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--list-profiles", action="store_true",
                       help="List available security profiles")
    parser.add_argument("--profile-info", help="Get information about a profile")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Initialize scanner
    scanner = BanditIntegration()

    # Handle list profiles
    if args.list_profiles:
        profiles = scanner.get_available_profiles()
        print("Available security profiles:")
        for profile in profiles:
            print(f"  - {profile}")
        return

    # Handle profile info
    if args.profile_info:
        info = scanner.get_profile_info(args.profile_info)
        if info:
            print(json.dumps(info, indent=2))
        else:
            print(f"Profile not found: {args.profile_info}")
        return

    # Run scan
    custom_config_path = Path(args.config) if args.config else None
    results = await scanner.scan_project(
        args.target,
        profile_name=args.profile,
        custom_config_path=custom_config_path,
        scan_options={"verbose": args.verbose}
    )

    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        print(f"Results saved to {args.output}")
    else:
        print(json.dumps(results, indent=2, default=str))

    # Print summary
    if results["success"]:
        summary = results["summary"]
        print(f"\nScan Summary:")
        print(f"Total findings: {summary['total_findings']}")
        print(f"High severity: {summary['high_severity']}")
        print(f"Medium severity: {summary['medium_severity']}")
        print(f"Files with issues: {summary['files_with_issues']}")
    else:
        print(f"Scan failed: {results.get('error', 'Unknown error')}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())