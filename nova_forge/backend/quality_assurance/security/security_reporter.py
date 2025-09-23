"""
Security Reporter for Nova Forge
Comprehensive security metrics, reporting, and dashboard generation
"""

import asyncio
import json
import logging
import os
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import aiofiles
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from jinja2 import Environment, FileSystemLoader, Template


class ReportFormat(Enum):
    """Available report formats"""
    HTML = "html"
    PDF = "pdf"
    JSON = "json"
    CSV = "csv"
    MARKDOWN = "markdown"
    EXCEL = "excel"


class MetricType(Enum):
    """Types of security metrics"""
    VULNERABILITY_COUNT = "vulnerability_count"
    SEVERITY_DISTRIBUTION = "severity_distribution"
    CATEGORY_BREAKDOWN = "category_breakdown"
    TREND_ANALYSIS = "trend_analysis"
    COVERAGE_METRICS = "coverage_metrics"
    REMEDIATION_STATUS = "remediation_status"
    RISK_SCORE = "risk_score"
    COMPLIANCE_STATUS = "compliance_status"


@dataclass
class SecurityMetric:
    """Represents a security metric"""
    name: str
    value: Union[int, float, str, Dict[str, Any]]
    metric_type: MetricType
    description: str = ""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    tags: Set[str] = field(default_factory=set)
    source: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert metric to dictionary"""
        return {
            "name": self.name,
            "value": self.value,
            "metric_type": self.metric_type.value,
            "description": self.description,
            "timestamp": self.timestamp.isoformat(),
            "tags": list(self.tags),
            "source": self.source
        }


@dataclass
class SecurityReport:
    """Represents a comprehensive security report"""
    id: str
    title: str
    summary: str
    generated_at: datetime
    scan_results: Dict[str, Any]
    metrics: List[SecurityMetric]
    findings_summary: Dict[str, Any]
    recommendations: List[str]
    charts: List[str] = field(default_factory=list)
    compliance_status: Dict[str, Any] = field(default_factory=dict)
    trend_data: Dict[str, Any] = field(default_factory=dict)
    executive_summary: str = ""
    technical_details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary"""
        return {
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "generated_at": self.generated_at.isoformat(),
            "scan_results": self.scan_results,
            "metrics": [m.to_dict() for m in self.metrics],
            "findings_summary": self.findings_summary,
            "recommendations": self.recommendations,
            "charts": self.charts,
            "compliance_status": self.compliance_status,
            "trend_data": self.trend_data,
            "executive_summary": self.executive_summary,
            "technical_details": self.technical_details
        }


