"""
Security Rules Engine for Nova Forge
Comprehensive rule definitions and security policy enforcement
"""

import asyncio
import json
import logging
import os
import re
import yaml
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import aiofiles


class RuleCategory(Enum):
    """Categories of security rules"""
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    CRYPTOGRAPHY = "cryptography"
    DATA_VALIDATION = "data_validation"
    ERROR_HANDLING = "error_handling"
    INJECTION = "injection"
    LOGGING = "logging"
    NETWORK_SECURITY = "network_security"
    SESSION_MANAGEMENT = "session_management"
    FILE_SECURITY = "file_security"
    CONFIGURATION = "configuration"
    DEPENDENCY = "dependency"
    CODE_QUALITY = "code_quality"
    PRIVACY = "privacy"
    COMPLIANCE = "compliance"


class RuleSeverity(Enum):
    """Severity levels for security rules"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class RuleType(Enum):
    """Types of security rules"""
    PATTERN_MATCH = "pattern_match"
    SEMANTIC_ANALYSIS = "semantic_analysis"
    DEPENDENCY_CHECK = "dependency_check"
    CONFIGURATION_CHECK = "configuration_check"
    BEHAVIORAL_ANALYSIS = "behavioral_analysis"
    COMPLIANCE_CHECK = "compliance_check"


@dataclass
class SecurityRule:
    """Represents a security rule"""
    id: str
    name: str
    description: str
    category: RuleCategory
    severity: RuleSeverity
    rule_type: RuleType
    patterns: List[str] = field(default_factory=list)
    exclusions: List[str] = field(default_factory=list)
    file_extensions: Set[str] = field(default_factory=set)
    frameworks: Set[str] = field(default_factory=set)
    languages: Set[str] = field(default_factory=set)
    enabled: bool = True
    custom: bool = False
    cwe_ids: List[str] = field(default_factory=list)
    owasp_categories: List[str] = field(default_factory=list)
    references: List[str] = field(default_factory=list)
    remediation_guidance: str = ""
    false_positive_patterns: List[str] = field(default_factory=list)
    confidence_adjustments: Dict[str, float] = field(default_factory=dict)
    tags: Set[str] = field(default_factory=set)

    def matches_file(self, file_path: str) -> bool:
        """Check if rule applies to the given file"""
        if not self.enabled:
            return False

        file_ext = Path(file_path).suffix.lower()
        if self.file_extensions and file_ext not in self.file_extensions:
            return False

        return True

    def is_false_positive(self, code_snippet: str) -> bool:
        """Check if finding is likely a false positive"""
        for fp_pattern in self.false_positive_patterns:
            if re.search(fp_pattern, code_snippet, re.IGNORECASE):
                return True
        return False

    def calculate_confidence(self, context: Dict[str, Any]) -> float:
        """Calculate confidence score based on context"""
        base_confidence = 1.0

        for factor, adjustment in self.confidence_adjustments.items():
            if factor in context:
                base_confidence *= adjustment

        return max(0.0, min(1.0, base_confidence))

    def to_dict(self) -> Dict[str, Any]:
        """Convert rule to dictionary"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "severity": self.severity.value,
            "rule_type": self.rule_type.value,
            "patterns": self.patterns,
            "exclusions": self.exclusions,
            "file_extensions": list(self.file_extensions),
            "frameworks": list(self.frameworks),
            "languages": list(self.languages),
            "enabled": self.enabled,
            "custom": self.custom,
            "cwe_ids": self.cwe_ids,
            "owasp_categories": self.owasp_categories,
            "references": self.references,
            "remediation_guidance": self.remediation_guidance,
            "false_positive_patterns": self.false_positive_patterns,
            "confidence_adjustments": self.confidence_adjustments,
            "tags": list(self.tags)
        }


@dataclass
class RuleViolation:
    """Represents a security rule violation"""
    rule_id: str
    file_path: str
    line_number: int
    column_number: Optional[int] = None
    matched_text: str = ""
    context: str = ""
    confidence: float = 1.0
    is_false_positive: bool = False
    additional_info: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        """Convert violation to dictionary"""
        return {
            "rule_id": self.rule_id,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "column_number": self.column_number,
            "matched_text": self.matched_text,
            "context": self.context,
            "confidence": self.confidence,
            "is_false_positive": self.is_false_positive,
            "additional_info": self.additional_info,
            "timestamp": self.timestamp.isoformat()
        }


