"""Resource Usage Benchmarking Suite for Nova Forge.

This module provides comprehensive resource usage benchmarking to monitor
CPU, memory, disk, and network utilization under various load conditions.
"""

from __future__ import annotations

import asyncio
import json
import logging
import psutil
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Callable
from uuid import uuid4

import httpx
import pytest
from faker import Faker

from backend.forge_orchestrator.profiling import ProfilerSuite


@dataclass
class ResourceSnapshot:
    """Single resource usage snapshot."""

    timestamp: datetime
    cpu_percent: float
    cpu_count: int
    memory_percent: float
    memory_used_mb: float
    memory_available_mb: float
    disk_read_mb: float
    disk_write_mb: float
    disk_usage_percent: float
    network_sent_mb: float
    network_recv_mb: float
    active_connections: int
    process_count: int
    load_average: Tuple[float, float, float] = (0.0, 0.0, 0.0)  # 1, 5, 15 min averages


@dataclass
class ResourceBaseline:
    """Baseline resource usage measurements."""

    operation: str
    timestamp: datetime
    idle_cpu_percent: float
    idle_memory_percent: float
    peak_cpu_percent: float
    peak_memory_percent: float
    average_cpu_percent: float
    average_memory_percent: float
    max_disk_io_mbps: float
    max_network_io_mbps: float
    duration_seconds: float
    environment: str = "test"


@dataclass
class ResourceBenchmarkResult:
    """Results of resource usage benchmarking."""

    benchmark_id: str
    operation: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float

    # CPU metrics
    idle_cpu_percent: float = 0.0
    peak_cpu_percent: float = 0.0
    average_cpu_percent: float = 0.0
    cpu_95th_percentile: float = 0.0
    cpu_efficiency: float = 0.0  # Work done per CPU unit

    # Memory metrics
    idle_memory_percent: float = 0.0
    peak_memory_percent: float = 0.0
    average_memory_percent: float = 0.0
    memory_95th_percentile: float = 0.0
    memory_growth_rate_mb_per_min: float = 0.0

    # Disk I/O metrics
    total_disk_read_mb: float = 0.0
    total_disk_write_mb: float = 0.0
    peak_disk_read_mbps: float = 0.0
    peak_disk_write_mbps: float = 0.0
    average_disk_io_mbps: float = 0.0

    # Network I/O metrics
    total_network_sent_mb: float = 0.0
    total_network_recv_mb: float = 0.0
    peak_network_sent_mbps: float = 0.0
    peak_network_recv_mbps: float = 0.0
    average_network_io_mbps: float = 0.0

    # System metrics
    peak_active_connections: int = 0
    peak_process_count: int = 0
    system_stability_score: float = 1.0  # 0-1 score based on resource stability

    # Detailed data
    snapshots: List[ResourceSnapshot] = field(default_factory=list)
    resource_alerts: List[str] = field(default_factory=list)

    # Baseline comparison
    baseline: Optional[ResourceBaseline] = None
    resource_regression: bool = False
    efficiency_degradation: float = 0.0


