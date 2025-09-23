"""
Resource Tracker for Nova Forge Performance Monitoring

This module tracks system resource utilization including CPU, memory,
and other resource metrics for performance regression detection.
"""

import logging
import psutil
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import threading
from collections import deque

from ..regression_detector import PerformanceMetric, RegressionType


@dataclass
class ResourceMetrics:
    """System resource utilization metrics."""
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_available_mb: float
    disk_read_mb_per_sec: float
    disk_write_mb_per_sec: float
    network_bytes_sent_per_sec: float
    network_bytes_recv_per_sec: float
    process_count: int
    load_average: List[float]
    timestamp: str


class ResourceTracker:
    """
    Tracks system resource utilization metrics.

    Monitors CPU, memory, disk I/O, network I/O, and other system
    resources to detect performance regressions and resource bottlenecks.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the resource tracker."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Resource tracking
        self._metrics_history = deque(maxlen=self.config["max_history_points"])
        self._last_disk_io = None
        self._last_network_io = None
        self._last_measurement_time = None

        self._lock = threading.Lock()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "measurement_interval_seconds": 5,
            "max_history_points": 720,  # 1 hour at 5-second intervals
            "cpu_threshold_percent": 80,
            "memory_threshold_percent": 85,
            "disk_io_threshold_mb_per_sec": 100,
            "network_threshold_mb_per_sec": 50
        }

    def collect_metrics(self) -> ResourceMetrics:
        """Collect current system resource metrics."""
        try:
            current_time = time.time()

            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=None)

            # Memory metrics
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used_mb = memory.used / (1024 * 1024)
            memory_available_mb = memory.available / (1024 * 1024)

            # Disk I/O metrics
            disk_read_rate, disk_write_rate = self._calculate_disk_io_rates(current_time)

            # Network I/O metrics
            network_sent_rate, network_recv_rate = self._calculate_network_io_rates(current_time)

            # Process count
            process_count = len(psutil.pids())

            # Load average (Unix systems)
            try:
                load_average = list(psutil.getloadavg()) if hasattr(psutil, 'getloadavg') else [0.0, 0.0, 0.0]
            except (OSError, AttributeError):
                load_average = [0.0, 0.0, 0.0]

            metrics = ResourceMetrics(
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                memory_used_mb=memory_used_mb,
                memory_available_mb=memory_available_mb,
                disk_read_mb_per_sec=disk_read_rate,
                disk_write_mb_per_sec=disk_write_rate,
                network_bytes_sent_per_sec=network_sent_rate,
                network_bytes_recv_per_sec=network_recv_rate,
                process_count=process_count,
                load_average=load_average,
                timestamp=datetime.utcnow().isoformat()
            )

            with self._lock:
                self._metrics_history.append(metrics)

            return metrics

        except Exception as e:
            self.logger.error(f"Error collecting resource metrics: {e}")
            return ResourceMetrics(
                cpu_percent=0.0,
                memory_percent=0.0,
                memory_used_mb=0.0,
                memory_available_mb=0.0,
                disk_read_mb_per_sec=0.0,
                disk_write_mb_per_sec=0.0,
                network_bytes_sent_per_sec=0.0,
                network_bytes_recv_per_sec=0.0,
                process_count=0,
                load_average=[0.0, 0.0, 0.0],
                timestamp=datetime.utcnow().isoformat()
            )

    def _calculate_disk_io_rates(self, current_time: float) -> tuple[float, float]:
        """Calculate disk I/O rates in MB/s."""
        try:
            current_disk_io = psutil.disk_io_counters()
            if not current_disk_io:
                return 0.0, 0.0

            if self._last_disk_io and self._last_measurement_time:
                time_delta = current_time - self._last_measurement_time

                if time_delta > 0:
                    read_bytes_delta = current_disk_io.read_bytes - self._last_disk_io.read_bytes
                    write_bytes_delta = current_disk_io.write_bytes - self._last_disk_io.write_bytes

                    read_rate = (read_bytes_delta / time_delta) / (1024 * 1024)  # MB/s
                    write_rate = (write_bytes_delta / time_delta) / (1024 * 1024)  # MB/s

                    self._last_disk_io = current_disk_io
                    self._last_measurement_time = current_time

                    return max(0, read_rate), max(0, write_rate)

            self._last_disk_io = current_disk_io
            self._last_measurement_time = current_time
            return 0.0, 0.0

        except Exception as e:
            self.logger.error(f"Error calculating disk I/O rates: {e}")
            return 0.0, 0.0

    def _calculate_network_io_rates(self, current_time: float) -> tuple[float, float]:
        """Calculate network I/O rates in bytes/s."""
        try:
            current_network_io = psutil.net_io_counters()
            if not current_network_io:
                return 0.0, 0.0

            if self._last_network_io and self._last_measurement_time:
                time_delta = current_time - self._last_measurement_time

                if time_delta > 0:
                    sent_bytes_delta = current_network_io.bytes_sent - self._last_network_io.bytes_sent
                    recv_bytes_delta = current_network_io.bytes_recv - self._last_network_io.bytes_recv

                    sent_rate = sent_bytes_delta / time_delta  # bytes/s
                    recv_rate = recv_bytes_delta / time_delta  # bytes/s

                    self._last_network_io = current_network_io

                    return max(0, sent_rate), max(0, recv_rate)

            self._last_network_io = current_network_io
            return 0.0, 0.0

        except Exception as e:
            self.logger.error(f"Error calculating network I/O rates: {e}")
            return 0.0, 0.0

    def get_current_metrics(self) -> Optional[ResourceMetrics]:
        """Get the most recent resource metrics."""
        with self._lock:
            if self._metrics_history:
                return self._metrics_history[-1]
        return None

    def get_metrics_history(self, minutes: int = 60) -> List[ResourceMetrics]:
        """Get resource metrics history for the specified duration."""
        cutoff_time = datetime.utcnow().timestamp() - (minutes * 60)

        with self._lock:
            return [
                metrics for metrics in self._metrics_history
                if datetime.fromisoformat(metrics.timestamp).timestamp() >= cutoff_time
            ]

    def generate_performance_metrics(self) -> List[PerformanceMetric]:
        """Generate PerformanceMetric objects for regression detection."""
        current_metrics = self.get_current_metrics()
        if not current_metrics:
            return []

        metrics = []

        # CPU utilization
        metrics.append(PerformanceMetric(
            metric_name="system_cpu_percent",
            metric_type=RegressionType.CPU_USAGE,
            value=current_metrics.cpu_percent,
            unit="percent",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "cpu_utilization"}
        ))

        # Memory utilization
        metrics.append(PerformanceMetric(
            metric_name="system_memory_percent",
            metric_type=RegressionType.MEMORY_USAGE,
            value=current_metrics.memory_percent,
            unit="percent",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "memory_utilization"}
        ))

        # Memory used (absolute)
        metrics.append(PerformanceMetric(
            metric_name="system_memory_used_mb",
            metric_type=RegressionType.MEMORY_USAGE,
            value=current_metrics.memory_used_mb,
            unit="MB",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "memory_absolute"}
        ))

        # Disk I/O
        metrics.append(PerformanceMetric(
            metric_name="system_disk_read_mb_per_sec",
            metric_type=RegressionType.RESOURCE_UTILIZATION,
            value=current_metrics.disk_read_mb_per_sec,
            unit="MB/s",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "disk_read"}
        ))

        metrics.append(PerformanceMetric(
            metric_name="system_disk_write_mb_per_sec",
            metric_type=RegressionType.RESOURCE_UTILIZATION,
            value=current_metrics.disk_write_mb_per_sec,
            unit="MB/s",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "disk_write"}
        ))

        # Network I/O
        metrics.append(PerformanceMetric(
            metric_name="system_network_sent_bytes_per_sec",
            metric_type=RegressionType.RESOURCE_UTILIZATION,
            value=current_metrics.network_bytes_sent_per_sec,
            unit="bytes/s",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "network_sent"}
        ))

        metrics.append(PerformanceMetric(
            metric_name="system_network_recv_bytes_per_sec",
            metric_type=RegressionType.RESOURCE_UTILIZATION,
            value=current_metrics.network_bytes_recv_per_sec,
            unit="bytes/s",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "network_received"}
        ))

        # Process count
        metrics.append(PerformanceMetric(
            metric_name="system_process_count",
            metric_type=RegressionType.RESOURCE_UTILIZATION,
            value=current_metrics.process_count,
            unit="count",
            timestamp=current_metrics.timestamp,
            context={"metric_type": "process_count"}
        ))

        # Load average (1-minute)
        if current_metrics.load_average and len(current_metrics.load_average) > 0:
            metrics.append(PerformanceMetric(
                metric_name="system_load_average_1min",
                metric_type=RegressionType.RESOURCE_UTILIZATION,
                value=current_metrics.load_average[0],
                unit="load",
                timestamp=current_metrics.timestamp,
                context={"metric_type": "load_average", "period": "1min"}
            ))

        return metrics

    def detect_resource_anomalies(self) -> List[Dict[str, Any]]:
        """Detect resource utilization anomalies."""
        anomalies = []
        current_metrics = self.get_current_metrics()

        if not current_metrics:
            return anomalies

        # CPU threshold check
        if current_metrics.cpu_percent > self.config["cpu_threshold_percent"]:
            anomalies.append({
                "type": "high_cpu_usage",
                "severity": "warning",
                "message": f"High CPU usage: {current_metrics.cpu_percent:.1f}%",
                "threshold": self.config["cpu_threshold_percent"],
                "actual_value": current_metrics.cpu_percent
            })

        # Memory threshold check
        if current_metrics.memory_percent > self.config["memory_threshold_percent"]:
            anomalies.append({
                "type": "high_memory_usage",
                "severity": "warning",
                "message": f"High memory usage: {current_metrics.memory_percent:.1f}%",
                "threshold": self.config["memory_threshold_percent"],
                "actual_value": current_metrics.memory_percent
            })

        # Disk I/O threshold check
        total_disk_io = current_metrics.disk_read_mb_per_sec + current_metrics.disk_write_mb_per_sec
        if total_disk_io > self.config["disk_io_threshold_mb_per_sec"]:
            anomalies.append({
                "type": "high_disk_io",
                "severity": "info",
                "message": f"High disk I/O: {total_disk_io:.1f} MB/s",
                "threshold": self.config["disk_io_threshold_mb_per_sec"],
                "actual_value": total_disk_io
            })

        # Network I/O threshold check
        total_network_io = (current_metrics.network_bytes_sent_per_sec +
                          current_metrics.network_bytes_recv_per_sec) / (1024 * 1024)  # Convert to MB/s
        if total_network_io > self.config["network_threshold_mb_per_sec"]:
            anomalies.append({
                "type": "high_network_io",
                "severity": "info",
                "message": f"High network I/O: {total_network_io:.1f} MB/s",
                "threshold": self.config["network_threshold_mb_per_sec"],
                "actual_value": total_network_io
            })

        return anomalies

    def get_resource_summary(self) -> Dict[str, Any]:
        """Get comprehensive resource utilization summary."""
        current_metrics = self.get_current_metrics()
        if not current_metrics:
            return {"error": "No resource metrics available"}

        # Get historical data for trends
        history = self.get_metrics_history(minutes=30)

        # Calculate averages over the last 30 minutes
        if history:
            avg_cpu = sum(m.cpu_percent for m in history) / len(history)
            avg_memory = sum(m.memory_percent for m in history) / len(history)
            avg_disk_read = sum(m.disk_read_mb_per_sec for m in history) / len(history)
            avg_disk_write = sum(m.disk_write_mb_per_sec for m in history) / len(history)
        else:
            avg_cpu = current_metrics.cpu_percent
            avg_memory = current_metrics.memory_percent
            avg_disk_read = current_metrics.disk_read_mb_per_sec
            avg_disk_write = current_metrics.disk_write_mb_per_sec

        anomalies = self.detect_resource_anomalies()

        return {
            "timestamp": current_metrics.timestamp,
            "current": {
                "cpu_percent": current_metrics.cpu_percent,
                "memory_percent": current_metrics.memory_percent,
                "memory_used_mb": current_metrics.memory_used_mb,
                "memory_available_mb": current_metrics.memory_available_mb,
                "disk_read_mb_per_sec": current_metrics.disk_read_mb_per_sec,
                "disk_write_mb_per_sec": current_metrics.disk_write_mb_per_sec,
                "network_sent_bytes_per_sec": current_metrics.network_bytes_sent_per_sec,
                "network_recv_bytes_per_sec": current_metrics.network_bytes_recv_per_sec,
                "process_count": current_metrics.process_count,
                "load_average": current_metrics.load_average
            },
            "averages_30min": {
                "cpu_percent": avg_cpu,
                "memory_percent": avg_memory,
                "disk_read_mb_per_sec": avg_disk_read,
                "disk_write_mb_per_sec": avg_disk_write
            },
            "anomalies": anomalies,
            "status": "healthy" if not anomalies else "warning",
            "history_points": len(history)
        }

    def start_monitoring(self, interval_seconds: Optional[int] = None) -> None:
        """Start continuous resource monitoring."""
        interval = interval_seconds or self.config["measurement_interval_seconds"]

        def monitor_loop():
            while True:
                try:
                    self.collect_metrics()
                    time.sleep(interval)
                except Exception as e:
                    self.logger.error(f"Error in monitoring loop: {e}")
                    time.sleep(interval)

        monitoring_thread = threading.Thread(target=monitor_loop, daemon=True)
        monitoring_thread.start()
        self.logger.info(f"Started resource monitoring with {interval}s interval")

    def reset_metrics(self) -> None:
        """Reset all collected metrics."""
        with self._lock:
            self._metrics_history.clear()
            self._last_disk_io = None
            self._last_network_io = None
            self._last_measurement_time = None
        self.logger.info("Resource metrics reset")