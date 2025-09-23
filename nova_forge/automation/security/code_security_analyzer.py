"""
Code Security Analyzer for Nova Forge

This module provides comprehensive static code analysis for security vulnerabilities,
code quality issues, and compliance with security best practices.
"""

import ast
import asyncio
import json
import logging
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Union, Tuple
from dataclasses import dataclass, asdict
import hashlib


class CodeIssueType(Enum):
    """Types of code security issues."""
    VULNERABILITY = "vulnerability"
    SECURITY_HOTSPOT = "security_hotspot"
    CODE_SMELL = "code_smell"
    BUG = "bug"
    COMPLIANCE = "compliance"


class SecurityDomain(Enum):
    """Security domains for classification."""
    INJECTION = "injection"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    CRYPTOGRAPHY = "cryptography"
    DATA_PROTECTION = "data_protection"
    INPUT_VALIDATION = "input_validation"
    ERROR_HANDLING = "error_handling"
    LOGGING = "logging"
    CONFIGURATION = "configuration"
    DEPENDENCIES = "dependencies"


@dataclass
class CodeIssue:
    """Represents a code security issue."""
    id: str
    title: str
    description: str
    severity: str  # critical, high, medium, low
    confidence: float  # 0.0 to 1.0
    issue_type: CodeIssueType
    security_domain: Optional[SecurityDomain] = None
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    code_snippet: Optional[str] = None
    cwe_id: Optional[str] = None
    owasp_category: Optional[str] = None
    remediation_guidance: Optional[str] = None
    references: Optional[List[str]] = None
    rule_id: Optional[str] = None
    tool_source: Optional[str] = None
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


@dataclass
class AnalysisResult:
    """Complete code analysis result."""
    scan_id: str
    project_path: str
    files_analyzed: int
    lines_analyzed: int
    issues: List[CodeIssue]
    summary: Dict[str, Any]
    metadata: Dict[str, Any]
    scan_duration: float


