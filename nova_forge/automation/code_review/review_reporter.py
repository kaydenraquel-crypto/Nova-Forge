"""
Review Reporter for Nova Forge Code Review System

This module generates various formats of code review reports including
JSON, Markdown, HTML, and integration formats for CI/CD systems.
"""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging

from .review_engine import ReviewReport, ReviewFinding, ReviewSeverity, ReviewCategory


class ReviewReporter:
    """
    Generates code review reports in multiple formats.

    Supports output formats:
    - JSON (machine-readable)
    - Markdown (human-readable, GitHub-compatible)
    - HTML (web-friendly with styling)
    - JUnit XML (CI/CD integration)
    - SARIF (security tools integration)
    """

    def __init__(self, config: Dict[str, Any]):
        """Initialize the review reporter with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)

    def export_report(
        self,
        report: ReviewReport,
        output_path: str,
        format: str = "json"
    ) -> None:
        """
        Export review report to specified format.

        Args:
            report: ReviewReport to export
            output_path: Path where to save the report
            format: Output format (json, markdown, html, junit, sarif)
        """
        self.logger.info(f"Exporting report {report.id} to {output_path} in {format} format")

        try:
            if format.lower() == "json":
                self._export_json(report, output_path)
            elif format.lower() == "markdown":
                self._export_markdown(report, output_path)
            elif format.lower() == "html":
                self._export_html(report, output_path)
            elif format.lower() == "junit":
                self._export_junit(report, output_path)
            elif format.lower() == "sarif":
                self._export_sarif(report, output_path)
            else:
                raise ValueError(f"Unsupported format: {format}")

            self.logger.info(f"Report exported successfully to {output_path}")

        except Exception as e:
            self.logger.error(f"Failed to export report: {e}")
            raise

    def _export_json(self, report: ReviewReport, output_path: str) -> None:
        """Export report as JSON."""
        from dataclasses import asdict

        # Convert dataclasses to dict, handling enums
        report_dict = self._serialize_report(report)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report_dict, f, indent=2, default=str, ensure_ascii=False)

    def _serialize_report(self, report: ReviewReport) -> Dict[str, Any]:
        """Serialize report to dictionary with enum handling."""
        def serialize_finding(finding: ReviewFinding) -> Dict[str, Any]:
            return {
                "id": finding.id,
                "file_path": finding.file_path,
                "line_number": finding.line_number,
                "column": finding.column,
                "severity": finding.severity.value,
                "category": finding.category.value,
                "rule_id": finding.rule_id,
                "message": finding.message,
                "description": finding.description,
                "suggestion": finding.suggestion,
                "confidence": finding.confidence,
                "tool": finding.tool,
                "timestamp": finding.timestamp
            }

        return {
            "id": report.id,
            "commit_hash": report.commit_hash,
            "branch": report.branch,
            "author": report.author,
            "timestamp": report.timestamp,
            "files_analyzed": report.files_analyzed,
            "findings": [serialize_finding(f) for f in report.findings],
            "metrics": report.metrics,
            "quality_score": report.quality_score,
            "passed_gates": report.passed_gates,
            "failed_gates": report.failed_gates
        }

    def _export_markdown(self, report: ReviewReport, output_path: str) -> None:
        """Export report as Markdown."""
        content = self._generate_markdown_content(report)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

    def _generate_markdown_content(self, report: ReviewReport) -> str:
        """Generate Markdown content for the report."""
        lines = []

        # Header
        lines.append(f"# Code Review Report: {report.id}")
        lines.append("")
        lines.append(f"**Generated:** {report.timestamp}")
        lines.append(f"**Quality Score:** {report.quality_score:.2f}/1.0")

        if report.commit_hash:
            lines.append(f"**Commit:** {report.commit_hash}")
        if report.branch:
            lines.append(f"**Branch:** {report.branch}")
        if report.author:
            lines.append(f"**Author:** {report.author}")

        lines.append("")

        # Summary
        lines.append("## Summary")
        lines.append("")
        lines.append(f"- **Files Analyzed:** {len(report.files_analyzed)}")
        lines.append(f"- **Total Findings:** {len(report.findings)}")
        lines.append(f"- **Quality Gates Passed:** {len(report.passed_gates)}")
        lines.append(f"- **Quality Gates Failed:** {len(report.failed_gates)}")
        lines.append("")

        # Quality Gates
        if report.failed_gates:
            lines.append("## ❌ Failed Quality Gates")
            lines.append("")
            for gate in report.failed_gates:
                lines.append(f"- {gate}")
            lines.append("")

        if report.passed_gates:
            lines.append("## ✅ Passed Quality Gates")
            lines.append("")
            for gate in report.passed_gates:
                lines.append(f"- {gate}")
            lines.append("")

        # Metrics
        if report.metrics:
            lines.append("## 📊 Metrics")
            lines.append("")
            self._add_metrics_to_markdown(lines, report.metrics)

        # Findings by severity
        if report.findings:
            lines.append("## 🔍 Findings by Severity")
            lines.append("")

            findings_by_severity = {}
            for finding in report.findings:
                severity = finding.severity.value
                if severity not in findings_by_severity:
                    findings_by_severity[severity] = []
                findings_by_severity[severity].append(finding)

            # Order by severity
            severity_order = ["critical", "high", "medium", "low", "info"]
            for severity in severity_order:
                if severity in findings_by_severity:
                    findings = findings_by_severity[severity]
                    emoji = self._get_severity_emoji(severity)
                    lines.append(f"### {emoji} {severity.title()} ({len(findings)} issues)")
                    lines.append("")

                    for finding in findings:
                        lines.append(f"**{finding.file_path}:{finding.line_number}** - {finding.message}")
                        lines.append(f"- **Rule:** {finding.rule_id}")
                        lines.append(f"- **Tool:** {finding.tool}")
                        if finding.suggestion:
                            lines.append(f"- **Suggestion:** {finding.suggestion}")
                        lines.append("")

        # Files analyzed
        lines.append("## 📁 Files Analyzed")
        lines.append("")
        for file_path in sorted(report.files_analyzed):
            # Count findings for this file
            file_findings = [f for f in report.findings if f.file_path == file_path]
            if file_findings:
                lines.append(f"- `{file_path}` ({len(file_findings)} issues)")
            else:
                lines.append(f"- `{file_path}` ✅")
        lines.append("")

        return '\n'.join(lines)

    def _add_metrics_to_markdown(self, lines: List[str], metrics: Dict[str, Any]) -> None:
        """Add metrics section to markdown lines."""
        for key, value in metrics.items():
            if isinstance(value, dict):
                lines.append(f"### {key.replace('_', ' ').title()}")
                lines.append("")
                for subkey, subvalue in value.items():
                    lines.append(f"- **{subkey.replace('_', ' ').title()}:** {subvalue}")
                lines.append("")
            else:
                lines.append(f"- **{key.replace('_', ' ').title()}:** {value}")
        lines.append("")

    def _get_severity_emoji(self, severity: str) -> str:
        """Get emoji for severity level."""
        emoji_map = {
            "critical": "🚨",
            "high": "🔴",
            "medium": "🟡",
            "low": "🔵",
            "info": "ℹ️"
        }
        return emoji_map.get(severity, "❓")

    def _export_html(self, report: ReviewReport, output_path: str) -> None:
        """Export report as HTML."""
        content = self._generate_html_content(report)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

    def _generate_html_content(self, report: ReviewReport) -> str:
        """Generate HTML content for the report."""
        findings_by_severity = {}
        for finding in report.findings:
            severity = finding.severity.value
            if severity not in findings_by_severity:
                findings_by_severity[severity] = []
            findings_by_severity[severity].append(finding)

        html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Code Review Report: {report.id}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; line-height: 1.6; }}
        .header {{ background-color: #f4f4f4; padding: 20px; border-radius: 5px; margin-bottom: 20px; }}
        .summary {{ display: flex; gap: 20px; margin-bottom: 20px; }}
        .metric-card {{ background-color: #e8f4fd; padding: 15px; border-radius: 5px; flex: 1; }}
        .quality-score {{ font-size: 2em; font-weight: bold; color: #2196F3; }}
        .failed-gates {{ background-color: #ffebee; color: #c62828; padding: 10px; border-radius: 5px; }}
        .passed-gates {{ background-color: #e8f5e8; color: #2e7d32; padding: 10px; border-radius: 5px; }}
        .finding {{ border-left: 4px solid #ddd; padding: 10px; margin: 10px 0; background-color: #fafafa; }}
        .finding.critical {{ border-left-color: #f44336; }}
        .finding.high {{ border-left-color: #ff9800; }}
        .finding.medium {{ border-left-color: #ffc107; }}
        .finding.low {{ border-left-color: #2196F3; }}
        .finding.info {{ border-left-color: #9e9e9e; }}
        .file-path {{ font-family: monospace; background-color: #f5f5f5; padding: 2px 4px; }}
        .rule-id {{ background-color: #e1f5fe; color: #0277bd; padding: 2px 6px; border-radius: 3px; font-size: 0.9em; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Code Review Report: {report.id}</h1>
        <p><strong>Generated:</strong> {report.timestamp}</p>
        <div class="quality-score">Quality Score: {report.quality_score:.2f}/1.0</div>
        {f'<p><strong>Commit:</strong> {report.commit_hash}</p>' if report.commit_hash else ''}
        {f'<p><strong>Branch:</strong> {report.branch}</p>' if report.branch else ''}
        {f'<p><strong>Author:</strong> {report.author}</p>' if report.author else ''}
    </div>

    <div class="summary">
        <div class="metric-card">
            <h3>Files Analyzed</h3>
            <div style="font-size: 1.5em; font-weight: bold;">{len(report.files_analyzed)}</div>
        </div>
        <div class="metric-card">
            <h3>Total Findings</h3>
            <div style="font-size: 1.5em; font-weight: bold;">{len(report.findings)}</div>
        </div>
        <div class="metric-card">
            <h3>Passed Gates</h3>
            <div style="font-size: 1.5em; font-weight: bold; color: green;">{len(report.passed_gates)}</div>
        </div>
        <div class="metric-card">
            <h3>Failed Gates</h3>
            <div style="font-size: 1.5em; font-weight: bold; color: red;">{len(report.failed_gates)}</div>
        </div>
    </div>
"""

        # Quality Gates
        if report.failed_gates:
            html += """
    <div class="failed-gates">
        <h3>❌ Failed Quality Gates</h3>
        <ul>
"""
            for gate in report.failed_gates:
                html += f"            <li>{gate}</li>\n"
            html += """        </ul>
    </div>
"""

        if report.passed_gates:
            html += """
    <div class="passed-gates">
        <h3>✅ Passed Quality Gates</h3>
        <ul>
"""
            for gate in report.passed_gates:
                html += f"            <li>{gate}</li>\n"
            html += """        </ul>
    </div>
"""

        # Findings by severity
        if report.findings:
            html += "\n    <h2>🔍 Findings by Severity</h2>\n"

            severity_order = ["critical", "high", "medium", "low", "info"]
            for severity in severity_order:
                if severity in findings_by_severity:
                    findings = findings_by_severity[severity]
                    emoji = self._get_severity_emoji(severity)

                    html += f"""
    <h3>{emoji} {severity.title()} ({len(findings)} issues)</h3>
"""

                    for finding in findings:
                        suggestion_html = ""
                        if finding.suggestion:
                            suggestion_html = f"<p><strong>Suggestion:</strong> {finding.suggestion}</p>"

                        html += f"""
    <div class="finding {severity}">
        <p><strong><span class="file-path">{finding.file_path}:{finding.line_number}</span></strong> - {finding.message}</p>
        <p><span class="rule-id">{finding.rule_id}</span> | Tool: {finding.tool}</p>
        {suggestion_html}
    </div>
"""

        # Files table
        html += """
    <h2>📁 Files Analyzed</h2>
    <table>
        <tr>
            <th>File Path</th>
            <th>Issues</th>
            <th>Status</th>
        </tr>
"""

        for file_path in sorted(report.files_analyzed):
            file_findings = [f for f in report.findings if f.file_path == file_path]
            status = "✅ Clean" if not file_findings else f"⚠️ {len(file_findings)} issues"

            html += f"""
        <tr>
            <td><code>{file_path}</code></td>
            <td>{len(file_findings)}</td>
            <td>{status}</td>
        </tr>
"""

        html += """
    </table>
</body>
</html>
"""

        return html

    def _export_junit(self, report: ReviewReport, output_path: str) -> None:
        """Export report as JUnit XML for CI/CD integration."""
        from xml.etree.ElementTree import Element, SubElement, tostring
        from xml.dom import minidom

        # Create root test suite
        testsuite = Element("testsuite")
        testsuite.set("name", f"code_review_{report.id}")
        testsuite.set("tests", str(len(report.findings) + len(report.failed_gates)))
        testsuite.set("failures", str(len(report.findings)))
        testsuite.set("errors", str(len(report.failed_gates)))
        testsuite.set("time", "0")
        testsuite.set("timestamp", report.timestamp)

        # Add findings as test cases
        for finding in report.findings:
            testcase = SubElement(testsuite, "testcase")
            testcase.set("classname", finding.file_path.replace("/", ".").replace("\\", "."))
            testcase.set("name", f"{finding.rule_id}:{finding.line_number}")
            testcase.set("time", "0")

            # Add failure element
            failure = SubElement(testcase, "failure")
            failure.set("message", finding.message)
            failure.set("type", finding.severity.value)
            failure.text = f"{finding.description}\nSuggestion: {finding.suggestion or 'N/A'}"

        # Add quality gate failures as test cases
        for gate in report.failed_gates:
            testcase = SubElement(testsuite, "testcase")
            testcase.set("classname", "quality_gates")
            testcase.set("name", gate)
            testcase.set("time", "0")

            # Add error element
            error = SubElement(testcase, "error")
            error.set("message", f"Quality gate failed: {gate}")
            error.set("type", "quality_gate_failure")

        # Format and write XML
        xml_str = minidom.parseString(tostring(testsuite)).toprettyxml(indent="  ")

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(xml_str)

    def _export_sarif(self, report: ReviewReport, output_path: str) -> None:
        """Export report as SARIF format for security tools integration."""
        sarif_report = {
            "version": "2.1.0",
            "$schema": "https://schemastore.azurewebsites.net/schemas/json/sarif-2.1.0.json",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "Nova Forge Code Review",
                            "version": "1.0.0",
                            "informationUri": "https://github.com/nova-forge/code-review",
                            "rules": self._generate_sarif_rules(report.findings)
                        }
                    },
                    "results": self._generate_sarif_results(report.findings),
                    "versionControlProvenance": []
                }
            ]
        }

        # Add version control info if available
        if report.commit_hash:
            sarif_report["runs"][0]["versionControlProvenance"] = [
                {
                    "repositoryUri": "file:///" + os.getcwd().replace("\\", "/"),
                    "revisionId": report.commit_hash,
                    "branch": report.branch
                }
            ]

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(sarif_report, f, indent=2, ensure_ascii=False)

    def _generate_sarif_rules(self, findings: List[ReviewFinding]) -> List[Dict[str, Any]]:
        """Generate SARIF rules from findings."""
        rules = {}

        for finding in findings:
            if finding.rule_id not in rules:
                rules[finding.rule_id] = {
                    "id": finding.rule_id,
                    "name": finding.rule_id,
                    "shortDescription": {
                        "text": finding.message
                    },
                    "fullDescription": {
                        "text": finding.description
                    },
                    "defaultConfiguration": {
                        "level": self._map_severity_to_sarif_level(finding.severity)
                    },
                    "properties": {
                        "category": finding.category.value,
                        "tool": finding.tool
                    }
                }

        return list(rules.values())

    def _generate_sarif_results(self, findings: List[ReviewFinding]) -> List[Dict[str, Any]]:
        """Generate SARIF results from findings."""
        results = []

        for finding in findings:
            result = {
                "ruleId": finding.rule_id,
                "level": self._map_severity_to_sarif_level(finding.severity),
                "message": {
                    "text": finding.message
                },
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {
                                "uri": finding.file_path.replace("\\", "/")
                            },
                            "region": {
                                "startLine": finding.line_number,
                                "startColumn": finding.column or 1
                            }
                        }
                    }
                ],
                "properties": {
                    "confidence": finding.confidence,
                    "tool": finding.tool
                }
            }

            if finding.suggestion:
                result["fixes"] = [
                    {
                        "description": {
                            "text": finding.suggestion
                        }
                    }
                ]

            results.append(result)

        return results

    def _map_severity_to_sarif_level(self, severity: ReviewSeverity) -> str:
        """Map ReviewSeverity to SARIF level."""
        mapping = {
            ReviewSeverity.CRITICAL: "error",
            ReviewSeverity.HIGH: "error",
            ReviewSeverity.MEDIUM: "warning",
            ReviewSeverity.LOW: "note",
            ReviewSeverity.INFO: "note"
        }
        return mapping.get(severity, "warning")

    def generate_summary_report(self, reports: List[ReviewReport]) -> Dict[str, Any]:
        """Generate a summary report from multiple review reports."""
        if not reports:
            return {"error": "No reports provided"}

        total_findings = sum(len(r.findings) for r in reports)
        total_files = sum(len(r.files_analyzed) for r in reports)

        # Calculate average quality score
        avg_quality_score = sum(r.quality_score for r in reports) / len(reports)

        # Aggregate findings by severity
        severity_counts = {}
        for report in reports:
            for finding in report.findings:
                severity = finding.severity.value
                severity_counts[severity] = severity_counts.get(severity, 0) + 1

        # Aggregate findings by category
        category_counts = {}
        for report in reports:
            for finding in report.findings:
                category = finding.category.value
                category_counts[category] = category_counts.get(category, 0) + 1

        return {
            "summary": {
                "total_reports": len(reports),
                "total_findings": total_findings,
                "total_files_analyzed": total_files,
                "average_quality_score": round(avg_quality_score, 3)
            },
            "findings_by_severity": severity_counts,
            "findings_by_category": category_counts,
            "reports": [
                {
                    "id": r.id,
                    "timestamp": r.timestamp,
                    "quality_score": r.quality_score,
                    "findings_count": len(r.findings),
                    "failed_gates": r.failed_gates
                }
                for r in reports
            ]
        }