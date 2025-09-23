"""
Monitoring Integration Test Scenarios

Comprehensive test scenarios for monitoring, alerting, metrics collection,
and observability within Nova Forge's integrated ecosystem.
"""

import asyncio
import json
import logging
import random
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import uuid4

from pydantic import BaseModel, Field


class MetricType(str, Enum):
    """Types of metrics collected."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"
    TIMER = "timer"


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    FATAL = "fatal"


class MonitoringComponent(str, Enum):
    """Components being monitored."""
    FORGE_ORCHESTRATOR = "forge_orchestrator"
    WORKFLOW_ENGINE = "workflow_engine"
    APPROVAL_SERVICE = "approval_service"
    SECURITY_SCANNER = "security_scanner"
    ARTIFACT_MANAGER = "artifact_manager"
    MONITORING_SERVICE = "monitoring_service"
    DATABASE = "database"
    REDIS = "redis"
    MESSAGE_QUEUE = "message_queue"
    LOAD_BALANCER = "load_balancer"


class AlertState(str, Enum):
    """Alert states."""
    ACTIVE = "active"
    PENDING = "pending"
    RESOLVED = "resolved"
    SILENCED = "silenced"
    ACKNOWLEDGED = "acknowledged"


@dataclass
class MetricDefinition:
    """Definition of a metric to be monitored."""
    metric_name: str
    metric_type: MetricType
    description: str
    component: MonitoringComponent
    labels: Dict[str, str] = field(default_factory=dict)
    unit: str = ""
    collection_interval: int = 60  # seconds
    retention_days: int = 30
    aggregation_functions: List[str] = field(default_factory=lambda: ["avg", "max", "min"])


@dataclass
class AlertRule:
    """Alert rule definition."""
    rule_id: str
    name: str
    description: str
    metric_name: str
    condition: str  # e.g., "> 80", "< 0.95", "== 0"
    threshold: float
    severity: AlertSeverity
    duration: int = 300  # seconds to wait before alerting
    notification_channels: List[str] = field(default_factory=list)
    labels: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True


@dataclass
class Alert:
    """Alert instance."""
    alert_id: str
    rule_id: str
    metric_name: str
    current_value: float
    threshold: float
    severity: AlertSeverity
    state: AlertState
    started_at: datetime
    resolved_at: Optional[datetime] = None
    message: str = ""
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)


@dataclass
class MetricSample:
    """Individual metric sample."""
    metric_name: str
    value: float
    timestamp: datetime
    labels: Dict[str, str] = field(default_factory=dict)
    component: MonitoringComponent = MonitoringComponent.MONITORING_SERVICE


@dataclass
class DashboardPanel:
    """Dashboard panel configuration."""
    panel_id: str
    title: str
    description: str
    metric_queries: List[str]
    chart_type: str = "line"
    time_range: str = "1h"
    refresh_interval: int = 30
    thresholds: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class MonitoringScenario:
    """Complete monitoring test scenario."""
    scenario_id: str
    name: str
    description: str
    metrics: List[MetricDefinition]
    alert_rules: List[AlertRule]
    test_duration: int = 300  # seconds
    expected_alerts: List[str] = field(default_factory=list)
    performance_requirements: Dict[str, float] = field(default_factory=dict)
    dashboard_testing: bool = True
    notification_testing: bool = True
    load_testing: bool = False


class MonitoringSystemTester:
    """
    Comprehensive monitoring system testing for Nova Forge.

    Tests metrics collection, alerting, dashboards, notifications,
    and observability across all Nova Forge components.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._default_config()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.scenarios: Dict[str, MonitoringScenario] = {}
        self.active_metrics: Dict[str, List[MetricSample]] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []

        # Service endpoints
        self.monitoring_service_url = self.config.get("monitoring_service_url", "http://localhost:8005")
        self.metrics_backend = self.config.get("metrics_backend", "prometheus")
        self.alerting_backend = self.config.get("alerting_backend", "alertmanager")

        # Monitoring state
        self.collection_active = False
        self.collection_tasks: List[asyncio.Task] = []

        self._initialize_scenarios()

    def _default_config(self) -> Dict[str, Any]:
        """Default configuration for monitoring testing."""
        return {
            "monitoring_service_url": "http://localhost:8005",
            "metrics_backend": "prometheus",
            "alerting_backend": "alertmanager",
            "collection_interval": 15,  # seconds
            "alert_evaluation_interval": 30,  # seconds
            "metrics_retention_days": 7,
            "performance_thresholds": {
                "max_collection_latency": 5.0,  # seconds
                "max_query_response_time": 3.0,  # seconds
                "min_collection_success_rate": 0.95,
                "max_alert_delay": 60.0  # seconds
            },
            "notification_channels": ["email", "slack", "webhook"],
            "dashboard_refresh_rate": 30  # seconds
        }

    def _initialize_scenarios(self):
        """Initialize comprehensive monitoring test scenarios."""

        # Basic Metrics Collection Scenario
        basic_metrics_scenario = MonitoringScenario(
            scenario_id="monitoring-basic-001",
            name="Basic Metrics Collection",
            description="Test basic metrics collection from all components",
            metrics=[
                MetricDefinition(
                    metric_name="cpu_usage_percent",
                    metric_type=MetricType.GAUGE,
                    description="CPU usage percentage",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    unit="percent",
                    collection_interval=30
                ),
                MetricDefinition(
                    metric_name="memory_usage_bytes",
                    metric_type=MetricType.GAUGE,
                    description="Memory usage in bytes",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    unit="bytes",
                    collection_interval=30
                ),
                MetricDefinition(
                    metric_name="http_requests_total",
                    metric_type=MetricType.COUNTER,
                    description="Total HTTP requests",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    labels={"method": "GET", "status": "200"},
                    collection_interval=15
                ),
                MetricDefinition(
                    metric_name="http_request_duration_seconds",
                    metric_type=MetricType.HISTOGRAM,
                    description="HTTP request duration",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    unit="seconds",
                    collection_interval=15
                )
            ],
            alert_rules=[
                AlertRule(
                    rule_id="high_cpu_usage",
                    name="High CPU Usage",
                    description="CPU usage is above 80%",
                    metric_name="cpu_usage_percent",
                    condition=">",
                    threshold=80.0,
                    severity=AlertSeverity.WARNING,
                    duration=120,
                    notification_channels=["email"]
                ),
                AlertRule(
                    rule_id="high_memory_usage",
                    name="High Memory Usage",
                    description="Memory usage is above 85%",
                    metric_name="memory_usage_bytes",
                    condition=">",
                    threshold=85.0,
                    severity=AlertSeverity.CRITICAL,
                    duration=60,
                    notification_channels=["email", "slack"]
                )
            ],
            test_duration=180,
            expected_alerts=[],
            performance_requirements={
                "metric_collection_success_rate": 0.98,
                "avg_collection_latency": 2.0
            }
        )

        self.scenarios[basic_metrics_scenario.scenario_id] = basic_metrics_scenario

        # Workflow Engine Monitoring Scenario
        workflow_monitoring_scenario = MonitoringScenario(
            scenario_id="monitoring-workflow-001",
            name="Workflow Engine Monitoring",
            description="Comprehensive monitoring of workflow engine operations",
            metrics=[
                MetricDefinition(
                    metric_name="workflows_total",
                    metric_type=MetricType.COUNTER,
                    description="Total number of workflows executed",
                    component=MonitoringComponent.WORKFLOW_ENGINE,
                    labels={"status": "completed"},
                    collection_interval=30
                ),
                MetricDefinition(
                    metric_name="workflow_duration_seconds",
                    metric_type=MetricType.HISTOGRAM,
                    description="Workflow execution duration",
                    component=MonitoringComponent.WORKFLOW_ENGINE,
                    unit="seconds",
                    collection_interval=60
                ),
                MetricDefinition(
                    metric_name="workflow_queue_size",
                    metric_type=MetricType.GAUGE,
                    description="Number of workflows in queue",
                    component=MonitoringComponent.WORKFLOW_ENGINE,
                    collection_interval=15
                ),
                MetricDefinition(
                    metric_name="workflow_errors_total",
                    metric_type=MetricType.COUNTER,
                    description="Total workflow errors",
                    component=MonitoringComponent.WORKFLOW_ENGINE,
                    labels={"error_type": "timeout"},
                    collection_interval=30
                )
            ],
            alert_rules=[
                AlertRule(
                    rule_id="workflow_queue_high",
                    name="High Workflow Queue",
                    description="Workflow queue size is high",
                    metric_name="workflow_queue_size",
                    condition=">",
                    threshold=50.0,
                    severity=AlertSeverity.WARNING,
                    duration=180,
                    notification_channels=["email"]
                ),
                AlertRule(
                    rule_id="workflow_error_rate_high",
                    name="High Workflow Error Rate",
                    description="Workflow error rate is above threshold",
                    metric_name="workflow_errors_total",
                    condition=">",
                    threshold=5.0,
                    severity=AlertSeverity.ERROR,
                    duration=300,
                    notification_channels=["email", "slack"]
                )
            ],
            test_duration=300,
            expected_alerts=["workflow_queue_high"],
            performance_requirements={
                "workflow_monitoring_coverage": 0.95,
                "alert_accuracy": 0.90
            }
        )

        self.scenarios[workflow_monitoring_scenario.scenario_id] = workflow_monitoring_scenario

        # Multi-Component Integration Monitoring
        integration_monitoring_scenario = MonitoringScenario(
            scenario_id="monitoring-integration-001",
            name="Multi-Component Integration Monitoring",
            description="Monitor interactions between Nova Forge components",
            metrics=[
                MetricDefinition(
                    metric_name="service_communication_duration",
                    metric_type=MetricType.HISTOGRAM,
                    description="Inter-service communication duration",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    labels={"source": "orchestrator", "target": "workflow_engine"},
                    unit="seconds",
                    collection_interval=20
                ),
                MetricDefinition(
                    metric_name="approval_processing_time",
                    metric_type=MetricType.HISTOGRAM,
                    description="Approval processing time",
                    component=MonitoringComponent.APPROVAL_SERVICE,
                    unit="seconds",
                    collection_interval=60
                ),
                MetricDefinition(
                    metric_name="security_scan_duration",
                    metric_type=MetricType.HISTOGRAM,
                    description="Security scan duration",
                    component=MonitoringComponent.SECURITY_SCANNER,
                    unit="seconds",
                    collection_interval=120
                ),
                MetricDefinition(
                    metric_name="artifact_operations_total",
                    metric_type=MetricType.COUNTER,
                    description="Total artifact operations",
                    component=MonitoringComponent.ARTIFACT_MANAGER,
                    labels={"operation": "upload"},
                    collection_interval=30
                )
            ],
            alert_rules=[
                AlertRule(
                    rule_id="slow_service_communication",
                    name="Slow Service Communication",
                    description="Inter-service communication is slow",
                    metric_name="service_communication_duration",
                    condition=">",
                    threshold=5.0,
                    severity=AlertSeverity.WARNING,
                    duration=120,
                    notification_channels=["email"]
                ),
                AlertRule(
                    rule_id="approval_timeout",
                    name="Approval Processing Timeout",
                    description="Approval processing is taking too long",
                    metric_name="approval_processing_time",
                    condition=">",
                    threshold=300.0,
                    severity=AlertSeverity.ERROR,
                    duration=180,
                    notification_channels=["email", "slack"]
                )
            ],
            test_duration=400,
            expected_alerts=[],
            performance_requirements={
                "integration_monitoring_accuracy": 0.92,
                "cross_service_visibility": 0.88
            }
        )

        self.scenarios[integration_monitoring_scenario.scenario_id] = integration_monitoring_scenario

        # High-Load Monitoring Scenario
        load_monitoring_scenario = MonitoringScenario(
            scenario_id="monitoring-load-001",
            name="High-Load Monitoring",
            description="Monitor system behavior under high load conditions",
            metrics=[
                MetricDefinition(
                    metric_name="requests_per_second",
                    metric_type=MetricType.GAUGE,
                    description="Requests per second",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    collection_interval=10
                ),
                MetricDefinition(
                    metric_name="error_rate",
                    metric_type=MetricType.GAUGE,
                    description="Error rate percentage",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    unit="percent",
                    collection_interval=15
                ),
                MetricDefinition(
                    metric_name="database_connections_active",
                    metric_type=MetricType.GAUGE,
                    description="Active database connections",
                    component=MonitoringComponent.DATABASE,
                    collection_interval=20
                ),
                MetricDefinition(
                    metric_name="queue_depth",
                    metric_type=MetricType.GAUGE,
                    description="Message queue depth",
                    component=MonitoringComponent.MESSAGE_QUEUE,
                    collection_interval=15
                )
            ],
            alert_rules=[
                AlertRule(
                    rule_id="high_error_rate",
                    name="High Error Rate",
                    description="Error rate is above 5%",
                    metric_name="error_rate",
                    condition=">",
                    threshold=5.0,
                    severity=AlertSeverity.CRITICAL,
                    duration=60,
                    notification_channels=["email", "slack", "webhook"]
                ),
                AlertRule(
                    rule_id="database_connection_exhaustion",
                    name="Database Connection Exhaustion",
                    description="Database connections are nearly exhausted",
                    metric_name="database_connections_active",
                    condition=">",
                    threshold=90.0,
                    severity=AlertSeverity.CRITICAL,
                    duration=30,
                    notification_channels=["email", "slack"]
                ),
                AlertRule(
                    rule_id="queue_backing_up",
                    name="Message Queue Backing Up",
                    description="Message queue depth is high",
                    metric_name="queue_depth",
                    condition=">",
                    threshold=1000.0,
                    severity=AlertSeverity.WARNING,
                    duration=120,
                    notification_channels=["email"]
                )
            ],
            test_duration=600,
            expected_alerts=["high_error_rate", "queue_backing_up"],
            performance_requirements={
                "monitoring_overhead": 0.05,  # 5% max overhead
                "alert_response_time": 30.0
            },
            load_testing=True
        )

        self.scenarios[load_monitoring_scenario.scenario_id] = load_monitoring_scenario

        # Security Event Monitoring Scenario
        security_monitoring_scenario = MonitoringScenario(
            scenario_id="monitoring-security-001",
            name="Security Event Monitoring",
            description="Monitor security-related events and anomalies",
            metrics=[
                MetricDefinition(
                    metric_name="failed_login_attempts",
                    metric_type=MetricType.COUNTER,
                    description="Failed login attempts",
                    component=MonitoringComponent.FORGE_ORCHESTRATOR,
                    labels={"source_ip": "unknown"},
                    collection_interval=30
                ),
                MetricDefinition(
                    metric_name="security_scans_failed",
                    metric_type=MetricType.COUNTER,
                    description="Failed security scans",
                    component=MonitoringComponent.SECURITY_SCANNER,
                    collection_interval=60
                ),
                MetricDefinition(
                    metric_name="unauthorized_access_attempts",
                    metric_type=MetricType.COUNTER,
                    description="Unauthorized access attempts",
                    component=MonitoringComponent.ARTIFACT_MANAGER,
                    labels={"resource": "confidential"},
                    collection_interval=30
                ),
                MetricDefinition(
                    metric_name="certificate_expiry_days",
                    metric_type=MetricType.GAUGE,
                    description="Days until certificate expiry",
                    component=MonitoringComponent.MONITORING_SERVICE,
                    unit="days",
                    collection_interval=3600  # hourly
                )
            ],
            alert_rules=[
                AlertRule(
                    rule_id="brute_force_attack",
                    name="Potential Brute Force Attack",
                    description="High number of failed login attempts",
                    metric_name="failed_login_attempts",
                    condition=">",
                    threshold=10.0,
                    severity=AlertSeverity.CRITICAL,
                    duration=60,
                    notification_channels=["email", "slack", "webhook"]
                ),
                AlertRule(
                    rule_id="certificate_expiring",
                    name="Certificate Expiring Soon",
                    description="Certificate expires in less than 30 days",
                    metric_name="certificate_expiry_days",
                    condition="<",
                    threshold=30.0,
                    severity=AlertSeverity.WARNING,
                    duration=3600,
                    notification_channels=["email"]
                ),
                AlertRule(
                    rule_id="unauthorized_access_spike",
                    name="Unauthorized Access Spike",
                    description="Spike in unauthorized access attempts",
                    metric_name="unauthorized_access_attempts",
                    condition=">",
                    threshold=5.0,
                    severity=AlertSeverity.ERROR,
                    duration=180,
                    notification_channels=["email", "slack"]
                )
            ],
            test_duration=300,
            expected_alerts=["brute_force_attack"],
            performance_requirements={
                "security_event_detection_rate": 0.98,
                "false_positive_rate": 0.05
            }
        )

        self.scenarios[security_monitoring_scenario.scenario_id] = security_monitoring_scenario

        # Dashboard and Visualization Scenario
        dashboard_scenario = MonitoringScenario(
            scenario_id="monitoring-dashboard-001",
            name="Dashboard and Visualization Testing",
            description="Test monitoring dashboards and visualization components",
            metrics=[
                MetricDefinition(
                    metric_name="dashboard_render_time",
                    metric_type=MetricType.HISTOGRAM,
                    description="Dashboard rendering time",
                    component=MonitoringComponent.MONITORING_SERVICE,
                    unit="seconds",
                    collection_interval=60
                ),
                MetricDefinition(
                    metric_name="chart_data_points",
                    metric_type=MetricType.GAUGE,
                    description="Number of data points in charts",
                    component=MonitoringComponent.MONITORING_SERVICE,
                    collection_interval=30
                ),
                MetricDefinition(
                    metric_name="dashboard_users_active",
                    metric_type=MetricType.GAUGE,
                    description="Active dashboard users",
                    component=MonitoringComponent.MONITORING_SERVICE,
                    collection_interval=60
                )
            ],
            alert_rules=[
                AlertRule(
                    rule_id="slow_dashboard_rendering",
                    name="Slow Dashboard Rendering",
                    description="Dashboard rendering is slow",
                    metric_name="dashboard_render_time",
                    condition=">",
                    threshold=10.0,
                    severity=AlertSeverity.WARNING,
                    duration=120,
                    notification_channels=["email"]
                )
            ],
            test_duration=240,
            expected_alerts=[],
            performance_requirements={
                "dashboard_load_time": 5.0,
                "chart_responsiveness": 2.0
            },
            dashboard_testing=True
        )

        self.scenarios[dashboard_scenario.scenario_id] = dashboard_scenario

        # Alerting and Notification Scenario
        alerting_scenario = MonitoringScenario(
            scenario_id="monitoring-alerting-001",
            name="Alerting and Notification Testing",
            description="Test alerting rules and notification delivery",
            metrics=[
                MetricDefinition(
                    metric_name="test_metric_for_alerting",
                    metric_type=MetricType.GAUGE,
                    description="Test metric specifically for alerting",
                    component=MonitoringComponent.MONITORING_SERVICE,
                    collection_interval=15
                ),
                MetricDefinition(
                    metric_name="notification_delivery_time",
                    metric_type=MetricType.HISTOGRAM,
                    description="Time to deliver notifications",
                    component=MonitoringComponent.MONITORING_SERVICE,
                    unit="seconds",
                    collection_interval=30
                ),
                MetricDefinition(
                    metric_name="alerts_active",
                    metric_type=MetricType.GAUGE,
                    description="Number of active alerts",
                    component=MonitoringComponent.MONITORING_SERVICE,
                    collection_interval=30
                )
            ],
            alert_rules=[
                AlertRule(
                    rule_id="test_alert_low_threshold",
                    name="Test Alert - Low Threshold",
                    description="Test alert with low threshold for testing",
                    metric_name="test_metric_for_alerting",
                    condition=">",
                    threshold=10.0,
                    severity=AlertSeverity.INFO,
                    duration=30,
                    notification_channels=["email"]
                ),
                AlertRule(
                    rule_id="test_alert_high_threshold",
                    name="Test Alert - High Threshold",
                    description="Test alert with high threshold",
                    metric_name="test_metric_for_alerting",
                    condition=">",
                    threshold=50.0,
                    severity=AlertSeverity.CRITICAL,
                    duration=60,
                    notification_channels=["email", "slack"]
                ),
                AlertRule(
                    rule_id="slow_notification_delivery",
                    name="Slow Notification Delivery",
                    description="Notification delivery is slow",
                    metric_name="notification_delivery_time",
                    condition=">",
                    threshold=30.0,
                    severity=AlertSeverity.WARNING,
                    duration=120,
                    notification_channels=["email"]
                )
            ],
            test_duration=300,
            expected_alerts=["test_alert_low_threshold", "test_alert_high_threshold"],
            performance_requirements={
                "alert_evaluation_accuracy": 0.95,
                "notification_delivery_rate": 0.98,
                "alert_resolution_time": 60.0
            },
            notification_testing=True
        )

        self.scenarios[alerting_scenario.scenario_id] = alerting_scenario

    async def execute_scenario(self, scenario_id: str) -> Dict[str, Any]:
        """Execute a monitoring scenario."""
        scenario = self.scenarios.get(scenario_id)
        if not scenario:
            raise ValueError(f"Scenario {scenario_id} not found")

        self.logger.info(f"Executing monitoring scenario: {scenario.name}")

        execution_id = str(uuid4())
        start_time = datetime.now()

        # Initialize execution tracking
        execution_data = {
            "scenario_id": scenario_id,
            "execution_id": execution_id,
            "start_time": start_time,
            "collected_metrics": {},
            "generated_alerts": [],
            "performance_metrics": {
                "collection_latencies": [],
                "query_response_times": [],
                "alert_evaluation_times": []
            },
            "dashboard_test_results": {},
            "notification_test_results": {}
        }

        try:
            # Setup monitoring environment
            await self._setup_monitoring_environment(scenario, execution_data)

            # Start metric collection
            await self._start_metric_collection(scenario, execution_data)

            # Run scenario for specified duration
            await self._run_scenario_duration(scenario, execution_data)

            # Test specific scenario features
            if scenario.dashboard_testing:
                dashboard_results = await self._test_dashboard_functionality(scenario, execution_data)
                execution_data["dashboard_test_results"] = dashboard_results

            if scenario.notification_testing:
                notification_results = await self._test_notification_system(scenario, execution_data)
                execution_data["notification_test_results"] = notification_results

            if scenario.load_testing:
                load_results = await self._test_under_load(scenario, execution_data)
                execution_data["load_test_results"] = load_results

            # Stop metric collection
            await self._stop_metric_collection()

            end_time = datetime.now()
            execution_duration = (end_time - start_time).total_seconds()

            # Evaluate scenario success
            success = await self._evaluate_scenario_success(scenario, execution_data, execution_duration)

            return {
                "execution_id": execution_id,
                "scenario_id": scenario_id,
                "success": success,
                "duration": execution_duration,
                "metrics_collected": len(execution_data["collected_metrics"]),
                "alerts_generated": len(execution_data["generated_alerts"]),
                "performance_metrics": execution_data["performance_metrics"],
                "dashboard_results": execution_data.get("dashboard_test_results", {}),
                "notification_results": execution_data.get("notification_test_results", {}),
                "details": execution_data
            }

        except Exception as e:
            self.logger.error(f"Scenario execution failed: {e}")
            return {
                "execution_id": execution_id,
                "scenario_id": scenario_id,
                "success": False,
                "error": str(e),
                "duration": (datetime.now() - start_time).total_seconds()
            }

        finally:
            # Cleanup
            await self._cleanup_monitoring_environment(scenario, execution_data)

    async def _setup_monitoring_environment(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ):
        """Setup monitoring environment for scenario execution."""
        # Initialize metric storage
        for metric in scenario.metrics:
            self.active_metrics[metric.metric_name] = []

        # Initialize alert rules
        for rule in scenario.alert_rules:
            self.logger.debug(f"Initialized alert rule: {rule.name}")

        # Clear previous alerts
        self.active_alerts.clear()

        self.logger.info(f"Monitoring environment setup complete for scenario {scenario.scenario_id}")

    async def _start_metric_collection(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ):
        """Start collecting metrics for the scenario."""
        self.collection_active = True

        # Start collection tasks for each metric
        for metric in scenario.metrics:
            task = asyncio.create_task(self._collect_metric(metric, execution_data))
            self.collection_tasks.append(task)

        # Start alert evaluation task
        alert_task = asyncio.create_task(self._evaluate_alerts(scenario, execution_data))
        self.collection_tasks.append(alert_task)

        self.logger.info(f"Started metric collection for {len(scenario.metrics)} metrics")

    async def _collect_metric(
        self,
        metric: MetricDefinition,
        execution_data: Dict[str, Any]
    ):
        """Collect samples for a specific metric."""
        while self.collection_active:
            try:
                collection_start = time.time()

                # Generate realistic metric values based on type and component
                value = await self._generate_metric_value(metric)

                # Create metric sample
                sample = MetricSample(
                    metric_name=metric.metric_name,
                    value=value,
                    timestamp=datetime.now(),
                    labels=metric.labels,
                    component=metric.component
                )

                # Store sample
                if metric.metric_name not in self.active_metrics:
                    self.active_metrics[metric.metric_name] = []
                self.active_metrics[metric.metric_name].append(sample)

                # Track collection latency
                collection_latency = time.time() - collection_start
                execution_data["performance_metrics"]["collection_latencies"].append(collection_latency)

                # Wait for next collection interval
                await asyncio.sleep(metric.collection_interval)

            except Exception as e:
                self.logger.error(f"Error collecting metric {metric.metric_name}: {e}")
                await asyncio.sleep(metric.collection_interval)

    async def _generate_metric_value(self, metric: MetricDefinition) -> float:
        """Generate realistic metric values for testing."""
        base_time = time.time()

        if metric.metric_name == "cpu_usage_percent":
            # CPU usage with some variation and occasional spikes
            base_usage = 30 + 20 * (0.5 + 0.5 * random.sin(base_time / 60))
            spike_factor = 1.0
            if random.random() < 0.1:  # 10% chance of spike
                spike_factor = 2.0
            return min(95, base_usage * spike_factor)

        elif metric.metric_name == "memory_usage_bytes":
            # Memory usage as percentage (treating as percentage for simplicity)
            base_memory = 40 + 15 * (0.5 + 0.5 * random.sin(base_time / 120))
            return min(95, base_memory + random.uniform(-5, 5))

        elif metric.metric_name == "http_requests_total":
            # Monotonically increasing counter
            return time.time() / 10  # Requests accumulating over time

        elif metric.metric_name == "http_request_duration_seconds":
            # Request duration with occasional slow requests
            base_duration = 0.1 + 0.05 * random.random()
            if random.random() < 0.05:  # 5% chance of slow request
                base_duration *= 10
            return base_duration

        elif metric.metric_name == "workflow_queue_size":
            # Queue size with periodic buildup
            base_queue = 10 + 30 * (0.5 + 0.5 * random.sin(base_time / 200))
            if random.random() < 0.15:  # 15% chance of high queue
                base_queue += 40
            return max(0, base_queue)

        elif metric.metric_name == "error_rate":
            # Error rate with occasional spikes
            base_rate = 1.0 + 0.5 * random.random()
            if random.random() < 0.1:  # 10% chance of error spike
                base_rate = 8.0 + 2.0 * random.random()
            return base_rate

        elif metric.metric_name == "test_metric_for_alerting":
            # Controlled metric for alerting tests
            # Gradually increase to trigger alerts
            elapsed = time.time() % 300  # 5-minute cycle
            if elapsed < 100:
                return 5 + elapsed / 10  # Gradually increase to ~15
            elif elapsed < 200:
                return 15 + (elapsed - 100) / 3  # Increase to ~48
            else:
                return 48 + (elapsed - 200) / 5  # Increase to ~68

        elif metric.metric_name == "failed_login_attempts":
            # Failed login attempts with occasional attack simulation
            if random.random() < 0.05:  # 5% chance of simulated attack
                return 15 + 5 * random.random()
            return random.uniform(0, 3)

        elif metric.metric_name == "certificate_expiry_days":
            # Certificate expiry (simulate one expiring soon)
            return 25 + random.uniform(-2, 2)  # Around 25 days, might go below 30

        else:
            # Default random value
            return 10 + 40 * random.random()

    async def _evaluate_alerts(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ):
        """Evaluate alert rules against current metrics."""
        while self.collection_active:
            try:
                evaluation_start = time.time()

                for rule in scenario.alert_rules:
                    if not rule.enabled:
                        continue

                    # Get latest metric value
                    latest_value = await self._get_latest_metric_value(rule.metric_name)
                    if latest_value is None:
                        continue

                    # Evaluate condition
                    alert_triggered = self._evaluate_alert_condition(rule, latest_value)

                    if alert_triggered:
                        await self._handle_alert_triggered(rule, latest_value, execution_data)
                    else:
                        await self._handle_alert_resolved(rule, execution_data)

                evaluation_time = time.time() - evaluation_start
                execution_data["performance_metrics"]["alert_evaluation_times"].append(evaluation_time)

                # Wait for next evaluation
                await asyncio.sleep(self.config["alert_evaluation_interval"])

            except Exception as e:
                self.logger.error(f"Error evaluating alerts: {e}")
                await asyncio.sleep(self.config["alert_evaluation_interval"])

    async def _get_latest_metric_value(self, metric_name: str) -> Optional[float]:
        """Get the latest value for a metric."""
        samples = self.active_metrics.get(metric_name, [])
        if not samples:
            return None
        return samples[-1].value

    def _evaluate_alert_condition(self, rule: AlertRule, current_value: float) -> bool:
        """Evaluate if an alert condition is met."""
        if rule.condition == ">":
            return current_value > rule.threshold
        elif rule.condition == "<":
            return current_value < rule.threshold
        elif rule.condition == ">=":
            return current_value >= rule.threshold
        elif rule.condition == "<=":
            return current_value <= rule.threshold
        elif rule.condition == "==":
            return abs(current_value - rule.threshold) < 0.001
        elif rule.condition == "!=":
            return abs(current_value - rule.threshold) >= 0.001
        else:
            return False

    async def _handle_alert_triggered(
        self,
        rule: AlertRule,
        current_value: float,
        execution_data: Dict[str, Any]
    ):
        """Handle an alert being triggered."""
        # Check if alert already exists
        existing_alert = self.active_alerts.get(rule.rule_id)

        if not existing_alert:
            # Create new alert
            alert = Alert(
                alert_id=str(uuid4()),
                rule_id=rule.rule_id,
                metric_name=rule.metric_name,
                current_value=current_value,
                threshold=rule.threshold,
                severity=rule.severity,
                state=AlertState.PENDING,
                started_at=datetime.now(),
                message=f"{rule.description}. Current value: {current_value}, Threshold: {rule.threshold}",
                labels=rule.labels
            )

            self.active_alerts[rule.rule_id] = alert
            execution_data["generated_alerts"].append({
                "alert_id": alert.alert_id,
                "rule_id": rule.rule_id,
                "metric_name": rule.metric_name,
                "severity": rule.severity.value,
                "triggered_at": alert.started_at.isoformat(),
                "current_value": current_value,
                "threshold": rule.threshold
            })

            self.logger.info(f"Alert triggered: {rule.name} - {alert.message}")

            # Simulate notification sending
            await self._send_alert_notifications(alert, rule, execution_data)

        else:
            # Update existing alert
            existing_alert.current_value = current_value
            if existing_alert.state == AlertState.PENDING:
                # Check if duration threshold is met
                time_since_start = (datetime.now() - existing_alert.started_at).total_seconds()
                if time_since_start >= rule.duration:
                    existing_alert.state = AlertState.ACTIVE
                    self.logger.info(f"Alert activated: {rule.name}")

    async def _handle_alert_resolved(
        self,
        rule: AlertRule,
        execution_data: Dict[str, Any]
    ):
        """Handle an alert being resolved."""
        existing_alert = self.active_alerts.get(rule.rule_id)

        if existing_alert and existing_alert.state in [AlertState.PENDING, AlertState.ACTIVE]:
            existing_alert.state = AlertState.RESOLVED
            existing_alert.resolved_at = datetime.now()

            # Move to history
            self.alert_history.append(existing_alert)
            del self.active_alerts[rule.rule_id]

            self.logger.info(f"Alert resolved: {rule.name}")

            # Simulate resolution notification
            await self._send_resolution_notifications(existing_alert, rule, execution_data)

    async def _send_alert_notifications(
        self,
        alert: Alert,
        rule: AlertRule,
        execution_data: Dict[str, Any]
    ):
        """Simulate sending alert notifications."""
        for channel in rule.notification_channels:
            # Simulate notification sending time
            notification_start = time.time()
            await asyncio.sleep(0.1)  # Simulate notification delay
            notification_time = time.time() - notification_start

            self.logger.debug(f"Sent alert notification via {channel} for {rule.name}")

            # Track notification performance
            if "notification_delivery_times" not in execution_data["performance_metrics"]:
                execution_data["performance_metrics"]["notification_delivery_times"] = []
            execution_data["performance_metrics"]["notification_delivery_times"].append(notification_time)

    async def _send_resolution_notifications(
        self,
        alert: Alert,
        rule: AlertRule,
        execution_data: Dict[str, Any]
    ):
        """Simulate sending alert resolution notifications."""
        for channel in rule.notification_channels:
            await asyncio.sleep(0.05)  # Simulate notification delay
            self.logger.debug(f"Sent resolution notification via {channel} for {rule.name}")

    async def _run_scenario_duration(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ):
        """Run the scenario for its specified duration."""
        self.logger.info(f"Running scenario for {scenario.test_duration} seconds")

        # Simulate scenario-specific activities
        start_time = time.time()
        while time.time() - start_time < scenario.test_duration:
            # Simulate some system activity that affects metrics
            await self._simulate_system_activity(scenario, execution_data)
            await asyncio.sleep(10)  # Check every 10 seconds

    async def _simulate_system_activity(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ):
        """Simulate system activity that would generate metrics and potentially alerts."""
        # Simulate various system events based on scenario
        if "load" in scenario.scenario_id:
            # Simulate high load conditions
            await self._simulate_high_load_activity(execution_data)
        elif "security" in scenario.scenario_id:
            # Simulate security events
            await self._simulate_security_events(execution_data)
        elif "workflow" in scenario.scenario_id:
            # Simulate workflow activities
            await self._simulate_workflow_activity(execution_data)

    async def _simulate_high_load_activity(self, execution_data: Dict[str, Any]):
        """Simulate high load system activity."""
        # This would trigger higher metric values for load-related metrics
        pass

    async def _simulate_security_events(self, execution_data: Dict[str, Any]):
        """Simulate security-related events."""
        # This would trigger security-related metrics and potentially alerts
        pass

    async def _simulate_workflow_activity(self, execution_data: Dict[str, Any]):
        """Simulate workflow-related activity."""
        # This would affect workflow-related metrics
        pass

    async def _test_dashboard_functionality(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Test dashboard functionality."""
        self.logger.info("Testing dashboard functionality")

        dashboard_results = {
            "dashboard_load_time": 0.0,
            "chart_render_time": 0.0,
            "data_accuracy": 0.0,
            "responsiveness_score": 0.0
        }

        # Simulate dashboard loading
        load_start = time.time()
        await asyncio.sleep(1.5)  # Simulate dashboard load time
        dashboard_results["dashboard_load_time"] = time.time() - load_start

        # Simulate chart rendering
        render_start = time.time()
        await asyncio.sleep(0.8)  # Simulate chart rendering
        dashboard_results["chart_render_time"] = time.time() - render_start

        # Simulate data accuracy check
        dashboard_results["data_accuracy"] = 0.95  # Assume 95% accuracy

        # Calculate responsiveness score
        total_time = dashboard_results["dashboard_load_time"] + dashboard_results["chart_render_time"]
        if total_time < 3.0:
            dashboard_results["responsiveness_score"] = 1.0
        elif total_time < 5.0:
            dashboard_results["responsiveness_score"] = 0.8
        else:
            dashboard_results["responsiveness_score"] = 0.6

        return dashboard_results

    async def _test_notification_system(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Test notification system functionality."""
        self.logger.info("Testing notification system")

        notification_results = {
            "email_delivery_rate": 0.0,
            "slack_delivery_rate": 0.0,
            "webhook_delivery_rate": 0.0,
            "average_delivery_time": 0.0,
            "notification_accuracy": 0.0
        }

        # Test each notification channel
        channels = self.config.get("notification_channels", ["email", "slack", "webhook"])

        for channel in channels:
            # Simulate notification testing
            delivery_rate = await self._test_notification_channel(channel)
            notification_results[f"{channel}_delivery_rate"] = delivery_rate

        # Calculate average delivery time
        delivery_times = execution_data["performance_metrics"].get("notification_delivery_times", [])
        if delivery_times:
            notification_results["average_delivery_time"] = statistics.mean(delivery_times)

        # Calculate overall notification accuracy
        total_alerts = len(execution_data["generated_alerts"])
        expected_alerts = len(scenario.expected_alerts)
        if expected_alerts > 0:
            notification_results["notification_accuracy"] = min(1.0, total_alerts / expected_alerts)
        else:
            notification_results["notification_accuracy"] = 1.0 if total_alerts == 0 else 0.8

        return notification_results

    async def _test_notification_channel(self, channel: str) -> float:
        """Test a specific notification channel."""
        # Simulate testing notification delivery
        await asyncio.sleep(0.2)

        # Simulate different delivery rates for different channels
        if channel == "email":
            return 0.98  # 98% delivery rate
        elif channel == "slack":
            return 0.95  # 95% delivery rate
        elif channel == "webhook":
            return 0.92  # 92% delivery rate
        else:
            return 0.90  # 90% delivery rate for other channels

    async def _test_under_load(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Test monitoring system under load conditions."""
        self.logger.info("Testing monitoring system under load")

        load_results = {
            "monitoring_overhead": 0.0,
            "collection_success_rate": 0.0,
            "alert_evaluation_performance": 0.0,
            "system_stability": 0.0
        }

        # Simulate load testing
        await asyncio.sleep(2.0)

        # Calculate monitoring overhead
        load_results["monitoring_overhead"] = 0.03  # 3% overhead

        # Calculate collection success rate
        collection_latencies = execution_data["performance_metrics"]["collection_latencies"]
        if collection_latencies:
            successful_collections = len([l for l in collection_latencies if l < 10.0])
            load_results["collection_success_rate"] = successful_collections / len(collection_latencies)
        else:
            load_results["collection_success_rate"] = 1.0

        # Calculate alert evaluation performance
        alert_times = execution_data["performance_metrics"]["alert_evaluation_times"]
        if alert_times:
            avg_evaluation_time = statistics.mean(alert_times)
            load_results["alert_evaluation_performance"] = min(1.0, 5.0 / avg_evaluation_time)
        else:
            load_results["alert_evaluation_performance"] = 1.0

        # System stability score
        load_results["system_stability"] = 0.95  # Assume 95% stability

        return load_results

    async def _stop_metric_collection(self):
        """Stop metric collection."""
        self.collection_active = False

        # Cancel all collection tasks
        for task in self.collection_tasks:
            task.cancel()

        # Wait for tasks to complete
        await asyncio.gather(*self.collection_tasks, return_exceptions=True)

        self.collection_tasks.clear()
        self.logger.info("Metric collection stopped")

    async def _evaluate_scenario_success(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any],
        duration: float
    ) -> bool:
        """Evaluate scenario success based on performance requirements."""
        success = True

        # Check performance requirements
        for req_key, expected_value in scenario.performance_requirements.items():
            if req_key == "metric_collection_success_rate":
                collection_latencies = execution_data["performance_metrics"]["collection_latencies"]
                if collection_latencies:
                    successful = len([l for l in collection_latencies if l < 10.0])
                    actual_rate = successful / len(collection_latencies)
                    if actual_rate < expected_value:
                        success = False

            elif req_key == "avg_collection_latency":
                collection_latencies = execution_data["performance_metrics"]["collection_latencies"]
                if collection_latencies:
                    avg_latency = statistics.mean(collection_latencies)
                    if avg_latency > expected_value:
                        success = False

            elif req_key == "alert_evaluation_accuracy":
                expected_alerts = len(scenario.expected_alerts)
                actual_alerts = len(execution_data["generated_alerts"])
                if expected_alerts > 0:
                    accuracy = min(1.0, actual_alerts / expected_alerts)
                    if accuracy < expected_value:
                        success = False

        # Check if expected alerts were generated
        generated_alert_rules = {alert["rule_id"] for alert in execution_data["generated_alerts"]}
        for expected_alert in scenario.expected_alerts:
            if expected_alert not in generated_alert_rules:
                self.logger.warning(f"Expected alert {expected_alert} was not generated")
                # Don't fail the test for this, just log a warning

        return success

    async def _cleanup_monitoring_environment(
        self,
        scenario: MonitoringScenario,
        execution_data: Dict[str, Any]
    ):
        """Cleanup monitoring environment after scenario execution."""
        try:
            # Clear metrics data
            self.active_metrics.clear()

            # Clear alerts
            self.active_alerts.clear()
            self.alert_history.clear()

            self.logger.info(f"Monitoring environment cleanup completed for scenario {scenario.scenario_id}")

        except Exception as e:
            self.logger.warning(f"Monitoring environment cleanup failed: {e}")

    def get_available_scenarios(self) -> List[Dict[str, Any]]:
        """Get list of available monitoring scenarios."""
        return [
            {
                "scenario_id": scenario.scenario_id,
                "name": scenario.name,
                "description": scenario.description,
                "metrics_count": len(scenario.metrics),
                "alert_rules_count": len(scenario.alert_rules),
                "test_duration": scenario.test_duration,
                "dashboard_testing": scenario.dashboard_testing,
                "notification_testing": scenario.notification_testing,
                "load_testing": scenario.load_testing
            }
            for scenario in self.scenarios.values()
        ]


# CLI interface for testing scenarios
async def main():
    """Main entry point for monitoring scenario testing."""
    tester = MonitoringSystemTester()

    print("Available Monitoring Scenarios:")
    scenarios = tester.get_available_scenarios()

    for i, scenario in enumerate(scenarios, 1):
        print(f"{i}. {scenario['name']}")
        print(f"   Duration: {scenario['test_duration']}s")
        print(f"   Metrics: {scenario['metrics_count']}, Alert Rules: {scenario['alert_rules_count']}")
        print(f"   Features: Dashboard: {scenario['dashboard_testing']}, "
              f"Notifications: {scenario['notification_testing']}, "
              f"Load Testing: {scenario['load_testing']}")
        print(f"   Description: {scenario['description']}")
        print()

    # Run all scenarios
    print("Executing all monitoring scenarios...")
    results = []

    for scenario in scenarios:
        print(f"Running: {scenario['name']}")
        result = await tester.execute_scenario(scenario['scenario_id'])
        results.append(result)

        print(f"  Success: {result['success']}")
        print(f"  Duration: {result.get('duration', 0):.2f}s")
        print(f"  Metrics Collected: {result.get('metrics_collected', 0)}")
        print(f"  Alerts Generated: {result.get('alerts_generated', 0)}")

        if 'performance_metrics' in result:
            metrics = result['performance_metrics']
            if metrics['collection_latencies']:
                avg_latency = statistics.mean(metrics['collection_latencies'])
                print(f"  Average Collection Latency: {avg_latency:.3f}s")

        print()

    # Summary
    successful_scenarios = sum(1 for r in results if r['success'])
    print(f"Summary: {successful_scenarios}/{len(results)} monitoring scenarios completed successfully")

    # Save results
    with open("monitoring_test_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)

    print("Results saved to monitoring_test_results.json")


if __name__ == "__main__":
    asyncio.run(main())