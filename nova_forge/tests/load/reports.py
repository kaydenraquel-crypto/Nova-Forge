"""Load test reporting and visualization."""

import json
from typing import Dict, Any
from .load_tester import LoadTestResult
from .metrics import LoadTestMetrics, PerformanceAnalyzer


class LoadTestReportGenerator:
    """Generates comprehensive load test reports."""

    def generate_summary_report(self, result: LoadTestResult) -> Dict[str, Any]:
        """Generate summary report from load test results."""
        analyzer = PerformanceAnalyzer()
        metrics = analyzer.analyze_results(result)

        return {
            "test_info": {
                "test_id": result.test_id,
                "test_name": result.config.test_name,
                "description": result.config.description,
                "start_time": result.start_time.isoformat(),
                "duration_seconds": result.duration_seconds,
                "status": result.status.value,
                "passed": result.passed
            },
            "configuration": {
                "max_users": result.config.max_users,
                "requests_per_user": result.config.requests_per_user,
                "target_endpoints": result.config.endpoints,
                "base_url": result.config.base_url
            },
            "performance": {
                "total_requests": result.total_requests,
                "successful_requests": result.successful_requests,
                "failed_requests": result.failed_requests,
                "error_rate_percent": metrics.error_rate * 100,
                "avg_response_time_ms": metrics.avg_response_time,
                "p95_response_time_ms": metrics.p95_response_time,
                "throughput_rps": metrics.throughput_rps
            },
            "system_resources": {
                "peak_cpu_percent": metrics.peak_cpu,
                "peak_memory_percent": metrics.peak_memory,
                "avg_cpu_percent": metrics.avg_cpu,
                "avg_memory_percent": metrics.avg_memory
            },
            "errors": metrics.error_breakdown,
            "verdict": {
                "passed": result.passed,
                "failure_reasons": result.failure_reasons
            }
        }

    def generate_json_report(self, result: LoadTestResult) -> str:
        """Generate JSON format report."""
        report = self.generate_summary_report(result)
        return json.dumps(report, indent=2)


__all__ = ["LoadTestReportGenerator"]