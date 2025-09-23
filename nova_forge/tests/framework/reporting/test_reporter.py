"""
Advanced Test Reporter for Nova Forge Phase 3.

This module provides comprehensive test reporting capabilities including
real-time dashboards, trend analysis, quality metrics, and automated
report generation across all testing frameworks.
"""

import json
import logging
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union
from dataclasses import dataclass, asdict
from enum import Enum
import asyncio
from collections import defaultdict

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from jinja2 import Template
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots


class ReportFormat(Enum):
    """Report output formats."""
    HTML = "html"
    JSON = "json"
    PDF = "pdf"
    MARKDOWN = "markdown"
    EXCEL = "excel"


class ReportType(Enum):
    """Types of reports to generate."""
    EXECUTION_SUMMARY = "execution_summary"
    QUALITY_DASHBOARD = "quality_dashboard"
    PERFORMANCE_ANALYSIS = "performance_analysis"
    COVERAGE_REPORT = "coverage_report"
    FLAKINESS_REPORT = "flakiness_report"
    TREND_ANALYSIS = "trend_analysis"
    COMPLIANCE_REPORT = "compliance_report"
    COMPREHENSIVE = "comprehensive"


@dataclass
class ReportConfig:
    """Configuration for test reporting."""
    output_dir: Path = Path("test_reports")
    formats: List[ReportFormat] = None
    include_charts: bool = True
    include_raw_data: bool = False
    real_time_updates: bool = True
    retention_days: int = 30
    dashboard_port: int = 8080
    auto_publish: bool = False
    notification_webhooks: List[str] = None

    def __post_init__(self):
        if self.formats is None:
            self.formats = [ReportFormat.HTML, ReportFormat.JSON]
        if self.notification_webhooks is None:
            self.notification_webhooks = []


@dataclass
class TestMetrics:
    """Aggregated test metrics."""
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    error_tests: int
    total_duration: float
    average_duration: float
    success_rate: float
    efficiency_score: float
    coverage_percentage: Optional[float] = None
    flakiness_score: float = 0.0
    quality_score: float = 0.0


@dataclass
class TrendData:
    """Trend analysis data."""
    date: datetime
    success_rate: float
    average_duration: float
    coverage_percentage: float
    test_count: int
    flakiness_score: float


