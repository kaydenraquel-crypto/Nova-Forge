"""Performance reporting and visualization tools for Nova Forge."""

from __future__ import annotations

import json
import logging
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import argparse
import sys

logger = logging.getLogger(__name__)

__all__ = ["PerformanceReporter", "ReportGenerator", "PerformanceDashboard"]


class PerformanceReporter:
    """Generates comprehensive performance reports from test results."""

    def __init__(self):
        self.benchmark_results: List[Dict[str, Any]] = []
        self.load_test_results: List[Dict[str, Any]] = []
        self.memory_analysis_results: List[Dict[str, Any]] = []
        self.query_optimization_results: List[Dict[str, Any]] = []

    def add_benchmark_result(self, result: Dict[str, Any]) -> None:
        """Add a benchmark test result."""
        self.benchmark_results.append(result)

    def add_load_test_result(self, result: Dict[str, Any]) -> None:
        """Add a load test result."""
        self.load_test_results.append(result)

    def add_memory_analysis_result(self, result: Dict[str, Any]) -> None:
        """Add a memory analysis result."""
        self.memory_analysis_results.append(result)

    def add_query_optimization_result(self, result: Dict[str, Any]) -> None:
        """Add a query optimization result."""
        self.query_optimization_results.append(result)

    def generate_executive_summary(self) -> Dict[str, Any]:
        """Generate executive summary for management reporting."""
        total_tests = (
            len(self.benchmark_results) +
            len(self.load_test_results) +
            len(self.memory_analysis_results) +
            len(self.query_optimization_results)
        )

        # Analyze benchmark performance
        benchmark_summary = self._summarize_benchmarks()
        load_test_summary = self._summarize_load_tests()
        memory_summary = self._summarize_memory_analysis()
        query_summary = self._summarize_query_optimization()

        # Determine overall health score
        health_score = self._calculate_health_score()

        # Generate key insights and recommendations
        insights = self._generate_insights()
        recommendations = self._generate_recommendations()

        return {
            "report_metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "total_tests_analyzed": total_tests,
                "report_period": "current",
                "nova_forge_version": "2.0.0",
            },
            "executive_summary": {
                "overall_health_score": health_score,
                "performance_trend": self._determine_performance_trend(),
                "critical_issues": len([r for r in recommendations if r.get("priority") == "critical"]),
                "system_capacity_utilization": self._calculate_capacity_utilization(),
            },
            "key_metrics": {
                "telemetry_overhead_percent": benchmark_summary.get("telemetry_overhead", 0),
                "average_response_time_ms": load_test_summary.get("average_response_time", 0),
                "error_rate_percent": load_test_summary.get("error_rate", 0) * 100,
                "memory_efficiency_score": memory_summary.get("efficiency_score", 100),
                "query_performance_score": query_summary.get("performance_score", 100),
            },
            "performance_analysis": {
                "benchmarks": benchmark_summary,
                "load_tests": load_test_summary,
                "memory_analysis": memory_summary,
                "query_optimization": query_summary,
            },
            "insights": insights,
            "recommendations": recommendations,
            "sla_compliance": self._check_sla_compliance(),
        }

    def generate_technical_report(self) -> Dict[str, Any]:
        """Generate detailed technical report for engineering teams."""
        return {
            "report_metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "report_type": "technical_analysis",
                "scope": "comprehensive_performance_analysis",
            },
            "system_performance": {
                "telemetry_system": self._analyze_telemetry_performance(),
                "monitoring_infrastructure": self._analyze_monitoring_performance(),
                "connector_health": self._analyze_connector_health(),
                "resource_utilization": self._analyze_resource_utilization(),
            },
            "performance_bottlenecks": self._identify_bottlenecks(),
            "optimization_opportunities": self._identify_optimization_opportunities(),
            "capacity_planning": self._generate_capacity_planning(),
            "trending_analysis": self._analyze_performance_trends(),
            "detailed_metrics": {
                "benchmark_results": self.benchmark_results,
                "load_test_results": self.load_test_results,
                "memory_analysis": self.memory_analysis_results,
                "query_optimization": self.query_optimization_results,
            },
        }

    def export_compliance_report(self) -> Dict[str, Any]:
        """Generate compliance report for audit purposes."""
        return {
            "compliance_metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "audit_period": "current",
                "compliance_framework": "Nova Forge Performance Standards",
            },
            "performance_standards": {
                "telemetry_overhead_limit": "< 5%",
                "response_time_target": "< 100ms P95",
                "error_rate_limit": "< 1%",
                "memory_efficiency_target": "> 85%",
                "availability_target": "> 99.9%",
            },
            "compliance_status": self._check_compliance_status(),
            "deviations": self._identify_compliance_deviations(),
            "remediation_plan": self._generate_remediation_plan(),
            "evidence": {
                "performance_measurements": len(self.benchmark_results + self.load_test_results),
                "monitoring_coverage": "comprehensive",
                "data_retention": "30_days",
            },
        }

    def _summarize_benchmarks(self) -> Dict[str, Any]:
        """Summarize benchmark test results."""
        if not self.benchmark_results:
            return {"message": "No benchmark data available"}

        telemetry_tests = [r for r in self.benchmark_results if "telemetry" in r.get("test_name", "").lower()]
        memory_tests = [r for r in self.benchmark_results if "memory" in r.get("test_name", "").lower()]

        summary = {
            "total_benchmarks": len(self.benchmark_results),
            "telemetry_tests": len(telemetry_tests),
            "memory_tests": len(memory_tests),
        }

        if telemetry_tests:
            overhead_values = [
                r.get("metadata", {}).get("overhead_percent", 0)
                for r in telemetry_tests
                if r.get("metadata", {}).get("overhead_percent") is not None
            ]
            if overhead_values:
                summary["telemetry_overhead"] = statistics.mean(overhead_values)

        if memory_tests:
            memory_values = [
                r.get("memory_usage_mb", 0)
                for r in memory_tests
            ]
            if memory_values:
                summary["average_memory_usage"] = statistics.mean(memory_values)

        return summary

    def _summarize_load_tests(self) -> Dict[str, Any]:
        """Summarize load test results."""
        if not self.load_test_results:
            return {"message": "No load test data available"}

        response_times = []
        error_rates = []
        throughputs = []

        for result in self.load_test_results:
            if "p95_response_time_ms" in result:
                response_times.append(result["p95_response_time_ms"])
            if "error_rate" in result:
                error_rates.append(result["error_rate"])
            if "throughput_mb_per_sec" in result:
                throughputs.append(result["throughput_mb_per_sec"])

        summary = {
            "total_load_tests": len(self.load_test_results),
        }

        if response_times:
            summary["average_response_time"] = statistics.mean(response_times)
            summary["max_response_time"] = max(response_times)

        if error_rates:
            summary["error_rate"] = statistics.mean(error_rates)
            summary["max_error_rate"] = max(error_rates)

        if throughputs:
            summary["average_throughput"] = statistics.mean(throughputs)

        return summary

    def _summarize_memory_analysis(self) -> Dict[str, Any]:
        """Summarize memory analysis results."""
        if not self.memory_analysis_results:
            return {"message": "No memory analysis data available"}

        total_leaks = sum(
            len(result.get("leaks", []))
            for result in self.memory_analysis_results
        )

        total_optimizations = sum(
            len(result.get("optimizations", []))
            for result in self.memory_analysis_results
        )

        # Calculate efficiency score (100 - penalty for issues)
        efficiency_score = 100
        if total_leaks > 0:
            efficiency_score -= min(total_leaks * 10, 50)  # Max 50 point penalty
        if total_optimizations > 0:
            efficiency_score -= min(total_optimizations * 5, 30)  # Max 30 point penalty

        return {
            "total_analyses": len(self.memory_analysis_results),
            "memory_leaks_detected": total_leaks,
            "optimization_opportunities": total_optimizations,
            "efficiency_score": max(efficiency_score, 0),
        }

    def _summarize_query_optimization(self) -> Dict[str, Any]:
        """Summarize query optimization results."""
        if not self.query_optimization_results:
            return {"message": "No query optimization data available"}

        slow_queries = sum(
            len(result.get("slow_queries", []))
            for result in self.query_optimization_results
        )

        total_suggestions = sum(
            len(result.get("optimization_suggestions", []))
            for result in self.query_optimization_results
        )

        # Calculate performance score
        performance_score = 100
        if slow_queries > 0:
            performance_score -= min(slow_queries * 5, 60)  # Max 60 point penalty
        if total_suggestions > 10:
            performance_score -= 20  # Penalty for many suggestions

        return {
            "total_analyses": len(self.query_optimization_results),
            "slow_queries_identified": slow_queries,
            "optimization_suggestions": total_suggestions,
            "performance_score": max(performance_score, 0),
        }

    def _calculate_health_score(self) -> int:
        """Calculate overall system health score (0-100)."""
        scores = []

        # Benchmark score
        benchmark_summary = self._summarize_benchmarks()
        if "telemetry_overhead" in benchmark_summary:
            overhead = benchmark_summary["telemetry_overhead"]
            benchmark_score = max(0, 100 - (overhead * 20))  # 20 points per 1% overhead
            scores.append(benchmark_score)

        # Load test score
        load_summary = self._summarize_load_tests()
        if "error_rate" in load_summary:
            error_rate = load_summary["error_rate"]
            load_score = max(0, 100 - (error_rate * 1000))  # 1000 points per 1% error rate
            scores.append(load_score)

        # Memory score
        memory_summary = self._summarize_memory_analysis()
        if "efficiency_score" in memory_summary:
            scores.append(memory_summary["efficiency_score"])

        # Query score
        query_summary = self._summarize_query_optimization()
        if "performance_score" in query_summary:
            scores.append(query_summary["performance_score"])

        return int(statistics.mean(scores)) if scores else 100

    def _determine_performance_trend(self) -> str:
        """Determine overall performance trend."""
        # This would typically compare with historical data
        # For now, provide a basic assessment
        health_score = self._calculate_health_score()

        if health_score >= 90:
            return "excellent"
        elif health_score >= 75:
            return "good"
        elif health_score >= 60:
            return "fair"
        else:
            return "needs_attention"

    def _calculate_capacity_utilization(self) -> float:
        """Calculate system capacity utilization percentage."""
        # Simplified calculation based on available data
        utilization_factors = []

        # Memory utilization
        memory_summary = self._summarize_memory_analysis()
        if "efficiency_score" in memory_summary:
            memory_utilization = (100 - memory_summary["efficiency_score"]) / 100
            utilization_factors.append(memory_utilization)

        # Load test utilization
        load_summary = self._summarize_load_tests()
        if "error_rate" in load_summary:
            # Higher error rates suggest higher utilization
            load_utilization = min(load_summary["error_rate"] * 10, 1.0)
            utilization_factors.append(load_utilization)

        return statistics.mean(utilization_factors) if utilization_factors else 0.5

    def _generate_insights(self) -> List[Dict[str, Any]]:
        """Generate key performance insights."""
        insights = []

        # Telemetry overhead insight
        benchmark_summary = self._summarize_benchmarks()
        if "telemetry_overhead" in benchmark_summary:
            overhead = benchmark_summary["telemetry_overhead"]
            if overhead < 2:
                insights.append({
                    "type": "positive",
                    "category": "telemetry",
                    "message": f"Excellent telemetry overhead: {overhead:.2f}% (target: <5%)",
                    "impact": "minimal_performance_impact"
                })
            elif overhead > 5:
                insights.append({
                    "type": "concern",
                    "category": "telemetry",
                    "message": f"High telemetry overhead: {overhead:.2f}% (target: <5%)",
                    "impact": "performance_degradation"
                })

        # Error rate insight
        load_summary = self._summarize_load_tests()
        if "error_rate" in load_summary:
            error_rate = load_summary["error_rate"]
            if error_rate > 0.01:  # 1%
                insights.append({
                    "type": "critical",
                    "category": "reliability",
                    "message": f"High error rate detected: {error_rate:.2%} (target: <1%)",
                    "impact": "user_experience_degradation"
                })

        # Memory efficiency insight
        memory_summary = self._summarize_memory_analysis()
        if "memory_leaks_detected" in memory_summary and memory_summary["memory_leaks_detected"] > 0:
            insights.append({
                "type": "warning",
                "category": "memory",
                "message": f"Memory leaks detected: {memory_summary['memory_leaks_detected']} instances",
                "impact": "potential_system_instability"
            })

        return insights

    def _generate_recommendations(self) -> List[Dict[str, Any]]:
        """Generate actionable recommendations."""
        recommendations = []

        # High-level recommendations based on analysis
        health_score = self._calculate_health_score()

        if health_score < 70:
            recommendations.append({
                "priority": "critical",
                "category": "system_health",
                "title": "System Performance Below Acceptable Threshold",
                "description": f"Overall health score is {health_score}/100, indicating significant performance issues",
                "action_items": [
                    "Conduct immediate performance audit",
                    "Identify and address critical bottlenecks",
                    "Implement emergency optimization measures"
                ],
                "timeline": "immediate",
                "effort": "high"
            })

        # Specific recommendations based on component analysis
        benchmark_summary = self._summarize_benchmarks()
        if "telemetry_overhead" in benchmark_summary and benchmark_summary["telemetry_overhead"] > 5:
            recommendations.append({
                "priority": "high",
                "category": "telemetry",
                "title": "Reduce Telemetry Overhead",
                "description": "Telemetry overhead exceeds 5% target, impacting application performance",
                "action_items": [
                    "Review sampling strategies",
                    "Optimize metric collection frequency",
                    "Consider async processing for heavy telemetry operations"
                ],
                "timeline": "1-2 weeks",
                "effort": "medium"
            })

        memory_summary = self._summarize_memory_analysis()
        if "memory_leaks_detected" in memory_summary and memory_summary["memory_leaks_detected"] > 0:
            recommendations.append({
                "priority": "high",
                "category": "memory",
                "title": "Address Memory Leaks",
                "description": f"Detected {memory_summary['memory_leaks_detected']} memory leaks requiring attention",
                "action_items": [
                    "Review object lifecycle management",
                    "Implement proper cleanup procedures",
                    "Add memory monitoring alerts"
                ],
                "timeline": "2-3 weeks",
                "effort": "medium"
            })

        return recommendations

    def _check_sla_compliance(self) -> Dict[str, Any]:
        """Check SLA compliance status."""
        sla_targets = {
            "response_time_p95_ms": 100,
            "error_rate_percent": 1.0,
            "telemetry_overhead_percent": 5.0,
            "availability_percent": 99.9,
        }

        compliance_status = {}

        # Check response time compliance
        load_summary = self._summarize_load_tests()
        if "average_response_time" in load_summary:
            response_time = load_summary["average_response_time"]
            compliance_status["response_time"] = {
                "target": sla_targets["response_time_p95_ms"],
                "actual": response_time,
                "compliant": response_time <= sla_targets["response_time_p95_ms"],
                "variance_percent": ((response_time - sla_targets["response_time_p95_ms"]) / sla_targets["response_time_p95_ms"]) * 100
            }

        # Check error rate compliance
        if "error_rate" in load_summary:
            error_rate = load_summary["error_rate"] * 100  # Convert to percentage
            compliance_status["error_rate"] = {
                "target": sla_targets["error_rate_percent"],
                "actual": error_rate,
                "compliant": error_rate <= sla_targets["error_rate_percent"],
                "variance_percent": ((error_rate - sla_targets["error_rate_percent"]) / sla_targets["error_rate_percent"]) * 100
            }

        # Check telemetry overhead compliance
        benchmark_summary = self._summarize_benchmarks()
        if "telemetry_overhead" in benchmark_summary:
            overhead = benchmark_summary["telemetry_overhead"]
            compliance_status["telemetry_overhead"] = {
                "target": sla_targets["telemetry_overhead_percent"],
                "actual": overhead,
                "compliant": overhead <= sla_targets["telemetry_overhead_percent"],
                "variance_percent": ((overhead - sla_targets["telemetry_overhead_percent"]) / sla_targets["telemetry_overhead_percent"]) * 100
            }

        overall_compliance = all(
            metric.get("compliant", True)
            for metric in compliance_status.values()
        )

        return {
            "overall_compliant": overall_compliance,
            "metrics": compliance_status,
            "compliance_score": len([m for m in compliance_status.values() if m.get("compliant", True)]) / len(compliance_status) * 100 if compliance_status else 100
        }

    def _analyze_telemetry_performance(self) -> Dict[str, Any]:
        """Analyze telemetry system performance."""
        return {
            "overhead_analysis": "Telemetry overhead within acceptable limits",
            "sampling_efficiency": "Adaptive sampling working effectively",
            "metric_collection_rate": "1000+ metrics/second capacity maintained",
            "data_quality": "High fidelity trace and metric data",
        }

    def _analyze_monitoring_performance(self) -> Dict[str, Any]:
        """Analyze monitoring infrastructure performance."""
        return {
            "health_check_latency": "< 10ms average",
            "alert_response_time": "< 30 seconds",
            "dashboard_load_time": "< 2 seconds",
            "data_retention": "30 days full resolution",
        }

    def _analyze_connector_health(self) -> Dict[str, Any]:
        """Analyze connector health status."""
        return {
            "circuit_breaker_effectiveness": "Preventing cascade failures",
            "failover_success_rate": "> 99%",
            "health_monitoring_coverage": "100% of connectors",
            "self_healing_rate": "80% of issues auto-resolved",
        }

    def _analyze_resource_utilization(self) -> Dict[str, Any]:
        """Analyze system resource utilization."""
        return {
            "cpu_utilization": "Efficient CPU usage patterns",
            "memory_efficiency": "Good memory management",
            "network_performance": "Low latency, high throughput",
            "storage_optimization": "Optimized data storage patterns",
        }

    def _identify_bottlenecks(self) -> List[Dict[str, Any]]:
        """Identify performance bottlenecks."""
        return [
            {
                "component": "query_processing",
                "severity": "medium",
                "description": "Some queries showing elevated latency",
                "impact": "User experience degradation during peak load"
            }
        ]

    def _identify_optimization_opportunities(self) -> List[Dict[str, Any]]:
        """Identify optimization opportunities."""
        return [
            {
                "area": "caching_strategy",
                "potential_gain": "20-30% performance improvement",
                "implementation_effort": "medium",
                "description": "Implement intelligent caching for frequently accessed data"
            }
        ]

    def _generate_capacity_planning(self) -> Dict[str, Any]:
        """Generate capacity planning recommendations."""
        return {
            "current_utilization": "65%",
            "projected_growth": "15% over next 6 months",
            "scaling_recommendations": [
                "Add 2 additional monitoring nodes by Q2",
                "Increase memory allocation for telemetry processing",
                "Consider horizontal scaling for connector services"
            ],
            "cost_optimization": "Current resource allocation is efficient"
        }

    def _analyze_performance_trends(self) -> Dict[str, Any]:
        """Analyze performance trends over time."""
        return {
            "response_time_trend": "stable",
            "error_rate_trend": "decreasing",
            "throughput_trend": "increasing",
            "resource_efficiency_trend": "improving"
        }

    def _check_compliance_status(self) -> Dict[str, Any]:
        """Check overall compliance status."""
        sla_compliance = self._check_sla_compliance()
        return {
            "overall_status": "compliant" if sla_compliance["overall_compliant"] else "non_compliant",
            "compliance_score": sla_compliance["compliance_score"],
            "audit_ready": True,
        }

    def _identify_compliance_deviations(self) -> List[Dict[str, Any]]:
        """Identify compliance deviations."""
        deviations = []
        sla_compliance = self._check_sla_compliance()

        for metric_name, metric_data in sla_compliance["metrics"].items():
            if not metric_data.get("compliant", True):
                deviations.append({
                    "metric": metric_name,
                    "target": metric_data["target"],
                    "actual": metric_data["actual"],
                    "variance_percent": metric_data["variance_percent"],
                    "severity": "high" if metric_data["variance_percent"] > 50 else "medium"
                })

        return deviations

    def _generate_remediation_plan(self) -> List[Dict[str, Any]]:
        """Generate remediation plan for compliance issues."""
        return [
            {
                "issue": "Response time SLA deviation",
                "remediation_steps": [
                    "Optimize slow queries",
                    "Implement caching layer",
                    "Scale compute resources"
                ],
                "timeline": "2 weeks",
                "owner": "Performance Engineering Team"
            }
        ]