class ResourceUsageBenchmarker:
    """Comprehensive resource usage benchmarking framework."""

    def __init__(
        self,
        baseline_file: Optional[Path] = None,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize resource usage benchmarker."""
        self.baseline_file = baseline_file or Path("resource_baselines.json")
        self.logger = logger or logging.getLogger("nova_forge.resource_benchmark")
        self.profiler = ProfilerSuite()

        # Resource monitoring configuration
        self.monitoring_interval = 1.0  # seconds
        self.alert_thresholds = {
            "cpu_critical": 90.0,
            "cpu_warning": 75.0,
            "memory_critical": 85.0,
            "memory_warning": 70.0,
            "disk_io_warning": 100.0,  # MB/s
            "network_io_warning": 50.0,  # MB/s
        }

        # Load existing baselines
        self.baselines: Dict[str, ResourceBaseline] = self._load_baselines()

        # Get initial system state
        self.initial_snapshot = self._take_resource_snapshot()

    def _load_baselines(self) -> Dict[str, ResourceBaseline]:
        """Load resource usage baselines."""
        baselines = {}

        if self.baseline_file.exists():
            try:
                with open(self.baseline_file, 'r') as f:
                    data = json.load(f)

                for operation, baseline_data in data.items():
                    baselines[operation] = ResourceBaseline(
                        operation=baseline_data["operation"],
                        timestamp=datetime.fromisoformat(baseline_data["timestamp"]),
                        idle_cpu_percent=baseline_data["idle_cpu_percent"],
                        idle_memory_percent=baseline_data["idle_memory_percent"],
                        peak_cpu_percent=baseline_data["peak_cpu_percent"],
                        peak_memory_percent=baseline_data["peak_memory_percent"],
                        average_cpu_percent=baseline_data["average_cpu_percent"],
                        average_memory_percent=baseline_data["average_memory_percent"],
                        max_disk_io_mbps=baseline_data["max_disk_io_mbps"],
                        max_network_io_mbps=baseline_data["max_network_io_mbps"],
                        duration_seconds=baseline_data["duration_seconds"],
                        environment=baseline_data.get("environment", "test")
                    )

                self.logger.info("Loaded %d resource baselines", len(baselines))

            except Exception as e:
                self.logger.warning("Failed to load resource baselines: %s", e)

        return baselines

    def _save_baselines(self) -> None:
        """Save resource usage baselines."""
        try:
            data = {}
            for operation, baseline in self.baselines.items():
                data[operation] = {
                    "operation": baseline.operation,
                    "timestamp": baseline.timestamp.isoformat(),
                    "idle_cpu_percent": baseline.idle_cpu_percent,
                    "idle_memory_percent": baseline.idle_memory_percent,
                    "peak_cpu_percent": baseline.peak_cpu_percent,
                    "peak_memory_percent": baseline.peak_memory_percent,
                    "average_cpu_percent": baseline.average_cpu_percent,
                    "average_memory_percent": baseline.average_memory_percent,
                    "max_disk_io_mbps": baseline.max_disk_io_mbps,
                    "max_network_io_mbps": baseline.max_network_io_mbps,
                    "duration_seconds": baseline.duration_seconds,
                    "environment": baseline.environment
                }

            with open(self.baseline_file, 'w') as f:
                json.dump(data, f, indent=2)

            self.logger.info("Saved %d resource baselines", len(data))

        except Exception as e:
            self.logger.error("Failed to save resource baselines: %s", e)

    def _take_resource_snapshot(self) -> ResourceSnapshot:
        """Take a snapshot of current resource usage."""
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=None)
            cpu_count = psutil.cpu_count()

            # Memory metrics
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used_mb = memory.used / 1024 / 1024
            memory_available_mb = memory.available / 1024 / 1024

            # Disk I/O metrics
            disk_io = psutil.disk_io_counters()
            disk_read_mb = disk_io.read_bytes / 1024 / 1024 if disk_io else 0
            disk_write_mb = disk_io.write_bytes / 1024 / 1024 if disk_io else 0

            # Disk usage
            disk_usage = psutil.disk_usage('/')
            disk_usage_percent = (disk_usage.used / disk_usage.total) * 100

            # Network I/O metrics
            network_io = psutil.net_io_counters()
            network_sent_mb = network_io.bytes_sent / 1024 / 1024 if network_io else 0
            network_recv_mb = network_io.bytes_recv / 1024 / 1024 if network_io else 0

            # System metrics
            active_connections = len(psutil.net_connections())
            process_count = len(psutil.pids())

            # Load average (Unix-like systems)
            try:
                load_average = psutil.getloadavg()
            except (AttributeError, OSError):
                load_average = (0.0, 0.0, 0.0)

            return ResourceSnapshot(
                timestamp=datetime.now(timezone.utc),
                cpu_percent=cpu_percent,
                cpu_count=cpu_count,
                memory_percent=memory_percent,
                memory_used_mb=memory_used_mb,
                memory_available_mb=memory_available_mb,
                disk_read_mb=disk_read_mb,
                disk_write_mb=disk_write_mb,
                disk_usage_percent=disk_usage_percent,
                network_sent_mb=network_sent_mb,
                network_recv_mb=network_recv_mb,
                active_connections=active_connections,
                process_count=process_count,
                load_average=load_average
            )

        except Exception as e:
            self.logger.error("Failed to take resource snapshot: %s", e)
            return ResourceSnapshot(
                timestamp=datetime.now(timezone.utc),
                cpu_percent=0.0,
                cpu_count=1,
                memory_percent=0.0,
                memory_used_mb=0.0,
                memory_available_mb=0.0,
                disk_read_mb=0.0,
                disk_write_mb=0.0,
                disk_usage_percent=0.0,
                network_sent_mb=0.0,
                network_recv_mb=0.0,
                active_connections=0,
                process_count=0
            )

    async def benchmark_resource_usage(
        self,
        operation_name: str,
        workload_func: Callable,
        duration_seconds: int = 120,
        monitoring_interval: float = 1.0,
        update_baseline: bool = False
    ) -> ResourceBenchmarkResult:
        """Benchmark resource usage during a workload."""

        benchmark_id = str(uuid4())
        start_time = datetime.now(timezone.utc)

        self.logger.info(
            "Starting resource usage benchmark: %s (duration: %ds)",
            operation_name, duration_seconds
        )

        result = ResourceBenchmarkResult(
            benchmark_id=benchmark_id,
            operation=operation_name,
            start_time=start_time,
            end_time=start_time,  # Will be updated
            duration_seconds=duration_seconds
        )

        # Take initial snapshot
        initial_snapshot = self._take_resource_snapshot()
        result.idle_cpu_percent = initial_snapshot.cpu_percent
        result.idle_memory_percent = initial_snapshot.memory_percent

        # Start resource monitoring
        monitor_task = asyncio.create_task(
            self._monitor_resources(result, monitoring_interval)
        )

        # Start workload
        workload_task = asyncio.create_task(workload_func())

        try:
            # Wait for workload to complete or timeout
            await asyncio.wait_for(workload_task, timeout=duration_seconds + 30)

        except asyncio.TimeoutError:
            self.logger.warning("Workload timed out, cancelling...")
            workload_task.cancel()

        except Exception as e:
            self.logger.error("Workload failed: %s", e)

        finally:
            # Stop monitoring
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass

        result.end_time = datetime.now(timezone.utc)
        result.duration_seconds = (result.end_time - result.start_time).total_seconds()

        # Analyze results
        self._analyze_resource_results(result)

        # Compare with baseline
        if operation_name in self.baselines:
            result.baseline = self.baselines[operation_name]
            self._detect_resource_regression(result)

        # Update baseline if requested
        if update_baseline:
            self._update_resource_baseline(result)

        self.logger.info(
            "Resource benchmark completed: %s - Peak CPU: %.1f%%, Peak Memory: %.1f%%",
            operation_name, result.peak_cpu_percent, result.peak_memory_percent
        )

        return result

    async def _monitor_resources(
        self,
        result: ResourceBenchmarkResult,
        interval: float
    ) -> None:
        """Monitor resource usage during benchmark."""

        previous_snapshot = None

        while True:
            try:
                snapshot = self._take_resource_snapshot()
                result.snapshots.append(snapshot)

                # Check for resource alerts
                self._check_resource_alerts(snapshot, result)

                # Calculate deltas if we have a previous snapshot
                if previous_snapshot:
                    self._calculate_resource_deltas(previous_snapshot, snapshot, result, interval)

                previous_snapshot = snapshot
                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Resource monitoring error: %s", e)
                await asyncio.sleep(interval)

    def _check_resource_alerts(
        self,
        snapshot: ResourceSnapshot,
        result: ResourceBenchmarkResult
    ) -> None:
        """Check for resource usage alerts."""

        alerts = []

        # CPU alerts
        if snapshot.cpu_percent >= self.alert_thresholds["cpu_critical"]:
            alerts.append(f"CRITICAL: CPU usage at {snapshot.cpu_percent:.1f}%")
        elif snapshot.cpu_percent >= self.alert_thresholds["cpu_warning"]:
            alerts.append(f"WARNING: CPU usage at {snapshot.cpu_percent:.1f}%")

        # Memory alerts
        if snapshot.memory_percent >= self.alert_thresholds["memory_critical"]:
            alerts.append(f"CRITICAL: Memory usage at {snapshot.memory_percent:.1f}%")
        elif snapshot.memory_percent >= self.alert_thresholds["memory_warning"]:
            alerts.append(f"WARNING: Memory usage at {snapshot.memory_percent:.1f}%")

        for alert in alerts:
            if alert not in result.resource_alerts:
                result.resource_alerts.append(alert)
                self.logger.warning(alert)

    def _calculate_resource_deltas(
        self,
        previous: ResourceSnapshot,
        current: ResourceSnapshot,
        result: ResourceBenchmarkResult,
        interval: float
    ) -> None:
        """Calculate resource usage deltas and rates."""

        # Disk I/O rates
        disk_read_delta = current.disk_read_mb - previous.disk_read_mb
        disk_write_delta = current.disk_write_mb - previous.disk_write_mb
        disk_read_mbps = disk_read_delta / interval
        disk_write_mbps = disk_write_delta / interval

        result.peak_disk_read_mbps = max(result.peak_disk_read_mbps, disk_read_mbps)
        result.peak_disk_write_mbps = max(result.peak_disk_write_mbps, disk_write_mbps)

        # Network I/O rates
        network_sent_delta = current.network_sent_mb - previous.network_sent_mb
        network_recv_delta = current.network_recv_mb - previous.network_recv_mb
        network_sent_mbps = network_sent_delta / interval
        network_recv_mbps = network_recv_delta / interval

        result.peak_network_sent_mbps = max(result.peak_network_sent_mbps, network_sent_mbps)
        result.peak_network_recv_mbps = max(result.peak_network_recv_mbps, network_recv_mbps)

        # Check I/O alerts
        total_disk_io_mbps = disk_read_mbps + disk_write_mbps
        total_network_io_mbps = network_sent_mbps + network_recv_mbps

        if total_disk_io_mbps > self.alert_thresholds["disk_io_warning"]:
            alert = f"HIGH DISK I/O: {total_disk_io_mbps:.1f} MB/s"
            if alert not in result.resource_alerts:
                result.resource_alerts.append(alert)

        if total_network_io_mbps > self.alert_thresholds["network_io_warning"]:
            alert = f"HIGH NETWORK I/O: {total_network_io_mbps:.1f} MB/s"
            if alert not in result.resource_alerts:
                result.resource_alerts.append(alert)

    def _analyze_resource_results(self, result: ResourceBenchmarkResult) -> None:
        """Analyze resource benchmark results."""

        if not result.snapshots:
            return

        # CPU analysis
        cpu_values = [s.cpu_percent for s in result.snapshots]
        result.peak_cpu_percent = max(cpu_values)
        result.average_cpu_percent = statistics.mean(cpu_values)
        result.cpu_95th_percentile = sorted(cpu_values)[int(0.95 * len(cpu_values))]

        # Memory analysis
        memory_values = [s.memory_percent for s in result.snapshots]
        result.peak_memory_percent = max(memory_values)
        result.average_memory_percent = statistics.mean(memory_values)
        result.memory_95th_percentile = sorted(memory_values)[int(0.95 * len(memory_values))]

        # Memory growth rate
        if len(result.snapshots) > 1:
            first_memory_mb = result.snapshots[0].memory_used_mb
            last_memory_mb = result.snapshots[-1].memory_used_mb
            memory_growth_mb = last_memory_mb - first_memory_mb
            result.memory_growth_rate_mb_per_min = (memory_growth_mb / result.duration_seconds) * 60

        # Disk I/O totals
        if result.snapshots:
            first_snapshot = result.snapshots[0]
            last_snapshot = result.snapshots[-1]
            result.total_disk_read_mb = last_snapshot.disk_read_mb - first_snapshot.disk_read_mb
            result.total_disk_write_mb = last_snapshot.disk_write_mb - first_snapshot.disk_write_mb

        # Network I/O totals
        if result.snapshots:
            result.total_network_sent_mb = last_snapshot.network_sent_mb - first_snapshot.network_sent_mb
            result.total_network_recv_mb = last_snapshot.network_recv_mb - first_snapshot.network_recv_mb

        # System metrics
        result.peak_active_connections = max(s.active_connections for s in result.snapshots)
        result.peak_process_count = max(s.process_count for s in result.snapshots)

        # Average I/O rates
        if result.duration_seconds > 0:
            total_disk_io_mb = result.total_disk_read_mb + result.total_disk_write_mb
            total_network_io_mb = result.total_network_sent_mb + result.total_network_recv_mb
            result.average_disk_io_mbps = total_disk_io_mb / result.duration_seconds
            result.average_network_io_mbps = total_network_io_mb / result.duration_seconds

        # System stability score (based on resource variance)
        cpu_variance = statistics.variance(cpu_values) if len(cpu_values) > 1 else 0
        memory_variance = statistics.variance(memory_values) if len(memory_values) > 1 else 0

        # Lower variance = higher stability
        max_cpu_variance = 100.0  # Arbitrary scale
        max_memory_variance = 100.0
        cpu_stability = max(0, 1 - (cpu_variance / max_cpu_variance))
        memory_stability = max(0, 1 - (memory_variance / max_memory_variance))
        result.system_stability_score = (cpu_stability + memory_stability) / 2

    def _detect_resource_regression(self, result: ResourceBenchmarkResult) -> None:
        """Detect resource usage regression compared to baseline."""
        if not result.baseline:
            return

        baseline = result.baseline

        # Calculate efficiency degradation
        cpu_degradation = ((result.average_cpu_percent - baseline.average_cpu_percent) /
                          baseline.average_cpu_percent * 100)
        memory_degradation = ((result.average_memory_percent - baseline.average_memory_percent) /
                             baseline.average_memory_percent * 100)

        result.efficiency_degradation = max(cpu_degradation, memory_degradation)

        # Regression thresholds
        regression_threshold = 25.0  # 25% increase in resource usage

        if (cpu_degradation > regression_threshold or
            memory_degradation > regression_threshold):
            result.resource_regression = True
            self.logger.warning(
                "Resource regression detected for %s: CPU +%.1f%%, Memory +%.1f%%",
                result.operation, cpu_degradation, memory_degradation
            )

    def _update_resource_baseline(self, result: ResourceBenchmarkResult) -> None:
        """Update resource baseline with new measurements."""
        baseline = ResourceBaseline(
            operation=result.operation,
            timestamp=result.end_time,
            idle_cpu_percent=result.idle_cpu_percent,
            idle_memory_percent=result.idle_memory_percent,
            peak_cpu_percent=result.peak_cpu_percent,
            peak_memory_percent=result.peak_memory_percent,
            average_cpu_percent=result.average_cpu_percent,
            average_memory_percent=result.average_memory_percent,
            max_disk_io_mbps=max(result.peak_disk_read_mbps, result.peak_disk_write_mbps),
            max_network_io_mbps=max(result.peak_network_sent_mbps, result.peak_network_recv_mbps),
            duration_seconds=result.duration_seconds
        )

        self.baselines[result.operation] = baseline
        self._save_baselines()

        self.logger.info("Updated resource baseline for %s", result.operation)

    # Predefined resource benchmark workloads

    async def benchmark_idle_resources(self, duration: int = 60) -> ResourceBenchmarkResult:
        """Benchmark resource usage during idle state."""

        async def idle_workload():
            # Just wait - measure baseline resource usage
            await asyncio.sleep(duration)

        return await self.benchmark_resource_usage(
            "idle_resources",
            idle_workload,
            duration
        )

    async def benchmark_cpu_intensive_workload(self, duration: int = 60) -> ResourceBenchmarkResult:
        """Benchmark resource usage during CPU-intensive operations."""

        async def cpu_intensive_workload():
            import math

            def cpu_work():
                # CPU-intensive computation
                result = 0
                for i in range(1000000):
                    result += math.sqrt(i) * math.sin(i) * math.cos(i)
                return result

            # Run CPU work in thread pool to avoid blocking event loop
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=psutil.cpu_count()) as executor:
                tasks = []
                end_time = time.time() + duration

                while time.time() < end_time:
                    # Submit CPU work to all cores
                    for _ in range(psutil.cpu_count()):
                        task = executor.submit(cpu_work)
                        tasks.append(task)

                    # Wait a bit before next batch
                    await asyncio.sleep(1.0)

                # Wait for completion
                for task in tasks:
                    try:
                        task.result(timeout=5.0)
                    except:
                        pass

        return await self.benchmark_resource_usage(
            "cpu_intensive_workload",
            cpu_intensive_workload,
            duration
        )

    async def benchmark_memory_intensive_workload(self, duration: int = 60) -> ResourceBenchmarkResult:
        """Benchmark resource usage during memory-intensive operations."""

        async def memory_intensive_workload():
            data_structures = []
            chunk_size = 10 * 1024 * 1024  # 10MB chunks
            end_time = time.time() + duration

            try:
                while time.time() < end_time:
                    # Allocate memory in chunks
                    chunk = bytearray(chunk_size)
                    # Fill with data to ensure allocation
                    for i in range(0, len(chunk), 1024):
                        chunk[i:i+4] = b'test'
                    data_structures.append(chunk)

                    await asyncio.sleep(0.5)

            except MemoryError:
                self.logger.warning("Memory allocation limit reached")

            finally:
                # Clean up
                del data_structures

        return await self.benchmark_resource_usage(
            "memory_intensive_workload",
            memory_intensive_workload,
            duration
        )

    async def benchmark_io_intensive_workload(self, duration: int = 60) -> ResourceBenchmarkResult:
        """Benchmark resource usage during I/O-intensive operations."""

        async def io_intensive_workload():
            import tempfile
            import os

            temp_files = []
            end_time = time.time() + duration

            try:
                while time.time() < end_time:
                    # Create temporary file and write data
                    with tempfile.NamedTemporaryFile(delete=False) as f:
                        temp_files.append(f.name)
                        # Write 1MB of data
                        data = b'x' * (1024 * 1024)
                        f.write(data)
                        f.flush()
                        os.fsync(f.fileno())  # Force disk write

                    await asyncio.sleep(0.1)

            finally:
                # Clean up temporary files
                for filename in temp_files:
                    try:
                        os.unlink(filename)
                    except:
                        pass

        return await self.benchmark_resource_usage(
            "io_intensive_workload",
            io_intensive_workload,
            duration
        )

    async def run_comprehensive_resource_benchmark(
        self,
        update_baselines: bool = False
    ) -> Dict[str, ResourceBenchmarkResult]:
        """Run comprehensive resource usage benchmarks."""

        self.logger.info("Starting comprehensive resource usage benchmark suite")
        start_time = time.time()

        results = {}

        # Define resource benchmarks
        benchmarks = [
            ("idle", self.benchmark_idle_resources, 30),
            ("cpu_intensive", self.benchmark_cpu_intensive_workload, 30),
            ("memory_intensive", self.benchmark_memory_intensive_workload, 30),
            ("io_intensive", self.benchmark_io_intensive_workload, 30),
        ]

        for operation_name, benchmark_func, duration in benchmarks:
            try:
                self.logger.info("Running resource benchmark: %s", operation_name)
                result = await benchmark_func(duration)
                results[operation_name] = result

                # Allow system to settle between benchmarks
                await asyncio.sleep(10.0)

            except Exception as e:
                self.logger.error("Resource benchmark %s failed: %s", operation_name, e)

        total_time = time.time() - start_time
        self.logger.info(
            "Completed comprehensive resource benchmark in %.1f seconds",
            total_time
        )

        return results


# Pytest test functions

@pytest.mark.asyncio
async def test_resource_idle_benchmark():
    """Test idle resource usage benchmark."""
    benchmarker = ResourceUsageBenchmarker()
    result = await benchmarker.benchmark_idle_resources(duration=10)

    assert len(result.snapshots) > 0, "No resource snapshots captured"
    assert result.duration_seconds > 0, "Invalid test duration"
    assert result.peak_cpu_percent >= 0, "Invalid CPU measurement"
    assert result.peak_memory_percent >= 0, "Invalid memory measurement"

@pytest.mark.asyncio
async def test_resource_cpu_intensive_benchmark():
    """Test CPU-intensive workload resource benchmark."""
    benchmarker = ResourceUsageBenchmarker()
    result = await benchmarker.benchmark_cpu_intensive_workload(duration=10)

    assert len(result.snapshots) > 0, "No resource snapshots captured"
    assert result.peak_cpu_percent > result.idle_cpu_percent, "CPU usage did not increase"
    assert result.average_cpu_percent > 0, "No CPU usage measured"

@pytest.mark.asyncio
@pytest.mark.slow
async def test_comprehensive_resource_benchmark():
    """Test comprehensive resource benchmark suite."""
    benchmarker = ResourceUsageBenchmarker()
    results = await benchmarker.run_comprehensive_resource_benchmark()

    assert len(results) >= 2, "Insufficient resource benchmarks completed"

    for operation, result in results.items():
        assert len(result.snapshots) > 0, f"No snapshots for {operation}"
        assert result.duration_seconds > 0, f"Invalid duration for {operation}"


if __name__ == "__main__":
    """Run resource usage benchmarks directly."""
    import asyncio

    async def main():
        benchmarker = ResourceUsageBenchmarker()

        print("Running resource usage benchmarks...")

        # Test idle resources
        print("\n=== Idle Resource Usage ===")
        result = await benchmarker.benchmark_idle_resources(duration=10)
        print(f"Idle CPU: {result.idle_cpu_percent:.1f}%")
        print(f"Idle Memory: {result.idle_memory_percent:.1f}%")
        print(f"System Stability: {result.system_stability_score:.2f}")

        # Test CPU intensive workload
        print("\n=== CPU Intensive Workload ===")
        result = await benchmarker.benchmark_cpu_intensive_workload(duration=15)
        print(f"Peak CPU: {result.peak_cpu_percent:.1f}%")
        print(f"Average CPU: {result.average_cpu_percent:.1f}%")
        print(f"Peak Memory: {result.peak_memory_percent:.1f}%")
        print(f"Resource Alerts: {len(result.resource_alerts)}")

    asyncio.run(main())