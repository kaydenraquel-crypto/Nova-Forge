"""
Test execution analytics and flakiness detection components.

Provides comprehensive analytics for test execution patterns,
performance trends, and automated flakiness detection.
"""

import json
import math
import statistics
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, asdict
from enum import Enum

import numpy as np
from scipy import stats

from .core import TestResult, TestStatus, TestType, TestPriority


class TrendDirection(Enum):
    """Trend direction indicators."""
    IMPROVING = "improving"
    DEGRADING = "degrading"
    STABLE = "stable"
    VOLATILE = "volatile"


class AlertLevel(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class FlakeAnalysis:
    """Analysis results for test flakiness."""
    test_id: str
    flake_score: float
    confidence_level: float
    pattern_type: str
    failure_rate: float
    consecutive_failures: int
    time_between_failures: List[float]
    failure_reasons: List[str]
    recommended_actions: List[str]
    last_analysis: datetime


@dataclass
class PerformanceTrend:
    """Performance trend analysis."""
    metric_name: str
    direction: TrendDirection
    change_percentage: float
    confidence: float
    time_period: str
    data_points: int
    significance_level: float
    forecast_values: List[float]


@dataclass
class TestAlert:
    """Test execution alert."""
    alert_id: str
    level: AlertLevel
    title: str
    description: str
    test_ids: List[str]
    metrics: Dict[str, Any]
    timestamp: datetime
    action_required: bool
    recommendations: List[str]


@dataclass
class ExecutionSummary:
    """Test execution summary statistics."""
    total_tests: int
    passed: int
    failed: int
    skipped: int
    errors: int
    total_duration: float
    average_duration: float
    success_rate: float
    flaky_tests_count: int
    performance_regressions: int
    timestamp: datetime


class FlakeDetector:
    """Advanced flakiness detection engine."""

    def __init__(self,
                 min_runs: int = 10,
                 flake_threshold: float = 0.15,
                 confidence_threshold: float = 0.8):
        self.min_runs = min_runs
        self.flake_threshold = flake_threshold
        self.confidence_threshold = confidence_threshold

    def analyze_test_flakiness(self,
                              test_id: str,
                              results: List[TestResult]) -> Optional[FlakeAnalysis]:
        """Analyze flakiness for a single test."""
        if len(results) < self.min_runs:
            return None

        # Sort results by time
        sorted_results = sorted(results, key=lambda r: r.start_time)

        # Calculate basic failure rate
        failures = [r for r in sorted_results if r.status == TestStatus.FAILED]
        failure_rate = len(failures) / len(sorted_results)

        # Calculate flake score using multiple factors
        flake_score = self._calculate_flake_score(sorted_results)

        # Determine pattern type
        pattern_type = self._identify_flake_pattern(sorted_results)

        # Calculate confidence level
        confidence = self._calculate_confidence(sorted_results, flake_score)

        # Analyze failure timing
        time_between_failures = self._calculate_failure_intervals(failures)

        # Extract failure reasons
        failure_reasons = self._extract_failure_reasons(failures)

        # Count consecutive failures
        consecutive_failures = self._count_consecutive_failures(sorted_results)

        # Generate recommendations
        recommendations = self._generate_recommendations(
            flake_score, pattern_type, failure_rate, consecutive_failures
        )

        return FlakeAnalysis(
            test_id=test_id,
            flake_score=flake_score,
            confidence_level=confidence,
            pattern_type=pattern_type,
            failure_rate=failure_rate,
            consecutive_failures=consecutive_failures,
            time_between_failures=time_between_failures,
            failure_reasons=failure_reasons,
            recommended_actions=recommendations,
            last_analysis=datetime.now()
        )

    def _calculate_flake_score(self, results: List[TestResult]) -> float:
        """Calculate comprehensive flake score."""
        if len(results) < 2:
            return 0.0

        # Factor 1: Basic failure rate (40%)
        failure_rate = len([r for r in results if r.status == TestStatus.FAILED]) / len(results)

        # Factor 2: Alternating pattern detection (30%)
        pattern_score = self._detect_alternating_pattern(results)

        # Factor 3: Temporal clustering (20%)
        clustering_score = self._detect_temporal_clustering(results)

        # Factor 4: Duration variance (10%)
        duration_variance = self._calculate_duration_variance(results)

        flake_score = (
            failure_rate * 0.4 +
            pattern_score * 0.3 +
            clustering_score * 0.2 +
            duration_variance * 0.1
        )

        return min(flake_score, 1.0)

    def _detect_alternating_pattern(self, results: List[TestResult]) -> float:
        """Detect alternating pass/fail patterns."""
        if len(results) < 4:
            return 0.0

        # Look for alternating patterns
        alternations = 0
        for i in range(1, len(results)):
            prev_failed = results[i-1].status == TestStatus.FAILED
            curr_failed = results[i].status == TestStatus.FAILED
            if prev_failed != curr_failed:
                alternations += 1

        # High alternation rate indicates flakiness
        alternation_rate = alternations / (len(results) - 1)
        return min(alternation_rate * 2, 1.0)  # Scale to 0-1

    def _detect_temporal_clustering(self, results: List[TestResult]) -> float:
        """Detect if failures cluster in time."""
        failures = [r for r in results if r.status == TestStatus.FAILED]
        if len(failures) < 2:
            return 0.0

        # Calculate time gaps between failures
        failure_times = [f.start_time for f in failures]
        failure_times.sort()

        gaps = []
        for i in range(1, len(failure_times)):
            gap = (failure_times[i] - failure_times[i-1]).total_seconds()
            gaps.append(gap)

        if not gaps:
            return 0.0

        # Check for clustering (small gaps between failures)
        median_gap = statistics.median(gaps)
        small_gaps = [g for g in gaps if g < median_gap * 0.5]
        clustering_score = len(small_gaps) / len(gaps)

        return clustering_score

    def _calculate_duration_variance(self, results: List[TestResult]) -> float:
        """Calculate duration variance as flakiness indicator."""
        durations = [r.duration for r in results if r.status != TestStatus.FAILED]
        if len(durations) < 2:
            return 0.0

        try:
            cv = statistics.stdev(durations) / statistics.mean(durations)
            return min(cv, 1.0)  # Coefficient of variation, capped at 1
        except (statistics.StatisticsError, ZeroDivisionError):
            return 0.0

    def _identify_flake_pattern(self, results: List[TestResult]) -> str:
        """Identify the type of flakiness pattern."""
        failures = [r for r in results if r.status == TestStatus.FAILED]
        failure_rate = len(failures) / len(results)

        # Analyze temporal patterns
        recent_results = results[-10:]  # Last 10 runs
        recent_failures = [r for r in recent_results if r.status == TestStatus.FAILED]
        recent_failure_rate = len(recent_failures) / len(recent_results)

        if failure_rate < 0.1:
            return "low_frequency"
        elif failure_rate > 0.8:
            return "mostly_failing"
        elif abs(recent_failure_rate - failure_rate) > 0.3:
            return "trending"
        elif self._detect_alternating_pattern(results) > 0.5:
            return "alternating"
        elif self._detect_temporal_clustering(results) > 0.5:
            return "clustered"
        else:
            return "random"

    def _calculate_confidence(self, results: List[TestResult], flake_score: float) -> float:
        """Calculate confidence level in flakiness assessment."""
        # More data points increase confidence
        data_confidence = min(len(results) / 50.0, 1.0)

        # Clear patterns increase confidence
        pattern_confidence = abs(flake_score - 0.5) * 2  # Distance from uncertain (0.5)

        # Combine confidence factors
        confidence = (data_confidence + pattern_confidence) / 2
        return confidence

    def _calculate_failure_intervals(self, failures: List[TestResult]) -> List[float]:
        """Calculate time intervals between failures."""
        if len(failures) < 2:
            return []

        sorted_failures = sorted(failures, key=lambda f: f.start_time)
        intervals = []

        for i in range(1, len(sorted_failures)):
            interval = (sorted_failures[i].start_time - sorted_failures[i-1].start_time).total_seconds()
            intervals.append(interval)

        return intervals

    def _extract_failure_reasons(self, failures: List[TestResult]) -> List[str]:
        """Extract and categorize failure reasons."""
        reasons = []
        for failure in failures:
            if failure.error:
                # Categorize common error types
                error_lower = failure.error.lower()
                if 'timeout' in error_lower:
                    reasons.append("timeout")
                elif 'connection' in error_lower:
                    reasons.append("connection")
                elif 'assertion' in error_lower:
                    reasons.append("assertion")
                elif 'null' in error_lower or 'none' in error_lower:
                    reasons.append("null_reference")
                elif 'race' in error_lower or 'concurrent' in error_lower:
                    reasons.append("race_condition")
                else:
                    reasons.append("other")
            else:
                reasons.append("unknown")

        return reasons

    def _count_consecutive_failures(self, results: List[TestResult]) -> int:
        """Count maximum consecutive failures."""
        max_consecutive = 0
        current_consecutive = 0

        for result in results:
            if result.status == TestStatus.FAILED:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0

        return max_consecutive

    def _generate_recommendations(self,
                                 flake_score: float,
                                 pattern_type: str,
                                 failure_rate: float,
                                 consecutive_failures: int) -> List[str]:
        """Generate actionable recommendations for flaky tests."""
        recommendations = []

        if flake_score > 0.7:
            recommendations.append("High flakiness detected - consider test rewrite")
        elif flake_score > 0.3:
            recommendations.append("Moderate flakiness - investigate and stabilize")

        if pattern_type == "timeout":
            recommendations.append("Add timeout handling and retries")
        elif pattern_type == "connection":
            recommendations.append("Improve connection error handling")
        elif pattern_type == "race_condition":
            recommendations.append("Add synchronization or delays")
        elif pattern_type == "alternating":
            recommendations.append("Check for state dependencies between runs")

        if consecutive_failures > 5:
            recommendations.append("High consecutive failure rate - immediate attention needed")

        if failure_rate > 0.5:
            recommendations.append("Consider disabling test until fixed")

        return recommendations


class TestAnalytics:
    """Comprehensive test execution analytics."""

    def __init__(self, storage_path: Path = None):
        self.storage_path = storage_path or Path("test_analytics")
        self.storage_path.mkdir(exist_ok=True)
        self.flake_detector = FlakeDetector()

    def analyze_execution_results(self, results: List[TestResult]) -> Dict[str, Any]:
        """Perform comprehensive analysis of test execution results."""
        if not results:
            return {}

        analysis = {
            'summary': self._generate_summary(results),
            'performance_analysis': self._analyze_performance(results),
            'flakiness_analysis': self._analyze_flakiness(results),
            'trend_analysis': self._analyze_trends(results),
            'alerts': self._generate_alerts(results),
            'recommendations': self._generate_recommendations(results)
        }

        return analysis

    def _generate_summary(self, results: List[TestResult]) -> ExecutionSummary:
        """Generate execution summary statistics."""
        status_counts = Counter(r.status for r in results)
        total_duration = sum(r.duration for r in results)
        avg_duration = total_duration / len(results) if results else 0

        success_rate = (status_counts[TestStatus.PASSED] / len(results) * 100) if results else 0

        return ExecutionSummary(
            total_tests=len(results),
            passed=status_counts[TestStatus.PASSED],
            failed=status_counts[TestStatus.FAILED],
            skipped=status_counts[TestStatus.SKIPPED],
            errors=status_counts[TestStatus.ERROR],
            total_duration=total_duration,
            average_duration=avg_duration,
            success_rate=success_rate,
            flaky_tests_count=0,  # Will be calculated in flakiness analysis
            performance_regressions=0,  # Will be calculated in performance analysis
            timestamp=datetime.now()
        )

    def _analyze_performance(self, results: List[TestResult]) -> Dict[str, Any]:
        """Analyze performance metrics and trends."""
        performance_data = {
            'duration_stats': self._calculate_duration_stats(results),
            'slowest_tests': self._identify_slowest_tests(results),
            'performance_outliers': self._detect_performance_outliers(results),
            'duration_trends': self._analyze_duration_trends(results)
        }

        return performance_data

    def _calculate_duration_stats(self, results: List[TestResult]) -> Dict[str, float]:
        """Calculate duration statistics."""
        durations = [r.duration for r in results]
        if not durations:
            return {}

        return {
            'mean': statistics.mean(durations),
            'median': statistics.median(durations),
            'std_dev': statistics.stdev(durations) if len(durations) > 1 else 0,
            'min': min(durations),
            'max': max(durations),
            'p95': np.percentile(durations, 95),
            'p99': np.percentile(durations, 99)
        }

    def _identify_slowest_tests(self, results: List[TestResult], top_n: int = 10) -> List[Dict[str, Any]]:
        """Identify slowest running tests."""
        sorted_results = sorted(results, key=lambda r: r.duration, reverse=True)
        slowest = []

        for result in sorted_results[:top_n]:
            slowest.append({
                'test_id': result.test_id,
                'duration': result.duration,
                'status': result.status.value,
                'timestamp': result.start_time.isoformat()
            })

        return slowest

    def _detect_performance_outliers(self, results: List[TestResult]) -> List[Dict[str, Any]]:
        """Detect performance outliers using statistical methods."""
        durations = [r.duration for r in results]
        if len(durations) < 10:
            return []

        # Use Z-score method
        mean_duration = statistics.mean(durations)
        std_duration = statistics.stdev(durations)
        threshold = 2.5  # Z-score threshold

        outliers = []
        for result in results:
            z_score = abs(result.duration - mean_duration) / std_duration
            if z_score > threshold:
                outliers.append({
                    'test_id': result.test_id,
                    'duration': result.duration,
                    'z_score': z_score,
                    'expected_duration': mean_duration,
                    'deviation': result.duration - mean_duration
                })

        return sorted(outliers, key=lambda x: x['z_score'], reverse=True)

    def _analyze_duration_trends(self, results: List[TestResult]) -> List[PerformanceTrend]:
        """Analyze duration trends over time."""
        # Group results by test ID
        test_groups = defaultdict(list)
        for result in results:
            test_id = result.test_id.split('_')[0]  # Remove execution ID
            test_groups[test_id].append(result)

        trends = []
        for test_id, test_results in test_groups.items():
            if len(test_results) < 5:  # Need minimum data points
                continue

            # Sort by time and extract durations
            test_results.sort(key=lambda r: r.start_time)
            durations = [r.duration for r in test_results]
            time_points = list(range(len(durations)))

            # Calculate trend using linear regression
            if len(durations) > 1:
                slope, intercept, r_value, p_value, std_err = stats.linregress(time_points, durations)

                # Determine trend direction
                if abs(slope) < 0.01:  # Minimal change
                    direction = TrendDirection.STABLE
                elif slope > 0:
                    direction = TrendDirection.DEGRADING
                else:
                    direction = TrendDirection.IMPROVING

                # Calculate change percentage
                if durations[0] != 0:
                    change_percentage = ((durations[-1] - durations[0]) / durations[0]) * 100
                else:
                    change_percentage = 0

                trend = PerformanceTrend(
                    metric_name=f"{test_id}_duration",
                    direction=direction,
                    change_percentage=change_percentage,
                    confidence=abs(r_value),
                    time_period=f"{len(durations)}_runs",
                    data_points=len(durations),
                    significance_level=p_value,
                    forecast_values=[]  # Could add forecasting here
                )
                trends.append(trend)

        return trends

    def _analyze_flakiness(self, results: List[TestResult]) -> Dict[str, Any]:
        """Analyze test flakiness patterns."""
        # Group results by test ID
        test_groups = defaultdict(list)
        for result in results:
            test_id = result.test_id.split('_')[0]
            test_groups[test_id].append(result)

        flaky_tests = []
        for test_id, test_results in test_groups.items():
            flake_analysis = self.flake_detector.analyze_test_flakiness(test_id, test_results)
            if flake_analysis and flake_analysis.flake_score > 0.2:
                flaky_tests.append(flake_analysis)

        # Sort by flake score
        flaky_tests.sort(key=lambda f: f.flake_score, reverse=True)

        return {
            'flaky_tests': [asdict(f) for f in flaky_tests],
            'total_flaky_tests': len(flaky_tests),
            'average_flake_score': statistics.mean([f.flake_score for f in flaky_tests]) if flaky_tests else 0,
            'flakiness_trends': self._analyze_flakiness_trends(test_groups)
        }

    def _analyze_flakiness_trends(self, test_groups: Dict[str, List[TestResult]]) -> List[Dict[str, Any]]:
        """Analyze trends in test flakiness over time."""
        trends = []

        for test_id, results in test_groups.items():
            if len(results) < 10:
                continue

            # Calculate flakiness over time windows
            window_size = max(5, len(results) // 4)
            windows = []

            for i in range(0, len(results) - window_size + 1, window_size // 2):
                window_results = results[i:i + window_size]
                failures = sum(1 for r in window_results if r.status == TestStatus.FAILED)
                flake_rate = failures / len(window_results)
                windows.append(flake_rate)

            if len(windows) >= 2:
                # Calculate trend
                slope = (windows[-1] - windows[0]) / (len(windows) - 1)
                direction = "increasing" if slope > 0.05 else "decreasing" if slope < -0.05 else "stable"

                trends.append({
                    'test_id': test_id,
                    'direction': direction,
                    'change': slope,
                    'current_flake_rate': windows[-1],
                    'windows_analyzed': len(windows)
                })

        return trends

    def _analyze_trends(self, results: List[TestResult]) -> Dict[str, Any]:
        """Analyze various trends in test execution."""
        # Time-based analysis
        results_by_day = defaultdict(list)
        for result in results:
            day = result.start_time.date()
            results_by_day[day].append(result)

        daily_stats = []
        for day, day_results in sorted(results_by_day.items()):
            stats = {
                'date': day.isoformat(),
                'total_tests': len(day_results),
                'success_rate': len([r for r in day_results if r.status == TestStatus.PASSED]) / len(day_results) * 100,
                'average_duration': sum(r.duration for r in day_results) / len(day_results),
                'failed_tests': len([r for r in day_results if r.status == TestStatus.FAILED])
            }
            daily_stats.append(stats)

        return {
            'daily_statistics': daily_stats,
            'success_rate_trend': self._calculate_success_rate_trend(daily_stats),
            'duration_trend': self._calculate_duration_trend(daily_stats)
        }

    def _calculate_success_rate_trend(self, daily_stats: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate success rate trend."""
        if len(daily_stats) < 2:
            return {'trend': 'insufficient_data'}

        success_rates = [stat['success_rate'] for stat in daily_stats]
        first_rate = success_rates[0]
        last_rate = success_rates[-1]
        change = last_rate - first_rate

        return {
            'trend': 'improving' if change > 5 else 'degrading' if change < -5 else 'stable',
            'change_percentage': change,
            'current_rate': last_rate,
            'average_rate': statistics.mean(success_rates)
        }

    def _calculate_duration_trend(self, daily_stats: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate duration trend."""
        if len(daily_stats) < 2:
            return {'trend': 'insufficient_data'}

        durations = [stat['average_duration'] for stat in daily_stats]
        first_duration = durations[0]
        last_duration = durations[-1]
        change_percentage = ((last_duration - first_duration) / first_duration * 100) if first_duration > 0 else 0

        return {
            'trend': 'slower' if change_percentage > 10 else 'faster' if change_percentage < -10 else 'stable',
            'change_percentage': change_percentage,
            'current_duration': last_duration,
            'average_duration': statistics.mean(durations)
        }

    def _generate_alerts(self, results: List[TestResult]) -> List[TestAlert]:
        """Generate alerts based on analysis results."""
        alerts = []

        # High failure rate alert
        failure_rate = len([r for r in results if r.status == TestStatus.FAILED]) / len(results) if results else 0
        if failure_rate > 0.2:  # More than 20% failures
            alerts.append(TestAlert(
                alert_id=f"high_failure_rate_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                level=AlertLevel.ERROR if failure_rate > 0.5 else AlertLevel.WARNING,
                title="High Test Failure Rate",
                description=f"Test failure rate is {failure_rate:.1%}, exceeding acceptable threshold",
                test_ids=[r.test_id for r in results if r.status == TestStatus.FAILED],
                metrics={'failure_rate': failure_rate},
                timestamp=datetime.now(),
                action_required=True,
                recommendations=["Investigate failing tests", "Check for environmental issues"]
            ))

        # Performance degradation alert
        performance_analysis = self._analyze_performance(results)
        outliers = performance_analysis.get('performance_outliers', [])
        if outliers:
            alerts.append(TestAlert(
                alert_id=f"performance_outliers_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                level=AlertLevel.WARNING,
                title="Performance Outliers Detected",
                description=f"Found {len(outliers)} tests with unusual execution times",
                test_ids=[o['test_id'] for o in outliers[:5]],
                metrics={'outlier_count': len(outliers)},
                timestamp=datetime.now(),
                action_required=False,
                recommendations=["Review slow tests", "Consider performance optimization"]
            ))

        return alerts

    def _generate_recommendations(self, results: List[TestResult]) -> List[str]:
        """Generate actionable recommendations based on analysis."""
        recommendations = []

        # Analyze overall health
        if not results:
            return ["No test results to analyze"]

        failure_rate = len([r for r in results if r.status == TestStatus.FAILED]) / len(results)
        avg_duration = sum(r.duration for r in results) / len(results)

        if failure_rate > 0.1:
            recommendations.append("Investigate and fix failing tests to improve stability")

        if avg_duration > 300:  # 5 minutes
            recommendations.append("Consider optimizing test execution time")

        # Check for patterns
        test_groups = defaultdict(list)
        for result in results:
            test_id = result.test_id.split('_')[0]
            test_groups[test_id].append(result)

        flaky_count = 0
        for test_id, test_results in test_groups.items():
            if len(test_results) >= 5:
                recent_failures = sum(1 for r in test_results[-5:] if r.status == TestStatus.FAILED)
                if recent_failures > 1:
                    flaky_count += 1

        if flaky_count > 0:
            recommendations.append(f"Address {flaky_count} potentially flaky tests")

        if len(recommendations) == 0:
            recommendations.append("Test suite appears healthy - continue monitoring")

        return recommendations

    def save_analysis(self, analysis: Dict[str, Any], filename: str = None):
        """Save analysis results to file."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"test_analysis_{timestamp}.json"

        filepath = self.storage_path / filename

        # Convert datetime objects to strings for JSON serialization
        serializable_analysis = self._make_json_serializable(analysis)

        with open(filepath, 'w') as f:
            json.dump(serializable_analysis, f, indent=2)

    def _make_json_serializable(self, obj: Any) -> Any:
        """Convert objects to JSON-serializable format."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif isinstance(obj, dict):
            return {k: self._make_json_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._make_json_serializable(item) for item in obj]
        elif hasattr(obj, '__dict__'):
            return self._make_json_serializable(obj.__dict__)
        else:
            return obj

    def load_historical_data(self, days: int = 30) -> List[Dict[str, Any]]:
        """Load historical analysis data."""
        cutoff_date = datetime.now() - timedelta(days=days)
        historical_data = []

        for file_path in self.storage_path.glob("test_analysis_*.json"):
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    # Extract timestamp from filename or data
                    timestamp_str = file_path.stem.split('_')[-2] + '_' + file_path.stem.split('_')[-1]
                    timestamp = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")

                    if timestamp >= cutoff_date:
                        data['file_timestamp'] = timestamp.isoformat()
                        historical_data.append(data)
            except (json.JSONDecodeError, ValueError, IndexError):
                continue

        return sorted(historical_data, key=lambda x: x.get('file_timestamp', ''))

    def generate_dashboard_data(self, results: List[TestResult]) -> Dict[str, Any]:
        """Generate data for test dashboard visualization."""
        analysis = self.analyze_execution_results(results)

        return {
            'summary_metrics': {
                'total_tests': len(results),
                'success_rate': analysis['summary'].success_rate,
                'average_duration': analysis['summary'].average_duration,
                'flaky_tests': len(analysis.get('flakiness_analysis', {}).get('flaky_tests', []))
            },
            'charts': {
                'success_rate_over_time': self._prepare_time_series_data(results, 'success_rate'),
                'duration_distribution': self._prepare_duration_distribution(results),
                'test_type_breakdown': self._prepare_test_type_breakdown(results),
                'flakiness_heatmap': self._prepare_flakiness_heatmap(analysis.get('flakiness_analysis', {}))
            },
            'alerts': analysis.get('alerts', []),
            'recommendations': analysis.get('recommendations', [])
        }

    def _prepare_time_series_data(self, results: List[TestResult], metric: str) -> List[Dict[str, Any]]:
        """Prepare time series data for charts."""
        # Group by hour
        hourly_data = defaultdict(list)
        for result in results:
            hour = result.start_time.replace(minute=0, second=0, microsecond=0)
            hourly_data[hour].append(result)

        time_series = []
        for hour, hour_results in sorted(hourly_data.items()):
            if metric == 'success_rate':
                value = len([r for r in hour_results if r.status == TestStatus.PASSED]) / len(hour_results) * 100
            else:
                value = sum(r.duration for r in hour_results) / len(hour_results)

            time_series.append({
                'timestamp': hour.isoformat(),
                'value': value,
                'count': len(hour_results)
            })

        return time_series

    def _prepare_duration_distribution(self, results: List[TestResult]) -> Dict[str, Any]:
        """Prepare duration distribution data."""
        durations = [r.duration for r in results]
        if not durations:
            return {}

        # Create histogram bins
        bins = np.histogram(durations, bins=20)

        return {
            'bins': bins[1].tolist(),
            'counts': bins[0].tolist(),
            'statistics': {
                'mean': statistics.mean(durations),
                'median': statistics.median(durations),
                'p95': np.percentile(durations, 95)
            }
        }

    def _prepare_test_type_breakdown(self, results: List[TestResult]) -> Dict[str, int]:
        """Prepare test type breakdown data."""
        # This would require test metadata - simplified for now
        return {
            'unit': len([r for r in results if 'unit' in r.test_id.lower()]),
            'integration': len([r for r in results if 'integration' in r.test_id.lower()]),
            'e2e': len([r for r in results if 'e2e' in r.test_id.lower()]),
            'other': len([r for r in results if not any(t in r.test_id.lower()
                          for t in ['unit', 'integration', 'e2e'])])
        }

    def _prepare_flakiness_heatmap(self, flakiness_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Prepare flakiness heatmap data."""
        flaky_tests = flakiness_analysis.get('flaky_tests', [])
        heatmap_data = []

        for test_data in flaky_tests[:20]:  # Top 20 flaky tests
            heatmap_data.append({
                'test_id': test_data['test_id'],
                'flake_score': test_data['flake_score'],
                'failure_rate': test_data['failure_rate'],
                'pattern_type': test_data['pattern_type']
            })

        return heatmap_data