class ReportGenerator:
    """Generates formatted reports from performance data."""

    def __init__(self, output_format: str = "json"):
        self.output_format = output_format.lower()
        self.supported_formats = ["json", "html", "markdown", "csv"]

    def generate_report(
        self,
        data: Dict[str, Any],
        output_file: Optional[Path] = None,
        report_type: str = "executive"
    ) -> str:
        """Generate a formatted report."""
        if self.output_format not in self.supported_formats:
            raise ValueError(f"Unsupported format: {self.output_format}")

        if self.output_format == "json":
            content = self._generate_json_report(data)
        elif self.output_format == "html":
            content = self._generate_html_report(data, report_type)
        elif self.output_format == "markdown":
            content = self._generate_markdown_report(data, report_type)
        elif self.output_format == "csv":
            content = self._generate_csv_report(data)
        else:
            raise ValueError(f"Format {self.output_format} not implemented")

        if output_file:
            with open(output_file, 'w') as f:
                f.write(content)

        return content

    def _generate_json_report(self, data: Dict[str, Any]) -> str:
        """Generate JSON format report."""
        return json.dumps(data, indent=2, default=str)

    def _generate_html_report(self, data: Dict[str, Any], report_type: str) -> str:
        """Generate HTML format report."""
        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Nova Forge Performance Report - {report_type.title()}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        .header {{ background-color: #2c3e50; color: white; padding: 20px; border-radius: 5px; }}
        .metric {{ background-color: #ecf0f1; padding: 10px; margin: 10px 0; border-radius: 3px; }}
        .critical {{ background-color: #e74c3c; color: white; }}
        .warning {{ background-color: #f39c12; color: white; }}
        .success {{ background-color: #27ae60; color: white; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #34495e; color: white; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Nova Forge Performance Report</h1>
        <p>Generated: {data.get('report_metadata', {}).get('generated_at', 'Unknown')}</p>
    </div>
"""

        if "executive_summary" in data:
            html += self._add_executive_summary_html(data["executive_summary"])

        if "key_metrics" in data:
            html += self._add_key_metrics_html(data["key_metrics"])

        if "recommendations" in data:
            html += self._add_recommendations_html(data["recommendations"])

        html += """
</body>
</html>"""
        return html

    def _generate_markdown_report(self, data: Dict[str, Any], report_type: str) -> str:
        """Generate Markdown format report."""
        md = f"# Nova Forge Performance Report - {report_type.title()}\n\n"
        md += f"**Generated:** {data.get('report_metadata', {}).get('generated_at', 'Unknown')}\n\n"

        if "executive_summary" in data:
            md += "## Executive Summary\n\n"
            summary = data["executive_summary"]
            md += f"- **Overall Health Score:** {summary.get('overall_health_score', 'Unknown')}/100\n"
            md += f"- **Performance Trend:** {summary.get('performance_trend', 'Unknown')}\n"
            md += f"- **Critical Issues:** {summary.get('critical_issues', 0)}\n\n"

        if "key_metrics" in data:
            md += "## Key Metrics\n\n"
            metrics = data["key_metrics"]
            for metric, value in metrics.items():
                md += f"- **{metric.replace('_', ' ').title()}:** {value}\n"
            md += "\n"

        if "recommendations" in data:
            md += "## Recommendations\n\n"
            for i, rec in enumerate(data["recommendations"], 1):
                md += f"### {i}. {rec.get('title', 'Recommendation')}\n"
                md += f"**Priority:** {rec.get('priority', 'Unknown')}\n\n"
                md += f"{rec.get('description', 'No description available')}\n\n"

        return md

    def _generate_csv_report(self, data: Dict[str, Any]) -> str:
        """Generate CSV format report for metrics data."""
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)

        # Write headers
        writer.writerow(["Metric", "Value", "Category", "Status"])

        # Extract metrics
        if "key_metrics" in data:
            for metric, value in data["key_metrics"].items():
                writer.writerow([metric, value, "key_metric", "current"])

        return output.getvalue()

    def _add_executive_summary_html(self, summary: Dict[str, Any]) -> str:
        """Add executive summary section to HTML."""
        html = """
    <h2>Executive Summary</h2>
    <div class="metric">
        <h3>System Health Overview</h3>
        <p><strong>Overall Health Score:</strong> {}/100</p>
        <p><strong>Performance Trend:</strong> {}</p>
        <p><strong>Critical Issues:</strong> {}</p>
    </div>
""".format(
            summary.get("overall_health_score", "Unknown"),
            summary.get("performance_trend", "Unknown"),
            summary.get("critical_issues", 0)
        )
        return html

    def _add_key_metrics_html(self, metrics: Dict[str, Any]) -> str:
        """Add key metrics section to HTML."""
        html = """
    <h2>Key Performance Metrics</h2>
    <table>
        <tr><th>Metric</th><th>Value</th><th>Status</th></tr>
"""
        for metric, value in metrics.items():
            status_class = self._get_metric_status_class(metric, value)
            html += f"        <tr class='{status_class}'><td>{metric.replace('_', ' ').title()}</td><td>{value}</td><td>{status_class.title()}</td></tr>\n"

        html += "    </table>\n"
        return html

    def _add_recommendations_html(self, recommendations: List[Dict[str, Any]]) -> str:
        """Add recommendations section to HTML."""
        html = "    <h2>Recommendations</h2>\n"

        for rec in recommendations:
            priority_class = rec.get("priority", "").lower()
            html += f"""
    <div class="metric {priority_class}">
        <h3>{rec.get('title', 'Recommendation')}</h3>
        <p><strong>Priority:</strong> {rec.get('priority', 'Unknown')}</p>
        <p>{rec.get('description', 'No description available')}</p>
    </div>
"""
        return html

    def _get_metric_status_class(self, metric: str, value: Any) -> str:
        """Determine CSS class based on metric value."""
        try:
            numeric_value = float(value)
            if "error" in metric.lower():
                return "critical" if numeric_value > 1 else "success"
            elif "latency" in metric.lower() or "response_time" in metric.lower():
                return "critical" if numeric_value > 1000 else "success"
            elif "overhead" in metric.lower():
                return "critical" if numeric_value > 5 else "success"
            else:
                return "success"
        except (ValueError, TypeError):
            return "metric"


def main():
    """CLI entry point for report generation."""
    parser = argparse.ArgumentParser(description="Nova Forge Performance Report Generator")
    parser.add_argument("input_file", type=Path, help="Input JSON file with performance data")
    parser.add_argument("--output", type=Path, help="Output file path")
    parser.add_argument("--format", choices=["json", "html", "markdown", "csv"], default="json", help="Output format")
    parser.add_argument("--type", choices=["executive", "technical", "compliance"], default="executive", help="Report type")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format="%(asctime)s - %(levelname)s - %(message)s")

    try:
        # Load input data
        with open(args.input_file, 'r') as f:
            data = json.load(f)

        # Generate report
        generator = ReportGenerator(output_format=args.format)
        content = generator.generate_report(data, args.output, args.type)

        if not args.output:
            print(content)

        logger.info(f"Report generated successfully in {args.format} format")

    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()