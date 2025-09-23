"""
Advanced Semgrep Integration for Nova Forge Security Scanning

This module provides comprehensive Semgrep integration with custom rules,
advanced pattern matching, and Nova Forge specific security policies.
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
import time
import yaml
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
import aiofiles


@dataclass
class SemgrepRule:
    """Represents a custom Semgrep security rule."""
    id: str
    message: str
    languages: List[str]
    severity: str
    patterns: List[str]
    pattern_either: Optional[List[str]] = None
    pattern_not: Optional[List[str]] = None
    metadata: Dict[str, Any] = None
    fix: Optional[str] = None
    paths: Optional[Dict[str, List[str]]] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class SemgrepFinding:
    """Represents a Semgrep finding."""
    id: str
    rule_id: str
    path: str
    start_line: int
    end_line: int
    start_col: int
    end_col: int
    message: str
    severity: str
    match_text: str
    metadata: Dict[str, Any]
    fix: Optional[str] = None

    @classmethod
    def from_semgrep_result(cls, result: Dict[str, Any]) -> "SemgrepFinding":
        """Create SemgrepFinding from Semgrep JSON result."""
        return cls(
            id=result.get("fingerprint", ""),
            rule_id=result.get("check_id", ""),
            path=result.get("path", ""),
            start_line=result.get("start", {}).get("line", 0),
            end_line=result.get("end", {}).get("line", 0),
            start_col=result.get("start", {}).get("col", 0),
            end_col=result.get("end", {}).get("col", 0),
            message=result.get("extra", {}).get("message", ""),
            severity=result.get("extra", {}).get("severity", "INFO"),
            match_text=result.get("extra", {}).get("lines", ""),
            metadata=result.get("extra", {}).get("metadata", {}),
            fix=result.get("extra", {}).get("fix")
        )


class SemgrepIntegration:
    """
    Advanced Semgrep integration for Nova Forge security scanning.

    Provides custom rule management, advanced pattern matching,
    and integration with Nova Forge security policies.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Semgrep integration."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Custom rules storage
        self.custom_rules: List[SemgrepRule] = []
        self.rule_sets = {
            "nova_forge_security": self._get_nova_forge_security_rules(),
            "compliance_soc": self._get_compliance_soc_rules(),
            "compliance_gdpr": self._get_compliance_gdpr_rules(),
            "compliance_hipaa": self._get_compliance_hipaa_rules(),
            "compliance_pci": self._get_compliance_pci_rules(),
            "authentication": self._get_authentication_rules(),
            "encryption": self._get_encryption_rules(),
            "input_validation": self._get_input_validation_rules(),
            "secret_detection": self._get_secret_detection_rules(),
        }

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default Semgrep configuration."""
        return {
            "timeout": 3600,
            "max_memory_mb": 4096,
            "max_target_bytes": 100_000_000,  # 100MB
            "exclude_paths": [
                "*.git*",
                "node_modules",
                "__pycache__",
                "*.pyc",
                "*.log",
                "*.tmp",
                "test*",
                "*test*",
                "tests"
            ],
            "include_paths": [],
            "severity_levels": ["ERROR", "WARNING", "INFO"],
            "output_format": "json",
            "enable_metrics": True,
            "enable_fix_suggestions": True,
            "parallel_jobs": 4,
            "use_git_ignore": True,
            "baseline_ref": None  # Git ref for baseline scanning
        }

    def _get_nova_forge_security_rules(self) -> List[SemgrepRule]:
        """Get Nova Forge specific security rules."""
        return [
            SemgrepRule(
                id="nova-forge.security.hardcoded-secrets",
                message="Hardcoded secret detected in Nova Forge component",
                languages=["python", "javascript", "typescript", "go"],
                severity="ERROR",
                patterns=[
                    "$KEY = \"...$SECRET...\"",
                    "$KEY = '...$SECRET...'",
                    "password=\"...\"",
                    "password='...'",
                    "secret=\"...\"",
                    "secret='...'",
                    "token=\"...\"",
                    "token='...'",
                    "api_key=\"...\"",
                    "api_key='...'"
                ],
                metadata={
                    "cwe": "CWE-798: Use of Hard-coded Credentials",
                    "owasp": "A02:2021 – Cryptographic Failures",
                    "category": "security",
                    "confidence": "HIGH",
                    "impact": "HIGH",
                    "likelihood": "HIGH",
                    "subcategory": ["secrets"]
                },
                fix="Use environment variables or secure secret management"
            ),

            SemgrepRule(
                id="nova-forge.security.sql-injection",
                message="Potential SQL injection vulnerability in Nova Forge",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "cursor.execute(f\"...{$VAR}...\")",
                    "cursor.execute(\"...\" + $VAR + \"...\")",
                    "cursor.execute(\"...%s...\" % $VAR)",
                    "query = f\"...{$VAR}...\"",
                    "query = \"...\" + $VAR + \"...\"",
                    "db.query(f\"...{$VAR}...\")",
                    "session.execute(f\"...{$VAR}...\")"
                ],
                pattern_not=[
                    "cursor.execute(\"...\", ($VAR,))",
                    "cursor.execute(\"...\", [$VAR])",
                    "cursor.execute(\"...\", {\"param\": $VAR})"
                ],
                metadata={
                    "cwe": "CWE-89: SQL Injection",
                    "owasp": "A03:2021 – Injection",
                    "category": "security",
                    "confidence": "HIGH",
                    "impact": "HIGH",
                    "likelihood": "MEDIUM"
                },
                fix="Use parameterized queries or ORM methods"
            ),

            SemgrepRule(
                id="nova-forge.security.xss-vulnerability",
                message="Potential XSS vulnerability in Nova Forge web components",
                languages=["javascript", "typescript", "python"],
                severity="WARNING",
                patterns=[
                    "innerHTML = $VAR",
                    "outerHTML = $VAR",
                    "document.write($VAR)",
                    "eval($VAR)",
                    "render_template_string($VAR)"
                ],
                metadata={
                    "cwe": "CWE-79: Cross-site Scripting (XSS)",
                    "owasp": "A03:2021 – Injection",
                    "category": "security",
                    "confidence": "MEDIUM",
                    "impact": "HIGH",
                    "likelihood": "MEDIUM"
                },
                fix="Sanitize user input and use safe rendering methods"
            ),

            SemgrepRule(
                id="nova-forge.security.insecure-random",
                message="Insecure random number generation in Nova Forge",
                languages=["python", "javascript", "typescript"],
                severity="WARNING",
                patterns=[
                    "random.random()",
                    "Math.random()",
                    "random.choice(...)",
                    "random.randint(...)"
                ],
                metadata={
                    "cwe": "CWE-338: Use of Cryptographically Weak PRNG",
                    "owasp": "A02:2021 – Cryptographic Failures",
                    "category": "security",
                    "confidence": "MEDIUM",
                    "impact": "MEDIUM",
                    "likelihood": "HIGH"
                },
                fix="Use cryptographically secure random generators"
            ),

            SemgrepRule(
                id="nova-forge.security.path-traversal",
                message="Potential path traversal vulnerability in Nova Forge",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "open($VAR)",
                    "file($VAR)",
                    "fs.readFile($VAR)",
                    "fs.writeFile($VAR)",
                    "Path($VAR)"
                ],
                pattern_either=[
                    "$VAR = request.args.get(...)",
                    "$VAR = request.form.get(...)",
                    "$VAR = request.json.get(...)",
                    "$VAR = req.query[...]",
                    "$VAR = req.body[...]",
                    "$VAR = req.params[...]"
                ],
                metadata={
                    "cwe": "CWE-22: Path Traversal",
                    "owasp": "A01:2021 – Broken Access Control",
                    "category": "security",
                    "confidence": "HIGH",
                    "impact": "HIGH",
                    "likelihood": "MEDIUM"
                },
                fix="Validate and sanitize file paths, use allow-lists"
            )
        ]

    def _get_compliance_soc_rules(self) -> List[SemgrepRule]:
        """Get SOX compliance specific rules."""
        return [
            SemgrepRule(
                id="nova-forge.sox.logging-missing",
                message="SOX Compliance: Missing audit logging for financial operations",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "def calculate_financial_...",
                    "def process_payment_...",
                    "def update_balance_...",
                    "def transfer_funds_..."
                ],
                pattern_not=[
                    "audit_logger.log(...)",
                    "logger.audit(...)",
                    "log_audit_event(...)"
                ],
                metadata={
                    "compliance": "SOX",
                    "category": "audit",
                    "confidence": "HIGH",
                    "impact": "HIGH"
                },
                fix="Add comprehensive audit logging for financial operations"
            ),

            SemgrepRule(
                id="nova-forge.sox.data-integrity",
                message="SOX Compliance: Potential data integrity issue",
                languages=["python", "javascript", "typescript"],
                severity="WARNING",
                patterns=[
                    "UPDATE financial_records SET ...",
                    "DELETE FROM financial_records ...",
                    "financial_data[$KEY] = $VAL"
                ],
                pattern_not=[
                    "WHERE created_by = current_user",
                    "WHERE user_id = $USER_ID",
                    "check_authorization(...)"
                ],
                metadata={
                    "compliance": "SOX",
                    "category": "data_integrity",
                    "confidence": "MEDIUM",
                    "impact": "HIGH"
                },
                fix="Implement proper authorization checks and data validation"
            )
        ]

    def _get_compliance_gdpr_rules(self) -> List[SemgrepRule]:
        """Get GDPR compliance specific rules."""
        return [
            SemgrepRule(
                id="nova-forge.gdpr.pii-collection",
                message="GDPR Compliance: PII collection without consent tracking",
                languages=["python", "javascript", "typescript"],
                severity="WARNING",
                patterns=[
                    "email = request...",
                    "phone = request...",
                    "address = request...",
                    "personal_data = request..."
                ],
                pattern_not=[
                    "consent.check(...)",
                    "privacy_consent(...)",
                    "gdpr_consent(...)"
                ],
                metadata={
                    "compliance": "GDPR",
                    "category": "privacy",
                    "confidence": "MEDIUM",
                    "impact": "HIGH"
                },
                fix="Implement consent tracking for PII collection"
            ),

            SemgrepRule(
                id="nova-forge.gdpr.data-retention",
                message="GDPR Compliance: Missing data retention policy",
                languages=["python", "javascript", "typescript"],
                severity="INFO",
                patterns=[
                    "CREATE TABLE ... personal_info",
                    "personal_data.save(...)",
                    "user_profile.update(...)"
                ],
                pattern_not=[
                    "retention_policy",
                    "delete_after",
                    "expiry_date"
                ],
                metadata={
                    "compliance": "GDPR",
                    "category": "data_retention",
                    "confidence": "LOW",
                    "impact": "MEDIUM"
                },
                fix="Implement data retention policies and automatic deletion"
            )
        ]

    def _get_compliance_hipaa_rules(self) -> List[SemgrepRule]:
        """Get HIPAA compliance specific rules."""
        return [
            SemgrepRule(
                id="nova-forge.hipaa.phi-logging",
                message="HIPAA Compliance: PHI in log statements",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "logger.info(f\"...{patient_id}...\")",
                    "logger.debug(f\"...{medical_record}...\")",
                    "console.log(`...${patient_data}...`)",
                    "print(f\"...{health_info}...\")"
                ],
                metadata={
                    "compliance": "HIPAA",
                    "category": "privacy",
                    "confidence": "HIGH",
                    "impact": "HIGH"
                },
                fix="Remove PHI from log statements or use secure logging"
            ),

            SemgrepRule(
                id="nova-forge.hipaa.encryption-required",
                message="HIPAA Compliance: PHI transmission without encryption",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "requests.get($URL, data=medical_data)",
                    "requests.post($URL, json=patient_info)",
                    "http.request($URL, health_record)"
                ],
                pattern_not=[
                    "https://...",
                    "ssl_context",
                    "verify=True"
                ],
                metadata={
                    "compliance": "HIPAA",
                    "category": "encryption",
                    "confidence": "HIGH",
                    "impact": "HIGH"
                },
                fix="Use HTTPS and proper encryption for PHI transmission"
            )
        ]

    def _get_compliance_pci_rules(self) -> List[SemgrepRule]:
        """Get PCI DSS compliance specific rules."""
        return [
            SemgrepRule(
                id="nova-forge.pci.card-data-storage",
                message="PCI DSS: Prohibited card data storage",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "card_number = ...",
                    "credit_card = ...",
                    "cvv = ...",
                    "expiry_date = ...",
                    "cardholder_name = ..."
                ],
                pattern_either=[
                    "database.save(...)",
                    "file.write(...)",
                    "localStorage.setItem(...)",
                    "sessionStorage.setItem(...)"
                ],
                metadata={
                    "compliance": "PCI_DSS",
                    "category": "data_protection",
                    "confidence": "HIGH",
                    "impact": "HIGH"
                },
                fix="Use tokenization and never store sensitive card data"
            )
        ]

    def _get_authentication_rules(self) -> List[SemgrepRule]:
        """Get authentication security rules."""
        return [
            SemgrepRule(
                id="nova-forge.auth.weak-password-check",
                message="Weak password validation in authentication",
                languages=["python", "javascript", "typescript"],
                severity="WARNING",
                patterns=[
                    "if len(password) < 8:",
                    "if password.length < 8",
                    "password == \"admin\"",
                    "password == \"password\""
                ],
                metadata={
                    "category": "authentication",
                    "confidence": "HIGH",
                    "impact": "MEDIUM"
                },
                fix="Implement strong password policies"
            ),

            SemgrepRule(
                id="nova-forge.auth.session-fixation",
                message="Potential session fixation vulnerability",
                languages=["python", "javascript", "typescript"],
                severity="WARNING",
                patterns=[
                    "session_id = request.cookies.get('session')",
                    "sessionId = req.cookies.session"
                ],
                pattern_not=[
                    "session.regenerate(...)",
                    "new_session_id(...)",
                    "regenerate_session(...)"
                ],
                metadata={
                    "cwe": "CWE-384: Session Fixation",
                    "category": "authentication",
                    "confidence": "MEDIUM",
                    "impact": "HIGH"
                },
                fix="Regenerate session IDs after authentication"
            )
        ]

    def _get_encryption_rules(self) -> List[SemgrepRule]:
        """Get encryption security rules."""
        return [
            SemgrepRule(
                id="nova-forge.crypto.weak-algorithms",
                message="Weak cryptographic algorithm detected",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "hashlib.md5(...)",
                    "hashlib.sha1(...)",
                    "crypto.createHash('md5')",
                    "crypto.createHash('sha1')",
                    "DES.new(...)",
                    "RC4.new(...)"
                ],
                metadata={
                    "cwe": "CWE-327: Use of Broken Cryptographic Algorithm",
                    "category": "cryptography",
                    "confidence": "HIGH",
                    "impact": "HIGH"
                },
                fix="Use strong cryptographic algorithms (SHA-256, AES, etc.)"
            ),

            SemgrepRule(
                id="nova-forge.crypto.insecure-tls",
                message="Insecure TLS configuration",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "ssl.PROTOCOL_TLSv1",
                    "ssl.PROTOCOL_SSLv3",
                    "secureProtocol: 'TLSv1'",
                    "verify: false",
                    "rejectUnauthorized: false"
                ],
                metadata={
                    "cwe": "CWE-326: Inadequate Encryption Strength",
                    "category": "cryptography",
                    "confidence": "HIGH",
                    "impact": "HIGH"
                },
                fix="Use TLS 1.2+ and enable certificate verification"
            )
        ]

    def _get_input_validation_rules(self) -> List[SemgrepRule]:
        """Get input validation security rules."""
        return [
            SemgrepRule(
                id="nova-forge.validation.missing-sanitization",
                message="Missing input validation and sanitization",
                languages=["python", "javascript", "typescript"],
                severity="WARNING",
                patterns=[
                    "$VAR = request.args.get(...)",
                    "$VAR = request.form.get(...)",
                    "$VAR = req.query[...]",
                    "$VAR = req.body[...]"
                ],
                pattern_not=[
                    "validate(...)",
                    "sanitize(...)",
                    "escape(...)",
                    "clean(...)"
                ],
                metadata={
                    "cwe": "CWE-20: Improper Input Validation",
                    "category": "input_validation",
                    "confidence": "MEDIUM",
                    "impact": "MEDIUM"
                },
                fix="Validate and sanitize all user input"
            )
        ]

    def _get_secret_detection_rules(self) -> List[SemgrepRule]:
        """Get secret detection rules."""
        return [
            SemgrepRule(
                id="nova-forge.secrets.aws-access-key",
                message="AWS Access Key detected",
                languages=["python", "javascript", "typescript", "yaml", "json"],
                severity="ERROR",
                patterns=[
                    "AKIA[0-9A-Z]{16}",
                    "aws_access_key_id = \"AKIA...\""
                ],
                metadata={
                    "category": "secrets",
                    "confidence": "HIGH",
                    "impact": "HIGH",
                    "secret_type": "aws_access_key"
                },
                fix="Use IAM roles or environment variables"
            ),

            SemgrepRule(
                id="nova-forge.secrets.github-token",
                message="GitHub token detected",
                languages=["python", "javascript", "typescript", "yaml", "json"],
                severity="ERROR",
                patterns=[
                    "ghp_[0-9a-zA-Z]{36}",
                    "github_token = \"ghp_...\""
                ],
                metadata={
                    "category": "secrets",
                    "confidence": "HIGH",
                    "impact": "HIGH",
                    "secret_type": "github_token"
                },
                fix="Use GitHub Apps or environment variables"
            ),

            SemgrepRule(
                id="nova-forge.secrets.jwt-secret",
                message="JWT secret in code",
                languages=["python", "javascript", "typescript"],
                severity="ERROR",
                patterns=[
                    "jwt_secret = \"...\"",
                    "JWT_SECRET = \"...\"",
                    "secret_key = \"...\""
                ],
                metadata={
                    "category": "secrets",
                    "confidence": "HIGH",
                    "impact": "HIGH",
                    "secret_type": "jwt_secret"
                },
                fix="Use environment variables or secure key management"
            )
        ]

    async def scan_project(
        self,
        target_path: Union[str, Path],
        rule_sets: Optional[List[str]] = None,
        custom_rules_path: Optional[Path] = None,
        scan_options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive Semgrep scan with custom rules.

        Args:
            target_path: Path to scan
            rule_sets: List of rule sets to use
            custom_rules_path: Path to custom rules file
            scan_options: Additional scan options

        Returns:
            Dictionary containing scan results
        """
        target_path = Path(target_path)
        scan_options = scan_options or {}
        rule_sets = rule_sets or ["nova_forge_security"]

        self.logger.info(f"Starting Semgrep scan of {target_path}")

        try:
            # Prepare rules configuration
            rules_config = await self._prepare_rules_config(rule_sets, custom_rules_path)

            # Execute scan
            scan_result = await self._execute_scan(target_path, rules_config, scan_options)

            # Process results
            processed_results = await self._process_scan_results(scan_result)

            return {
                "success": True,
                "scan_timestamp": datetime.now(timezone.utc).isoformat(),
                "target_path": str(target_path),
                "rule_sets_used": rule_sets,
                "findings": processed_results["findings"],
                "metrics": processed_results["metrics"],
                "summary": processed_results["summary"]
            }

        except Exception as e:
            self.logger.error(f"Semgrep scan failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "findings": []
            }

    async def _prepare_rules_config(
        self,
        rule_sets: List[str],
        custom_rules_path: Optional[Path]
    ) -> Path:
        """Prepare Semgrep rules configuration file."""
        all_rules = []

        # Add selected rule sets
        for rule_set_name in rule_sets:
            if rule_set_name in self.rule_sets:
                all_rules.extend(self.rule_sets[rule_set_name])
            else:
                self.logger.warning(f"Unknown rule set: {rule_set_name}")

        # Add custom rules if provided
        if custom_rules_path and custom_rules_path.exists():
            try:
                async with aiofiles.open(custom_rules_path, 'r') as f:
                    custom_rules_data = yaml.safe_load(await f.read())
                    if isinstance(custom_rules_data, dict) and "rules" in custom_rules_data:
                        for rule_data in custom_rules_data["rules"]:
                            custom_rule = SemgrepRule(**rule_data)
                            all_rules.append(custom_rule)
            except Exception as e:
                self.logger.warning(f"Failed to load custom rules: {e}")

        # Convert rules to Semgrep YAML format
        semgrep_config = {
            "rules": []
        }

        for rule in all_rules:
            rule_config = {
                "id": rule.id,
                "message": rule.message,
                "languages": rule.languages,
                "severity": rule.severity,
                "patterns": rule.patterns
            }

            if rule.pattern_either:
                rule_config["pattern-either"] = rule.pattern_either

            if rule.pattern_not:
                rule_config["pattern-not"] = rule.pattern_not

            if rule.metadata:
                rule_config["metadata"] = rule.metadata

            if rule.fix:
                rule_config["fix"] = rule.fix

            if rule.paths:
                rule_config["paths"] = rule.paths

            semgrep_config["rules"].append(rule_config)

        # Write to temporary file
        temp_file = Path(tempfile.mktemp(suffix=".yaml"))
        async with aiofiles.open(temp_file, 'w') as f:
            await f.write(yaml.dump(semgrep_config, default_flow_style=False))

        return temp_file

    async def _execute_scan(
        self,
        target_path: Path,
        rules_config: Path,
        scan_options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute Semgrep scan."""
        # Build command
        cmd = ["semgrep", "--config", str(rules_config), "--json", "--quiet"]

        # Add timeout
        if self.config.get("timeout"):
            cmd.extend(["--timeout", str(self.config["timeout"])])

        # Add memory limit
        if self.config.get("max_memory_mb"):
            cmd.extend(["--max-memory", str(self.config["max_memory_mb"])])

        # Add target size limit
        if self.config.get("max_target_bytes"):
            cmd.extend(["--max-target-bytes", str(self.config["max_target_bytes"])])

        # Add parallel jobs
        if self.config.get("parallel_jobs"):
            cmd.extend(["--jobs", str(self.config["parallel_jobs"])])

        # Add exclude patterns
        for exclude in self.config.get("exclude_paths", []):
            cmd.extend(["--exclude", exclude])

        # Add include patterns
        for include in self.config.get("include_paths", []):
            cmd.extend(["--include", include])

        # Use .gitignore
        if self.config.get("use_git_ignore", True):
            cmd.append("--use-git-ignore")

        # Baseline scanning
        if self.config.get("baseline_ref"):
            cmd.extend(["--baseline-ref", self.config["baseline_ref"]])

        # Enable metrics
        if self.config.get("enable_metrics", True):
            cmd.append("--metrics")

        # Target path
        cmd.append(str(target_path))

        try:
            # Execute command
            self.logger.debug(f"Running Semgrep: {' '.join(cmd)}")

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=target_path.parent
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.config.get("timeout", 3600)
            )

            # Parse results
            if process.returncode == 0:
                try:
                    results = json.loads(stdout.decode('utf-8'))
                    return {
                        "success": True,
                        "results": results,
                        "stderr": stderr.decode('utf-8')
                    }
                except json.JSONDecodeError as e:
                    return {
                        "success": False,
                        "error": f"Failed to parse Semgrep output: {e}",
                        "stdout": stdout.decode('utf-8'),
                        "stderr": stderr.decode('utf-8')
                    }
            else:
                return {
                    "success": False,
                    "error": f"Semgrep failed with exit code {process.returncode}",
                    "stdout": stdout.decode('utf-8'),
                    "stderr": stderr.decode('utf-8')
                }

        except asyncio.TimeoutError:
            return {
                "success": False,
                "error": f"Semgrep scan timed out after {self.config.get('timeout', 3600)} seconds"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to execute Semgrep: {e}"
            }
        finally:
            # Clean up temporary rules file
            try:
                rules_config.unlink()
            except:
                pass

    async def _process_scan_results(self, scan_result: Dict[str, Any]) -> Dict[str, Any]:
        """Process and enrich Semgrep scan results."""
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
            finding = SemgrepFinding.from_semgrep_result(result)
            findings.append(asdict(finding))

        # Generate metrics
        metrics = self._generate_metrics(findings, results)

        # Generate summary
        summary = self._generate_summary(findings, results)

        return {
            "findings": findings,
            "metrics": metrics,
            "summary": summary
        }

    def _generate_metrics(
        self,
        findings: List[Dict[str, Any]],
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate scan metrics."""
        metrics = {
            "total_findings": len(findings),
            "scan_time": results.get("time", {}).get("total_time", 0),
            "files_scanned": results.get("stats", {}).get("total_files", 0),
            "lines_scanned": results.get("stats", {}).get("total_lines", 0)
        }

        # Count by severity
        severity_counts = {}
        for finding in findings:
            severity = finding.get("severity", "INFO").upper()
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        metrics["severity_counts"] = severity_counts

        # Count by rule category
        category_counts = {}
        for finding in findings:
            metadata = finding.get("metadata", {})
            category = metadata.get("category", "unknown")
            category_counts[category] = category_counts.get(category, 0) + 1

        metrics["category_counts"] = category_counts

        # Count by compliance framework
        compliance_counts = {}
        for finding in findings:
            metadata = finding.get("metadata", {})
            compliance = metadata.get("compliance")
            if compliance:
                compliance_counts[compliance] = compliance_counts.get(compliance, 0) + 1

        metrics["compliance_counts"] = compliance_counts

        return metrics

    def _generate_summary(
        self,
        findings: List[Dict[str, Any]],
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate scan summary."""
        critical_findings = [f for f in findings if f.get("severity", "").upper() == "ERROR"]
        high_findings = [f for f in findings if f.get("severity", "").upper() == "WARNING"]

        return {
            "total_findings": len(findings),
            "critical_findings": len(critical_findings),
            "high_findings": len(high_findings),
            "scan_duration": results.get("time", {}).get("total_time", 0),
            "files_with_issues": len(set(f.get("path", "") for f in findings)),
            "top_categories": self._get_top_categories(findings),
            "compliance_issues": self._get_compliance_issues(findings)
        }

    def _get_top_categories(self, findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Get top issue categories."""
        category_counts = {}
        for finding in findings:
            metadata = finding.get("metadata", {})
            category = metadata.get("category", "unknown")
            category_counts[category] = category_counts.get(category, 0) + 1

        return [
            {"category": cat, "count": count}
            for cat, count in sorted(category_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        ]

    def _get_compliance_issues(self, findings: List[Dict[str, Any]]) -> Dict[str, int]:
        """Get compliance framework issue counts."""
        compliance_counts = {}
        for finding in findings:
            metadata = finding.get("metadata", {})
            compliance = metadata.get("compliance")
            if compliance:
                compliance_counts[compliance] = compliance_counts.get(compliance, 0) + 1

        return compliance_counts

    async def create_custom_rules_file(
        self,
        rules: List[SemgrepRule],
        output_path: Path
    ) -> bool:
        """Create a custom rules file from SemgrepRule objects."""
        try:
            rules_config = {
                "rules": [asdict(rule) for rule in rules]
            }

            async with aiofiles.open(output_path, 'w') as f:
                await f.write(yaml.dump(rules_config, default_flow_style=False))

            self.logger.info(f"Created custom rules file: {output_path}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to create custom rules file: {e}")
            return False

    def get_available_rule_sets(self) -> List[str]:
        """Get list of available rule sets."""
        return list(self.rule_sets.keys())

    def get_rule_set_info(self, rule_set_name: str) -> Dict[str, Any]:
        """Get information about a specific rule set."""
        if rule_set_name not in self.rule_sets:
            return {}

        rules = self.rule_sets[rule_set_name]
        return {
            "name": rule_set_name,
            "rule_count": len(rules),
            "languages": list(set().union(*[rule.languages for rule in rules])),
            "categories": list(set(rule.metadata.get("category", "unknown") for rule in rules if rule.metadata)),
            "rules": [
                {
                    "id": rule.id,
                    "message": rule.message,
                    "severity": rule.severity,
                    "languages": rule.languages
                }
                for rule in rules
            ]
        }


# CLI Interface
async def main():
    """Main CLI interface for Semgrep integration."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Semgrep Integration")
    parser.add_argument("target", help="Path to scan")
    parser.add_argument("--rule-sets", nargs="*",
                       default=["nova_forge_security"],
                       help="Rule sets to use")
    parser.add_argument("--custom-rules", help="Path to custom rules file")
    parser.add_argument("--output", help="Output file for results")
    parser.add_argument("--list-rule-sets", action="store_true",
                       help="List available rule sets")
    parser.add_argument("--rule-set-info", help="Get information about a rule set")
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
    scanner = SemgrepIntegration()

    # Handle list rule sets
    if args.list_rule_sets:
        rule_sets = scanner.get_available_rule_sets()
        print("Available rule sets:")
        for rule_set in rule_sets:
            print(f"  - {rule_set}")
        return

    # Handle rule set info
    if args.rule_set_info:
        info = scanner.get_rule_set_info(args.rule_set_info)
        if info:
            print(json.dumps(info, indent=2))
        else:
            print(f"Rule set not found: {args.rule_set_info}")
        return

    # Run scan
    custom_rules_path = Path(args.custom_rules) if args.custom_rules else None
    results = await scanner.scan_project(
        args.target,
        rule_sets=args.rule_sets,
        custom_rules_path=custom_rules_path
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
        print(f"Critical: {summary['critical_findings']}")
        print(f"High: {summary['high_findings']}")
        print(f"Files with issues: {summary['files_with_issues']}")
    else:
        print(f"Scan failed: {results.get('error', 'Unknown error')}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())