class CodeSecurityAnalyzer:
    """
    Comprehensive code security analyzer.

    Integrates multiple static analysis tools and custom rules to identify
    security vulnerabilities, code quality issues, and compliance violations.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the code security analyzer."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Security patterns for custom rule matching
        self.security_patterns = self._load_security_patterns()

        # Tool configurations
        self.tools_config = {
            "bandit": {
                "enabled": True,
                "confidence": ["HIGH", "MEDIUM"],
                "severity": ["HIGH", "MEDIUM", "LOW"],
                "exclude_paths": ["test*", "*/tests/*"]
            },
            "semgrep": {
                "enabled": True,
                "rules": ["p/security-audit", "p/owasp-top-ten"],
                "config_file": None
            },
            "pylint": {
                "enabled": True,
                "security_plugins": ["pylint-django", "pylint-flask"]
            }
        }

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default analyzer configuration."""
        return {
            "analysis_timeout": 1800,  # 30 minutes
            "max_file_size_mb": 10,
            "supported_languages": ["python", "javascript", "typescript", "java", "go"],
            "exclude_patterns": [
                "*.test.*", "test_*", "*_test.*", "tests/*", "__pycache__/*",
                "node_modules/*", "venv/*", ".venv/*", "build/*", "dist/*"
            ],
            "security_rules": {
                "injection_detection": True,
                "crypto_analysis": True,
                "auth_analysis": True,
                "input_validation": True,
                "error_handling": True
            },
            "output_formats": ["json", "sarif", "sonarqube"],
            "enable_custom_rules": True,
            "enable_ast_analysis": True,
            "severity_thresholds": {
                "fail_on_critical": True,
                "fail_on_high": True,
                "max_medium": 20,
                "max_low": 50
            }
        }

    def _load_security_patterns(self) -> Dict[str, List[Dict[str, Any]]]:
        """Load security patterns for custom analysis."""
        return {
            "sql_injection": [
                {
                    "pattern": r"(?i)(execute|exec)\s*\(\s*['\"][^'\"]*\s*\+",
                    "description": "Potential SQL injection in execute statement",
                    "severity": "high",
                    "cwe": "CWE-89",
                    "owasp": "A03:2021-Injection"
                },
                {
                    "pattern": r"(?i)cursor\.execute\s*\(\s*['\"][^'\"]*%",
                    "description": "SQL injection via string formatting",
                    "severity": "high",
                    "cwe": "CWE-89",
                    "owasp": "A03:2021-Injection"
                }
            ],
            "xss_patterns": [
                {
                    "pattern": r"(?i)\.innerHTML\s*=\s*[^;]*user|request|param",
                    "description": "Potential XSS via innerHTML assignment",
                    "severity": "medium",
                    "cwe": "CWE-79",
                    "owasp": "A03:2021-Injection"
                }
            ],
            "crypto_issues": [
                {
                    "pattern": r"(?i)(md5|sha1)\s*\(",
                    "description": "Weak cryptographic hash function",
                    "severity": "medium",
                    "cwe": "CWE-327",
                    "owasp": "A02:2021-Cryptographic Failures"
                },
                {
                    "pattern": r"(?i)random\.random\(\)",
                    "description": "Cryptographically weak random number generator",
                    "severity": "low",
                    "cwe": "CWE-338",
                    "owasp": "A02:2021-Cryptographic Failures"
                }
            ],
            "hardcoded_secrets": [
                {
                    "pattern": r"(?i)(password|pwd|secret|key)\s*=\s*['\"][^'\"]{8,}",
                    "description": "Potential hardcoded secret",
                    "severity": "high",
                    "cwe": "CWE-798",
                    "owasp": "A07:2021-Identification and Authentication Failures"
                }
            ],
            "path_traversal": [
                {
                    "pattern": r"(?i)open\s*\(\s*[^,)]*\+.*\.\./",
                    "description": "Potential path traversal vulnerability",
                    "severity": "high",
                    "cwe": "CWE-22",
                    "owasp": "A01:2021-Broken Access Control"
                }
            ],
            "command_injection": [
                {
                    "pattern": r"(?i)(os\.system|subprocess\.call|subprocess\.run)\s*\([^)]*user|request|param",
                    "description": "Potential command injection",
                    "severity": "critical",
                    "cwe": "CWE-78",
                    "owasp": "A03:2021-Injection"
                }
            ]
        }

    async def analyze(
        self,
        project_path: Union[str, Path],
        include_patterns: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None
    ) -> AnalysisResult:
        """
        Perform comprehensive code security analysis.

        Args:
            project_path: Path to project/code to analyze
            include_patterns: File patterns to include
            exclude_patterns: Additional file patterns to exclude

        Returns:
            Complete analysis results
        """
        start_time = datetime.now()
        project_path = Path(project_path)
        scan_id = self._generate_scan_id(project_path)

        self.logger.info(f"Starting code security analysis: {scan_id}")

        try:
            # Discover files to analyze
            files_to_analyze = self._discover_files(
                project_path, include_patterns, exclude_patterns
            )

            self.logger.info(f"Found {len(files_to_analyze)} files to analyze")

            # Run analysis tools
            all_issues = []

            # Run Bandit (Python security analysis)
            if self.tools_config["bandit"]["enabled"]:
                bandit_issues = await self._run_bandit_analysis(project_path, files_to_analyze)
                all_issues.extend(bandit_issues)

            # Run Semgrep (multi-language security analysis)
            if self.tools_config["semgrep"]["enabled"]:
                semgrep_issues = await self._run_semgrep_analysis(project_path)
                all_issues.extend(semgrep_issues)

            # Run custom pattern matching
            if self.config["enable_custom_rules"]:
                custom_issues = await self._run_custom_analysis(files_to_analyze)
                all_issues.extend(custom_issues)

            # Run AST-based analysis for Python files
            if self.config["enable_ast_analysis"]:
                ast_issues = await self._run_ast_analysis(files_to_analyze)
                all_issues.extend(ast_issues)

            # Calculate metrics
            lines_analyzed = self._count_lines_of_code(files_to_analyze)
            scan_duration = (datetime.now() - start_time).total_seconds()

            # Generate summary
            summary = self._generate_summary(all_issues)

            result = AnalysisResult(
                scan_id=scan_id,
                project_path=str(project_path),
                files_analyzed=len(files_to_analyze),
                lines_analyzed=lines_analyzed,
                issues=all_issues,
                summary=summary,
                metadata={
                    "tools_used": [tool for tool, config in self.tools_config.items() if config["enabled"]],
                    "analysis_scope": "full",
                    "custom_rules_enabled": self.config["enable_custom_rules"]
                },
                scan_duration=scan_duration
            )

            self.logger.info(f"Analysis complete: found {len(all_issues)} issues")
            return result

        except Exception as e:
            self.logger.error(f"Error during code analysis: {e}")
            raise

    def _discover_files(
        self,
        project_path: Path,
        include_patterns: Optional[List[str]],
        exclude_patterns: Optional[List[str]]
    ) -> List[Path]:
        """Discover files to analyze based on patterns."""
        files = []
        exclude_patterns = (exclude_patterns or []) + self.config["exclude_patterns"]

        # Supported file extensions
        supported_extensions = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".php", ".rb", ".cs"
        }

        def should_exclude(file_path: Path) -> bool:
            """Check if file should be excluded."""
            file_str = str(file_path)
            for pattern in exclude_patterns:
                if pattern in file_str or file_path.match(pattern):
                    return True
            return False

        def is_too_large(file_path: Path) -> bool:
            """Check if file is too large."""
            try:
                size_mb = file_path.stat().st_size / (1024 * 1024)
                return size_mb > self.config["max_file_size_mb"]
            except:
                return True

        # Walk directory tree
        for file_path in project_path.rglob("*"):
            if (file_path.is_file() and
                file_path.suffix in supported_extensions and
                not should_exclude(file_path) and
                not is_too_large(file_path)):
                files.append(file_path)

        return files

    async def _run_bandit_analysis(
        self,
        project_path: Path,
        files: List[Path]
    ) -> List[CodeIssue]:
        """Run Bandit security analysis for Python files."""
        issues = []
        python_files = [f for f in files if f.suffix == ".py"]

        if not python_files:
            return issues

        try:
            # Create temporary file list
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                for file_path in python_files:
                    f.write(f"{file_path}\n")
                temp_file = f.name

            # Run Bandit
            cmd = [
                "python", "-m", "bandit",
                "--format", "json",
                "--recursive", str(project_path),
                "--exclude", ",".join(self.tools_config["bandit"]["exclude_paths"])
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                cwd=project_path
            )

            # Parse Bandit output
            if result.stdout:
                try:
                    bandit_data = json.loads(result.stdout)

                    for result_item in bandit_data.get("results", []):
                        issue = CodeIssue(
                            id=f"BANDIT-{result_item.get('test_id', 'UNKNOWN')}",
                            title=result_item.get("test_name", "Security Issue"),
                            description=result_item.get("issue_text", ""),
                            severity=result_item.get("issue_severity", "medium").lower(),
                            confidence=self._map_bandit_confidence(result_item.get("issue_confidence", "MEDIUM")),
                            issue_type=CodeIssueType.VULNERABILITY,
                            security_domain=self._map_security_domain(result_item.get("test_id", "")),
                            file_path=result_item.get("filename", ""),
                            line_number=result_item.get("line_number"),
                            code_snippet=result_item.get("code", ""),
                            rule_id=result_item.get("test_id", ""),
                            tool_source="bandit"
                        )
                        issues.append(issue)

                except json.JSONDecodeError:
                    self.logger.warning("Failed to parse Bandit JSON output")

            # Clean up
            os.unlink(temp_file)

        except subprocess.TimeoutExpired:
            self.logger.warning("Bandit analysis timed out")
        except Exception as e:
            self.logger.error(f"Error running Bandit analysis: {e}")

        return issues

    async def _run_semgrep_analysis(self, project_path: Path) -> List[CodeIssue]:
        """Run Semgrep security analysis."""
        issues = []

        try:
            # Run Semgrep with security rules
            cmd = [
                "semgrep",
                "--config=p/security-audit",
                "--json",
                "--timeout=300",
                str(project_path)
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300
            )

            if result.stdout:
                try:
                    semgrep_data = json.loads(result.stdout)

                    for finding in semgrep_data.get("results", []):
                        issue = CodeIssue(
                            id=f"SEMGREP-{finding.get('check_id', 'UNKNOWN')}",
                            title=finding.get("extra", {}).get("message", "Security Finding"),
                            description=finding.get("extra", {}).get("message", ""),
                            severity=finding.get("extra", {}).get("severity", "medium"),
                            confidence=0.8,  # Semgrep generally has good confidence
                            issue_type=CodeIssueType.VULNERABILITY,
                            file_path=finding.get("path", ""),
                            line_number=finding.get("start", {}).get("line"),
                            column_number=finding.get("start", {}).get("col"),
                            rule_id=finding.get("check_id", ""),
                            tool_source="semgrep"
                        )
                        issues.append(issue)

                except json.JSONDecodeError:
                    self.logger.warning("Failed to parse Semgrep JSON output")

        except subprocess.TimeoutExpired:
            self.logger.warning("Semgrep analysis timed out")
        except FileNotFoundError:
            self.logger.info("Semgrep not available, skipping analysis")
        except Exception as e:
            self.logger.error(f"Error running Semgrep analysis: {e}")

        return issues

    async def _run_custom_analysis(self, files: List[Path]) -> List[CodeIssue]:
        """Run custom pattern-based security analysis."""
        issues = []

        for file_path in files:
            try:
                content = file_path.read_text(encoding='utf-8', errors='ignore')
                file_issues = self._analyze_file_content(file_path, content)
                issues.extend(file_issues)

            except Exception as e:
                self.logger.debug(f"Error analyzing file {file_path}: {e}")

        return issues

    def _analyze_file_content(self, file_path: Path, content: str) -> List[CodeIssue]:
        """Analyze file content using custom security patterns."""
        issues = []

        for category, patterns in self.security_patterns.items():
            for pattern_info in patterns:
                pattern = pattern_info["pattern"]
                matches = re.finditer(pattern, content, re.MULTILINE)

                for match in matches:
                    # Calculate line number
                    line_number = content[:match.start()].count('\n') + 1

                    # Extract code snippet
                    lines = content.split('\n')
                    start_line = max(0, line_number - 2)
                    end_line = min(len(lines), line_number + 2)
                    snippet = '\n'.join(lines[start_line:end_line])

                    issue = CodeIssue(
                        id=f"CUSTOM-{hashlib.md5(f'{file_path}{line_number}{pattern}'.encode()).hexdigest()[:8]}",
                        title=pattern_info["description"],
                        description=pattern_info["description"],
                        severity=pattern_info["severity"],
                        confidence=0.7,  # Medium confidence for pattern matching
                        issue_type=CodeIssueType.VULNERABILITY,
                        security_domain=self._map_security_domain_from_category(category),
                        file_path=str(file_path),
                        line_number=line_number,
                        code_snippet=snippet,
                        cwe_id=pattern_info.get("cwe"),
                        owasp_category=pattern_info.get("owasp"),
                        tool_source="custom_patterns"
                    )
                    issues.append(issue)

        return issues

    async def _run_ast_analysis(self, files: List[Path]) -> List[CodeIssue]:
        """Run AST-based analysis for Python files."""
        issues = []
        python_files = [f for f in files if f.suffix == ".py"]

        for file_path in python_files:
            try:
                content = file_path.read_text(encoding='utf-8')
                tree = ast.parse(content)
                file_issues = self._analyze_python_ast(file_path, tree, content)
                issues.extend(file_issues)

            except SyntaxError:
                self.logger.debug(f"Syntax error in {file_path}, skipping AST analysis")
            except Exception as e:
                self.logger.debug(f"Error in AST analysis for {file_path}: {e}")

        return issues

    def _analyze_python_ast(self, file_path: Path, tree: ast.AST, content: str) -> List[CodeIssue]:
        """Analyze Python AST for security issues."""
        issues = []
        lines = content.split('\n')

        class SecurityVisitor(ast.NodeVisitor):
            def __init__(self, analyzer):
                self.analyzer = analyzer
                self.issues = []

            def visit_Call(self, node):
                # Check for dangerous function calls
                if isinstance(node.func, ast.Name):
                    if node.func.id == 'eval':
                        self.add_issue(
                            node, "Use of eval() function",
                            "Use of eval() can lead to code injection",
                            "high", "CWE-95"
                        )
                    elif node.func.id == 'exec':
                        self.add_issue(
                            node, "Use of exec() function",
                            "Use of exec() can lead to code injection",
                            "high", "CWE-95"
                        )

                elif isinstance(node.func, ast.Attribute):
                    # Check subprocess calls with shell=True
                    if (node.func.attr in ['call', 'run', 'Popen'] and
                        any(isinstance(kw.value, ast.Constant) and kw.value.value is True
                            for kw in node.keywords if kw.arg == 'shell')):
                        self.add_issue(
                            node, "Subprocess with shell=True",
                            "Using shell=True can lead to command injection",
                            "medium", "CWE-78"
                        )

                self.generic_visit(node)

            def visit_Import(self, node):
                # Check for imports of insecure modules
                for alias in node.names:
                    if alias.name in ['pickle', 'cPickle']:
                        self.add_issue(
                            node, "Insecure pickle import",
                            "pickle module can execute arbitrary code during deserialization",
                            "medium", "CWE-502"
                        )

                self.generic_visit(node)

            def add_issue(self, node, title, description, severity, cwe_id):
                issue = CodeIssue(
                    id=f"AST-{hashlib.md5(f'{file_path}{node.lineno}{title}'.encode()).hexdigest()[:8]}",
                    title=title,
                    description=description,
                    severity=severity,
                    confidence=0.8,
                    issue_type=CodeIssueType.VULNERABILITY,
                    file_path=str(file_path),
                    line_number=node.lineno,
                    code_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else "",
                    cwe_id=cwe_id,
                    tool_source="ast_analysis"
                )
                self.issues.append(issue)

        visitor = SecurityVisitor(self)
        visitor.visit(tree)
        return visitor.issues

    def _map_bandit_confidence(self, confidence: str) -> float:
        """Map Bandit confidence to float."""
        mapping = {"HIGH": 0.9, "MEDIUM": 0.7, "LOW": 0.4}
        return mapping.get(confidence, 0.5)

    def _map_security_domain(self, test_id: str) -> Optional[SecurityDomain]:
        """Map Bandit test ID to security domain."""
        domain_mapping = {
            "B101": SecurityDomain.ERROR_HANDLING,  # assert_used
            "B102": SecurityDomain.CONFIGURATION,   # exec_used
            "B103": SecurityDomain.CONFIGURATION,   # set_bad_file_permissions
            "B108": SecurityDomain.DEPENDENCIES,    # hardcoded_tmp_directory
            "B201": SecurityDomain.INJECTION,       # flask_debug_true
            "B301": SecurityDomain.CRYPTOGRAPHY,    # pickle
            "B302": SecurityDomain.CRYPTOGRAPHY,    # marshal
            "B303": SecurityDomain.CRYPTOGRAPHY,    # md5
            "B324": SecurityDomain.CRYPTOGRAPHY,    # md5
            "B401": SecurityDomain.INJECTION,       # import_telnetlib
            "B501": SecurityDomain.INPUT_VALIDATION,# request_with_no_cert_validation
            "B601": SecurityDomain.INJECTION,       # paramiko_calls
            "B602": SecurityDomain.INJECTION,       # subprocess_popen_with_shell_equals_true
        }
        return domain_mapping.get(test_id)

    def _map_security_domain_from_category(self, category: str) -> Optional[SecurityDomain]:
        """Map pattern category to security domain."""
        mapping = {
            "sql_injection": SecurityDomain.INJECTION,
            "xss_patterns": SecurityDomain.INJECTION,
            "crypto_issues": SecurityDomain.CRYPTOGRAPHY,
            "hardcoded_secrets": SecurityDomain.AUTHENTICATION,
            "path_traversal": SecurityDomain.INPUT_VALIDATION,
            "command_injection": SecurityDomain.INJECTION,
        }
        return mapping.get(category)

    def _count_lines_of_code(self, files: List[Path]) -> int:
        """Count total lines of code in analyzed files."""
        total_lines = 0
        for file_path in files:
            try:
                content = file_path.read_text(encoding='utf-8', errors='ignore')
                total_lines += len([line for line in content.split('\n') if line.strip()])
            except:
                pass
        return total_lines

    def _generate_scan_id(self, project_path: Path) -> str:
        """Generate unique scan identifier."""
        import time
        content = f"{project_path}_{time.time()}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def _generate_summary(self, issues: List[CodeIssue]) -> Dict[str, Any]:
        """Generate analysis summary statistics."""
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        domain_counts = {}
        tool_counts = {}

        for issue in issues:
            # Count by severity
            severity_counts[issue.severity] += 1

            # Count by security domain
            if issue.security_domain:
                domain = issue.security_domain.value
                domain_counts[domain] = domain_counts.get(domain, 0) + 1

            # Count by tool
            tool = issue.tool_source or "unknown"
            tool_counts[tool] = tool_counts.get(tool, 0) + 1

        return {
            "total_issues": len(issues),
            "severity_distribution": severity_counts,
            "security_domain_distribution": domain_counts,
            "tool_distribution": tool_counts,
            "risk_score": self._calculate_risk_score(issues)
        }

    def _calculate_risk_score(self, issues: List[CodeIssue]) -> float:
        """Calculate overall security risk score (0-100)."""
        if not issues:
            return 0.0

        severity_weights = {"critical": 10.0, "high": 6.0, "medium": 3.0, "low": 1.0}

        total_score = sum(
            severity_weights.get(issue.severity, 0) * issue.confidence
            for issue in issues
        )

        # Normalize to 0-100 scale
        return min(100.0, total_score / len(issues) * 10)

    def export_results(self, result: AnalysisResult, format: str = "json") -> str:
        """Export analysis results in specified format."""
        if format.lower() == "json":
            return json.dumps(asdict(result), indent=2, default=str)
        elif format.lower() == "sarif":
            return self._export_sarif(result)
        elif format.lower() == "csv":
            return self._export_csv(result)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def _export_sarif(self, result: AnalysisResult) -> str:
        """Export results in SARIF 2.1.0 format."""
        sarif_report = {
            "version": "2.1.0",
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "Nova Forge Code Security Analyzer",
                            "version": "1.0.0"
                        }
                    },
                    "results": []
                }
            ]
        }

        for issue in result.issues:
            sarif_result = {
                "ruleId": issue.rule_id or issue.id,
                "message": {"text": issue.description},
                "level": self._map_sarif_level(issue.severity),
                "locations": []
            }

            if issue.file_path:
                sarif_result["locations"].append({
                    "physicalLocation": {
                        "artifactLocation": {"uri": issue.file_path},
                        "region": {
                            "startLine": issue.line_number or 1,
                            "startColumn": issue.column_number or 1
                        }
                    }
                })

            sarif_report["runs"][0]["results"].append(sarif_result)

        return json.dumps(sarif_report, indent=2)

    def _export_csv(self, result: AnalysisResult) -> str:
        """Export results in CSV format."""
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)

        # Header
        writer.writerow([
            "ID", "Title", "Severity", "File", "Line", "Description",
            "CWE", "OWASP", "Tool", "Confidence"
        ])

        # Issues
        for issue in result.issues:
            writer.writerow([
                issue.id, issue.title, issue.severity,
                issue.file_path or "", issue.line_number or "",
                issue.description, issue.cwe_id or "",
                issue.owasp_category or "", issue.tool_source or "",
                f"{issue.confidence:.2f}"
            ])

        return output.getvalue()

    def _map_sarif_level(self, severity: str) -> str:
        """Map severity to SARIF level."""
        mapping = {
            "critical": "error",
            "high": "error",
            "medium": "warning",
            "low": "note"
        }
        return mapping.get(severity, "warning")