class SecurityRuleEngine:
    """
    Security Rules Engine
    Manages and executes security rules for vulnerability detection
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.rules: Dict[str, SecurityRule] = {}
        self.rule_categories: Dict[RuleCategory, List[SecurityRule]] = {}

        # Load default rules
        self._load_default_rules()

        self.logger.info("SecurityRuleEngine initialized with {} rules".format(len(self.rules)))

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("SecurityRuleEngine")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _load_default_rules(self):
        """Load comprehensive set of default security rules"""

        # SQL Injection Rules
        self.add_rule(SecurityRule(
            id="sql_injection_001",
            name="SQL Injection - String Concatenation",
            description="Detects potential SQL injection through string concatenation",
            category=RuleCategory.INJECTION,
            severity=RuleSeverity.HIGH,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"execute\s*\(\s*['\"].*['\"].*\+.*\)",
                r"query\s*\(\s*['\"].*['\"].*\+.*\)",
                r"cursor\.execute\s*\([^)]*%[^)]*\)",
                r"SELECT.*\+.*FROM",
                r"INSERT.*\+.*VALUES",
                r"UPDATE.*\+.*SET",
                r"DELETE.*\+.*WHERE"
            ],
            file_extensions={".py", ".php", ".java", ".cs", ".js", ".ts"},
            cwe_ids=["CWE-89"],
            owasp_categories=["A03:2021 – Injection"],
            remediation_guidance="Use parameterized queries or prepared statements instead of string concatenation"
        ))

        self.add_rule(SecurityRule(
            id="sql_injection_002",
            name="SQL Injection - Format String",
            description="Detects potential SQL injection through format strings",
            category=RuleCategory.INJECTION,
            severity=RuleSeverity.HIGH,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"\.format\([^)]*\).*execute",
                r"f['\"].*\{.*\}.*['\"].*execute",
                r"%s.*execute",
                r"String\.format.*execute"
            ],
            file_extensions={".py", ".java", ".cs"},
            cwe_ids=["CWE-89"],
            remediation_guidance="Use parameterized queries instead of format strings"
        ))

        # XSS Rules
        self.add_rule(SecurityRule(
            id="xss_001",
            name="Cross-Site Scripting - innerHTML",
            description="Detects potential XSS through innerHTML manipulation",
            category=RuleCategory.INJECTION,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"\.innerHTML\s*=\s*.*\+",
                r"\.innerHTML\s*\+=\s*",
                r"innerHTML.*\$\{",
                r"innerHTML.*\+.*user"
            ],
            file_extensions={".js", ".ts", ".html"},
            cwe_ids=["CWE-79"],
            owasp_categories=["A03:2021 – Injection"],
            remediation_guidance="Use textContent or proper HTML escaping"
        ))

        self.add_rule(SecurityRule(
            id="xss_002",
            name="Cross-Site Scripting - document.write",
            description="Detects potential XSS through document.write",
            category=RuleCategory.INJECTION,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"document\.write\s*\([^)]*\+",
                r"document\.write\s*\([^)]*\$\{"
            ],
            file_extensions={".js", ".ts", ".html"},
            cwe_ids=["CWE-79"],
            remediation_guidance="Avoid document.write with user input, use DOM manipulation instead"
        ))

        # Authentication Rules
        self.add_rule(SecurityRule(
            id="auth_001",
            name="Hardcoded Credentials",
            description="Detects hardcoded passwords and API keys",
            category=RuleCategory.AUTHENTICATION,
            severity=RuleSeverity.CRITICAL,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"password\s*=\s*['\"][^'\"]{8,}['\"]",
                r"api_key\s*=\s*['\"][^'\"]{16,}['\"]",
                r"secret_key\s*=\s*['\"][^'\"]{16,}['\"]",
                r"private_key\s*=\s*['\"].*['\"]",
                r"access_token\s*=\s*['\"][^'\"]{20,}['\"]"
            ],
            exclusions=[
                r"password\s*=\s*['\"]['\"]",  # Empty passwords
                r"password.*example",  # Example passwords
                r"password.*test",  # Test passwords
                r"password.*placeholder"  # Placeholder passwords
            ],
            cwe_ids=["CWE-798"],
            owasp_categories=["A07:2021 – Identification and Authentication Failures"],
            remediation_guidance="Use environment variables or secure key management systems"
        ))

        self.add_rule(SecurityRule(
            id="auth_002",
            name="Weak Password Requirements",
            description="Detects weak password validation patterns",
            category=RuleCategory.AUTHENTICATION,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"len\(password\)\s*<\s*8",
                r"password\.length\s*<\s*8",
                r"password_min_length.*[1-7]"
            ],
            cwe_ids=["CWE-521"],
            remediation_guidance="Implement strong password requirements (minimum 8 characters, complexity)"
        ))

        # Cryptography Rules
        self.add_rule(SecurityRule(
            id="crypto_001",
            name="Weak Cryptographic Algorithm",
            description="Detects use of weak cryptographic algorithms",
            category=RuleCategory.CRYPTOGRAPHY,
            severity=RuleSeverity.HIGH,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"MD5\s*\(",
                r"SHA1\s*\(",
                r"DES\s*\(",
                r"RC4\s*\(",
                r"ECB\s*mode",
                r"hashlib\.md5",
                r"hashlib\.sha1",
                r"Cipher\.DES",
                r"CryptoJS\.MD5",
                r"CryptoJS\.SHA1"
            ],
            cwe_ids=["CWE-327"],
            owasp_categories=["A02:2021 – Cryptographic Failures"],
            remediation_guidance="Use strong cryptographic algorithms like SHA-256, AES-256"
        ))

        self.add_rule(SecurityRule(
            id="crypto_002",
            name="Insecure Random Number Generation",
            description="Detects use of non-cryptographically secure random number generators",
            category=RuleCategory.CRYPTOGRAPHY,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"random\.random\s*\(",
                r"Math\.random\s*\(",
                r"rand\s*\(",
                r"srand\s*\(",
                r"Random\s*\(",
                r"new Random\s*\("
            ],
            false_positive_patterns=[
                r"// test",
                r"# test",
                r"Math\.random.*shuffle"  # Array shuffling is often OK
            ],
            cwe_ids=["CWE-338"],
            remediation_guidance="Use cryptographically secure random number generators"
        ))

        # Path Traversal Rules
        self.add_rule(SecurityRule(
            id="path_001",
            name="Path Traversal",
            description="Detects potential path traversal vulnerabilities",
            category=RuleCategory.FILE_SECURITY,
            severity=RuleSeverity.HIGH,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"\.\./",
                r"\.\.\\",
                r"open\s*\([^)]*\+[^)]*\)",
                r"file\s*\([^)]*\+[^)]*\)",
                r"readFile\s*\([^)]*\+[^)]*\)",
                r"Path\.join\([^)]*user"
            ],
            false_positive_patterns=[
                r"\.\./(test|spec)",  # Test directories
                r"\.\./package\.json"  # Common parent directory access
            ],
            cwe_ids=["CWE-22"],
            remediation_guidance="Validate and sanitize file paths, use allowlists"
        ))

        # CSRF Rules
        self.add_rule(SecurityRule(
            id="csrf_001",
            name="Missing CSRF Protection",
            description="Detects forms without CSRF protection",
            category=RuleCategory.SESSION_MANAGEMENT,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"<form[^>]*method=['\"]post['\"][^>]*>(?!.*csrf)",
                r"@app\.route.*methods.*POST.*\ndef.*:(?!.*csrf)"
            ],
            file_extensions={".html", ".py", ".php"},
            frameworks={"flask", "django", "express"},
            cwe_ids=["CWE-352"],
            owasp_categories=["A01:2021 – Broken Access Control"],
            remediation_guidance="Implement CSRF tokens for state-changing operations"
        ))

        # Configuration Rules
        self.add_rule(SecurityRule(
            id="config_001",
            name="Debug Mode Enabled",
            description="Detects debug mode enabled in production",
            category=RuleCategory.CONFIGURATION,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"DEBUG\s*=\s*True",
                r"debug\s*:\s*true",
                r"debug_mode\s*=\s*1",
                r"app\.debug\s*=\s*True"
            ],
            cwe_ids=["CWE-489"],
            remediation_guidance="Disable debug mode in production environments"
        ))

        self.add_rule(SecurityRule(
            id="config_002",
            name="Insecure SSL/TLS Configuration",
            description="Detects insecure SSL/TLS settings",
            category=RuleCategory.NETWORK_SECURITY,
            severity=RuleSeverity.HIGH,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"SSL_VERIFY\s*=\s*False",
                r"verify_ssl\s*=\s*False",
                r"verify\s*:\s*false",
                r"ssl_verify_mode.*NONE",
                r"TLS.*1\.0",
                r"SSL.*2\.0",
                r"SSL.*3\.0"
            ],
            cwe_ids=["CWE-295"],
            owasp_categories=["A02:2021 – Cryptographic Failures"],
            remediation_guidance="Enable SSL certificate verification and use secure TLS versions"
        ))

        # Error Handling Rules
        self.add_rule(SecurityRule(
            id="error_001",
            name="Information Disclosure in Error Messages",
            description="Detects potential information disclosure in error handling",
            category=RuleCategory.ERROR_HANDLING,
            severity=RuleSeverity.LOW,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"except.*:.*print.*e",
                r"catch.*Exception.*e.*printStackTrace",
                r"console\.error.*error\.stack",
                r"error_log.*\$e"
            ],
            cwe_ids=["CWE-209"],
            remediation_guidance="Log detailed errors securely, show generic messages to users"
        ))

        # Logging Rules
        self.add_rule(SecurityRule(
            id="logging_001",
            name="Sensitive Data in Logs",
            description="Detects potential logging of sensitive information",
            category=RuleCategory.LOGGING,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"log.*password",
                r"print.*password",
                r"console\.log.*password",
                r"logger.*api_key",
                r"log.*credit_card",
                r"log.*ssn"
            ],
            cwe_ids=["CWE-532"],
            remediation_guidance="Avoid logging sensitive information, use sanitized logging"
        ))

        # Dependency Rules
        self.add_rule(SecurityRule(
            id="dependency_001",
            name="Outdated Dependency",
            description="Detects potentially outdated dependencies",
            category=RuleCategory.DEPENDENCY,
            severity=RuleSeverity.MEDIUM,
            rule_type=RuleType.DEPENDENCY_CHECK,
            patterns=[
                r"django<3\.0",
                r"flask<2\.0",
                r"express<4\.17",
                r"lodash<4\.17\.20"
            ],
            file_extensions={".txt", ".json", ".xml", ".gradle"},
            remediation_guidance="Update dependencies to secure versions"
        ))

        # Privacy Rules
        self.add_rule(SecurityRule(
            id="privacy_001",
            name="Personal Data Collection",
            description="Detects potential personal data collection without consent",
            category=RuleCategory.PRIVACY,
            severity=RuleSeverity.LOW,
            rule_type=RuleType.PATTERN_MATCH,
            patterns=[
                r"email.*collect",
                r"phone.*store",
                r"address.*save",
                r"geolocation",
                r"navigator\.geolocation"
            ],
            remediation_guidance="Ensure proper consent and privacy policies for data collection"
        ))

        # Build rule category index
        self._build_category_index()

    def _build_category_index(self):
        """Build index of rules by category"""
        self.rule_categories.clear()
        for rule in self.rules.values():
            if rule.category not in self.rule_categories:
                self.rule_categories[rule.category] = []
            self.rule_categories[rule.category].append(rule)

    def add_rule(self, rule: SecurityRule):
        """Add a security rule to the engine"""
        self.rules[rule.id] = rule
        self._build_category_index()
        self.logger.info(f"Added security rule: {rule.id}")

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a security rule"""
        if rule_id in self.rules:
            del self.rules[rule_id]
            self._build_category_index()
            self.logger.info(f"Removed security rule: {rule_id}")
            return True
        return False

    def enable_rule(self, rule_id: str) -> bool:
        """Enable a security rule"""
        if rule_id in self.rules:
            self.rules[rule_id].enabled = True
            return True
        return False

    def disable_rule(self, rule_id: str) -> bool:
        """Disable a security rule"""
        if rule_id in self.rules:
            self.rules[rule_id].enabled = False
            return True
        return False

    def get_rules_by_category(self, category: RuleCategory) -> List[SecurityRule]:
        """Get all rules in a specific category"""
        return self.rule_categories.get(category, [])

    def get_rules_by_severity(self, severity: RuleSeverity) -> List[SecurityRule]:
        """Get all rules with specific severity"""
        return [rule for rule in self.rules.values() if rule.severity == severity]

    async def analyze_file(self, file_path: str, content: Optional[str] = None) -> List[RuleViolation]:
        """
        Analyze a file for security rule violations

        Args:
            file_path: Path to the file
            content: Optional file content (will read if not provided)

        Returns:
            List of rule violations found
        """
        violations = []

        try:
            # Read file content if not provided
            if content is None:
                if not os.path.exists(file_path):
                    return violations

                async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = await f.read()

            # Apply applicable rules
            applicable_rules = [rule for rule in self.rules.values() if rule.matches_file(file_path)]

            for rule in applicable_rules:
                rule_violations = await self._apply_rule(rule, file_path, content)
                violations.extend(rule_violations)

        except Exception as e:
            self.logger.error(f"Failed to analyze file {file_path}: {str(e)}")

        return violations

    async def _apply_rule(self, rule: SecurityRule, file_path: str, content: str) -> List[RuleViolation]:
        """Apply a single rule to file content"""
        violations = []

        if rule.rule_type == RuleType.PATTERN_MATCH:
            violations = await self._apply_pattern_rule(rule, file_path, content)
        elif rule.rule_type == RuleType.SEMANTIC_ANALYSIS:
            violations = await self._apply_semantic_rule(rule, file_path, content)
        elif rule.rule_type == RuleType.DEPENDENCY_CHECK:
            violations = await self._apply_dependency_rule(rule, file_path, content)
        elif rule.rule_type == RuleType.CONFIGURATION_CHECK:
            violations = await self._apply_configuration_rule(rule, file_path, content)

        return violations

    async def _apply_pattern_rule(self, rule: SecurityRule, file_path: str, content: str) -> List[RuleViolation]:
        """Apply pattern matching rule"""
        violations = []
        lines = content.split('\n')

        for pattern in rule.patterns:
            try:
                for line_num, line in enumerate(lines, 1):
                    matches = re.finditer(pattern, line, re.IGNORECASE)

                    for match in matches:
                        # Check exclusions
                        if self._is_excluded(rule, line):
                            continue

                        # Check if it's a false positive
                        is_fp = rule.is_false_positive(line)

                        # Get context (surrounding lines)
                        context = self._get_context(lines, line_num - 1, context_size=2)

                        # Calculate confidence
                        context_data = {
                            'file_type': Path(file_path).suffix,
                            'line_length': len(line),
                            'has_comment': '//' in line or '#' in line
                        }
                        confidence = rule.calculate_confidence(context_data)

                        violation = RuleViolation(
                            rule_id=rule.id,
                            file_path=file_path,
                            line_number=line_num,
                            column_number=match.start(),
                            matched_text=match.group(),
                            context=context,
                            confidence=confidence,
                            is_false_positive=is_fp
                        )

                        violations.append(violation)

            except re.error as e:
                self.logger.error(f"Invalid regex pattern in rule {rule.id}: {pattern} - {str(e)}")

        return violations

    async def _apply_semantic_rule(self, rule: SecurityRule, file_path: str, content: str) -> List[RuleViolation]:
        """Apply semantic analysis rule (placeholder for future implementation)"""
        # This would require AST parsing and more sophisticated analysis
        # For now, return empty list
        return []

    async def _apply_dependency_rule(self, rule: SecurityRule, file_path: str, content: str) -> List[RuleViolation]:
        """Apply dependency checking rule"""
        violations = []

        # Check if this is a dependency file
        filename = os.path.basename(file_path)
        if filename not in ["requirements.txt", "package.json", "pom.xml", "build.gradle", "Pipfile"]:
            return violations

        lines = content.split('\n')

        for pattern in rule.patterns:
            for line_num, line in enumerate(lines, 1):
                if re.search(pattern, line, re.IGNORECASE):
                    violation = RuleViolation(
                        rule_id=rule.id,
                        file_path=file_path,
                        line_number=line_num,
                        matched_text=line.strip(),
                        context=line.strip(),
                        confidence=0.9
                    )
                    violations.append(violation)

        return violations

    async def _apply_configuration_rule(self, rule: SecurityRule, file_path: str, content: str) -> List[RuleViolation]:
        """Apply configuration checking rule"""
        violations = []

        # Check if this is a configuration file
        filename = os.path.basename(file_path)
        config_files = [".env", "config.py", "settings.py", "config.json", "config.yaml", "config.yml"]

        if not any(cf in filename for cf in config_files):
            return violations

        return await self._apply_pattern_rule(rule, file_path, content)

    def _is_excluded(self, rule: SecurityRule, line: str) -> bool:
        """Check if line matches exclusion patterns"""
        for exclusion in rule.exclusions:
            if re.search(exclusion, line, re.IGNORECASE):
                return True
        return False

    def _get_context(self, lines: List[str], line_index: int, context_size: int = 2) -> str:
        """Get surrounding context for a line"""
        start = max(0, line_index - context_size)
        end = min(len(lines), line_index + context_size + 1)

        context_lines = []
        for i in range(start, end):
            prefix = ">>> " if i == line_index else "    "
            context_lines.append(f"{prefix}{lines[i]}")

        return '\n'.join(context_lines)

    async def analyze_findings(self, findings: List[Any]) -> List[Any]:
        """
        Analyze existing findings and apply additional rules

        Args:
            findings: List of existing vulnerability findings

        Returns:
            List of additional findings from rule analysis
        """
        additional_findings = []

        try:
            # Group findings by file for efficient processing
            files_to_analyze = set()
            for finding in findings:
                if hasattr(finding, 'file_path') and finding.file_path:
                    files_to_analyze.add(finding.file_path)

            # Analyze each file
            for file_path in files_to_analyze:
                violations = await self.analyze_file(file_path)

                # Convert violations to findings format
                for violation in violations:
                    if not violation.is_false_positive and violation.confidence > 0.5:
                        rule = self.rules[violation.rule_id]

                        # Create finding-like object (would need to import proper class)
                        finding = {
                            'id': f"rule_{violation.rule_id}_{hash(violation.file_path + str(violation.line_number))}",
                            'title': rule.name,
                            'description': rule.description,
                            'severity': rule.severity.value,
                            'category': rule.category.value,
                            'file_path': violation.file_path,
                            'line_number': violation.line_number,
                            'code_snippet': violation.matched_text,
                            'cwe_id': rule.cwe_ids[0] if rule.cwe_ids else None,
                            'scanner_name': 'SecurityRuleEngine',
                            'remediation_suggestions': [rule.remediation_guidance] if rule.remediation_guidance else [],
                            'references': rule.references,
                            'tags': list(rule.tags),
                            'confidence': violation.confidence
                        }
                        additional_findings.append(finding)

        except Exception as e:
            self.logger.error(f"Failed to analyze findings: {str(e)}")

        return additional_findings

    async def load_custom_rules(self, rules_file: str):
        """Load custom rules from file"""
        try:
            async with aiofiles.open(rules_file, 'r') as f:
                if rules_file.endswith('.yaml') or rules_file.endswith('.yml'):
                    rules_data = yaml.safe_load(await f.read())
                else:
                    rules_data = json.loads(await f.read())

            for rule_data in rules_data.get('rules', []):
                rule = SecurityRule(
                    id=rule_data['id'],
                    name=rule_data['name'],
                    description=rule_data['description'],
                    category=RuleCategory(rule_data['category']),
                    severity=RuleSeverity(rule_data['severity']),
                    rule_type=RuleType(rule_data['rule_type']),
                    patterns=rule_data.get('patterns', []),
                    exclusions=rule_data.get('exclusions', []),
                    file_extensions=set(rule_data.get('file_extensions', [])),
                    frameworks=set(rule_data.get('frameworks', [])),
                    languages=set(rule_data.get('languages', [])),
                    custom=True,
                    cwe_ids=rule_data.get('cwe_ids', []),
                    owasp_categories=rule_data.get('owasp_categories', []),
                    references=rule_data.get('references', []),
                    remediation_guidance=rule_data.get('remediation_guidance', ''),
                    false_positive_patterns=rule_data.get('false_positive_patterns', []),
                    tags=set(rule_data.get('tags', []))
                )
                self.add_rule(rule)

            self.logger.info(f"Loaded {len(rules_data.get('rules', []))} custom rules from {rules_file}")

        except Exception as e:
            self.logger.error(f"Failed to load custom rules from {rules_file}: {str(e)}")

    async def export_rules(self, output_file: str, include_custom_only: bool = False):
        """Export rules to file"""
        try:
            rules_to_export = []

            for rule in self.rules.values():
                if include_custom_only and not rule.custom:
                    continue
                rules_to_export.append(rule.to_dict())

            export_data = {
                'metadata': {
                    'export_timestamp': datetime.utcnow().isoformat(),
                    'total_rules': len(rules_to_export),
                    'custom_only': include_custom_only
                },
                'rules': rules_to_export
            }

            async with aiofiles.open(output_file, 'w') as f:
                if output_file.endswith('.yaml') or output_file.endswith('.yml'):
                    await f.write(yaml.dump(export_data, default_flow_style=False))
                else:
                    await f.write(json.dumps(export_data, indent=2))

            self.logger.info(f"Exported {len(rules_to_export)} rules to {output_file}")

        except Exception as e:
            self.logger.error(f"Failed to export rules to {output_file}: {str(e)}")

    def get_rule_statistics(self) -> Dict[str, Any]:
        """Get statistics about loaded rules"""
        stats = {
            'total_rules': len(self.rules),
            'enabled_rules': len([r for r in self.rules.values() if r.enabled]),
            'custom_rules': len([r for r in self.rules.values() if r.custom]),
            'categories': {},
            'severities': {},
            'rule_types': {}
        }

        for rule in self.rules.values():
            # Category stats
            cat_name = rule.category.value
            stats['categories'][cat_name] = stats['categories'].get(cat_name, 0) + 1

            # Severity stats
            sev_name = rule.severity.value
            stats['severities'][sev_name] = stats['severities'].get(sev_name, 0) + 1

            # Rule type stats
            type_name = rule.rule_type.value
            stats['rule_types'][type_name] = stats['rule_types'].get(type_name, 0) + 1

        return stats