class SecurityReporter:
    """
    Security Reporter
    Generates comprehensive security reports, metrics, and dashboards
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or self._setup_logger()
        self.metrics_history = []
        self.report_templates = self._load_report_templates()

        # Configure plotting style
        plt.style.use('seaborn-v0_8')
        sns.set_palette("husl")

        self.logger.info("SecurityReporter initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger("SecurityReporter")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _load_report_templates(self) -> Dict[str, str]:
        """Load report templates"""
        return {
            'html_template': '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ report.title }}</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .header {
            border-bottom: 3px solid #007acc;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }
        .title {
            color: #007acc;
            margin: 0;
            font-size: 2.5em;
        }
        .subtitle {
            color: #666;
            margin: 10px 0 0 0;
            font-size: 1.1em;
        }
        .section {
            margin: 30px 0;
        }
        .section-title {
            color: #333;
            border-bottom: 2px solid #eee;
            padding-bottom: 10px;
            margin-bottom: 20px;
            font-size: 1.5em;
        }
        .metric-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }
        .metric-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }
        .metric-value {
            font-size: 2.5em;
            font-weight: bold;
            margin-bottom: 5px;
        }
        .metric-label {
            font-size: 0.9em;
            opacity: 0.9;
        }
        .severity-critical { background: linear-gradient(135deg, #ff416c, #ff4757); }
        .severity-high { background: linear-gradient(135deg, #f7b733, #fc4a1a); }
        .severity-medium { background: linear-gradient(135deg, #4834d4, #dda0dd); }
        .severity-low { background: linear-gradient(135deg, #00d2d3, #54a0ff); }
        .finding-item {
            background: #f8f9fa;
            border-left: 4px solid #007acc;
            padding: 15px;
            margin: 10px 0;
            border-radius: 4px;
        }
        .finding-title {
            font-weight: bold;
            color: #333;
            margin-bottom: 5px;
        }
        .finding-description {
            color: #666;
            margin-bottom: 10px;
        }
        .finding-meta {
            font-size: 0.9em;
            color: #999;
        }
        .chart-container {
            text-align: center;
            margin: 20px 0;
        }
        .recommendation {
            background: #e8f5e8;
            border-left: 4px solid #28a745;
            padding: 15px;
            margin: 10px 0;
            border-radius: 4px;
        }
        .compliance-status {
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 10px;
        }
        .compliance-item {
            background: #f1f3f4;
            padding: 15px;
            border-radius: 8px;
            flex: 1;
            min-width: 200px;
        }
        .status-pass { border-left: 4px solid #28a745; }
        .status-fail { border-left: 4px solid #dc3545; }
        .status-warning { border-left: 4px solid #ffc107; }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }
        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        th {
            background-color: #f8f9fa;
            font-weight: bold;
        }
        .footer {
            margin-top: 50px;
            padding-top: 20px;
            border-top: 1px solid #eee;
            text-align: center;
            color: #666;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 class="title">{{ report.title }}</h1>
            <p class="subtitle">Generated on {{ report.generated_at.strftime('%Y-%m-%d %H:%M:%S UTC') }}</p>
        </div>

        <!-- Executive Summary -->
        <div class="section">
            <h2 class="section-title">Executive Summary</h2>
            <p>{{ report.executive_summary or report.summary }}</p>
        </div>

        <!-- Key Metrics -->
        <div class="section">
            <h2 class="section-title">Security Metrics</h2>
            <div class="metric-grid">
                {% for metric in report.metrics %}
                <div class="metric-card{% if metric.name|lower|includes('critical') %} severity-critical{% elif metric.name|lower|includes('high') %} severity-high{% elif metric.name|lower|includes('medium') %} severity-medium{% elif metric.name|lower|includes('low') %} severity-low{% endif %}">
                    <div class="metric-value">{{ metric.value }}</div>
                    <div class="metric-label">{{ metric.name }}</div>
                </div>
                {% endfor %}
            </div>
        </div>

        <!-- Findings Summary -->
        {% if report.findings_summary %}
        <div class="section">
            <h2 class="section-title">Vulnerability Findings</h2>
            {% for category, findings in report.findings_summary.items() %}
            <div class="finding-item">
                <div class="finding-title">{{ category|title }}</div>
                <div class="finding-description">{{ findings|length }} vulnerabilities found</div>
                <div class="finding-meta">
                    {% for finding in findings[:3] %}
                    • {{ finding.title }}<br>
                    {% endfor %}
                    {% if findings|length > 3 %}
                    ... and {{ findings|length - 3 }} more
                    {% endif %}
                </div>
            </div>
            {% endfor %}
        </div>
        {% endif %}

        <!-- Charts -->
        {% if report.charts %}
        <div class="section">
            <h2 class="section-title">Visual Analysis</h2>
            {% for chart in report.charts %}
            <div class="chart-container">
                <img src="{{ chart }}" alt="Security Chart" style="max-width: 100%; height: auto;">
            </div>
            {% endfor %}
        </div>
        {% endif %}

        <!-- Compliance Status -->
        {% if report.compliance_status %}
        <div class="section">
            <h2 class="section-title">Compliance Status</h2>
            <div class="compliance-status">
                {% for framework, status in report.compliance_status.items() %}
                <div class="compliance-item status-{{ status.status|lower }}">
                    <strong>{{ framework }}</strong><br>
                    Status: {{ status.status }}<br>
                    Score: {{ status.score }}%
                </div>
                {% endfor %}
            </div>
        </div>
        {% endif %}

        <!-- Recommendations -->
        <div class="section">
            <h2 class="section-title">Recommendations</h2>
            {% for recommendation in report.recommendations %}
            <div class="recommendation">
                {{ recommendation }}
            </div>
            {% endfor %}
        </div>

        <div class="footer">
            <p>Report generated by Nova Forge Security Scanner</p>
        </div>
    </div>
</body>
</html>
            ''',

            'markdown_template': '''
# {{ report.title }}

**Generated:** {{ report.generated_at.strftime('%Y-%m-%d %H:%M:%S UTC') }}

## Executive Summary

{{ report.executive_summary or report.summary }}

## Security Metrics

{% for metric in report.metrics %}
- **{{ metric.name }}:** {{ metric.value }}
{% endfor %}

## Vulnerability Findings

{% for category, findings in report.findings_summary.items() %}
### {{ category|title }}

Found {{ findings|length }} vulnerabilities:

{% for finding in findings[:5] %}
- {{ finding.title }} ({{ finding.severity }})
{% endfor %}
{% if findings|length > 5 %}
... and {{ findings|length - 5 }} more
{% endif %}

{% endfor %}

## Recommendations

{% for recommendation in report.recommendations %}
{{ loop.index }}. {{ recommendation }}
{% endfor %}

---
*Generated by Nova Forge Security Scanner*
            '''
        }

    async def generate_report(self, scan_results, project_path: str,
                            report_format: ReportFormat = ReportFormat.HTML,
                            output_path: Optional[str] = None) -> str:
        """
        Generate comprehensive security report

        Args:
            scan_results: ScanResults object or dict with scan data
            project_path: Path to the scanned project
            report_format: Format for the output report
            output_path: Optional path for output file

        Returns:
            Path to generated report file
        """
        try:
            self.logger.info(f"Generating {report_format.value} security report")

            # Calculate metrics
            metrics = await self._calculate_metrics(scan_results, project_path)

            # Generate charts
            chart_paths = await self._generate_charts(scan_results, project_path)

            # Create comprehensive report object
            report = SecurityReport(
                id=f"security_report_{int(datetime.utcnow().timestamp())}",
                title=f"Security Assessment Report - {os.path.basename(project_path)}",
                summary=self._generate_summary(scan_results),
                generated_at=datetime.utcnow(),
                scan_results=scan_results.to_dict() if hasattr(scan_results, 'to_dict') else scan_results,
                metrics=metrics,
                findings_summary=self._organize_findings(scan_results),
                recommendations=self._generate_recommendations(scan_results),
                charts=chart_paths,
                compliance_status=await self._assess_compliance(scan_results),
                trend_data=await self._analyze_trends(scan_results),
                executive_summary=self._generate_executive_summary(scan_results),
                technical_details=self._extract_technical_details(scan_results)
            )

            # Generate report in requested format
            if not output_path:
                timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
                output_path = f"security_report_{timestamp}.{report_format.value}"

            if report_format == ReportFormat.HTML:
                output_path = await self._generate_html_report(report, output_path)
            elif report_format == ReportFormat.JSON:
                output_path = await self._generate_json_report(report, output_path)
            elif report_format == ReportFormat.MARKDOWN:
                output_path = await self._generate_markdown_report(report, output_path)
            elif report_format == ReportFormat.CSV:
                output_path = await self._generate_csv_report(report, output_path)
            elif report_format == ReportFormat.PDF:
                output_path = await self._generate_pdf_report(report, output_path)
            elif report_format == ReportFormat.EXCEL:
                output_path = await self._generate_excel_report(report, output_path)

            self.logger.info(f"Security report generated: {output_path}")
            return output_path

        except Exception as e:
            self.logger.error(f"Failed to generate security report: {str(e)}")
            raise

    async def _calculate_metrics(self, scan_results, project_path: str) -> List[SecurityMetric]:
        """Calculate comprehensive security metrics"""
        metrics = []

        try:
            findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings

            # Vulnerability count metrics
            total_vulns = len(findings)
            metrics.append(SecurityMetric(
                name="Total Vulnerabilities",
                value=total_vulns,
                metric_type=MetricType.VULNERABILITY_COUNT,
                description="Total number of vulnerabilities found"
            ))

            # Severity distribution
            severity_counts = Counter()
            for finding in findings:
                severity = finding.get('severity') if isinstance(finding, dict) else finding.severity
                severity_counts[severity] += 1

            for severity, count in severity_counts.items():
                metrics.append(SecurityMetric(
                    name=f"{severity.title()} Severity",
                    value=count,
                    metric_type=MetricType.SEVERITY_DISTRIBUTION,
                    description=f"Number of {severity} severity vulnerabilities"
                ))

            # Category breakdown
            category_counts = Counter()
            for finding in findings:
                category = finding.get('category') if isinstance(finding, dict) else finding.category
                category_counts[category] += 1

            metrics.append(SecurityMetric(
                name="Categories Affected",
                value=len(category_counts),
                metric_type=MetricType.CATEGORY_BREAKDOWN,
                description="Number of different vulnerability categories"
            ))

            # Risk score calculation
            risk_score = self._calculate_risk_score(findings)
            metrics.append(SecurityMetric(
                name="Risk Score",
                value=f"{risk_score:.1f}",
                metric_type=MetricType.RISK_SCORE,
                description="Overall security risk score (0-100)"
            ))

            # Coverage metrics
            total_files = scan_results.get('total_files', 0) if isinstance(scan_results, dict) else scan_results.total_files
            scanned_files = scan_results.get('scanned_files', 0) if isinstance(scan_results, dict) else scan_results.scanned_files

            coverage = (scanned_files / total_files * 100) if total_files > 0 else 0
            metrics.append(SecurityMetric(
                name="Scan Coverage",
                value=f"{coverage:.1f}%",
                metric_type=MetricType.COVERAGE_METRICS,
                description="Percentage of files scanned"
            ))

            # Files with vulnerabilities
            files_with_vulns = len(set(
                finding.get('file_path') if isinstance(finding, dict) else finding.file_path
                for finding in findings
                if (finding.get('file_path') if isinstance(finding, dict) else finding.file_path)
            ))

            metrics.append(SecurityMetric(
                name="Files with Vulnerabilities",
                value=files_with_vulns,
                metric_type=MetricType.VULNERABILITY_COUNT,
                description="Number of files containing vulnerabilities"
            ))

            # Vulnerability density
            density = (total_vulns / total_files * 100) if total_files > 0 else 0
            metrics.append(SecurityMetric(
                name="Vulnerability Density",
                value=f"{density:.2f}%",
                metric_type=MetricType.VULNERABILITY_COUNT,
                description="Vulnerabilities per 100 files"
            ))

        except Exception as e:
            self.logger.error(f"Metrics calculation failed: {str(e)}")

        return metrics

    def _calculate_risk_score(self, findings: List[Any]) -> float:
        """Calculate overall security risk score"""
        if not findings:
            return 0.0

        severity_weights = {
            'critical': 10,
            'high': 7,
            'medium': 4,
            'low': 2,
            'info': 1
        }

        total_weight = 0
        for finding in findings:
            severity = finding.get('severity') if isinstance(finding, dict) else finding.severity
            severity = severity.lower() if isinstance(severity, str) else str(severity).lower()
            total_weight += severity_weights.get(severity, 1)

        # Normalize to 0-100 scale
        max_possible = len(findings) * 10
        risk_score = (total_weight / max_possible * 100) if max_possible > 0 else 0

        return min(100, risk_score)

    async def _generate_charts(self, scan_results, project_path: str) -> List[str]:
        """Generate visualization charts"""
        chart_paths = []

        try:
            findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings

            # Create charts directory
            charts_dir = Path(project_path) / ".nova_security" / "charts"
            charts_dir.mkdir(parents=True, exist_ok=True)

            # Severity distribution pie chart
            severity_chart = await self._create_severity_chart(findings, charts_dir)
            if severity_chart:
                chart_paths.append(severity_chart)

            # Category breakdown bar chart
            category_chart = await self._create_category_chart(findings, charts_dir)
            if category_chart:
                chart_paths.append(category_chart)

            # Vulnerability trend over files
            trend_chart = await self._create_trend_chart(findings, charts_dir)
            if trend_chart:
                chart_paths.append(trend_chart)

            # Risk heatmap
            heatmap_chart = await self._create_risk_heatmap(findings, charts_dir)
            if heatmap_chart:
                chart_paths.append(heatmap_chart)

        except Exception as e:
            self.logger.error(f"Chart generation failed: {str(e)}")

        return chart_paths

    async def _create_severity_chart(self, findings: List[Any], charts_dir: Path) -> Optional[str]:
        """Create severity distribution pie chart"""
        try:
            severity_counts = Counter()
            for finding in findings:
                severity = finding.get('severity') if isinstance(finding, dict) else finding.severity
                severity_counts[severity] += 1

            if not severity_counts:
                return None

            plt.figure(figsize=(10, 8))
            colors = ['#ff4757', '#ff7675', '#fdcb6e', '#74b9ff', '#81ecec']

            wedges, texts, autotexts = plt.pie(
                severity_counts.values(),
                labels=severity_counts.keys(),
                autopct='%1.1f%%',
                colors=colors[:len(severity_counts)],
                explode=[0.1 if k == 'critical' else 0 for k in severity_counts.keys()]
            )

            plt.title('Vulnerability Severity Distribution', fontsize=16, fontweight='bold')
            plt.axis('equal')

            # Enhance text appearance
            for autotext in autotexts:
                autotext.set_color('white')
                autotext.set_fontweight('bold')

            chart_path = charts_dir / "severity_distribution.png"
            plt.savefig(chart_path, dpi=300, bbox_inches='tight')
            plt.close()

            return str(chart_path)

        except Exception as e:
            self.logger.error(f"Severity chart creation failed: {str(e)}")
            return None

    async def _create_category_chart(self, findings: List[Any], charts_dir: Path) -> Optional[str]:
        """Create category breakdown bar chart"""
        try:
            category_counts = Counter()
            for finding in findings:
                category = finding.get('category') if isinstance(finding, dict) else finding.category
                category_counts[category] += 1

            if not category_counts:
                return None

            plt.figure(figsize=(12, 8))
            categories = list(category_counts.keys())
            counts = list(category_counts.values())

            bars = plt.bar(categories, counts, color='#74b9ff', alpha=0.8)
            plt.title('Vulnerabilities by Category', fontsize=16, fontweight='bold')
            plt.xlabel('Category', fontsize=12)
            plt.ylabel('Number of Vulnerabilities', fontsize=12)
            plt.xticks(rotation=45, ha='right')

            # Add value labels on bars
            for bar in bars:
                height = bar.get_height()
                plt.text(bar.get_x() + bar.get_width()/2., height,
                        f'{int(height)}', ha='center', va='bottom')

            plt.tight_layout()
            chart_path = charts_dir / "category_breakdown.png"
            plt.savefig(chart_path, dpi=300, bbox_inches='tight')
            plt.close()

            return str(chart_path)

        except Exception as e:
            self.logger.error(f"Category chart creation failed: {str(e)}")
            return None

    async def _create_trend_chart(self, findings: List[Any], charts_dir: Path) -> Optional[str]:
        """Create vulnerability trend chart"""
        try:
            # Group findings by file
            file_vuln_counts = Counter()
            for finding in findings:
                file_path = finding.get('file_path') if isinstance(finding, dict) else finding.file_path
                if file_path:
                    file_name = os.path.basename(file_path)
                    file_vuln_counts[file_name] += 1

            if not file_vuln_counts:
                return None

            # Take top 10 files with most vulnerabilities
            top_files = dict(file_vuln_counts.most_common(10))

            plt.figure(figsize=(12, 8))
            files = list(top_files.keys())
            counts = list(top_files.values())

            plt.barh(files, counts, color='#fd79a8', alpha=0.8)
            plt.title('Top Files by Vulnerability Count', fontsize=16, fontweight='bold')
            plt.xlabel('Number of Vulnerabilities', fontsize=12)
            plt.ylabel('Files', fontsize=12)

            # Add value labels
            for i, v in enumerate(counts):
                plt.text(v + 0.1, i, str(v), va='center')

            plt.tight_layout()
            chart_path = charts_dir / "vulnerability_trend.png"
            plt.savefig(chart_path, dpi=300, bbox_inches='tight')
            plt.close()

            return str(chart_path)

        except Exception as e:
            self.logger.error(f"Trend chart creation failed: {str(e)}")
            return None

    async def _create_risk_heatmap(self, findings: List[Any], charts_dir: Path) -> Optional[str]:
        """Create risk assessment heatmap"""
        try:
            # Create severity vs category matrix
            severities = ['critical', 'high', 'medium', 'low', 'info']
            categories = list(set(
                finding.get('category') if isinstance(finding, dict) else finding.category
                for finding in findings
            ))

            if not categories:
                return None

            # Initialize matrix
            matrix = [[0 for _ in categories] for _ in severities]

            for finding in findings:
                severity = finding.get('severity') if isinstance(finding, dict) else finding.severity
                category = finding.get('category') if isinstance(finding, dict) else finding.category

                if severity in severities and category in categories:
                    sev_idx = severities.index(severity)
                    cat_idx = categories.index(category)
                    matrix[sev_idx][cat_idx] += 1

            plt.figure(figsize=(12, 8))
            sns.heatmap(
                matrix,
                annot=True,
                fmt='d',
                xticklabels=categories,
                yticklabels=severities,
                cmap='Reds',
                cbar_kws={'label': 'Number of Vulnerabilities'}
            )

            plt.title('Security Risk Heatmap', fontsize=16, fontweight='bold')
            plt.xlabel('Vulnerability Categories', fontsize=12)
            plt.ylabel('Severity Levels', fontsize=12)
            plt.xticks(rotation=45, ha='right')
            plt.tight_layout()

            chart_path = charts_dir / "risk_heatmap.png"
            plt.savefig(chart_path, dpi=300, bbox_inches='tight')
            plt.close()

            return str(chart_path)

        except Exception as e:
            self.logger.error(f"Heatmap creation failed: {str(e)}")
            return None

    def _organize_findings(self, scan_results) -> Dict[str, List[Any]]:
        """Organize findings by category"""
        findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings
        organized = defaultdict(list)

        for finding in findings:
            category = finding.get('category') if isinstance(finding, dict) else finding.category
            organized[category].append(finding)

        return dict(organized)

    def _generate_summary(self, scan_results) -> str:
        """Generate report summary"""
        findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings
        total_vulns = len(findings)

        if total_vulns == 0:
            return "No security vulnerabilities were detected in this scan."

        severity_counts = Counter()
        for finding in findings:
            severity = finding.get('severity') if isinstance(finding, dict) else finding.severity
            severity_counts[severity] += 1

        critical_count = severity_counts.get('critical', 0)
        high_count = severity_counts.get('high', 0)

        summary = f"Security scan identified {total_vulns} vulnerabilities. "

        if critical_count > 0:
            summary += f"CRITICAL: {critical_count} critical issues require immediate attention. "
        if high_count > 0:
            summary += f"HIGH: {high_count} high-priority vulnerabilities need urgent remediation. "

        return summary

    def _generate_executive_summary(self, scan_results) -> str:
        """Generate executive summary"""
        findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings
        total_vulns = len(findings)

        if total_vulns == 0:
            return "The security assessment found no vulnerabilities in the analyzed codebase. The application demonstrates good security practices."

        severity_counts = Counter()
        category_counts = Counter()

        for finding in findings:
            severity = finding.get('severity') if isinstance(finding, dict) else finding.severity
            category = finding.get('category') if isinstance(finding, dict) else finding.category
            severity_counts[severity] += 1
            category_counts[category] += 1

        risk_level = "LOW"
        if severity_counts.get('critical', 0) > 0:
            risk_level = "CRITICAL"
        elif severity_counts.get('high', 0) > 0:
            risk_level = "HIGH"
        elif severity_counts.get('medium', 0) > 0:
            risk_level = "MEDIUM"

        top_categories = category_counts.most_common(3)
        top_cat_text = ", ".join([f"{cat} ({count})" for cat, count in top_categories])

        summary = f"""