class TestReporter:
    """
    Advanced test reporter providing comprehensive reporting and analytics.

    Generates real-time dashboards, trend analysis, and automated reports
    for all aspects of the Nova Forge testing framework.
    """

    def __init__(self, config: ReportConfig):
        """
        Initialize test reporter.

        Args:
            config: Reporter configuration
        """
        self.config = config
        self.config.output_dir.mkdir(exist_ok=True, parents=True)

        # Data storage
        self.execution_history: List[Dict[str, Any]] = []
        self.metrics_history: List[TestMetrics] = []
        self.trend_data: List[TrendData] = []

        # Real-time data
        self.current_execution: Optional[Dict[str, Any]] = None
        self.live_metrics: Dict[str, Any] = {}

        # Dashboard state
        self.dashboard_running = False
        self.dashboard_task: Optional[asyncio.Task] = None

        # Setup logging
        self._setup_logging()

        # Load historical data
        self._load_historical_data()

    def _setup_logging(self):
        """Setup reporter logging."""
        self.logger = logging.getLogger(f"reporter.{id(self)}")

        if not self.logger.handlers:
            log_file = self.config.output_dir / "reporter.log"
            handler = logging.FileHandler(log_file)
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _load_historical_data(self):
        """Load historical execution data."""
        history_file = self.config.output_dir / "execution_history.json"

        if history_file.exists():
            try:
                with open(history_file, 'r') as f:
                    self.execution_history = json.load(f)

                # Convert to metrics
                self.metrics_history = [
                    self._extract_metrics(execution)
                    for execution in self.execution_history
                ]

                # Generate trend data
                self._generate_trend_data()

                self.logger.info(f"Loaded {len(self.execution_history)} historical executions")

            except Exception as e:
                self.logger.error(f"Failed to load historical data: {str(e)}")

    def _extract_metrics(self, execution: Dict[str, Any]) -> TestMetrics:
        """Extract metrics from execution data."""
        return TestMetrics(
            total_tests=execution.get('total_tests', 0),
            passed_tests=execution.get('passed_tests', 0),
            failed_tests=execution.get('failed_tests', 0),
            skipped_tests=execution.get('skipped_tests', 0),
            error_tests=execution.get('error_tests', 0),
            total_duration=execution.get('total_duration', 0.0),
            average_duration=execution.get('total_duration', 0.0) / max(execution.get('total_tests', 1), 1),
            success_rate=execution.get('success_rate', 0.0),
            efficiency_score=execution.get('efficiency_score', 0.0),
            coverage_percentage=execution.get('coverage_percentage'),
            flakiness_score=execution.get('flakiness_score', 0.0)
        )

    def _generate_trend_data(self):
        """Generate trend data from historical metrics."""
        self.trend_data = []

        for execution in self.execution_history:
            trend_point = TrendData(
                date=datetime.fromisoformat(execution['start_time'].replace('Z', '+00:00')),
                success_rate=execution.get('success_rate', 0.0),
                average_duration=execution.get('total_duration', 0.0) / max(execution.get('total_tests', 1), 1),
                coverage_percentage=execution.get('coverage_percentage', 0.0),
                test_count=execution.get('total_tests', 0),
                flakiness_score=execution.get('flakiness_score', 0.0)
            )
            self.trend_data.append(trend_point)

    async def record_execution(self, execution_result: Dict[str, Any]):
        """
        Record a test execution result.

        Args:
            execution_result: Execution result data
        """
        self.logger.info(f"Recording execution {execution_result.get('session_id')}")

        # Add to history
        self.execution_history.append(execution_result)

        # Extract metrics
        metrics = self._extract_metrics(execution_result)
        self.metrics_history.append(metrics)

        # Update trend data
        trend_point = TrendData(
            date=datetime.fromisoformat(execution_result['start_time'].replace('Z', '+00:00')),
            success_rate=execution_result.get('success_rate', 0.0),
            average_duration=execution_result.get('total_duration', 0.0) / max(execution_result.get('total_tests', 1), 1),
            coverage_percentage=execution_result.get('coverage_percentage', 0.0),
            test_count=execution_result.get('total_tests', 0),
            flakiness_score=execution_result.get('flakiness_score', 0.0)
        )
        self.trend_data.append(trend_point)

        # Save to storage
        await self._save_historical_data()

        # Generate reports
        await self._generate_automatic_reports(execution_result)

        # Send notifications
        await self._send_notifications(execution_result)

    async def _save_historical_data(self):
        """Save historical data to storage."""
        history_file = self.config.output_dir / "execution_history.json"

        # Keep only recent data based on retention policy
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=self.config.retention_days)

        filtered_history = [
            execution for execution in self.execution_history
            if datetime.fromisoformat(execution['start_time'].replace('Z', '+00:00')) > cutoff_date
        ]

        with open(history_file, 'w') as f:
            json.dump(filtered_history, f, indent=2, default=str)

    async def _generate_automatic_reports(self, execution_result: Dict[str, Any]):
        """Generate automatic reports after execution."""
        # Generate execution summary
        await self.generate_execution_summary_report(execution_result)

        # Generate trend analysis if we have enough data
        if len(self.trend_data) >= 5:
            await self.generate_trend_analysis_report()

    async def _send_notifications(self, execution_result: Dict[str, Any]):
        """Send notifications via configured webhooks."""
        if not self.config.notification_webhooks:
            return

        # Prepare notification payload
        payload = {
            'session_id': execution_result.get('session_id'),
            'success_rate': execution_result.get('success_rate', 0.0),
            'total_tests': execution_result.get('total_tests', 0),
            'duration': execution_result.get('total_duration', 0.0),
            'timestamp': execution_result.get('start_time'),
            'status': 'success' if execution_result.get('success_rate', 0) > 0.8 else 'warning'
        }

        # Send to webhooks (simplified - would use actual HTTP client)
        for webhook_url in self.config.notification_webhooks:
            try:
                self.logger.info(f"Sending notification to {webhook_url}")
                # In real implementation: await http_client.post(webhook_url, json=payload)
            except Exception as e:
                self.logger.error(f"Failed to send notification to {webhook_url}: {str(e)}")

    async def generate_execution_summary_report(self, execution_result: Dict[str, Any]) -> Dict[str, str]:
        """
        Generate execution summary report.

        Args:
            execution_result: Execution result data

        Returns:
            Dictionary of generated report file paths by format
        """
        self.logger.info("Generating execution summary report")

        report_data = {
            'execution': execution_result,
            'metrics': self._extract_metrics(execution_result),
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'charts': {}
        }

        # Generate charts if requested
        if self.config.include_charts:
            report_data['charts'] = await self._generate_execution_charts(execution_result)

        # Generate reports in requested formats
        report_files = {}
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        session_id = execution_result.get('session_id', 'unknown')

        for format_type in self.config.formats:
            if format_type == ReportFormat.HTML:
                file_path = await self._generate_html_report(
                    report_data, f"execution_summary_{session_id}_{timestamp}.html"
                )
            elif format_type == ReportFormat.JSON:
                file_path = await self._generate_json_report(
                    report_data, f"execution_summary_{session_id}_{timestamp}.json"
                )
            elif format_type == ReportFormat.MARKDOWN:
                file_path = await self._generate_markdown_report(
                    report_data, f"execution_summary_{session_id}_{timestamp}.md"
                )
            else:
                continue

            report_files[format_type.value] = str(file_path)

        self.logger.info(f"Generated execution summary reports: {list(report_files.keys())}")

        return report_files

    async def generate_quality_dashboard_report(self) -> Dict[str, str]:
        """Generate quality dashboard report."""
        self.logger.info("Generating quality dashboard report")

        # Calculate quality metrics
        quality_data = await self._calculate_quality_metrics()

        report_data = {
            'quality_metrics': quality_data,
            'trend_data': [asdict(trend) for trend in self.trend_data[-30:]],  # Last 30 data points
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'charts': {}
        }

        # Generate quality charts
        if self.config.include_charts:
            report_data['charts'] = await self._generate_quality_charts(quality_data)

        # Generate reports
        report_files = {}
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        for format_type in self.config.formats:
            if format_type == ReportFormat.HTML:
                file_path = await self._generate_html_dashboard(
                    report_data, f"quality_dashboard_{timestamp}.html"
                )
            elif format_type == ReportFormat.JSON:
                file_path = await self._generate_json_report(
                    report_data, f"quality_dashboard_{timestamp}.json"
                )
            else:
                continue

            report_files[format_type.value] = str(file_path)

        return report_files

    async def generate_trend_analysis_report(self) -> Dict[str, str]:
        """Generate trend analysis report."""
        self.logger.info("Generating trend analysis report")

        # Perform trend analysis
        trend_analysis = await self._perform_trend_analysis()

        report_data = {
            'trend_analysis': trend_analysis,
            'trend_data': [asdict(trend) for trend in self.trend_data],
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'charts': {}
        }

        # Generate trend charts
        if self.config.include_charts:
            report_data['charts'] = await self._generate_trend_charts()

        # Generate reports
        report_files = {}
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        for format_type in self.config.formats:
            if format_type == ReportFormat.HTML:
                file_path = await self._generate_html_report(
                    report_data, f"trend_analysis_{timestamp}.html"
                )
            elif format_type == ReportFormat.JSON:
                file_path = await self._generate_json_report(
                    report_data, f"trend_analysis_{timestamp}.json"
                )
            else:
                continue

            report_files[format_type.value] = str(file_path)

        return report_files

    async def generate_comprehensive_report(self) -> Dict[str, str]:
        """Generate comprehensive report with all metrics and analysis."""
        self.logger.info("Generating comprehensive report")

        # Gather all data
        quality_metrics = await self._calculate_quality_metrics()
        trend_analysis = await self._perform_trend_analysis()
        performance_analysis = await self._analyze_performance_trends()

        report_data = {
            'summary': {
                'total_executions': len(self.execution_history),
                'date_range': {
                    'start': min(trend.date for trend in self.trend_data).isoformat() if self.trend_data else None,
                    'end': max(trend.date for trend in self.trend_data).isoformat() if self.trend_data else None
                },
                'overall_quality_score': quality_metrics.get('overall_score', 0.0)
            },
            'quality_metrics': quality_metrics,
            'trend_analysis': trend_analysis,
            'performance_analysis': performance_analysis,
            'recent_executions': self.execution_history[-10:],  # Last 10 executions
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'charts': {}
        }

        # Generate comprehensive charts
        if self.config.include_charts:
            report_data['charts'] = await self._generate_comprehensive_charts()

        # Generate reports
        report_files = {}
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        for format_type in self.config.formats:
            if format_type == ReportFormat.HTML:
                file_path = await self._generate_comprehensive_html_report(
                    report_data, f"comprehensive_report_{timestamp}.html"
                )
            elif format_type == ReportFormat.JSON:
                file_path = await self._generate_json_report(
                    report_data, f"comprehensive_report_{timestamp}.json"
                )
            else:
                continue

            report_files[format_type.value] = str(file_path)

        return report_files

    async def _calculate_quality_metrics(self) -> Dict[str, Any]:
        """Calculate quality metrics from historical data."""
        if not self.metrics_history:
            return {'overall_score': 0.0}

        recent_metrics = self.metrics_history[-10:]  # Last 10 executions

        avg_success_rate = sum(m.success_rate for m in recent_metrics) / len(recent_metrics)
        avg_coverage = sum(m.coverage_percentage or 0 for m in recent_metrics) / len(recent_metrics)
        avg_flakiness = sum(m.flakiness_score for m in recent_metrics) / len(recent_metrics)
        avg_efficiency = sum(m.efficiency_score for m in recent_metrics) / len(recent_metrics)

        # Calculate overall quality score
        quality_score = (
            avg_success_rate * 0.3 +
            (avg_coverage / 100) * 0.25 +
            (1 - avg_flakiness) * 0.2 +
            avg_efficiency * 0.25
        ) * 100

        return {
            'overall_score': quality_score,
            'success_rate': avg_success_rate,
            'coverage_percentage': avg_coverage,
            'flakiness_score': avg_flakiness,
            'efficiency_score': avg_efficiency,
            'test_stability': 1 - avg_flakiness,
            'quality_trend': 'improving' if len(recent_metrics) > 5 and
                           recent_metrics[-1].success_rate > recent_metrics[-5].success_rate else 'stable'
        }

    async def _perform_trend_analysis(self) -> Dict[str, Any]:
        """Perform trend analysis on historical data."""
        if len(self.trend_data) < 5:
            return {'insufficient_data': True}

        df = pd.DataFrame([asdict(trend) for trend in self.trend_data])
        df['date'] = pd.to_datetime(df['date'])

        # Calculate trends
        trends = {}

        for metric in ['success_rate', 'average_duration', 'coverage_percentage', 'flakiness_score']:
            if metric in df.columns:
                # Simple linear trend
                values = df[metric].values
                x = range(len(values))
                slope = np.polyfit(x, values, 1)[0]

                trends[metric] = {
                    'slope': slope,
                    'direction': 'improving' if slope > 0.01 else 'declining' if slope < -0.01 else 'stable',
                    'current_value': values[-1] if len(values) > 0 else 0,
                    'change_over_period': values[-1] - values[0] if len(values) > 1 else 0
                }

        return {
            'trends': trends,
            'data_points': len(self.trend_data),
            'analysis_period_days': (self.trend_data[-1].date - self.trend_data[0].date).days if len(self.trend_data) > 1 else 0
        }

    async def _analyze_performance_trends(self) -> Dict[str, Any]:
        """Analyze performance trends."""
        if not self.trend_data:
            return {}

        # Group by day and calculate daily averages
        daily_data = defaultdict(list)
        for trend in self.trend_data:
            day_key = trend.date.date()
            daily_data[day_key].append(trend)

        daily_averages = {}
        for day, trends in daily_data.items():
            daily_averages[day.isoformat()] = {
                'avg_duration': sum(t.average_duration for t in trends) / len(trends),
                'test_count': sum(t.test_count for t in trends),
                'success_rate': sum(t.success_rate for t in trends) / len(trends)
            }

        # Find performance patterns
        patterns = {
            'best_performing_day': max(daily_averages.items(), key=lambda x: x[1]['success_rate']) if daily_averages else None,
            'fastest_execution_day': min(daily_averages.items(), key=lambda x: x[1]['avg_duration']) if daily_averages else None,
            'highest_volume_day': max(daily_averages.items(), key=lambda x: x[1]['test_count']) if daily_averages else None
        }

        return {
            'daily_averages': daily_averages,
            'patterns': patterns,
            'total_days': len(daily_averages)
        }

    async def _generate_execution_charts(self, execution_result: Dict[str, Any]) -> Dict[str, str]:
        """Generate charts for execution report."""
        charts = {}

        # Test status pie chart
        fig = go.Figure(data=[go.Pie(
            labels=['Passed', 'Failed', 'Skipped', 'Error'],
            values=[
                execution_result.get('passed_tests', 0),
                execution_result.get('failed_tests', 0),
                execution_result.get('skipped_tests', 0),
                execution_result.get('error_tests', 0)
            ],
            hole=0.4
        )])
        fig.update_layout(title="Test Results Distribution")

        chart_file = self.config.output_dir / f"test_distribution_{execution_result.get('session_id', 'unknown')}.html"
        fig.write_html(str(chart_file))
        charts['test_distribution'] = str(chart_file)

        return charts

    async def _generate_quality_charts(self, quality_data: Dict[str, Any]) -> Dict[str, str]:
        """Generate charts for quality dashboard."""
        charts = {}

        # Quality metrics gauge
        fig = go.Figure(go.Indicator(
            mode = "gauge+number+delta",
            value = quality_data.get('overall_score', 0),
            domain = {'x': [0, 1], 'y': [0, 1]},
            title = {'text': "Overall Quality Score"},
            delta = {'reference': 80},
            gauge = {
                'axis': {'range': [None, 100]},
                'bar': {'color': "darkblue"},
                'steps': [
                    {'range': [0, 50], 'color': "lightgray"},
                    {'range': [50, 80], 'color': "gray"}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': 90
                }
            }
        ))

        chart_file = self.config.output_dir / "quality_score_gauge.html"
        fig.write_html(str(chart_file))
        charts['quality_gauge'] = str(chart_file)

        return charts

    async def _generate_trend_charts(self) -> Dict[str, str]:
        """Generate trend analysis charts."""
        charts = {}

        if not self.trend_data:
            return charts

        # Create DataFrame for easier plotting
        df = pd.DataFrame([asdict(trend) for trend in self.trend_data])
        df['date'] = pd.to_datetime(df['date'])

        # Success rate trend
        fig = px.line(df, x='date', y='success_rate', title='Success Rate Trend')
        chart_file = self.config.output_dir / "success_rate_trend.html"
        fig.write_html(str(chart_file))
        charts['success_rate_trend'] = str(chart_file)

        # Duration trend
        fig = px.line(df, x='date', y='average_duration', title='Average Duration Trend')
        chart_file = self.config.output_dir / "duration_trend.html"
        fig.write_html(str(chart_file))
        charts['duration_trend'] = str(chart_file)

        return charts

    async def _generate_comprehensive_charts(self) -> Dict[str, str]:
        """Generate comprehensive charts."""
        charts = {}

        if not self.trend_data:
            return charts

        # Combined metrics dashboard
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('Success Rate', 'Average Duration', 'Coverage', 'Test Count'),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )

        df = pd.DataFrame([asdict(trend) for trend in self.trend_data])
        df['date'] = pd.to_datetime(df['date'])

        # Add traces
        fig.add_trace(
            go.Scatter(x=df['date'], y=df['success_rate'], name='Success Rate'),
            row=1, col=1
        )
        fig.add_trace(
            go.Scatter(x=df['date'], y=df['average_duration'], name='Avg Duration'),
            row=1, col=2
        )
        fig.add_trace(
            go.Scatter(x=df['date'], y=df['coverage_percentage'], name='Coverage %'),
            row=2, col=1
        )
        fig.add_trace(
            go.Scatter(x=df['date'], y=df['test_count'], name='Test Count'),
            row=2, col=2
        )

        fig.update_layout(height=600, showlegend=False, title_text="Comprehensive Metrics Dashboard")

        chart_file = self.config.output_dir / "comprehensive_dashboard.html"
        fig.write_html(str(chart_file))
        charts['comprehensive_dashboard'] = str(chart_file)

        return charts

    async def _generate_html_report(self, report_data: Dict[str, Any], filename: str) -> Path:
        """Generate HTML report."""
        template_str = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Nova Forge Test Report</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; }
                .header { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
                .metric { display: inline-block; margin: 10px; padding: 15px; border: 1px solid #ddd; border-radius: 5px; }
                .success { background-color: #d4edda; }
                .warning { background-color: #fff3cd; }
                .danger { background-color: #f8d7da; }
                table { width: 100%; border-collapse: collapse; margin: 20px 0; }
                th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
                th { background-color: #f2f2f2; }
            </style>
        </head>
        <body>
            <h1 class="header">Nova Forge Test Execution Report</h1>

            <h2>Execution Summary</h2>
            {% if execution %}
            <div class="metric {{ 'success' if execution.success_rate > 0.8 else 'warning' if execution.success_rate > 0.6 else 'danger' }}">
                <strong>Success Rate:</strong> {{ "%.1f"|format(execution.success_rate * 100) }}%
            </div>
            <div class="metric">
                <strong>Total Tests:</strong> {{ execution.total_tests }}
            </div>
            <div class="metric">
                <strong>Duration:</strong> {{ "%.1f"|format(execution.total_duration) }}s
            </div>
            {% if execution.coverage_percentage %}
            <div class="metric">
                <strong>Coverage:</strong> {{ "%.1f"|format(execution.coverage_percentage) }}%
            </div>
            {% endif %}
            {% endif %}

            <h2>Generated at</h2>
            <p>{{ generated_at }}</p>

            {% if charts %}
            <h2>Charts</h2>
            {% for chart_name, chart_path in charts.items() %}
            <p><a href="{{ chart_path }}" target="_blank">{{ chart_name.replace('_', ' ').title() }}</a></p>
            {% endfor %}
            {% endif %}
        </body>
        </html>
        """

        template = Template(template_str)
        html_content = template.render(**report_data)

        file_path = self.config.output_dir / filename
        with open(file_path, 'w') as f:
            f.write(html_content)

        return file_path

    async def _generate_html_dashboard(self, report_data: Dict[str, Any], filename: str) -> Path:
        """Generate HTML dashboard."""
        # More elaborate dashboard template would go here
        return await self._generate_html_report(report_data, filename)

    async def _generate_comprehensive_html_report(self, report_data: Dict[str, Any], filename: str) -> Path:
        """Generate comprehensive HTML report."""
        # More comprehensive template would go here
        return await self._generate_html_report(report_data, filename)

    async def _generate_json_report(self, report_data: Dict[str, Any], filename: str) -> Path:
        """Generate JSON report."""
        file_path = self.config.output_dir / filename
        with open(file_path, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)
        return file_path

    async def _generate_markdown_report(self, report_data: Dict[str, Any], filename: str) -> Path:
        """Generate Markdown report."""
        markdown_content = f"""# Nova Forge Test Report

## Execution Summary

"""

        if 'execution' in report_data:
            execution = report_data['execution']
            markdown_content += f"""
- **Success Rate**: {execution.get('success_rate', 0) * 100:.1f}%
- **Total Tests**: {execution.get('total_tests', 0)}
- **Passed**: {execution.get('passed_tests', 0)}
- **Failed**: {execution.get('failed_tests', 0)}
- **Duration**: {execution.get('total_duration', 0):.1f}s
"""

            if execution.get('coverage_percentage'):
                markdown_content += f"- **Coverage**: {execution['coverage_percentage']:.1f}%\n"

        markdown_content += f"\n\n*Generated at: {report_data.get('generated_at')}*\n"

        file_path = self.config.output_dir / filename
        with open(file_path, 'w') as f:
            f.write(markdown_content)

        return file_path

    async def start_real_time_dashboard(self):
        """Start real-time dashboard server."""
        if self.config.real_time_updates and not self.dashboard_running:
            self.dashboard_running = True
            self.dashboard_task = asyncio.create_task(self._dashboard_server())
            self.logger.info(f"Started real-time dashboard on port {self.config.dashboard_port}")

    async def stop_real_time_dashboard(self):
        """Stop real-time dashboard server."""
        if self.dashboard_running and self.dashboard_task:
            self.dashboard_running = False
            self.dashboard_task.cancel()
            self.logger.info("Stopped real-time dashboard")

    async def _dashboard_server(self):
        """Simple dashboard server implementation."""
        try:
            while self.dashboard_running:
                # In a real implementation, this would serve a web dashboard
                # For now, just update live metrics
                self.live_metrics = {
                    'current_time': datetime.now(timezone.utc).isoformat(),
                    'total_executions': len(self.execution_history),
                    'avg_success_rate': sum(m.success_rate for m in self.metrics_history[-10:]) / min(len(self.metrics_history), 10) if self.metrics_history else 0
                }
                await asyncio.sleep(30)  # Update every 30 seconds
        except asyncio.CancelledError:
            self.logger.info("Dashboard server cancelled")

    def get_live_metrics(self) -> Dict[str, Any]:
        """Get current live metrics."""
        return self.live_metrics

    async def cleanup(self):
        """Cleanup reporter resources."""
        self.logger.info("Cleaning up test reporter")

        # Stop dashboard
        await self.stop_real_time_dashboard()

        # Save final historical data
        await self._save_historical_data()


# Factory function
def create_test_reporter(output_dir: str = "test_reports",
                        formats: List[str] = None,
                        enable_dashboard: bool = True) -> TestReporter:
    """
    Create test reporter with specified configuration.

    Args:
        output_dir: Output directory for reports
        formats: List of report formats
        enable_dashboard: Enable real-time dashboard

    Returns:
        Configured test reporter
    """
    format_objects = []
    if formats:
        for fmt in formats:
            try:
                format_objects.append(ReportFormat(fmt))
            except ValueError:
                logging.warning(f"Unknown report format: {fmt}")

    config = ReportConfig(
        output_dir=Path(output_dir),
        formats=format_objects or [ReportFormat.HTML, ReportFormat.JSON],
        real_time_updates=enable_dashboard
    )

    return TestReporter(config)


# Example usage
async def main():
    """Example usage of test reporter."""
    reporter = create_test_reporter()

    # Simulate execution result
    execution_result = {
        'session_id': 'test-session-123',
        'start_time': '2024-09-22T10:00:00Z',
        'end_time': '2024-09-22T10:05:00Z',
        'total_tests': 100,
        'passed_tests': 85,
        'failed_tests': 10,
        'skipped_tests': 5,
        'error_tests': 0,
        'total_duration': 300.0,
        'success_rate': 0.85,
        'efficiency_score': 0.92,
        'coverage_percentage': 87.5,
        'flakiness_score': 0.05
    }

    # Record execution and generate reports
    await reporter.record_execution(execution_result)

    # Generate comprehensive report
    report_files = await reporter.generate_comprehensive_report()
    print(f"Generated reports: {report_files}")

    # Start dashboard
    await reporter.start_real_time_dashboard()

    # Simulate some activity
    await asyncio.sleep(5)

    # Cleanup
    await reporter.cleanup()


if __name__ == "__main__":
    # Need numpy for trend analysis
    try:
        import numpy as np
    except ImportError:
        print("Installing required dependencies...")
        import subprocess
        subprocess.check_call(["pip", "install", "numpy", "pandas", "matplotlib", "seaborn", "plotly", "jinja2"])
        import numpy as np

    asyncio.run(main())