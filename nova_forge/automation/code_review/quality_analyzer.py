"""
Quality Analyzer for Nova Forge Code Review System

This module integrates multiple static analysis tools to provide comprehensive
code quality analysis including security, style, type checking, and best practices.
"""

import asyncio
import logging
import subprocess
import json
import os
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional
import re

from .review_engine import ReviewFinding, ReviewSeverity, ReviewCategory


class QualityAnalyzer:
    """
    Integrates multiple static analysis tools for comprehensive quality analysis.

    Supports:
    - Bandit (security analysis)
    - Flake8 (style and quality)
    - MyPy (type checking)
    - Pylint (code quality)
    - Safety (dependency security)
    """

    def __init__(self, config: Dict[str, Any]):
        """Initialize the quality analyzer with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.enabled_tools = config.get("enabled_analyzers", [])

    async def analyze(
        self, files: List[str], workspace_path: str
    ) -> Tuple[List[ReviewFinding], Dict[str, Any]]:
        """
        Analyze files using enabled static analysis tools.

        Args:
            files: List of file paths to analyze
            workspace_path: Root path of the workspace

        Returns:
            Tuple of (findings, metrics)
        """
        all_findings = []
        metrics = {}

        # Filter files by type for appropriate tools
        python_files = [f for f in files if f.endswith('.py')]
        js_files = [f for f in files if f.endswith(('.js', '.jsx', '.ts', '.tsx'))]
        yaml_files = [f for f in files if f.endswith(('.yml', '.yaml'))]

        # Run Python analysis tools
        if python_files:
            if "bandit" in self.enabled_tools:
                findings, tool_metrics = await self._run_bandit(python_files, workspace_path)
                all_findings.extend(findings)
                metrics["bandit"] = tool_metrics

            if "flake8" in self.enabled_tools:
                findings, tool_metrics = await self._run_flake8(python_files, workspace_path)
                all_findings.extend(findings)
                metrics["flake8"] = tool_metrics

            if "mypy" in self.enabled_tools:
                findings, tool_metrics = await self._run_mypy(python_files, workspace_path)
                all_findings.extend(findings)
                metrics["mypy"] = tool_metrics

            if "pylint" in self.enabled_tools:
                findings, tool_metrics = await self._run_pylint(python_files, workspace_path)
                all_findings.extend(findings)
                metrics["pylint"] = tool_metrics

        # Run dependency security analysis
        if "safety" in self.enabled_tools:
            findings, tool_metrics = await self._run_safety(workspace_path)
            all_findings.extend(findings)
            metrics["safety"] = tool_metrics

        # Calculate overall metrics
        overall_metrics = {
            "total_files_analyzed": len(files),
            "python_files_analyzed": len(python_files),
            "tools_executed": len([tool for tool in self.enabled_tools if tool in metrics]),
            "total_findings": len(all_findings)
        }
        metrics["overall"] = overall_metrics

        return all_findings, metrics

    async def _run_bandit(
        self, files: List[str], workspace_path: str
    ) -> Tuple[List[ReviewFinding], Dict[str, Any]]:
        """Run Bandit security analysis."""
        self.logger.info("Running Bandit security analysis")

        findings = []
        metrics = {"tool": "bandit", "files_scanned": len(files), "findings": 0}

        try:
            # Create temporary file list for bandit
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                for file_path in files:
                    f.write(f"{file_path}\n")
                file_list_path = f.name

            # Run bandit
            cmd = [
                "python", "-m", "bandit",
                "--format", "json",
                "--severity-level", "low",
                "--confidence-level", "low",
                "-f", file_list_path
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=workspace_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            # Clean up temp file
            os.unlink(file_list_path)

            if process.returncode == 0 or process.returncode == 1:  # 1 means issues found
                try:
                    bandit_output = json.loads(stdout.decode())
                    findings.extend(self._parse_bandit_output(bandit_output))
                    metrics["findings"] = len(findings)
                except json.JSONDecodeError as e:
                    self.logger.warning(f"Failed to parse Bandit JSON output: {e}")
            else:
                self.logger.warning(f"Bandit failed with return code {process.returncode}: {stderr.decode()}")

        except Exception as e:
            self.logger.error(f"Error running Bandit: {e}")
            metrics["error"] = str(e)

        return findings, metrics

    def _parse_bandit_output(self, bandit_output: Dict) -> List[ReviewFinding]:
        """Parse Bandit JSON output into ReviewFinding objects."""
        findings = []

        for result in bandit_output.get("results", []):
            # Map Bandit severity to our severity levels
            severity_map = {
                "LOW": ReviewSeverity.LOW,
                "MEDIUM": ReviewSeverity.MEDIUM,
                "HIGH": ReviewSeverity.HIGH
            }

            severity = severity_map.get(result.get("issue_severity", "MEDIUM"), ReviewSeverity.MEDIUM)

            finding = ReviewFinding(
                id=f"bandit_{result.get('test_id', 'unknown')}_{result.get('line_number', 0)}",
                file_path=result.get("filename", ""),
                line_number=result.get("line_number", 0),
                column=result.get("col_offset"),
                severity=severity,
                category=ReviewCategory.SECURITY,
                rule_id=result.get("test_id", ""),
                message=result.get("issue_text", "Security issue detected"),
                description=result.get("more_info", ""),
                confidence=self._map_confidence(result.get("issue_confidence", "MEDIUM")),
                tool="bandit"
            )

            findings.append(finding)

        return findings

    def _map_confidence(self, bandit_confidence: str) -> float:
        """Map Bandit confidence levels to numeric values."""
        confidence_map = {
            "LOW": 0.3,
            "MEDIUM": 0.6,
            "HIGH": 0.9
        }
        return confidence_map.get(bandit_confidence, 0.6)

    async def _run_flake8(
        self, files: List[str], workspace_path: str
    ) -> Tuple[List[ReviewFinding], Dict[str, Any]]:
        """Run Flake8 style and quality analysis."""
        self.logger.info("Running Flake8 style analysis")

        findings = []
        metrics = {"tool": "flake8", "files_scanned": len(files), "findings": 0}

        try:
            # Run flake8
            cmd = ["python", "-m", "flake8", "--format=json"] + files

            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=workspace_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0 or process.returncode == 1:
                # Parse line-by-line output (flake8 doesn't output valid JSON by default)
                output_lines = stdout.decode().strip().split('\n') if stdout else []
                findings.extend(self._parse_flake8_output(output_lines))
                metrics["findings"] = len(findings)
            else:
                self.logger.warning(f"Flake8 failed with return code {process.returncode}: {stderr.decode()}")

        except Exception as e:
            self.logger.error(f"Error running Flake8: {e}")
            metrics["error"] = str(e)

        return findings, metrics

    def _parse_flake8_output(self, output_lines: List[str]) -> List[ReviewFinding]:
        """Parse Flake8 output into ReviewFinding objects."""
        findings = []

        # Flake8 output format: filename:line:column: error_code message
        pattern = r"^(.+):(\d+):(\d+):\s+([A-Z]\d+)\s+(.+)$"

        for line in output_lines:
            if not line.strip():
                continue

            match = re.match(pattern, line)
            if match:
                file_path, line_num, column, error_code, message = match.groups()

                # Map error codes to severity and category
                severity, category = self._map_flake8_code(error_code)

                finding = ReviewFinding(
                    id=f"flake8_{error_code}_{line_num}_{column}",
                    file_path=file_path,
                    line_number=int(line_num),
                    column=int(column),
                    severity=severity,
                    category=category,
                    rule_id=error_code,
                    message=message,
                    description=f"Flake8 {error_code}: {message}",
                    tool="flake8"
                )

                findings.append(finding)

        return findings

    def _map_flake8_code(self, error_code: str) -> Tuple[ReviewSeverity, ReviewCategory]:
        """Map Flake8 error codes to severity and category."""
        code_prefix = error_code[0]

        # Map by error code prefix
        if code_prefix == 'E':  # Error
            if error_code.startswith('E9'):  # Runtime errors
                return ReviewSeverity.HIGH, ReviewCategory.RELIABILITY
            else:  # Style errors
                return ReviewSeverity.MEDIUM, ReviewCategory.STYLE
        elif code_prefix == 'W':  # Warning
            return ReviewSeverity.LOW, ReviewCategory.STYLE
        elif code_prefix == 'F':  # Flake (pyflakes)
            if error_code in ['F401', 'F811', 'F821', 'F822', 'F823']:  # Import/name issues
                return ReviewSeverity.MEDIUM, ReviewCategory.MAINTAINABILITY
            else:
                return ReviewSeverity.HIGH, ReviewCategory.RELIABILITY
        elif code_prefix == 'C':  # McCabe complexity
            return ReviewSeverity.MEDIUM, ReviewCategory.MAINTAINABILITY
        else:
            return ReviewSeverity.LOW, ReviewCategory.STYLE

    async def _run_mypy(
        self, files: List[str], workspace_path: str
    ) -> Tuple[List[ReviewFinding], Dict[str, Any]]:
        """Run MyPy type checking."""
        self.logger.info("Running MyPy type checking")

        findings = []
        metrics = {"tool": "mypy", "files_scanned": len(files), "findings": 0}

        try:
            # Run mypy with JSON output
            cmd = [
                "python", "-m", "mypy",
                "--show-error-codes",
                "--no-error-summary",
                "--no-pretty"
            ] + files

            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=workspace_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            # MyPy returns 1 when type errors are found, which is expected
            if process.returncode in [0, 1]:
                output_lines = stdout.decode().strip().split('\n') if stdout else []
                findings.extend(self._parse_mypy_output(output_lines))
                metrics["findings"] = len(findings)
            else:
                self.logger.warning(f"MyPy failed with return code {process.returncode}: {stderr.decode()}")

        except Exception as e:
            self.logger.error(f"Error running MyPy: {e}")
            metrics["error"] = str(e)

        return findings, metrics

    def _parse_mypy_output(self, output_lines: List[str]) -> List[ReviewFinding]:
        """Parse MyPy output into ReviewFinding objects."""
        findings = []

        # MyPy output format: filename:line: error: message [error-code]
        pattern = r"^(.+):(\d+):\s+(error|warning|note):\s+(.+?)(?:\s+\[([^\]]+)\])?$"

        for line in output_lines:
            if not line.strip():
                continue

            match = re.match(pattern, line)
            if match:
                file_path, line_num, level, message, error_code = match.groups()

                # Map MyPy levels to our severity
                severity_map = {
                    "error": ReviewSeverity.HIGH,
                    "warning": ReviewSeverity.MEDIUM,
                    "note": ReviewSeverity.INFO
                }

                severity = severity_map.get(level, ReviewSeverity.MEDIUM)

                finding = ReviewFinding(
                    id=f"mypy_{error_code or 'unknown'}_{line_num}",
                    file_path=file_path,
                    line_number=int(line_num),
                    column=None,
                    severity=severity,
                    category=ReviewCategory.RELIABILITY,
                    rule_id=error_code or "type-check",
                    message=message,
                    description=f"MyPy type checking: {message}",
                    tool="mypy"
                )

                findings.append(finding)

        return findings

    async def _run_pylint(
        self, files: List[str], workspace_path: str
    ) -> Tuple[List[ReviewFinding], Dict[str, Any]]:
        """Run Pylint code quality analysis."""
        self.logger.info("Running Pylint code quality analysis")

        findings = []
        metrics = {"tool": "pylint", "files_scanned": len(files), "findings": 0}

        try:
            # Run pylint with JSON output
            cmd = [
                "python", "-m", "pylint",
                "--output-format=json",
                "--disable=all",
                "--enable=C,R,W,E,F",  # Enable relevant categories
                "--score=no"
            ] + files

            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=workspace_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            # Pylint returns non-zero when issues are found
            if stdout:
                try:
                    pylint_output = json.loads(stdout.decode())
                    findings.extend(self._parse_pylint_output(pylint_output))
                    metrics["findings"] = len(findings)
                except json.JSONDecodeError as e:
                    self.logger.warning(f"Failed to parse Pylint JSON output: {e}")

        except Exception as e:
            self.logger.error(f"Error running Pylint: {e}")
            metrics["error"] = str(e)

        return findings, metrics

    def _parse_pylint_output(self, pylint_output: List[Dict]) -> List[ReviewFinding]:
        """Parse Pylint JSON output into ReviewFinding objects."""
        findings = []

        for result in pylint_output:
            # Map Pylint message types to our severity and category
            severity, category = self._map_pylint_type(result.get("type", "warning"))

            finding = ReviewFinding(
                id=f"pylint_{result.get('message-id', 'unknown')}_{result.get('line', 0)}",
                file_path=result.get("path", ""),
                line_number=result.get("line", 0),
                column=result.get("column"),
                severity=severity,
                category=category,
                rule_id=result.get("message-id", ""),
                message=result.get("message", ""),
                description=f"Pylint {result.get('symbol', '')}: {result.get('message', '')}",
                tool="pylint"
            )

            findings.append(finding)

        return findings

    def _map_pylint_type(self, msg_type: str) -> Tuple[ReviewSeverity, ReviewCategory]:
        """Map Pylint message types to severity and category."""
        type_map = {
            "error": (ReviewSeverity.HIGH, ReviewCategory.RELIABILITY),
            "warning": (ReviewSeverity.MEDIUM, ReviewCategory.MAINTAINABILITY),
            "refactor": (ReviewSeverity.LOW, ReviewCategory.MAINTAINABILITY),
            "convention": (ReviewSeverity.LOW, ReviewCategory.STYLE),
            "info": (ReviewSeverity.INFO, ReviewCategory.DOCUMENTATION)
        }

        return type_map.get(msg_type, (ReviewSeverity.MEDIUM, ReviewCategory.MAINTAINABILITY))

    async def _run_safety(
        self, workspace_path: str
    ) -> Tuple[List[ReviewFinding], Dict[str, Any]]:
        """Run Safety dependency security analysis."""
        self.logger.info("Running Safety dependency security analysis")

        findings = []
        metrics = {"tool": "safety", "dependencies_scanned": 0, "findings": 0}

        try:
            # Look for requirements files
            requirements_files = []
            for req_file in ["requirements.txt", "requirements-dev.txt", "requirements-test.txt"]:
                req_path = os.path.join(workspace_path, req_file)
                if os.path.exists(req_path):
                    requirements_files.append(req_path)

            if not requirements_files:
                self.logger.info("No requirements files found, skipping Safety analysis")
                return findings, metrics

            for req_file in requirements_files:
                # Run safety check
                cmd = [
                    "python", "-m", "safety", "check",
                    "--json",
                    "--file", req_file
                ]

                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    cwd=workspace_path,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )

                stdout, stderr = await process.communicate()

                if process.returncode in [0, 64]:  # 64 means vulnerabilities found
                    try:
                        if stdout:
                            safety_output = json.loads(stdout.decode())
                            file_findings = self._parse_safety_output(safety_output, req_file)
                            findings.extend(file_findings)
                    except json.JSONDecodeError as e:
                        self.logger.warning(f"Failed to parse Safety JSON output: {e}")

            metrics["dependencies_scanned"] = len(requirements_files)
            metrics["findings"] = len(findings)

        except Exception as e:
            self.logger.error(f"Error running Safety: {e}")
            metrics["error"] = str(e)

        return findings, metrics

    def _parse_safety_output(
        self, safety_output: List[Dict], requirements_file: str
    ) -> List[ReviewFinding]:
        """Parse Safety JSON output into ReviewFinding objects."""
        findings = []

        for vulnerability in safety_output:
            # Safety reports vulnerabilities with package info
            package_name = vulnerability.get("package_name", "unknown")
            vulnerability_id = vulnerability.get("vulnerability_id", "unknown")

            finding = ReviewFinding(
                id=f"safety_{vulnerability_id}_{package_name}",
                file_path=requirements_file,
                line_number=1,  # Requirements files don't have specific line numbers
                column=None,
                severity=ReviewSeverity.HIGH,  # All dependency vulnerabilities are high severity
                category=ReviewCategory.SECURITY,
                rule_id=vulnerability_id,
                message=f"Vulnerable dependency: {package_name}",
                description=vulnerability.get("advisory", "Security vulnerability in dependency"),
                suggestion=f"Update {package_name} to version {vulnerability.get('vulnerable_spec', 'latest')}",
                tool="safety"
            )

            findings.append(finding)

        return findings