# CLI interface for standalone usage
async def main():
    """CLI entry point for security rules engine"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Security Rules Engine")
    parser.add_argument("--file", help="File to analyze")
    parser.add_argument("--directory", help="Directory to analyze")
    parser.add_argument("--rules", help="Custom rules file to load")
    parser.add_argument("--export", help="Export rules to file")
    parser.add_argument("--stats", action="store_true", help="Show rule statistics")
    parser.add_argument("--output", help="Output file for results")

    args = parser.parse_args()

    # Initialize rule engine
    engine = SecurityRuleEngine()

    # Load custom rules if specified
    if args.rules:
        await engine.load_custom_rules(args.rules)

    results = {}

    if args.stats:
        results['statistics'] = engine.get_rule_statistics()

    if args.file:
        violations = await engine.analyze_file(args.file)
        results['violations'] = [v.to_dict() for v in violations]

    if args.directory:
        all_violations = []
        for root, dirs, files in os.walk(args.directory):
            for file in files:
                file_path = os.path.join(root, file)
                violations = await engine.analyze_file(file_path)
                all_violations.extend(violations)
        results['violations'] = [v.to_dict() for v in all_violations]

    if args.export:
        await engine.export_rules(args.export)
        results['message'] = f"Rules exported to {args.export}"

    # Output results
    if args.output:
        async with aiofiles.open(args.output, 'w') as f:
            await f.write(json.dumps(results, indent=2))
    else:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())