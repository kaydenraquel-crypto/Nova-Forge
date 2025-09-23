#!/usr/bin/env python3
"""Comprehensive performance reporting system for Nova Forge.

This script generates detailed performance reports combining profiling data,
bottleneck analysis, regression detection, and trend analysis into unified
HTML and JSON reports.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add backend to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'backend'))

from forge_orchestrator.profiling import (
    ProfilerSuite,
    MemoryAnalyzer,
    BottleneckDetector,
)


class PerformanceReportGenerator:
    """Generates comprehensive performance reports."""

    def __init__(self):
        self.profiler = ProfilerSuite()
        self.memory_analyzer = MemoryAnalyzer()
        self.bottleneck_detector = BottleneckDetector()

    def generate_workload_report(
        self,
        workload_name: str,
        workload_func: callable,
        *args,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate a comprehensive report for a single workload."""

        # Profile the workload
        self.profiler.profile_block(workload_name, workload_func, *args, **kwargs)
        snapshot = self.profiler.latest_snapshot(workload_name)

        # Analyze memory usage
        memory_sample = self.memory_analyzer.sample(include_traces=True)

        # Detect bottlenecks
        if snapshot:
            self.bottleneck_detector.ingest_snapshot(snapshot)
        self.bottleneck_detector.ingest_memory(memory_sample)
        bottleneck_report = self.bottleneck_detector.analyze()

        # Compile comprehensive report
        report = {
            "workload_name": workload_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "profiling": {
                "duration_ms": snapshot.duration_ms if snapshot else 0,
                "cpu_percent": snapshot.cpu_percent if snapshot else 0,
                "memory_mb": snapshot.memory_mb if snapshot else 0,
                "function_calls": snapshot.extra.get("total_calls", 0) if snapshot and snapshot.extra else 0,
                "top_functions": snapshot.extra.get("top_functions", []) if snapshot and snapshot.extra else [],
            },
            "memory_analysis": {
                "current_rss_mb": memory_sample.rss_mb,
                "peak_mb": memory_sample.peak_mb,
                "allocations": memory_sample.allocations or [],
                "allocation_count": len(memory_sample.allocations) if memory_sample.allocations else 0,
            },
            "bottleneck_analysis": {
                "regression_detected": bottleneck_report.regression_detected,
                "findings": [
                    {
                        "category": finding.category,
                        "severity": finding.severity,
                        "description": finding.description,
                        "metadata": finding.metadata,
                    }
                    for finding in bottleneck_report.findings
                ],
                "summary": bottleneck_report.summary,
            },
            "performance_score": self._calculate_performance_score(snapshot, memory_sample, bottleneck_report),
        }

        return report

    def _calculate_performance_score(self, snapshot, memory_sample, bottleneck_report) -> Dict[str, Any]:
        """Calculate a performance score based on multiple factors."""

        score = 100.0  # Start with perfect score
        factors = []

        # Duration penalty (normalize to 0-100ms baseline)
        if snapshot and snapshot.duration_ms:
            if snapshot.duration_ms > 100:
                duration_penalty = min(20, (snapshot.duration_ms - 100) / 10)
                score -= duration_penalty
                factors.append(f"Duration penalty: -{duration_penalty:.1f} ({snapshot.duration_ms:.1f}ms)")

        # CPU penalty (anything over 80% is concerning)
        if snapshot and snapshot.cpu_percent and snapshot.cpu_percent > 80:
            cpu_penalty = min(15, (snapshot.cpu_percent - 80) / 5)
            score -= cpu_penalty
            factors.append(f"CPU penalty: -{cpu_penalty:.1f} ({snapshot.cpu_percent:.1f}%)")

        # Memory penalty (anything over 100MB is concerning for small workloads)
        if memory_sample.rss_mb > 100:
            memory_penalty = min(10, (memory_sample.rss_mb - 100) / 10)
            score -= memory_penalty
            factors.append(f"Memory penalty: -{memory_penalty:.1f} ({memory_sample.rss_mb:.1f}MB)")

        # Bottleneck penalties
        for finding in bottleneck_report.findings:
            if finding.severity == "critical":
                score -= 25
                factors.append(f"Critical bottleneck: -{25} ({finding.category})")
            elif finding.severity == "warning":
                score -= 10
                factors.append(f"Warning bottleneck: -{10} ({finding.category})")

        # Regression penalty
        if bottleneck_report.regression_detected:
            score -= 20
            factors.append("Performance regression: -20")

        score = max(0, score)  # Don't go below 0

        return {
            "score": round(score, 1),
            "grade": self._score_to_grade(score),
            "factors": factors,
        }

    def _score_to_grade(self, score: float) -> str:
        """Convert numerical score to letter grade."""
        if score >= 90:
            return "A"
        elif score >= 80:
            return "B"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"

    def generate_trend_analysis(self, historical_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate trend analysis from historical performance reports."""

        if len(historical_reports) < 2:
            return {"error": "Insufficient data for trend analysis"}

        # Sort by timestamp
        sorted_reports = sorted(historical_reports, key=lambda r: r.get("timestamp", ""))

        # Extract time series data
        durations = [r["profiling"]["duration_ms"] for r in sorted_reports if r["profiling"]["duration_ms"] > 0]
        memory_usage = [r["memory_analysis"]["current_rss_mb"] for r in sorted_reports]
        cpu_usage = [r["profiling"]["cpu_percent"] for r in sorted_reports if r["profiling"]["cpu_percent"] > 0]
        scores = [r["performance_score"]["score"] for r in sorted_reports]

        trends = {}

        # Duration trend
        if len(durations) >= 2:
            trend_slope = (durations[-1] - durations[0]) / len(durations)
            trends["duration"] = {
                "current": durations[-1],
                "baseline": durations[0],
                "trend": "increasing" if trend_slope > 0 else "decreasing" if trend_slope < 0 else "stable",
                "change_percent": ((durations[-1] - durations[0]) / durations[0]) * 100 if durations[0] > 0 else 0,
                "avg": statistics.mean(durations),
                "std": statistics.stdev(durations) if len(durations) > 1 else 0,
            }

        # Memory trend
        if len(memory_usage) >= 2:
            trend_slope = (memory_usage[-1] - memory_usage[0]) / len(memory_usage)
            trends["memory"] = {
                "current": memory_usage[-1],
                "baseline": memory_usage[0],
                "trend": "increasing" if trend_slope > 0 else "decreasing" if trend_slope < 0 else "stable",
                "change_percent": ((memory_usage[-1] - memory_usage[0]) / memory_usage[0]) * 100 if memory_usage[0] > 0 else 0,
                "avg": statistics.mean(memory_usage),
                "std": statistics.stdev(memory_usage) if len(memory_usage) > 1 else 0,
            }

        # Performance score trend
        if len(scores) >= 2:
            trend_slope = (scores[-1] - scores[0]) / len(scores)
            trends["performance_score"] = {
                "current": scores[-1],
                "baseline": scores[0],
                "trend": "improving" if trend_slope > 0 else "degrading" if trend_slope < 0 else "stable",
                "change_points": scores[-1] - scores[0],
                "avg": statistics.mean(scores),
                "std": statistics.stdev(scores) if len(scores) > 1 else 0,
            }

        return {
            "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
            "samples_analyzed": len(sorted_reports),
            "time_span": {
                "start": sorted_reports[0].get("timestamp"),
                "end": sorted_reports[-1].get("timestamp"),
            },
            "trends": trends,
            "summary": self._generate_trend_summary(trends),
        }

    def _generate_trend_summary(self, trends: Dict[str, Any]) -> str:
        """Generate a human-readable summary of trends."""

        summaries = []

        duration_trend = trends.get("duration", {})
        if duration_trend.get("trend") == "increasing":
            summaries.append(f"Duration increasing by {duration_trend.get('change_percent', 0):.1f}%")
        elif duration_trend.get("trend") == "decreasing":
            summaries.append(f"Duration improving by {abs(duration_trend.get('change_percent', 0)):.1f}%")

        memory_trend = trends.get("memory", {})
        if memory_trend.get("trend") == "increasing":
            summaries.append(f"Memory usage increasing by {memory_trend.get('change_percent', 0):.1f}%")
        elif memory_trend.get("trend") == "decreasing":
            summaries.append(f"Memory usage decreasing by {abs(memory_trend.get('change_percent', 0)):.1f}%")

        score_trend = trends.get("performance_score", {})
        if score_trend.get("trend") == "degrading":
            summaries.append(f"Performance degrading by {abs(score_trend.get('change_points', 0)):.1f} points")
        elif score_trend.get("trend") == "improving":
            summaries.append(f"Performance improving by {score_trend.get('change_points', 0):.1f} points")

        if not summaries:
            return "Performance metrics are stable"

        return "; ".join(summaries)

    def generate_html_report(self, reports: List[Dict[str, Any]], output_file: Path) -> None:
        """Generate an HTML performance report."""

        html_template = """<!DOCTYPE html>
<html>
<head>
    <title>Nova Forge Performance Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .header {{ background-color: #f0f0f0; padding: 20px; border-radius: 5px; }}
        .workload {{ border: 1px solid #ddd; margin: 10px 0; padding: 15px; border-radius: 5px; }}
        .score-A {{ background-color: #d4edda; }}
        .score-B {{ background-color: #d1ecf1; }}
        .score-C {{ background-color: #fff3cd; }}
        .score-D {{ background-color: #f8d7da; }}
        .score-F {{ background-color: #f5c6cb; }}
        .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 10px; }}
        .metric {{ background-color: #f8f9fa; padding: 10px; border-radius: 3px; }}
        .bottleneck-critical {{ color: #dc3545; font-weight: bold; }}
        .bottleneck-warning {{ color: #ffc107; font-weight: bold; }}
        .trend-improving {{ color: #28a745; }}
        .trend-degrading {{ color: #dc3545; }}
        .trend-stable {{ color: #6c757d; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Nova Forge Performance Report</h1>
        <p>Generated: {timestamp}</p>
        <p>Total Workloads: {total_workloads}</p>
        <p>Average Score: {avg_score:.1f} ({avg_grade})</p>
    </div>

    {workload_sections}

    {trend_section}
</body>
</html>"""

        # Calculate summary statistics
        total_workloads = len(reports)
        scores = [r["performance_score"]["score"] for r in reports]
        avg_score = statistics.mean(scores) if scores else 0
        avg_grade = self._score_to_grade(avg_score)

        # Generate workload sections
        workload_sections = []
        for report in reports:
            score = report["performance_score"]
            profiling = report["profiling"]
            memory = report["memory_analysis"]
            bottlenecks = report["bottleneck_analysis"]

            workload_html = f"""
    <div class="workload score-{score['grade']}">
        <h2>{report['workload_name']}</h2>
        <div class="metrics">
            <div class="metric">
                <strong>Performance Score:</strong> {score['score']:.1f} ({score['grade']})
            </div>
            <div class="metric">
                <strong>Duration:</strong> {profiling['duration_ms']:.2f}ms
            </div>
            <div class="metric">
                <strong>Memory:</strong> {memory['current_rss_mb']:.2f}MB
            </div>
            <div class="metric">
                <strong>CPU:</strong> {profiling['cpu_percent']:.1f}%
            </div>
        </div>

        {self._generate_bottleneck_html(bottlenecks)}
        {self._generate_top_functions_html(profiling.get('top_functions', []))}
    </div>
            """
            workload_sections.append(workload_html)

        # Generate trend analysis if we have multiple reports
        trend_section = ""
        if len(reports) > 1:
            trend_analysis = self.generate_trend_analysis(reports)
            if "trends" in trend_analysis:
                trend_section = f"""
    <div class="header">
        <h2>Trend Analysis</h2>
        <p>{trend_analysis.get('summary', 'No significant trends detected')}</p>
        <p>Samples: {trend_analysis.get('samples_analyzed', 0)}</p>
    </div>
                """

        # Fill template
        html_content = html_template.format(
            timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            total_workloads=total_workloads,
            avg_score=avg_score,
            avg_grade=avg_grade,
            workload_sections="".join(workload_sections),
            trend_section=trend_section,
        )

        # Write HTML file
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w') as f:
            f.write(html_content)

    def _generate_bottleneck_html(self, bottlenecks: Dict[str, Any]) -> str:
        """Generate HTML for bottleneck findings."""
        if not bottlenecks.get("findings"):
            return "<p><strong>Bottlenecks:</strong> None detected</p>"

        html = "<div><strong>Bottlenecks:</strong><ul>"
        for finding in bottlenecks["findings"]:
            css_class = f"bottleneck-{finding['severity']}"
            html += f'<li class="{css_class}">[{finding["severity"].upper()}] {finding["category"]}: {finding["description"]}</li>'
        html += "</ul></div>"
        return html

    def _generate_top_functions_html(self, top_functions: List[Dict[str, Any]]) -> str:
        """Generate HTML for top functions table."""
        if not top_functions:
            return ""

        html = """
        <table>
            <tr><th>Function</th><th>Calls</th><th>Total Time (ms)</th><th>Time/Call (ms)</th></tr>
        """

        for func in top_functions[:5]:  # Top 5 functions
            html += f"""
            <tr>
                <td>{func.get('function', 'Unknown')}</td>
                <td>{func.get('call_count', 0)}</td>
                <td>{func.get('cumulative_time_ms', 0):.3f}</td>
                <td>{func.get('time_per_call_ms', 0):.3f}</td>
            </tr>
            """

        html += "</table>"
        return html


def sample_workloads():
    """Sample workloads for testing the reporter."""

    def cpu_workload(iterations: int = 20000) -> int:
        total = 0
        for i in range(iterations):
            total += i * i
        return total

    def memory_workload() -> list:
        return [i * j for i in range(200) for j in range(100)]

    def mixed_workload() -> tuple:
        data = [i ** 2 for i in range(5000)]
        return sum(data), len(data)

    return [
        ("CPU Intensive", cpu_workload, (25000,), {}),
        ("Memory Intensive", memory_workload, (), {}),
        ("Mixed Workload", mixed_workload, (), {}),
    ]


def main():
    """Main function for comprehensive performance reporting."""

    parser = argparse.ArgumentParser(description="Generate comprehensive Nova Forge performance reports")
    parser.add_argument("--output-dir", type=Path, default="performance_reports",
                       help="Output directory for reports")
    parser.add_argument("--format", choices=["json", "html", "both"], default="both",
                       help="Report format")
    parser.add_argument("--sample-workloads", action="store_true",
                       help="Run sample workloads for demonstration")

    args = parser.parse_args()

    # Ensure output directory exists
    args.output_dir.mkdir(parents=True, exist_ok=True)

    reporter = PerformanceReportGenerator()

    print("Generating comprehensive performance reports...")
    print(f"Output directory: {args.output_dir}")
    print()

    reports = []

    if args.sample_workloads:
        print("Running sample workloads for demonstration...")
        workloads = sample_workloads()

        for workload_name, workload_func, args_tuple, kwargs_dict in workloads:
            print(f"  Profiling {workload_name}...")
            report = reporter.generate_workload_report(
                workload_name.lower().replace(" ", "_"),
                workload_func,
                *args_tuple,
                **kwargs_dict
            )
            reports.append(report)

        print()

    if not reports:
        print("No performance data to report. Use --sample-workloads to generate demo data.")
        return

    # Generate timestamp for output files
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Generate JSON report
    if args.format in ["json", "both"]:
        json_file = args.output_dir / f"performance_report_{timestamp}.json"
        print(f"Generating JSON report: {json_file}")

        comprehensive_report = {
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "total_workloads": len(reports),
                "average_score": statistics.mean([r["performance_score"]["score"] for r in reports]),
            },
            "workload_reports": reports,
            "trend_analysis": reporter.generate_trend_analysis(reports) if len(reports) > 1 else None,
        }

        with open(json_file, 'w') as f:
            json.dump(comprehensive_report, f, indent=2)

    # Generate HTML report
    if args.format in ["html", "both"]:
        html_file = args.output_dir / f"performance_report_{timestamp}.html"
        print(f"Generating HTML report: {html_file}")
        reporter.generate_html_report(reports, html_file)

    print()
    print("Performance Report Summary:")
    print("=" * 30)

    for report in reports:
        score = report["performance_score"]
        profiling = report["profiling"]
        bottlenecks = report["bottleneck_analysis"]

        print(f"{report['workload_name']}: Score {score['score']:.1f} ({score['grade']})")
        print(f"  Duration: {profiling['duration_ms']:.2f}ms, Memory: {report['memory_analysis']['current_rss_mb']:.2f}MB")

        if bottlenecks["regression_detected"]:
            print(f"  [WARNING] Performance regression detected")

        if bottlenecks["findings"]:
            print(f"  [INFO] {len(bottlenecks['findings'])} bottleneck(s) found")

        print()

    avg_score = statistics.mean([r["performance_score"]["score"] for r in reports])
    print(f"Overall Performance Grade: {reporter._score_to_grade(avg_score)} ({avg_score:.1f}/100)")


if __name__ == "__main__":
    main()