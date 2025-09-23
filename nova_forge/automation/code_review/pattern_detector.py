"""
Pattern Detector for Nova Forge Code Review System

This module detects common code patterns, anti-patterns, and best practices
violations through static analysis and pattern matching.
"""

import logging
import os
import re
import ast
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional, Set
from dataclasses import dataclass
from enum import Enum

from .review_engine import ReviewFinding, ReviewSeverity, ReviewCategory


class PatternType(Enum):
    """Types of patterns that can be detected."""
    ANTI_PATTERN = "anti_pattern"
    BEST_PRACTICE = "best_practice"
    SECURITY_PATTERN = "security_pattern"
    PERFORMANCE_PATTERN = "performance_pattern"
    DESIGN_PATTERN = "design_pattern"


@dataclass
class PatternRule:
    """Represents a pattern detection rule."""
    id: str
    name: str
    pattern_type: PatternType
    severity: ReviewSeverity
    category: ReviewCategory
    description: str
    regex_pattern: Optional[str] = None
    ast_pattern: Optional[str] = None
    file_extensions: Optional[List[str]] = None
    suggestion: Optional[str] = None
    confidence: float = 0.8


class PatternDetector:
    """
    Detects code patterns, anti-patterns, and best practice violations.

    Uses both regex-based pattern matching and AST analysis for comprehensive
    pattern detection across multiple programming languages.
    """

    def __init__(self, config: Dict[str, Any]):
        """Initialize the pattern detector with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.rules = self._load_pattern_rules()

    def _load_pattern_rules(self) -> List[PatternRule]:
        """Load pattern detection rules."""
        rules = []

        # Python-specific patterns
        python_rules = [
            # Security anti-patterns
            PatternRule(
                id="PY001",
                name="hardcoded_password",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.CRITICAL,
                category=ReviewCategory.SECURITY,
                description="Hardcoded password or secret detected",
                regex_pattern=r'(password|secret|key|token)\s*=\s*["\'][^"\']{8,}["\']',
                file_extensions=[".py"],
                suggestion="Use environment variables or secure configuration management"
            ),
            PatternRule(
                id="PY002",
                name="sql_injection_risk",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.HIGH,
                category=ReviewCategory.SECURITY,
                description="Potential SQL injection vulnerability",
                regex_pattern=r'execute\s*\(\s*["\'].*%.*["\'].*%',
                file_extensions=[".py"],
                suggestion="Use parameterized queries or ORM methods"
            ),
            PatternRule(
                id="PY003",
                name="eval_usage",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.HIGH,
                category=ReviewCategory.SECURITY,
                description="Use of eval() function detected",
                regex_pattern=r'\beval\s*\(',
                file_extensions=[".py"],
                suggestion="Avoid eval() - use ast.literal_eval() for safe evaluation"
            ),

            # Performance anti-patterns
            PatternRule(
                id="PY004",
                name="inefficient_string_concat",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.MEDIUM,
                category=ReviewCategory.PERFORMANCE,
                description="Inefficient string concatenation in loop",
                regex_pattern=r'for\s+.*:\s*\n\s*.*\s*\+=\s*["\'].*["\']',
                file_extensions=[".py"],
                suggestion="Use list.join() or f-strings for better performance"
            ),
            PatternRule(
                id="PY005",
                name="global_variable_usage",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.MEDIUM,
                category=ReviewCategory.MAINTAINABILITY,
                description="Global variable usage detected",
                regex_pattern=r'^\s*global\s+\w+',
                file_extensions=[".py"],
                suggestion="Use function parameters or class attributes instead"
            ),

            # Best practices
            PatternRule(
                id="PY006",
                name="missing_docstring",
                pattern_type=PatternType.BEST_PRACTICE,
                severity=ReviewSeverity.LOW,
                category=ReviewCategory.DOCUMENTATION,
                description="Function or class missing docstring",
                ast_pattern="missing_docstring",
                file_extensions=[".py"],
                suggestion="Add docstring to describe purpose and parameters"
            ),
            PatternRule(
                id="PY007",
                name="broad_exception_catch",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.MEDIUM,
                category=ReviewCategory.RELIABILITY,
                description="Broad exception catching detected",
                regex_pattern=r'except\s*:\s*$|except\s+Exception\s*:\s*$',
                file_extensions=[".py"],
                suggestion="Catch specific exceptions instead of broad Exception"
            ),
            PatternRule(
                id="PY008",
                name="print_statement_in_production",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.LOW,
                category=ReviewCategory.MAINTAINABILITY,
                description="Print statement detected (prefer logging)",
                regex_pattern=r'\bprint\s*\(',
                file_extensions=[".py"],
                suggestion="Use logging instead of print statements"
            )
        ]

        # JavaScript/TypeScript patterns
        js_rules = [
            PatternRule(
                id="JS001",
                name="console_log_in_production",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.LOW,
                category=ReviewCategory.MAINTAINABILITY,
                description="Console.log statement detected",
                regex_pattern=r'console\.(log|debug|info|warn|error)\s*\(',
                file_extensions=[".js", ".jsx", ".ts", ".tsx"],
                suggestion="Remove console statements or use proper logging"
            ),
            PatternRule(
                id="JS002",
                name="var_declaration",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.MEDIUM,
                category=ReviewCategory.MAINTAINABILITY,
                description="Use of var declaration (prefer const/let)",
                regex_pattern=r'\bvar\s+\w+',
                file_extensions=[".js", ".jsx", ".ts", ".tsx"],
                suggestion="Use const or let instead of var"
            ),
            PatternRule(
                id="JS003",
                name="double_equals",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.MEDIUM,
                category=ReviewCategory.RELIABILITY,
                description="Use of == operator (prefer ===)",
                regex_pattern=r'[^!=]==[^=]',
                file_extensions=[".js", ".jsx", ".ts", ".tsx"],
                suggestion="Use === for strict equality comparison"
            )
        ]

        # YAML/Configuration patterns
        yaml_rules = [
            PatternRule(
                id="YML001",
                name="hardcoded_secret_in_config",
                pattern_type=PatternType.ANTI_PATTERN,
                severity=ReviewSeverity.CRITICAL,
                category=ReviewCategory.SECURITY,
                description="Hardcoded secret in configuration file",
                regex_pattern=r'(password|secret|key|token):\s*["\']?[a-zA-Z0-9]{16,}["\']?',
                file_extensions=[".yml", ".yaml"],
                suggestion="Use environment variables or secret management"
            )
        ]

        rules.extend(python_rules)
        rules.extend(js_rules)
        rules.extend(yaml_rules)

        return rules

    async def analyze(
        self, files: List[str], workspace_path: str
    ) -> Tuple[List[ReviewFinding], Dict[str, Any]]:
        """
        Analyze files for pattern violations.

        Args:
            files: List of file paths to analyze
            workspace_path: Root path of the workspace

        Returns:
            Tuple of (findings, metrics)
        """
        all_findings = []
        metrics = {
            "total_files_analyzed": len(files),
            "patterns_checked": len(self.rules),
            "findings_by_pattern": {},
            "findings_by_severity": {}
        }

        for file_path in files:
            if not os.path.exists(file_path):
                continue

            file_extension = Path(file_path).suffix.lower()
            applicable_rules = [
                rule for rule in self.rules
                if not rule.file_extensions or file_extension in rule.file_extensions
            ]

            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                # Apply regex-based rules
                for rule in applicable_rules:
                    if rule.regex_pattern:
                        findings = self._apply_regex_rule(rule, file_path, content)
                        all_findings.extend(findings)

                # Apply AST-based rules for Python files
                if file_extension == '.py':
                    ast_findings = self._apply_ast_rules(file_path, content)
                    all_findings.extend(ast_findings)

            except Exception as e:
                self.logger.warning(f"Error analyzing file {file_path}: {e}")

        # Update metrics
        for finding in all_findings:
            pattern_id = finding.rule_id
            severity = finding.severity.value

            metrics["findings_by_pattern"][pattern_id] = \
                metrics["findings_by_pattern"].get(pattern_id, 0) + 1
            metrics["findings_by_severity"][severity] = \
                metrics["findings_by_severity"].get(severity, 0) + 1

        metrics["total_findings"] = len(all_findings)

        return all_findings, metrics

    def _apply_regex_rule(
        self, rule: PatternRule, file_path: str, content: str
    ) -> List[ReviewFinding]:
        """Apply a regex-based pattern rule to file content."""
        findings = []

        try:
            pattern = re.compile(rule.regex_pattern, re.MULTILINE | re.IGNORECASE)
            lines = content.split('\n')

            for line_num, line in enumerate(lines, 1):
                matches = pattern.finditer(line)
                for match in matches:
                    finding = ReviewFinding(
                        id=f"{rule.id}_{line_num}_{match.start()}",
                        file_path=file_path,
                        line_number=line_num,
                        column=match.start(),
                        severity=rule.severity,
                        category=rule.category,
                        rule_id=rule.id,
                        message=rule.description,
                        description=f"{rule.name}: {rule.description}",
                        suggestion=rule.suggestion,
                        confidence=rule.confidence,
                        tool="pattern_detector"
                    )
                    findings.append(finding)

        except re.error as e:
            self.logger.warning(f"Invalid regex pattern in rule {rule.id}: {e}")

        return findings

    def _apply_ast_rules(self, file_path: str, content: str) -> List[ReviewFinding]:
        """Apply AST-based pattern rules to Python code."""
        findings = []

        try:
            tree = ast.parse(content)
            visitor = PatternASTVisitor(file_path)
            visitor.visit(tree)
            findings.extend(visitor.findings)

        except SyntaxError as e:
            self.logger.debug(f"Syntax error in {file_path}, skipping AST analysis: {e}")
        except Exception as e:
            self.logger.warning(f"Error in AST analysis for {file_path}: {e}")

        return findings


class PatternASTVisitor(ast.NodeVisitor):
    """AST visitor for detecting Python code patterns."""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.findings = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        """Visit function definitions to check for missing docstrings."""
        if not ast.get_docstring(node):
            # Skip special methods and simple functions
            if not node.name.startswith('_') and len(node.body) > 1:
                finding = ReviewFinding(
                    id=f"PY006_{node.lineno}",
                    file_path=self.file_path,
                    line_number=node.lineno,
                    column=node.col_offset,
                    severity=ReviewSeverity.LOW,
                    category=ReviewCategory.DOCUMENTATION,
                    rule_id="PY006",
                    message="Function missing docstring",
                    description="Function should have a docstring describing its purpose",
                    suggestion="Add docstring with function description and parameters",
                    tool="pattern_detector"
                )
                self.findings.append(finding)

        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef):
        """Visit class definitions to check for missing docstrings."""
        if not ast.get_docstring(node):
            finding = ReviewFinding(
                id=f"PY006_class_{node.lineno}",
                file_path=self.file_path,
                line_number=node.lineno,
                column=node.col_offset,
                severity=ReviewSeverity.LOW,
                category=ReviewCategory.DOCUMENTATION,
                rule_id="PY006",
                message="Class missing docstring",
                description="Class should have a docstring describing its purpose",
                suggestion="Add docstring with class description and usage",
                tool="pattern_detector"
            )
            self.findings.append(finding)

        self.generic_visit(node)

    def visit_For(self, node: ast.For):
        """Visit for loops to detect inefficient string concatenation."""
        # Look for string concatenation patterns in loop body
        for stmt in ast.walk(node):
            if isinstance(stmt, ast.AugAssign) and isinstance(stmt.op, ast.Add):
                if isinstance(stmt.value, (ast.Str, ast.Constant)):
                    finding = ReviewFinding(
                        id=f"PY004_{stmt.lineno}",
                        file_path=self.file_path,
                        line_number=stmt.lineno,
                        column=stmt.col_offset,
                        severity=ReviewSeverity.MEDIUM,
                        category=ReviewCategory.PERFORMANCE,
                        rule_id="PY004",
                        message="Inefficient string concatenation in loop",
                        description="String concatenation in loops is inefficient",
                        suggestion="Use list.join() or accumulate in list then join",
                        tool="pattern_detector"
                    )
                    self.findings.append(finding)

        self.generic_visit(node)

    def visit_With(self, node: ast.With):
        """Visit with statements to check for proper resource management."""
        # Check for file operations without proper context management
        for item in node.items:
            if isinstance(item.context_expr, ast.Call):
                func = item.context_expr.func
                if isinstance(func, ast.Name) and func.id == 'open':
                    # This is good - using 'with open()'
                    pass

        self.generic_visit(node)

    def visit_Try(self, node: ast.Try):
        """Visit try statements to check exception handling patterns."""
        for handler in node.handlers:
            if handler.type is None:  # bare except:
                finding = ReviewFinding(
                    id=f"PY007_bare_{handler.lineno}",
                    file_path=self.file_path,
                    line_number=handler.lineno,
                    column=handler.col_offset,
                    severity=ReviewSeverity.MEDIUM,
                    category=ReviewCategory.RELIABILITY,
                    rule_id="PY007",
                    message="Bare except clause detected",
                    description="Catching all exceptions with bare 'except:' is discouraged",
                    suggestion="Catch specific exceptions or use 'except Exception:'",
                    tool="pattern_detector"
                )
                self.findings.append(finding)

        self.generic_visit(node)


# Additional utility functions
def detect_code_smells(content: str, file_path: str) -> List[ReviewFinding]:
    """Detect common code smells in the given content."""
    findings = []

    # Long line detection
    lines = content.split('\n')
    max_line_length = 120

    for line_num, line in enumerate(lines, 1):
        if len(line) > max_line_length:
            finding = ReviewFinding(
                id=f"LINE_LENGTH_{line_num}",
                file_path=file_path,
                line_number=line_num,
                column=max_line_length,
                severity=ReviewSeverity.LOW,
                category=ReviewCategory.STYLE,
                rule_id="LINE_LENGTH",
                message=f"Line too long ({len(line)} > {max_line_length} characters)",
                description="Lines should be kept under the maximum length for readability",
                suggestion="Break long lines using parentheses or line continuation",
                tool="pattern_detector"
            )
            findings.append(finding)

    return findings


def detect_security_patterns(content: str, file_path: str) -> List[ReviewFinding]:
    """Detect potential security issues through pattern matching."""
    findings = []

    # Common security patterns
    security_patterns = [
        (r'pickle\.loads?\s*\(', "PICKLE_USAGE", "Use of pickle can be unsafe with untrusted data"),
        (r'subprocess\.call\s*\(.*shell\s*=\s*True', "SHELL_INJECTION", "Shell injection vulnerability"),
        (r'random\.random\(\)', "WEAK_RANDOM", "Use secrets module for cryptographic randomness"),
        (r'md5\s*\(|hashlib\.md5', "WEAK_HASH", "MD5 is cryptographically broken, use SHA-256 or better"),
    ]

    lines = content.split('\n')

    for line_num, line in enumerate(lines, 1):
        for pattern, rule_id, message in security_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                finding = ReviewFinding(
                    id=f"{rule_id}_{line_num}",
                    file_path=file_path,
                    line_number=line_num,
                    column=0,
                    severity=ReviewSeverity.HIGH,
                    category=ReviewCategory.SECURITY,
                    rule_id=rule_id,
                    message=message,
                    description=f"Security pattern detected: {message}",
                    tool="pattern_detector"
                )
                findings.append(finding)

    return findings