# CLI Interface
async def main():
    """Main CLI interface for code security analyzer."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Code Security Analyzer")
    parser.add_argument("project_path", nargs="?", default=".",
                       help="Path to project/code to analyze")
    parser.add_argument("--output-format", default="json",
                       choices=["json", "sarif", "csv"],
                       help="Output format")
    parser.add_argument("--output-file", help="Output file path")
    parser.add_argument("--include-patterns", nargs="*",
                       help="File patterns to include")
    parser.add_argument("--exclude-patterns", nargs="*",
                       help="Additional file patterns to exclude")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Initialize analyzer
    analyzer = CodeSecurityAnalyzer()

    try:
        # Run analysis
        result = await analyzer.analyze(
            args.project_path,
            args.include_patterns,
            args.exclude_patterns
        )

        # Export results
        output = analyzer.export_results(result, args.output_format)

        # Output results
        if args.output_file:
            with open(args.output_file, 'w') as f:
                f.write(output)
            print(f"Analysis results saved to {args.output_file}")
        else:
            print(output)

        # Print summary
        print(f"\nAnalysis Summary:")
        print(f"Files analyzed: {result.files_analyzed}")
        print(f"Issues found: {len(result.issues)}")
        print(f"Risk score: {result.summary['risk_score']:.1f}/100")

        # Exit with appropriate code
        critical_issues = sum(1 for issue in result.issues if issue.severity == "critical")
        high_issues = sum(1 for issue in result.issues if issue.severity == "high")

        if critical_issues > 0:
            print(f"CRITICAL: {critical_issues} critical security issues found")
            exit(1)
        elif high_issues > 5:
            print(f"WARNING: {high_issues} high severity issues found")
            exit(1)
        else:
            print("Analysis completed successfully")
            exit(0)

    except Exception as e:
        logging.error(f"Analysis failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())