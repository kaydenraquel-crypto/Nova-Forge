"""
Static Application Security Testing (SAST) Scanner for Nova Forge

This module provides comprehensive SAST scanning capabilities integrating
multiple tools for static code analysis and security vulnerability detection.
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass


@dataclass
class SASTFinding:
    """Represents a SAST finding."""
    id: str
    title: str
    description: str
    severity: str
    confidence: float
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    code_snippet: Optional[str] = None
    cwe_id: Optional[str] = None
    rule_id: Optional[str] = None
    tool_source: Optional[str] = None


class SASTScanner:
    """
    Static Application Security Testing scanner.

    Integrates multiple SAST tools to provide comprehensive static code
    analysis for security vulnerabilities and code quality issues.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize SAST scanner."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Tool availability
        self._tool_availability = {}
        self._check_tool_availability()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default SAST scanner configuration."""
        return {
            "tools": {
                "bandit": {
                    "enabled": True,
                    "confidence_levels": ["HIGH", "MEDIUM"],
                    "severity_levels": ["HIGH", "MEDIUM", "LOW"],
                    "exclude_paths": ["test*", "*/tests/*", "__pycache__"],
                    "skip_tests": ["B101"]  # Skip assert_used in tests
                },
                "semgrep": {
                    "enabled": True,
                    "rulesets": ["p/security-audit", "p/owasp-top-ten", "p/python"],
                    "custom_rules_path": None,
                    "max_memory_mb": 2048
                },
                "pylint": {
                    "enabled": True,
                    "security_checks": True,
                    "plugins": ["pylint-django", "pylint-flask"],
                    "disable_checks": ["C", "R"]  # Focus on security, not style
                },
                "flake8": {
                    "enabled": True,
                    "security_plugins": ["flake8-bandit", "flake8-security"],
                    "max_line_length": 120
                }
            },
            "scan_timeout": 600,  # 10 minutes
            "parallel_execution": True,
            "output_formats": ["json", "sarif"],
            "deduplication": {
                "enabled": True,
                "similarity_threshold": 0.8
            }
        }

    def _check_tool_availability(self):
        """Check availability of SAST tools."""
        tools_to_check = {
            "bandit": ["python", "-m", "bandit", "--version"],
            "semgrep": ["semgrep", "--version"],
            "pylint": ["pylint", "--version"],
            "flake8": ["flake8", "--version"]
        }

        for tool, cmd in tools_to_check.items():
            try:
                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=10
                )
                self._tool_availability[tool] = result.returncode == 0
                if self._tool_availability[tool]:
                    self.logger.debug(f"{tool} is available")
                else:
                    self.logger.warning(f"{tool} is not available")
            except Exception as e:
                self._tool_availability[tool] = False
                self.logger.warning(f"Failed to check {tool} availability: {e}")

    async def scan(
        self,
        target_path: Union[str, Path],
        scan_options: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform SAST scan on target path.

        Args:
            target_path: Path to scan
            scan_options: Additional scan options

        Returns:
            List of findings from all SAST tools
        """
        target_path = Path(target_path)
        scan_options = scan_options or {}

        self.logger.info(f"Starting SAST scan of {target_path}")

        all_findings = []
        scan_tasks = []

        # Run tools in parallel if enabled
        if self.config["parallel_execution"]:
            # Bandit scan
            if self._should_run_tool("bandit", target_path):
                scan_tasks.append(self._run_bandit(target_path, scan_options))

            # Semgrep scan
            if self._should_run_tool("semgrep", target_path):
                scan_tasks.append(self._run_semgrep(target_path, scan_options))

            # Pylint scan
            if self._should_run_tool("pylint", target_path):
                scan_tasks.append(self._run_pylint(target_path, scan_options))

            # Flake8 scan
            if self._should_run_tool("flake8", target_path):
                scan_tasks.append(self._run_flake8(target_path, scan_options))

            # Execute all scans in parallel
            if scan_tasks:
                results = await asyncio.gather(*scan_tasks, return_exceptions=True)
                for result in results:
                    if isinstance(result, Exception):
                        self.logger.error(f"SAST scan failed: {result}")
                    elif isinstance(result, list):
                        all_findings.extend(result)
        else:
            # Run tools sequentially
            if self._should_run_tool("bandit", target_path):
                bandit_findings = await self._run_bandit(target_path, scan_options)
                all_findings.extend(bandit_findings)

            if self._should_run_tool("semgrep", target_path):
                semgrep_findings = await self._run_semgrep(target_path, scan_options)
                all_findings.extend(semgrep_findings)

            if self._should_run_tool("pylint", target_path):
                pylint_findings = await self._run_pylint(target_path, scan_options)
                all_findings.extend(pylint_findings)

            if self._should_run_tool("flake8", target_path):
                flake8_findings = await self._run_flake8(target_path, scan_options)
                all_findings.extend(flake8_findings)

        # Deduplicate findings if enabled
        if self.config["deduplication"]["enabled"]:
            all_findings = self._deduplicate_findings(all_findings)

        self.logger.info(f"SAST scan complete: found {len(all_findings)} issues")
        return all_findings

    def _should_run_tool(self, tool_name: str, target_path: Path) -> bool:
        """Check if a tool should be run."""
        tool_config = self.config["tools"].get(tool_name, {})

        # Check if tool is enabled and available
        if not tool_config.get("enabled", False):
            return False

        if not self._tool_availability.get(tool_name, False):
            self.logger.warning(f"Skipping {tool_name}: tool not available")
            return False

        # Tool-specific checks
        if tool_name in ["bandit", "pylint"] and not self._has_python_files(target_path):
            self.logger.debug(f"Skipping {tool_name}: no Python files found")
            return False

        return True

    def _has_python_files(self, target_path: Path) -> bool:
        """Check if target path contains Python files."""
        if target_path.is_file():
            return target_path.suffix == ".py"

        return any(target_path.rglob("*.py"))

    async def _run_bandit(
        self,
        target_path: Path,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run Bandit security linter for Python."""
        findings = []
        tool_config = self.config["tools"]["bandit"]

        try:
            # Build Bandit command
            cmd = ["python", "-m", "bandit", "-f", "json"]

            # Add confidence levels
            if tool_config.get("confidence_levels"):
                confidence = ",".join(tool_config["confidence_levels"])
                cmd.extend(["-i", confidence])

            # Add severity levels
            if tool_config.get("severity_levels"):
                severity = ",".join(tool_config["severity_levels"])
                cmd.extend(["-l", severity])

            # Add exclude paths
            if tool_config.get("exclude_paths"):
                for exclude in tool_config["exclude_paths"]:
                    cmd.extend(["--exclude", exclude])

            # Skip specific tests
            if tool_config.get("skip_tests"):
                for skip in tool_config["skip_tests"]:
                    cmd.extend(["--skip", skip])

            # Add recursive flag for directories
            if target_path.is_dir():
                cmd.extend(["-r", str(target_path)])
            else:
                cmd.append(str(target_path))

            # Execute Bandit
            self.logger.debug(f"Running Bandit: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config["scan_timeout"],
                cwd=target_path.parent if target_path.is_file() else target_path
            )

            # Parse Bandit output
            if result.stdout:
                try:
                    bandit_data = json.loads(result.stdout)

                    for issue in bandit_data.get("results", []):
                        finding = {
                            "id": f"BANDIT-{issue.get('test_id', 'UNKNOWN')}",
                            "title": issue.get("test_name", "Security Issue"),
                            "description": issue.get("issue_text", ""),
                            "severity": issue.get("issue_severity", "medium").lower(),
                            "confidence": self._map_bandit_confidence(
                                issue.get("issue_confidence", "MEDIUM")
                            ),
                            "file_path": issue.get("filename"),
                            "line_number": issue.get("line_number"),
                            "code_snippet": issue.get("code", ""),
                            "rule_id": issue.get("test_id"),
                            "tool_source": "bandit"
                        }
                        findings.append(finding)

                except json.JSONDecodeError as e:
                    self.logger.warning(f"Failed to parse Bandit JSON output: {e}")

        except subprocess.TimeoutExpired:
            self.logger.error("Bandit scan timed out")
        except Exception as e:
            self.logger.error(f"Error running Bandit: {e}")

        return findings

    async def _run_semgrep(
        self,
        target_path: Path,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run Semgrep static analysis."""
        findings = []
        tool_config = self.config["tools"]["semgrep"]

        try:
            # Build Semgrep command
            cmd = ["semgrep", "--json", "--quiet"]

            # Add rulesets
            rulesets = tool_config.get("rulesets", ["p/security-audit"])
            for ruleset in rulesets:
                cmd.extend(["--config", ruleset])

            # Add custom rules if specified
            if tool_config.get("custom_rules_path"):
                cmd.extend(["--config", tool_config["custom_rules_path"]])

            # Memory limit
            if tool_config.get("max_memory_mb"):
                cmd.extend(["--max-memory", str(tool_config["max_memory_mb"])])

            # Timeout
            cmd.extend(["--timeout", str(self.config["scan_timeout"])])

            # Target path
            cmd.append(str(target_path))

            # Execute Semgrep
            self.logger.debug(f"Running Semgrep: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config["scan_timeout"] + 60  # Extra buffer
            )

            # Parse Semgrep output
            if result.stdout:
                try:
                    semgrep_data = json.loads(result.stdout)

                    for finding in semgrep_data.get("results", []):
                        issue = {
                            "id": f"SEMGREP-{finding.get('check_id', 'UNKNOWN')}",
                            "title": finding.get("extra", {}).get("message", "Security Finding"),
                            "description": finding.get("extra", {}).get("message", ""),
                            "severity": finding.get("extra", {}).get("severity", "medium"),
                            "confidence": 0.8,  # Semgrep has good accuracy
                            "file_path": finding.get("path"),
                            "line_number": finding.get("start", {}).get("line"),
                            "column_number": finding.get("start", {}).get("col"),
                            "rule_id": finding.get("check_id"),
                            "tool_source": "semgrep"
                        }

                        # Extract CWE if available
                        metadata = finding.get("extra", {}).get("metadata", {})
                        if "cwe" in metadata:
                            issue["cwe_id"] = f"CWE-{metadata['cwe'][0]}"
                        elif "cwe" in finding.get("extra", {}).get("message", "").lower():
                            # Try to extract CWE from message
                            import re
                            cwe_match = re.search(r'CWE-(\d+)', issue["description"], re.IGNORECASE)
                            if cwe_match:
                                issue["cwe_id"] = f"CWE-{cwe_match.group(1)}"

                        findings.append(issue)

                except json.JSONDecodeError as e:
                    self.logger.warning(f"Failed to parse Semgrep JSON output: {e}")

        except subprocess.TimeoutExpired:
            self.logger.error("Semgrep scan timed out")
        except Exception as e:
            self.logger.error(f"Error running Semgrep: {e}")

        return findings

    async def _run_pylint(
        self,
        target_path: Path,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run Pylint with security focus."""
        findings = []
        tool_config = self.config["tools"]["pylint"]

        # Skip if not security focused
        if not tool_config.get("security_checks", False):
            return findings

        try:
            # Build Pylint command
            cmd = ["pylint", "--output-format=json"]

            # Load security plugins
            plugins = tool_config.get("plugins", [])
            if plugins:
                cmd.extend(["--load-plugins", ",".join(plugins)])

            # Disable non-security checks if configured
            disable_checks = tool_config.get("disable_checks", [])
            if disable_checks:
                cmd.extend(["--disable", ",".join(disable_checks)])

            # Enable specific security checks
            cmd.extend([
                "--enable=W1201,W1202,W1203",  # Logging issues
                "--enable=W1300,W1301,W1302,W1303,W1305,W1306",  # String formatting
                "--enable=W1401,W1402,W1403",  # Anomalous backslash
            ])

            # Target path
            if target_path.is_dir():
                # Find Python files
                python_files = list(target_path.rglob("*.py"))
                if not python_files:
                    return findings
                cmd.extend([str(f) for f in python_files[:50]])  # Limit files
            else:
                cmd.append(str(target_path))

            # Execute Pylint
            self.logger.debug(f"Running Pylint: {' '.join(cmd[:10])}...")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config["scan_timeout"]
            )

            # Parse Pylint output
            if result.stdout:
                try:
                    pylint_data = json.loads(result.stdout)

                    # Filter for security-relevant messages
                    security_codes = ["W12", "W13", "W14", "E", "F", "R1"]  # Warnings, errors, refactor

                    for message in pylint_data:
                        if any(message.get("message-id", "").startswith(code) for code in security_codes):
                            finding = {
                                "id": f"PYLINT-{message.get('message-id', 'UNKNOWN')}",
                                "title": message.get("symbol", "Code Quality Issue"),
                                "description": message.get("message", ""),
                                "severity": self._map_pylint_severity(message.get("type", "info")),
                                "confidence": 0.6,  # Medium confidence for Pylint
                                "file_path": message.get("path"),
                                "line_number": message.get("line"),
                                "column_number": message.get("column"),
                                "rule_id": message.get("message-id"),
                                "tool_source": "pylint"
                            }
                            findings.append(finding)

                except json.JSONDecodeError as e:
                    self.logger.warning(f"Failed to parse Pylint JSON output: {e}")

        except subprocess.TimeoutExpired:
            self.logger.error("Pylint scan timed out")
        except Exception as e:
            self.logger.error(f"Error running Pylint: {e}")

        return findings

    async def _run_flake8(
        self,
        target_path: Path,
        scan_options: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Run Flake8 with security plugins."""
        findings = []
        tool_config = self.config["tools"]["flake8"]

        try:
            # Build Flake8 command
            cmd = ["flake8", "--format=json"]

            # Max line length
            if tool_config.get("max_line_length"):
                cmd.extend(["--max-line-length", str(tool_config["max_line_length"])])

            # Focus on security checks (if plugins available)
            security_codes = ["S", "B", "DUO"]  # Security, Bandit, Dlint
            cmd.extend(["--select", ",".join(security_codes)])

            # Target path
            cmd.append(str(target_path))

            # Execute Flake8
            self.logger.debug(f"Running Flake8: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config["scan_timeout"]
            )

            # Parse Flake8 output
            if result.stdout:
                try:
                    flake8_data = json.loads(result.stdout)

                    for issue in flake8_data:
                        finding = {
                            "id": f"FLAKE8-{issue.get('code', 'UNKNOWN')}",
                            "title": f"Flake8 {issue.get('code', 'Issue')}",
                            "description": issue.get("text", ""),
                            "severity": self._map_flake8_severity(issue.get("code", "")),
                            "confidence": 0.7,
                            "file_path": issue.get("filename"),
                            "line_number": issue.get("line_number"),
                            "column_number": issue.get("column_number"),
                            "rule_id": issue.get("code"),
                            "tool_source": "flake8"
                        }
                        findings.append(finding)

                except json.JSONDecodeError as e:
                    self.logger.warning(f"Failed to parse Flake8 JSON output: {e}")

        except subprocess.TimeoutExpired:
            self.logger.error("Flake8 scan timed out")
        except Exception as e:
            self.logger.error(f"Error running Flake8: {e}")

        return findings

    def _map_bandit_confidence(self, confidence: str) -> float:
        """Map Bandit confidence to float."""
        mapping = {"HIGH": 0.9, "MEDIUM": 0.7, "LOW": 0.4}
        return mapping.get(confidence.upper(), 0.5)

    def _map_pylint_severity(self, msg_type: str) -> str:
        """Map Pylint message type to severity."""
        mapping = {
            "error": "high",
            "warning": "medium",
            "refactor": "low",
            "convention": "low",
            "info": "low"
        }
        return mapping.get(msg_type.lower(), "medium")

    def _map_flake8_severity(self, code: str) -> str:
        """Map Flake8 code to severity."""
        if not code:
            return "medium"

        # Security codes are typically high priority
        if code.startswith(("S", "B6", "B3", "B5")):  # Security, Critical Bandit
            return "high"
        elif code.startswith("B"):  # Other Bandit
            return "medium"
        else:
            return "low"

    def _deduplicate_findings(self, findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate findings based on similarity."""
        if not findings:
            return findings

        threshold = self.config["deduplication"]["similarity_threshold"]
        unique_findings = []

        for finding in findings:
            is_duplicate = False

            for unique_finding in unique_findings:
                similarity = self._calculate_similarity(finding, unique_finding)
                if similarity >= threshold:
                    # Keep the finding with higher confidence
                    if finding.get("confidence", 0) > unique_finding.get("confidence", 0):
                        unique_findings.remove(unique_finding)
                        unique_findings.append(finding)
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique_findings.append(finding)

        removed_count = len(findings) - len(unique_findings)
        if removed_count > 0:
            self.logger.info(f"Removed {removed_count} duplicate findings")

        return unique_findings

    def _calculate_similarity(self, finding1: Dict[str, Any], finding2: Dict[str, Any]) -> float:
        """Calculate similarity between two findings."""
        # Simple similarity based on file path, line number, and description
        similarity_score = 0.0
        total_weight = 0.0

        # File path similarity (weight: 0.3)
        if finding1.get("file_path") == finding2.get("file_path"):
            similarity_score += 0.3
        total_weight += 0.3

        # Line number similarity (weight: 0.2)
        line1 = finding1.get("line_number")
        line2 = finding2.get("line_number")
        if line1 and line2:
            line_diff = abs(line1 - line2)
            if line_diff == 0:
                similarity_score += 0.2
            elif line_diff <= 2:  # Within 2 lines
                similarity_score += 0.1
        total_weight += 0.2

        # Description similarity (weight: 0.5)
        desc1 = finding1.get("description", "").lower()
        desc2 = finding2.get("description", "").lower()
        if desc1 and desc2:
            # Simple word overlap
            words1 = set(desc1.split())
            words2 = set(desc2.split())
            if words1 and words2:
                overlap = len(words1.intersection(words2))
                total_words = len(words1.union(words2))
                desc_similarity = overlap / total_words
                similarity_score += desc_similarity * 0.5
        total_weight += 0.5

        return similarity_score / total_weight if total_weight > 0 else 0.0


# CLI Interface
async def main():
    """Main CLI interface for SAST scanner."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge SAST Scanner")
    parser.add_argument("target", help="Path to scan")
    parser.add_argument("--tools", nargs="*",
                       choices=["bandit", "semgrep", "pylint", "flake8"],
                       help="Specific tools to run")
    parser.add_argument("--output-format", default="json",
                       choices=["json", "sarif"],
                       help="Output format")
    parser.add_argument("--output-file", help="Output file path")
    parser.add_argument("--config-file", help="Configuration file path")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Load configuration
    config = None
    if args.config_file:
        with open(args.config_file, 'r') as f:
            config = json.load(f)

    # Initialize scanner
    scanner = SASTScanner(config)

    # Override enabled tools if specified
    if args.tools:
        for tool in ["bandit", "semgrep", "pylint", "flake8"]:
            scanner.config["tools"][tool]["enabled"] = tool in args.tools

    try:
        # Run scan
        findings = await scanner.scan(args.target)

        # Output results
        if args.output_format == "json":
            output = json.dumps(findings, indent=2, default=str)
        elif args.output_format == "sarif":
            # Convert to SARIF format (simplified)
            sarif_report = {
                "version": "2.1.0",
                "runs": [{
                    "tool": {"driver": {"name": "Nova Forge SAST Scanner"}},
                    "results": [
                        {
                            "ruleId": finding.get("rule_id", finding["id"]),
                            "message": {"text": finding["description"]},
                            "level": "error" if finding["severity"] in ["critical", "high"] else "warning",
                            "locations": [{
                                "physicalLocation": {
                                    "artifactLocation": {"uri": finding.get("file_path", "")},
                                    "region": {"startLine": finding.get("line_number", 1)}
                                }
                            }] if finding.get("file_path") else []
                        }
                        for finding in findings
                    ]
                }]
            }
            output = json.dumps(sarif_report, indent=2)

        if args.output_file:
            with open(args.output_file, 'w') as f:
                f.write(output)
            print(f"Results saved to {args.output_file}")
        else:
            print(output)

        # Print summary
        print(f"\nScan Summary:")
        print(f"Total findings: {len(findings)}")

        severity_counts = {}
        for finding in findings:
            severity = finding.get("severity", "unknown")
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        for severity, count in severity_counts.items():
            print(f"{severity.title()}: {count}")

    except Exception as e:
        logging.error(f"SAST scan failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())