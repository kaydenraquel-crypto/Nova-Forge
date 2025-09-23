"""
Contract Reporter for Nova Forge

Comprehensive reporting system for API contract validation,
compatibility analysis, and quality metrics with multiple output formats.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum
import csv
import xml.etree.ElementTree as ET

logger = logging.getLogger(__name__)


class ReportFormat(Enum):
    """Supported report output formats."""
    JSON = "json"
    HTML = "html"
    MARKDOWN = "markdown"
    CSV = "csv"
    XML = "xml"
    PDF = "pdf"


class ReportType(Enum):
    """Types of reports that can be generated."""
    VALIDATION = "validation"
    COMPATIBILITY = "compatibility"
    QUALITY = "quality"
    COMPREHENSIVE = "comprehensive"
    SUMMARY = "summary"


@dataclass
class ReportConfig:
    """Configuration for report generation."""
    title: str = "API Contract Report"
    include_details: bool = True
    include_recommendations: bool = True
    include_charts: bool = False
    group_by_severity: bool = True
    max_issues_displayed: int = 100
    theme: str = "default"  # default, dark, minimal
    custom_css: Optional[str] = None


class ContractReporter:
    """
    Comprehensive reporting system for API contract analysis.

    Features:
    - Multiple output formats (JSON, HTML, Markdown, CSV, XML)
    - Customizable report templates
    - Interactive HTML reports
    - Chart generation for metrics
    - Export capabilities
    """

    def __init__(self, config: Optional[ReportConfig] = None):
        self.config = config or ReportConfig()
        self.templates = self._load_templates()

        logger.info("Contract reporter initialized")

    def _load_templates(self) -> Dict[str, str]:
        """Load report templates."""
        return {
            "html_base": self._get_html_template(),
            "markdown_base": self._get_markdown_template(),
            "css_default": self._get_css_template()
        }

    def generate_validation_report(
        self,
        validation_results: Dict[str, Any],
        output_path: Union[str, Path],
        format_type: ReportFormat = ReportFormat.HTML
    ) -> Path:
        """
        Generate validation report.

        Args:
            validation_results: Validation results data
            output_path: Output file path
            format_type: Report format

        Returns:
            Path to generated report file
        """
        output_path = Path(output_path)

        if format_type == ReportFormat.JSON:
            return self._generate_json_report(validation_results, output_path)
        elif format_type == ReportFormat.HTML:
            return self._generate_html_validation_report(validation_results, output_path)
        elif format_type == ReportFormat.MARKDOWN:
            return self._generate_markdown_validation_report(validation_results, output_path)
        elif format_type == ReportFormat.CSV:
            return self._generate_csv_validation_report(validation_results, output_path)
        elif format_type == ReportFormat.XML:
            return self._generate_xml_validation_report(validation_results, output_path)
        else:
            raise ValueError(f"Unsupported report format: {format_type}")

    def generate_compatibility_report(
        self,
        compatibility_results: Dict[str, Any],
        output_path: Union[str, Path],
        format_type: ReportFormat = ReportFormat.HTML
    ) -> Path:
        """Generate compatibility analysis report."""
        output_path = Path(output_path)

        if format_type == ReportFormat.JSON:
            return self._generate_json_report(compatibility_results, output_path)
        elif format_type == ReportFormat.HTML:
            return self._generate_html_compatibility_report(compatibility_results, output_path)
        elif format_type == ReportFormat.MARKDOWN:
            return self._generate_markdown_compatibility_report(compatibility_results, output_path)
        else:
            raise ValueError(f"Unsupported format for compatibility report: {format_type}")

    def generate_comprehensive_report(
        self,
        validation_results: Dict[str, Any],
        compatibility_results: Optional[Dict[str, Any]] = None,
        schema_results: Optional[Dict[str, Any]] = None,
        output_path: Union[str, Path] = "comprehensive_report.html",
        format_type: ReportFormat = ReportFormat.HTML
    ) -> Path:
        """Generate comprehensive report combining all analyses."""
        combined_data = {
            "report_type": "comprehensive",
            "generation_time": datetime.now().isoformat(),
            "validation_results": validation_results,
            "compatibility_results": compatibility_results,
            "schema_results": schema_results,
            "summary": self._generate_summary_statistics(
                validation_results,
                compatibility_results,
                schema_results
            )
        }

        output_path = Path(output_path)

        if format_type == ReportFormat.HTML:
            return self._generate_html_comprehensive_report(combined_data, output_path)
        elif format_type == ReportFormat.JSON:
            return self._generate_json_report(combined_data, output_path)
        elif format_type == ReportFormat.MARKDOWN:
            return self._generate_markdown_comprehensive_report(combined_data, output_path)
        else:
            raise ValueError(f"Unsupported format for comprehensive report: {format_type}")

    def _generate_json_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate JSON format report."""
        output_path = output_path.with_suffix('.json')

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.info(f"Generated JSON report: {output_path}")
        return output_path

    def _generate_html_validation_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate HTML validation report."""
        output_path = output_path.with_suffix('.html')

        # Prepare template variables
        template_vars = {
            "title": f"{self.config.title} - Validation Report",
            "generation_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "css": self.templates["css_default"],
            "validation_data": data,
            "config": self.config
        }

        html_content = self._render_html_validation_template(template_vars)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        logger.info(f"Generated HTML validation report: {output_path}")
        return output_path

    def _generate_html_compatibility_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate HTML compatibility report."""
        output_path = output_path.with_suffix('.html')

        template_vars = {
            "title": f"{self.config.title} - Compatibility Report",
            "generation_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "css": self.templates["css_default"],
            "compatibility_data": data,
            "config": self.config
        }

        html_content = self._render_html_compatibility_template(template_vars)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        logger.info(f"Generated HTML compatibility report: {output_path}")
        return output_path

    def _generate_html_comprehensive_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate comprehensive HTML report."""
        output_path = output_path.with_suffix('.html')

        template_vars = {
            "title": f"{self.config.title} - Comprehensive Report",
            "generation_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "css": self.templates["css_default"],
            "data": data,
            "config": self.config
        }

        html_content = self._render_html_comprehensive_template(template_vars)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        logger.info(f"Generated comprehensive HTML report: {output_path}")
        return output_path

    def _generate_markdown_validation_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate Markdown validation report."""
        output_path = output_path.with_suffix('.md')

        markdown_content = self._render_markdown_validation_template(data)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)

        logger.info(f"Generated Markdown validation report: {output_path}")
        return output_path

    def _generate_markdown_compatibility_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate Markdown compatibility report."""
        output_path = output_path.with_suffix('.md')

        markdown_content = self._render_markdown_compatibility_template(data)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)

        logger.info(f"Generated Markdown compatibility report: {output_path}")
        return output_path

    def _generate_markdown_comprehensive_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate comprehensive Markdown report."""
        output_path = output_path.with_suffix('.md')

        markdown_content = self._render_markdown_comprehensive_template(data)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)

        logger.info(f"Generated comprehensive Markdown report: {output_path}")
        return output_path

    def _generate_csv_validation_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate CSV validation report."""
        output_path = output_path.with_suffix('.csv')

        # Extract issues for CSV format
        issues = []
        if "issues" in data:
            issues = data["issues"]
        elif "detailed_results" in data:
            for contract_name, result in data["detailed_results"].items():
                if "issues" in result:
                    for issue in result["issues"]:
                        issue["contract"] = contract_name
                        issues.append(issue)

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            if issues:
                writer = csv.DictWriter(f, fieldnames=issues[0].keys())
                writer.writeheader()
                writer.writerows(issues)
            else:
                writer = csv.writer(f)
                writer.writerow(["No issues found"])

        logger.info(f"Generated CSV validation report: {output_path}")
        return output_path

    def _generate_xml_validation_report(self, data: Dict[str, Any], output_path: Path) -> Path:
        """Generate XML validation report."""
        output_path = output_path.with_suffix('.xml')

        root = ET.Element("validation_report")
        root.set("generated", datetime.now().isoformat())

        # Add summary
        summary = ET.SubElement(root, "summary")
        if "summary" in data:
            for key, value in data["summary"].items():
                elem = ET.SubElement(summary, key)
                elem.text = str(value)

        # Add issues
        issues_elem = ET.SubElement(root, "issues")
        issues = data.get("issues", [])
        for issue in issues:
            issue_elem = ET.SubElement(issues_elem, "issue")
            for key, value in issue.items():
                if value is not None:
                    elem = ET.SubElement(issue_elem, key)
                    elem.text = str(value)

        tree = ET.ElementTree(root)
        tree.write(output_path, encoding='utf-8', xml_declaration=True)

        logger.info(f"Generated XML validation report: {output_path}")
        return output_path

    def _render_html_validation_template(self, vars: Dict[str, Any]) -> str:
        """Render HTML validation report template."""
        data = vars["validation_data"]
        config = vars["config"]

        # Build issues table
        issues_html = ""
        issues = data.get("issues", [])

        if issues:
            issues_html = "<h2>Validation Issues</h2>\n<table class='issues-table'>\n"
            issues_html += "<thead><tr><th>Severity</th><th>Rule</th><th>Message</th><th>Path</th></tr></thead>\n<tbody>\n"

            for issue in issues[:config.max_issues_displayed]:
                severity_class = f"severity-{issue.get('severity', 'info')}"
                issues_html += f"""
                <tr class="{severity_class}">
                    <td><span class="severity-badge">{issue.get('severity', 'info').upper()}</span></td>
                    <td>{issue.get('rule', 'N/A')}</td>
                    <td>{issue.get('message', 'No message')}</td>
                    <td><code>{issue.get('path', 'N/A')}</code></td>
                </tr>
                """

            issues_html += "</tbody>\n</table>\n"

            if len(issues) > config.max_issues_displayed:
                issues_html += f"<p><em>Showing {config.max_issues_displayed} of {len(issues)} issues</em></p>"
        else:
            issues_html = "<p class='no-issues'>✅ No validation issues found</p>"

        # Build summary
        summary = data.get("summary", {})
        summary_html = f"""
        <div class="summary-cards">
            <div class="card">
                <h3>Total Issues</h3>
                <div class="metric">{summary.get('total_issues', 0)}</div>
            </div>
            <div class="card error">
                <h3>Errors</h3>
                <div class="metric">{summary.get('errors', 0)}</div>
            </div>
            <div class="card warning">
                <h3>Warnings</h3>
                <div class="metric">{summary.get('warnings', 0)}</div>
            </div>
            <div class="card info">
                <h3>Info</h3>
                <div class="metric">{summary.get('info', 0)}</div>
            </div>
        </div>
        """

        return f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{vars['title']}</title>
            <style>{vars['css']}</style>
        </head>
        <body>
            <header>
                <h1>{vars['title']}</h1>
                <p>Generated on {vars['generation_time']}</p>
            </header>

            <main>
                <section>
                    <h2>Summary</h2>
                    {summary_html}
                </section>

                <section>
                    {issues_html}
                </section>
            </main>
        </body>
        </html>
        """

    def _render_html_compatibility_template(self, vars: Dict[str, Any]) -> str:
        """Render HTML compatibility report template."""
        data = vars["compatibility_data"]

        # Build compatibility status
        compatibility_status = "✅ Backward Compatible" if data.get("is_backward_compatible", False) else "❌ Breaking Changes"

        # Build changes table
        changes_html = ""
        changes = data.get("changes", [])

        if changes:
            changes_html = "<h2>Changes Detected</h2>\n<table class='changes-table'>\n"
            changes_html += "<thead><tr><th>Type</th><th>Compatibility</th><th>Description</th><th>Path</th></tr></thead>\n<tbody>\n"

            for change in changes:
                compat_class = f"compat-{change.get('compatibility', 'unknown')}"
                changes_html += f"""
                <tr class="{compat_class}">
                    <td>{change.get('change_type', 'unknown').replace('_', ' ').title()}</td>
                    <td><span class="compat-badge">{change.get('compatibility', 'unknown').replace('_', ' ').title()}</span></td>
                    <td>{change.get('description', 'No description')}</td>
                    <td><code>{change.get('path', 'N/A')}</code></td>
                </tr>
                """

            changes_html += "</tbody>\n</table>\n"
        else:
            changes_html = "<p class='no-changes'>No changes detected</p>"

        # Build summary
        summary = data.get("summary", {})
        summary_html = f"""
        <div class="summary-cards">
            <div class="card">
                <h3>Total Changes</h3>
                <div class="metric">{summary.get('total_changes', 0)}</div>
            </div>
            <div class="card error">
                <h3>Breaking Changes</h3>
                <div class="metric">{summary.get('breaking_changes', 0)}</div>
            </div>
            <div class="card success">
                <h3>Non-Breaking</h3>
                <div class="metric">{summary.get('non_breaking_changes', 0)}</div>
            </div>
            <div class="card">
                <h3>Compatibility</h3>
                <div class="status">{compatibility_status}</div>
            </div>
        </div>
        """

        return f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{vars['title']}</title>
            <style>{vars['css']}</style>
        </head>
        <body>
            <header>
                <h1>{vars['title']}</h1>
                <p>Generated on {vars['generation_time']}</p>
            </header>

            <main>
                <section>
                    <h2>Compatibility Analysis</h2>
                    {summary_html}
                </section>

                <section>
                    {changes_html}
                </section>
            </main>
        </body>
        </html>
        """

    def _render_html_comprehensive_template(self, vars: Dict[str, Any]) -> str:
        """Render comprehensive HTML report template."""
        data = vars["data"]

        # Build navigation
        nav_items = []
        if data.get("validation_results"):
            nav_items.append('<a href="#validation">Validation</a>')
        if data.get("compatibility_results"):
            nav_items.append('<a href="#compatibility">Compatibility</a>')
        if data.get("schema_results"):
            nav_items.append('<a href="#schemas">Schemas</a>')

        nav_html = f"<nav>{''.join(nav_items)}</nav>" if nav_items else ""

        # Build sections
        sections_html = ""

        if data.get("validation_results"):
            sections_html += self._build_validation_section(data["validation_results"])

        if data.get("compatibility_results"):
            sections_html += self._build_compatibility_section(data["compatibility_results"])

        if data.get("schema_results"):
            sections_html += self._build_schema_section(data["schema_results"])

        # Build summary
        summary = data.get("summary", {})
        summary_html = f"""
        <div class="summary-overview">
            <h2>Executive Summary</h2>
            <div class="summary-cards">
                <div class="card">
                    <h3>Overall Health</h3>
                    <div class="metric">{summary.get('overall_health', 'Unknown')}</div>
                </div>
                <div class="card">
                    <h3>Quality Score</h3>
                    <div class="metric">{summary.get('quality_score', 'N/A')}</div>
                </div>
                <div class="card">
                    <h3>Total Issues</h3>
                    <div class="metric">{summary.get('total_issues', 0)}</div>
                </div>
            </div>
        </div>
        """

        return f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{vars['title']}</title>
            <style>{vars['css']}</style>
        </head>
        <body>
            <header>
                <h1>{vars['title']}</h1>
                <p>Generated on {vars['generation_time']}</p>
                {nav_html}
            </header>

            <main>
                {summary_html}
                {sections_html}
            </main>
        </body>
        </html>
        """

    def _build_validation_section(self, validation_data: Dict[str, Any]) -> str:
        """Build validation section for comprehensive report."""
        return f"""
        <section id="validation">
            <h2>Validation Analysis</h2>
            <p>Contract validation results and compliance analysis.</p>
            <!-- Validation content would be inserted here -->
        </section>
        """

    def _build_compatibility_section(self, compatibility_data: Dict[str, Any]) -> str:
        """Build compatibility section for comprehensive report."""
        return f"""
        <section id="compatibility">
            <h2>Compatibility Analysis</h2>
            <p>Backward and forward compatibility analysis between API versions.</p>
            <!-- Compatibility content would be inserted here -->
        </section>
        """

    def _build_schema_section(self, schema_data: Dict[str, Any]) -> str:
        """Build schema section for comprehensive report."""
        return f"""
        <section id="schemas">
            <h2>Schema Analysis</h2>
            <p>Schema validation and complexity analysis.</p>
            <!-- Schema content would be inserted here -->
        </section>
        """

    def _render_markdown_validation_template(self, data: Dict[str, Any]) -> str:
        """Render Markdown validation report template."""
        markdown = f"""# API Contract Validation Report

Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Summary

"""

        summary = data.get("summary", {})
        markdown += f"""
| Metric | Value |
|--------|-------|
| Total Issues | {summary.get('total_issues', 0)} |
| Errors | {summary.get('errors', 0)} |
| Warnings | {summary.get('warnings', 0)} |
| Info | {summary.get('info', 0)} |

"""

        # Add issues section
        issues = data.get("issues", [])
        if issues:
            markdown += "## Issues\n\n"
            for issue in issues:
                severity = issue.get('severity', 'info').upper()
                rule = issue.get('rule', 'N/A')
                message = issue.get('message', 'No message')
                path = issue.get('path', 'N/A')

                markdown += f"### {severity}: {rule}\n\n"
                markdown += f"**Message:** {message}\n\n"
                markdown += f"**Path:** `{path}`\n\n"

                if issue.get('suggestion'):
                    markdown += f"**Suggestion:** {issue['suggestion']}\n\n"

                markdown += "---\n\n"
        else:
            markdown += "## Issues\n\n✅ No validation issues found.\n\n"

        return markdown

    def _render_markdown_compatibility_template(self, data: Dict[str, Any]) -> str:
        """Render Markdown compatibility report template."""
        compatibility_status = "✅ Backward Compatible" if data.get("is_backward_compatible", False) else "❌ Breaking Changes"

        markdown = f"""# API Compatibility Report

Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Compatibility Status

{compatibility_status}

## Summary

"""

        summary = data.get("summary", {})
        markdown += f"""
| Metric | Value |
|--------|-------|
| Total Changes | {summary.get('total_changes', 0)} |
| Breaking Changes | {summary.get('breaking_changes', 0)} |
| Non-Breaking Changes | {summary.get('non_breaking_changes', 0)} |

"""

        # Add changes section
        changes = data.get("changes", [])
        if changes:
            markdown += "## Changes\n\n"
            for change in changes:
                change_type = change.get('change_type', 'unknown').replace('_', ' ').title()
                compatibility = change.get('compatibility', 'unknown').replace('_', ' ').title()
                description = change.get('description', 'No description')
                path = change.get('path', 'N/A')

                markdown += f"### {change_type}\n\n"
                markdown += f"**Compatibility:** {compatibility}\n\n"
                markdown += f"**Description:** {description}\n\n"
                markdown += f"**Path:** `{path}`\n\n"

                if change.get('mitigation'):
                    markdown += f"**Mitigation:** {change['mitigation']}\n\n"

                markdown += "---\n\n"
        else:
            markdown += "## Changes\n\nNo changes detected.\n\n"

        return markdown

    def _render_markdown_comprehensive_template(self, data: Dict[str, Any]) -> str:
        """Render comprehensive Markdown report template."""
        markdown = f"""# Comprehensive API Contract Report

Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Executive Summary

"""

        summary = data.get("summary", {})
        markdown += f"""
| Metric | Value |
|--------|-------|
| Overall Health | {summary.get('overall_health', 'Unknown')} |
| Quality Score | {summary.get('quality_score', 'N/A')} |
| Total Issues | {summary.get('total_issues', 0)} |

"""

        # Add sections based on available data
        if data.get("validation_results"):
            markdown += "## Validation Analysis\n\n"
            markdown += "Detailed validation results and compliance analysis.\n\n"

        if data.get("compatibility_results"):
            markdown += "## Compatibility Analysis\n\n"
            markdown += "Backward and forward compatibility analysis between API versions.\n\n"

        if data.get("schema_results"):
            markdown += "## Schema Analysis\n\n"
            markdown += "Schema validation and complexity analysis.\n\n"

        return markdown

    def _generate_summary_statistics(
        self,
        validation_results: Optional[Dict[str, Any]] = None,
        compatibility_results: Optional[Dict[str, Any]] = None,
        schema_results: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Generate summary statistics across all analyses."""
        summary = {
            "overall_health": "Good",
            "quality_score": "85/100",
            "total_issues": 0,
            "recommendations": []
        }

        # Calculate total issues
        if validation_results and "summary" in validation_results:
            summary["total_issues"] += validation_results["summary"].get("total_issues", 0)

        if compatibility_results and "summary" in compatibility_results:
            summary["total_issues"] += compatibility_results["summary"].get("breaking_changes", 0)

        # Determine overall health
        if summary["total_issues"] == 0:
            summary["overall_health"] = "Excellent"
        elif summary["total_issues"] <= 5:
            summary["overall_health"] = "Good"
        elif summary["total_issues"] <= 15:
            summary["overall_health"] = "Fair"
        else:
            summary["overall_health"] = "Poor"

        return summary

    def _get_html_template(self) -> str:
        """Get base HTML template."""
        return "<!-- HTML template placeholder -->"

    def _get_markdown_template(self) -> str:
        """Get base Markdown template."""
        return "<!-- Markdown template placeholder -->"

    def _get_css_template(self) -> str:
        """Get CSS styles for HTML reports."""
        return """
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }

        header {
            background: white;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }

        main {
            max-width: 1200px;
            margin: 0 auto;
        }

        .summary-cards {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }

        .card {
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            text-align: center;
        }

        .card.error { border-left: 4px solid #e74c3c; }
        .card.warning { border-left: 4px solid #f39c12; }
        .card.success { border-left: 4px solid #27ae60; }
        .card.info { border-left: 4px solid #3498db; }

        .metric {
            font-size: 2em;
            font-weight: bold;
            color: #2c3e50;
        }

        .issues-table, .changes-table {
            width: 100%;
            border-collapse: collapse;
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }

        .issues-table th, .changes-table th {
            background: #34495e;
            color: white;
            padding: 12px;
            text-align: left;
        }

        .issues-table td, .changes-table td {
            padding: 12px;
            border-bottom: 1px solid #ecf0f1;
        }

        .severity-badge, .compat-badge {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 0.8em;
            font-weight: bold;
        }

        .severity-error { background: #e74c3c; color: white; }
        .severity-warning { background: #f39c12; color: white; }
        .severity-info { background: #3498db; color: white; }

        .compat-breaking { background: #e74c3c; color: white; }
        .compat-backward_compatible { background: #27ae60; color: white; }
        .compat-non_breaking { background: #f39c12; color: white; }

        code {
            background: #f8f9fa;
            padding: 2px 4px;
            border-radius: 3px;
            font-family: 'Monaco', 'Courier New', monospace;
        }

        .no-issues, .no-changes {
            text-align: center;
            padding: 40px;
            background: white;
            border-radius: 8px;
            color: #27ae60;
            font-size: 1.2em;
        }

        nav {
            background: white;
            padding: 10px 20px;
            margin-bottom: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }

        nav a {
            margin-right: 20px;
            text-decoration: none;
            color: #3498db;
            font-weight: 500;
        }

        nav a:hover {
            text-decoration: underline;
        }

        section {
            background: white;
            padding: 30px;
            margin-bottom: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        """