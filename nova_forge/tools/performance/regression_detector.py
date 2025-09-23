#!/usr/bin/env python3
"""Automated performance regression detection for Nova Forge.

This script implements automated performance regression detection by comparing
current performance metrics against baseline measurements stored in a performance
database or file system.
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
import sys
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Add backend to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'backend'))

from forge_orchestrator.profiling import (
    ProfilerSuite,
    MemoryAnalyzer,
    BottleneckDetector,
)

logger = logging.getLogger(__name__)


class PerformanceBaseline:
    """Represents a performance baseline for a specific test or workload."""

    def __init__(
        self,
        test_name: str,
        baseline_data: Dict[str, Any],
        tolerance_percent: float = 10.0
    ):
        self.test_name = test_name
        self.baseline_data = baseline_data
        self.tolerance_percent = tolerance_percent

    def compare(self, current_data: Dict[str, Any]) -> Dict[str, Any]:
        """Compare current performance data against baseline."""

        regressions = []
        improvements = []
        metrics_compared = 0

        # Compare duration metrics
        baseline_duration = self.baseline_data.get("avg_duration_ms", 0)
        current_duration = current_data.get("duration_ms", 0)

        if baseline_duration > 0 and current_duration > 0:
            metrics_compared += 1
            duration_change_percent = ((current_duration - baseline_duration) / baseline_duration) * 100

            if duration_change_percent > self.tolerance_percent:
                regressions.append({
                    "metric": "duration_ms",
                    "baseline": baseline_duration,
                    "current": current_duration,
                    "change_percent": duration_change_percent,
                    "severity": "critical" if duration_change_percent > self.tolerance_percent * 2 else "warning"
                })
            elif duration_change_percent < -self.tolerance_percent:
                improvements.append({
                    "metric": "duration_ms",
                    "baseline": baseline_duration,
                    "current": current_duration,
                    "improvement_percent": abs(duration_change_percent)
                })

        # Compare memory metrics
        baseline_memory = self.baseline_data.get("avg_memory_mb", 0)
        current_memory = current_data.get("memory_mb", 0)

        if baseline_memory > 0 and current_memory > 0:
            metrics_compared += 1
            memory_change_percent = ((current_memory - baseline_memory) / baseline_memory) * 100

            if memory_change_percent > self.tolerance_percent:
                regressions.append({
                    "metric": "memory_mb",
                    "baseline": baseline_memory,
                    "current": current_memory,
                    "change_percent": memory_change_percent,
                    "severity": "critical" if memory_change_percent > self.tolerance_percent * 2 else "warning"
                })
            elif memory_change_percent < -self.tolerance_percent:
                improvements.append({
                    "metric": "memory_mb",
                    "baseline": baseline_memory,
                    "current": current_memory,
                    "improvement_percent": abs(memory_change_percent)
                })

        # Compare CPU metrics
        baseline_cpu = self.baseline_data.get("avg_cpu_percent", 0)
        current_cpu = current_data.get("cpu_percent", 0)

        if baseline_cpu > 0 and current_cpu > 0:
            metrics_compared += 1
            cpu_change_percent = ((current_cpu - baseline_cpu) / baseline_cpu) * 100

            if cpu_change_percent > self.tolerance_percent and current_cpu > 80:  # Only flag high CPU usage
                regressions.append({
                    "metric": "cpu_percent",
                    "baseline": baseline_cpu,
                    "current": current_cpu,
                    "change_percent": cpu_change_percent,
                    "severity": "warning"
                })

        return {
            "test_name": self.test_name,
            "metrics_compared": metrics_compared,
            "regressions": regressions,
            "improvements": improvements,
            "overall_regression": len(regressions) > 0,
            "regression_severity": max([r["severity"] for r in regressions], default="none"),
            "comparison_timestamp": datetime.now(timezone.utc).isoformat(),
        }


class RegressionDetector:
    """Automated performance regression detector."""

    def __init__(
        self,
        baseline_file: Path,
        tolerance_percent: float = 10.0,
        min_samples: int = 3
    ):
        self.baseline_file = baseline_file
        self.tolerance_percent = tolerance_percent
        self.min_samples = min_samples
        self.baselines: Dict[str, PerformanceBaseline] = {}

        # Load existing baselines
        self._load_baselines()

    def _load_baselines(self) -> None:
        """Load performance baselines from file."""
        if not self.baseline_file.exists():
            logger.warning(f"Baseline file {self.baseline_file} not found, starting fresh")
            return

        try:
            with open(self.baseline_file, 'r') as f:
                baseline_data = json.load(f)

            for test_name, test_data in baseline_data.items():
                self.baselines[test_name] = PerformanceBaseline(
                    test_name=test_name,
                    baseline_data=test_data.get("baseline", {}),
                    tolerance_percent=self.tolerance_percent
                )

            logger.info(f"Loaded {len(self.baselines)} performance baselines")

        except Exception as e:
            logger.error(f"Failed to load baselines: {e}")

    def _save_baselines(self) -> None:
        """Save performance baselines to file."""
        try:
            baseline_data = {}
            for test_name, baseline in self.baselines.items():
                baseline_data[test_name] = {
                    "baseline": baseline.baseline_data,
                    "tolerance_percent": baseline.tolerance_percent,
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                }

            self.baseline_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.baseline_file, 'w') as f:
                json.dump(baseline_data, f, indent=2)

            logger.info(f"Saved {len(self.baselines)} performance baselines")

        except Exception as e:
            logger.error(f"Failed to save baselines: {e}")

    def update_baseline(
        self,
        test_name: str,
        performance_samples: List[Dict[str, Any]]
    ) -> None:
        """Update baseline for a test based on recent performance samples."""

        if len(performance_samples) < self.min_samples:
            logger.warning(f"Insufficient samples for {test_name}: {len(performance_samples)} < {self.min_samples}")
            return

        # Calculate statistical baseline from samples
        durations = [s.get("duration_ms", 0) for s in performance_samples if s.get("duration_ms", 0) > 0]
        memories = [s.get("memory_mb", 0) for s in performance_samples if s.get("memory_mb", 0) > 0]
        cpus = [s.get("cpu_percent", 0) for s in performance_samples if s.get("cpu_percent", 0) > 0]

        baseline_data = {
            "sample_count": len(performance_samples),
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

        if durations:
            baseline_data.update({
                "avg_duration_ms": statistics.mean(durations),
                "p95_duration_ms": statistics.quantiles(durations, n=20)[18] if len(durations) >= 5 else max(durations),
                "std_duration_ms": statistics.stdev(durations) if len(durations) > 1 else 0,
            })

        if memories:
            baseline_data.update({
                "avg_memory_mb": statistics.mean(memories),
                "max_memory_mb": max(memories),
                "std_memory_mb": statistics.stdev(memories) if len(memories) > 1 else 0,
            })

        if cpus:
            baseline_data.update({
                "avg_cpu_percent": statistics.mean(cpus),
                "max_cpu_percent": max(cpus),
                "std_cpu_percent": statistics.stdev(cpus) if len(cpus) > 1 else 0,
            })

        self.baselines[test_name] = PerformanceBaseline(
            test_name=test_name,
            baseline_data=baseline_data,
            tolerance_percent=self.tolerance_percent
        )

        logger.info(f"Updated baseline for {test_name} with {len(performance_samples)} samples")

    def detect_regressions(
        self,
        test_name: str,
        current_performance: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Detect performance regressions for a specific test."""

        if test_name not in self.baselines:
            return {
                "test_name": test_name,
                "error": "No baseline found for test",
                "baseline_available": False,
            }

        baseline = self.baselines[test_name]
        return baseline.compare(current_performance)

    def run_automated_check(
        self,
        test_specs: List[Tuple[str, callable, tuple, dict]]
    ) -> Dict[str, Any]:
        """Run automated regression check on multiple test workloads."""

        profiler = ProfilerSuite()
        memory_analyzer = MemoryAnalyzer()

        results = {
            "check_timestamp": datetime.now(timezone.utc).isoformat(),
            "total_tests": len(test_specs),
            "test_results": [],
            "overall_regression": False,
            "critical_regressions": 0,
            "warning_regressions": 0,
            "improvements": 0,
        }

        for test_name, test_func, args, kwargs in test_specs:
            try:
                # Run the test and profile it
                profiler.profile_block(test_name, test_func, *args, **kwargs)
                snapshot = profiler.latest_snapshot(test_name)
                memory_sample = memory_analyzer.sample()

                # Extract performance metrics
                current_performance = {
                    "duration_ms": snapshot.duration_ms if snapshot else 0,
                    "cpu_percent": snapshot.cpu_percent if snapshot else 0,
                    "memory_mb": memory_sample.rss_mb,
                }

                # Detect regressions
                regression_result = self.detect_regressions(test_name, current_performance)
                regression_result["current_performance"] = current_performance

                results["test_results"].append(regression_result)

                # Update overall statistics
                if regression_result.get("overall_regression"):
                    results["overall_regression"] = True

                    severity = regression_result.get("regression_severity", "none")
                    if severity == "critical":
                        results["critical_regressions"] += 1
                    elif severity == "warning":
                        results["warning_regressions"] += 1

                if regression_result.get("improvements"):
                    results["improvements"] += len(regression_result["improvements"])

            except Exception as e:
                logger.error(f"Failed to run test {test_name}: {e}")
                results["test_results"].append({
                    "test_name": test_name,
                    "error": str(e),
                    "test_failed": True,
                })

        return results

    def save(self) -> None:
        """Save current baselines to disk."""
        self._save_baselines()