This security assessment identified {total_vulns} vulnerabilities across the analyzed codebase,
resulting in an overall risk level of {risk_level}.

Key findings include {severity_counts.get('critical', 0)} critical, {severity_counts.get('high', 0)} high,
and {severity_counts.get('medium', 0)} medium severity issues. The most prevalent vulnerability
categories are: {top_cat_text}.

Immediate action is required to address critical and high-severity vulnerabilities to reduce
the organization's security risk exposure.
        """.strip()

        return summary

    def _generate_recommendations(self, scan_results) -> List[str]:
        """Generate actionable recommendations"""
        findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings

        severity_counts = Counter()
        category_counts = Counter()

        for finding in findings:
            severity = finding.get('severity') if isinstance(finding, dict) else finding.severity
            category = finding.get('category') if isinstance(finding, dict) else finding.category
            severity_counts[severity] += 1
            category_counts[category] += 1

        recommendations = []

        # Priority recommendations based on severity
        if severity_counts.get('critical', 0) > 0:
            recommendations.append(
                f"URGENT: Address {severity_counts['critical']} critical vulnerabilities immediately. "
                "These pose severe security risks and should be fixed within 24 hours."
            )

        if severity_counts.get('high', 0) > 0:
            recommendations.append(
                f"HIGH PRIORITY: Remediate {severity_counts['high']} high-severity vulnerabilities "
                "within one week to prevent potential security breaches."
            )

        # Category-specific recommendations
        if 'injection' in [cat.lower() for cat in category_counts.keys()]:
            recommendations.append(
                "Implement comprehensive input validation and output encoding to prevent injection attacks. "
                "Use parameterized queries and prepared statements for database interactions."
            )

        if 'authentication' in [cat.lower() for cat in category_counts.keys()]:
            recommendations.append(
                "Strengthen authentication mechanisms by implementing multi-factor authentication, "
                "secure session management, and proper password policies."
            )

        if 'cryptography' in [cat.lower() for cat in category_counts.keys()]:
            recommendations.append(
                "Update cryptographic implementations to use strong algorithms (AES-256, SHA-256) "
                "and ensure proper key management practices."
            )

        # General recommendations
        recommendations.extend([
            "Establish a regular security scanning schedule to identify vulnerabilities early in the development cycle.",
            "Implement secure coding training for development teams to prevent common vulnerability patterns.",
            "Deploy a Web Application Firewall (WAF) to provide additional protection against common attacks.",
            "Establish an incident response plan to handle security breaches effectively.",
            "Consider implementing automated security testing in your CI/CD pipeline."
        ])

        return recommendations[:10]  # Limit to top 10 recommendations

    async def _assess_compliance(self, scan_results) -> Dict[str, Any]:
        """Assess compliance with security frameworks"""
        findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings

        compliance_status = {}

        # OWASP Top 10 compliance
        owasp_categories = {
            'A01:2021 – Broken Access Control': ['authorization', 'access_control'],
            'A02:2021 – Cryptographic Failures': ['cryptography', 'encryption'],
            'A03:2021 – Injection': ['injection', 'sql_injection', 'xss'],
            'A04:2021 – Insecure Design': ['design', 'architecture'],
            'A05:2021 – Security Misconfiguration': ['configuration', 'security_config'],
            'A06:2021 – Vulnerable Components': ['dependency', 'component'],
            'A07:2021 – Authentication Failures': ['authentication', 'session'],
            'A08:2021 – Software Integrity Failures': ['integrity', 'supply_chain'],
            'A09:2021 – Logging Failures': ['logging', 'monitoring'],
            'A10:2021 – SSRF': ['ssrf', 'server_side_request_forgery']
        }

        owasp_issues = 0
        for finding in findings:
            category = finding.get('category', '').lower() if isinstance(finding, dict) else str(finding.category).lower()
            for owasp_cat, keywords in owasp_categories.items():
                if any(keyword in category for keyword in keywords):
                    owasp_issues += 1
                    break

        owasp_score = max(0, 100 - (owasp_issues * 10))
        compliance_status['OWASP Top 10'] = {
            'status': 'Pass' if owasp_score >= 80 else 'Fail',
            'score': owasp_score,
            'issues': owasp_issues
        }

        # CWE compliance (simplified)
        cwe_count = len(set(
            finding.get('cwe_id') if isinstance(finding, dict) else getattr(finding, 'cwe_id', None)
            for finding in findings
            if (finding.get('cwe_id') if isinstance(finding, dict) else getattr(finding, 'cwe_id', None))
        ))

        cwe_score = max(0, 100 - (cwe_count * 5))
        compliance_status['CWE Coverage'] = {
            'status': 'Pass' if cwe_score >= 70 else 'Warning' if cwe_score >= 50 else 'Fail',
            'score': cwe_score,
            'issues': cwe_count
        }

        return compliance_status

    async def _analyze_trends(self, scan_results) -> Dict[str, Any]:
        """Analyze security trends (placeholder for historical data)"""
        # In a real implementation, this would compare with historical scan data
        return {
            'trend_direction': 'stable',
            'change_percentage': 0,
            'previous_scan_date': None,
            'improvement_areas': [],
            'degradation_areas': []
        }

    def _extract_technical_details(self, scan_results) -> Dict[str, Any]:
        """Extract technical details for the report"""
        return {
            'scan_duration': scan_results.get('duration_seconds') if isinstance(scan_results, dict) else getattr(scan_results, 'duration_seconds', 'Unknown'),
            'files_scanned': scan_results.get('scanned_files') if isinstance(scan_results, dict) else getattr(scan_results, 'scanned_files', 0),
            'total_files': scan_results.get('total_files') if isinstance(scan_results, dict) else getattr(scan_results, 'total_files', 0),
            'scanners_used': list(scan_results.get('scanner_results', {}).keys()) if isinstance(scan_results, dict) else [],
            'scan_errors': scan_results.get('errors', []) if isinstance(scan_results, dict) else getattr(scan_results, 'errors', [])
        }

    async def _generate_html_report(self, report: SecurityReport, output_path: str) -> str:
        """Generate HTML report"""
        try:
            template = Environment(loader=BaseLoader()).from_string(
                self.report_templates['html_template']
            )

            html_content = template.render(report=report)

            async with aiofiles.open(output_path, 'w', encoding='utf-8') as f:
                await f.write(html_content)

            return output_path

        except Exception as e:
            self.logger.error(f"HTML report generation failed: {str(e)}")
            raise

    async def _generate_json_report(self, report: SecurityReport, output_path: str) -> str:
        """Generate JSON report"""
        try:
            async with aiofiles.open(output_path, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(report.to_dict(), indent=2))

            return output_path

        except Exception as e:
            self.logger.error(f"JSON report generation failed: {str(e)}")
            raise

    async def _generate_markdown_report(self, report: SecurityReport, output_path: str) -> str:
        """Generate Markdown report"""
        try:
            template = Environment(loader=BaseLoader()).from_string(
                self.report_templates['markdown_template']
            )

            markdown_content = template.render(report=report)

            async with aiofiles.open(output_path, 'w', encoding='utf-8') as f:
                await f.write(markdown_content)

            return output_path

        except Exception as e:
            self.logger.error(f"Markdown report generation failed: {str(e)}")
            raise

    async def _generate_csv_report(self, report: SecurityReport, output_path: str) -> str:
        """Generate CSV report of findings"""
        try:
            findings = []
            for category, category_findings in report.findings_summary.items():
                for finding in category_findings:
                    finding_dict = finding if isinstance(finding, dict) else finding.__dict__
                    findings.append({
                        'Category': category,
                        'Title': finding_dict.get('title', ''),
                        'Severity': finding_dict.get('severity', ''),
                        'File': finding_dict.get('file_path', ''),
                        'Line': finding_dict.get('line_number', ''),
                        'Description': finding_dict.get('description', '')
                    })

            df = pd.DataFrame(findings)
            df.to_csv(output_path, index=False)

            return output_path

        except Exception as e:
            self.logger.error(f"CSV report generation failed: {str(e)}")
            raise

    async def _generate_pdf_report(self, report: SecurityReport, output_path: str) -> str:
        """Generate PDF report (requires additional dependencies)"""
        try:
            # Generate HTML first, then convert to PDF
            html_path = output_path.replace('.pdf', '.html')
            await self._generate_html_report(report, html_path)

            # Note: PDF generation would require additional libraries like weasyprint or pdfkit
            # For now, return the HTML path
            self.logger.warning("PDF generation requires additional dependencies. Generated HTML instead.")
            return html_path

        except Exception as e:
            self.logger.error(f"PDF report generation failed: {str(e)}")
            raise

    async def _generate_excel_report(self, report: SecurityReport, output_path: str) -> str:
        """Generate Excel report"""
        try:
            # Create comprehensive Excel workbook with multiple sheets
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                # Summary sheet
                summary_data = {
                    'Metric': [m.name for m in report.metrics],
                    'Value': [m.value for m in report.metrics],
                    'Description': [m.description for m in report.metrics]
                }
                pd.DataFrame(summary_data).to_excel(writer, sheet_name='Summary', index=False)

                # Findings sheet
                findings = []
                for category, category_findings in report.findings_summary.items():
                    for finding in category_findings:
                        finding_dict = finding if isinstance(finding, dict) else finding.__dict__
                        findings.append({
                            'Category': category,
                            'Title': finding_dict.get('title', ''),
                            'Severity': finding_dict.get('severity', ''),
                            'File': finding_dict.get('file_path', ''),
                            'Line': finding_dict.get('line_number', ''),
                            'Description': finding_dict.get('description', '')
                        })

                if findings:
                    pd.DataFrame(findings).to_excel(writer, sheet_name='Findings', index=False)

                # Recommendations sheet
                recommendations_data = {
                    'Priority': range(1, len(report.recommendations) + 1),
                    'Recommendation': report.recommendations
                }
                pd.DataFrame(recommendations_data).to_excel(writer, sheet_name='Recommendations', index=False)

            return output_path

        except Exception as e:
            self.logger.error(f"Excel report generation failed: {str(e)}")
            raise

    async def track_metrics_over_time(self, metrics: List[SecurityMetric]):
        """Track security metrics over time for trend analysis"""
        self.metrics_history.extend(metrics)

        # Keep only last 100 metric entries to prevent unlimited growth
        if len(self.metrics_history) > 100:
            self.metrics_history = self.metrics_history[-100:]

    async def generate_dashboard_data(self, scan_results) -> Dict[str, Any]:
        """Generate data for security dashboard"""
        try:
            findings = scan_results.get('findings', []) if isinstance(scan_results, dict) else scan_results.findings

            dashboard_data = {
                'timestamp': datetime.utcnow().isoformat(),
                'total_vulnerabilities': len(findings),
                'severity_breakdown': dict(Counter(
                    finding.get('severity') if isinstance(finding, dict) else finding.severity
                    for finding in findings
                )),
                'category_breakdown': dict(Counter(
                    finding.get('category') if isinstance(finding, dict) else finding.category
                    for finding in findings
                )),
                'risk_score': self._calculate_risk_score(findings),
                'scan_coverage': {
                    'files_scanned': scan_results.get('scanned_files') if isinstance(scan_results, dict) else getattr(scan_results, 'scanned_files', 0),
                    'total_files': scan_results.get('total_files') if isinstance(scan_results, dict) else getattr(scan_results, 'total_files', 0)
                },
                'trends': await self._analyze_trends(scan_results),
                'compliance': await self._assess_compliance(scan_results)
            }

            return dashboard_data

        except Exception as e:
            self.logger.error(f"Dashboard data generation failed: {str(e)}")
            return {}


# Jinja2 BaseLoader for template rendering
class BaseLoader:
    """Simple base loader for Jinja2 templates"""
    def get_source(self, environment, template):
        raise NotImplementedError()


# CLI interface for standalone usage
async def main():
    """CLI entry point for security reporter"""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Security Reporter")
    parser.add_argument("--scan-results", required=True, help="Path to scan results JSON file")
    parser.add_argument("--project", required=True, help="Path to project directory")
    parser.add_argument("--format", choices=["html", "json", "markdown", "csv", "pdf", "excel"],
                       default="html", help="Report format")
    parser.add_argument("--output", help="Output file path")

    args = parser.parse_args()

    # Load scan results
    with open(args.scan_results, 'r') as f:
        scan_results = json.load(f)

    # Generate report
    reporter = SecurityReporter()
    report_format = ReportFormat(args.format)

    output_path = await reporter.generate_report(
        scan_results, args.project, report_format, args.output
    )

    print(f"Security report generated: {output_path}")


if __name__ == "__main__":
    asyncio.run(main())