def sample_cpu_workload(iterations: int = 10000) -> int:
    """Sample CPU workload for testing."""
    total = 0
    for i in range(iterations):
        total += i * i
    return total


def sample_memory_workload() -> list:
    """Sample memory workload for testing."""
    return [i * j for i in range(500) for j in range(50)]


def main():
    """Main function for standalone regression detection."""

    parser = argparse.ArgumentParser(description="Nova Forge automated performance regression detection")
    parser.add_argument("--baseline-file", type=Path, default="performance_baselines.json",
                       help="Path to performance baselines file")
    parser.add_argument("--tolerance", type=float, default=10.0,
                       help="Regression tolerance percentage (default: 10.0)")
    parser.add_argument("--update-baseline", action="store_true",
                       help="Update baselines with current run results")
    parser.add_argument("--json-output", action="store_true",
                       help="Output results in JSON format")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    # Initialize regression detector
    detector = RegressionDetector(
        baseline_file=args.baseline_file,
        tolerance_percent=args.tolerance
    )

    # Define test workloads
    test_specs = [
        ("cpu_workload", sample_cpu_workload, (15000,), {}),
        ("memory_workload", sample_memory_workload, (), {}),
    ]

    print("Running automated performance regression detection...")
    print(f"Baseline file: {args.baseline_file}")
    print(f"Tolerance: {args.tolerance}%")
    print()

    # Run regression check
    results = detector.run_automated_check(test_specs)

    if args.json_output:
        print(json.dumps(results, indent=2))
    else:
        # Human-readable output
        print(f"Performance Regression Check Results")
        print("=" * 40)
        print(f"Tests run: {results['total_tests']}")
        print(f"Overall regression detected: {'YES' if results['overall_regression'] else 'NO'}")
        print(f"Critical regressions: {results['critical_regressions']}")
        print(f"Warning regressions: {results['warning_regressions']}")
        print(f"Performance improvements: {results['improvements']}")
        print()

        for test_result in results["test_results"]:
            test_name = test_result["test_name"]
            print(f"Test: {test_name}")

            if test_result.get("test_failed"):
                print(f"  [ERROR] {test_result.get('error', 'Unknown error')}")
                continue

            if not test_result.get("baseline_available", True):
                print(f"  [INFO] No baseline available")
                continue

            current_perf = test_result.get("current_performance", {})
            print(f"  Duration: {current_perf.get('duration_ms', 0):.2f}ms")
            print(f"  Memory: {current_perf.get('memory_mb', 0):.2f}MB")
            print(f"  CPU: {current_perf.get('cpu_percent', 0):.1f}%")

            regressions = test_result.get("regressions", [])
            if regressions:
                print(f"  [REGRESSION] {len(regressions)} regression(s) detected:")
                for reg in regressions:
                    print(f"    - {reg['metric']}: {reg['change_percent']:+.1f}% ({reg['severity']})")

            improvements = test_result.get("improvements", [])
            if improvements:
                print(f"  [IMPROVEMENT] {len(improvements)} improvement(s) detected:")
                for imp in improvements:
                    print(f"    - {imp['metric']}: {imp['improvement_percent']:.1f}% faster/smaller")

            print()

    # Update baselines if requested
    if args.update_baseline:
        print("Updating performance baselines...")
        # In a real implementation, you'd collect multiple samples over time
        # For demo purposes, we use the current run as baseline
        for test_result in results["test_results"]:
            if test_result.get("current_performance") and not test_result.get("test_failed"):
                test_name = test_result["test_name"]
                perf_data = test_result["current_performance"]
                detector.update_baseline(test_name, [perf_data])

        detector.save()
        print("Baselines updated successfully")

    # Exit with error code if regressions detected
    if results["overall_regression"]:
        print("Exiting with error due to performance regressions")
        sys.exit(1)
    else:
        print("All performance checks passed")
        sys.exit(0)


if __name__ == "__main__":
    main()