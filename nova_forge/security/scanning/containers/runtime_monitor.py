"""
Container Runtime Security Monitoring for Nova Forge
Real-time monitoring, threat detection, and anomaly analysis for containerized workloads
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Callable
from dataclasses import dataclass, field, asdict
import docker
import psutil
import aiofiles
from collections import defaultdict, deque
import hashlib
import re


@dataclass
class RuntimeSecurityConfig:
    """Runtime security monitoring configuration."""
    # Monitoring settings
    monitoring_interval: int = 30  # seconds
    enable_network_monitoring: bool = True
    enable_process_monitoring: bool = True
    enable_file_monitoring: bool = True
    enable_resource_monitoring: bool = True

    # Detection thresholds
    cpu_threshold: float = 80.0  # percentage
    memory_threshold: float = 80.0  # percentage
    network_threshold: int = 1000000  # bytes per second
    process_spawn_threshold: int = 10  # processes per minute

    # Security settings
    suspicious_process_patterns: List[str] = field(default_factory=lambda: [
        r".*wget.*",
        r".*curl.*http.*",
        r".*nc\s+-.*",
        r".*ncat.*",
        r".*netcat.*",
        r".*python.*-c.*",
        r".*sh\s+-c.*",
        r".*bash\s+-c.*",
        r".*perl.*-e.*",
        r".*ruby.*-e.*"
    ])

    suspicious_network_patterns: List[str] = field(default_factory=lambda: [
        r".*\.onion$",
        r".*\.tor$",
        r".*pastebin.*",
        r".*discord.*webhook.*",
        r".*telegram.*bot.*"
    ])

    sensitive_file_patterns: List[str] = field(default_factory=lambda: [
        r"/etc/passwd",
        r"/etc/shadow",
        r"/root/.*",
        r"/home/.*/.ssh/.*",
        r".*\.pem$",
        r".*\.key$",
        r".*\.crt$",
        r".*id_rsa.*",
        r".*\.aws/.*",
        r".*\.kube/.*"
    ])

    # Alerting
    alert_channels: List[str] = field(default_factory=lambda: ["log", "webhook"])
    webhook_url: Optional[str] = None
    alert_cooldown: int = 300  # 5 minutes

    # Data retention
    metrics_retention_days: int = 30
    alerts_retention_days: int = 90


@dataclass
class ContainerMetrics:
    """Container runtime metrics."""
    container_id: str
    container_name: str
    image_name: str
    timestamp: datetime

    # Resource metrics
    cpu_percent: float
    memory_percent: float
    memory_usage: int  # bytes
    memory_limit: int  # bytes

    # Network metrics
    network_rx_bytes: int
    network_tx_bytes: int
    network_rx_packets: int
    network_tx_packets: int

    # Process metrics
    process_count: int
    running_processes: List[Dict[str, Any]] = field(default_factory=list)

    # File system metrics
    fs_read_bytes: int = 0
    fs_write_bytes: int = 0


@dataclass
class SecurityEvent:
    """Security event detected during runtime monitoring."""
    event_id: str
    event_type: str  # process, network, file, resource, compliance
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    timestamp: datetime
    container_id: str
    container_name: str
    image_name: str

    # Event details
    title: str
    description: str
    details: Dict[str, Any] = field(default_factory=dict)

    # Classification
    threat_category: str = ""  # malware, lateral_movement, data_exfiltration, etc.
    attack_techniques: List[str] = field(default_factory=list)  # MITRE ATT&CK techniques

    # Context
    process_info: Optional[Dict[str, Any]] = None
    network_info: Optional[Dict[str, Any]] = None
    file_info: Optional[Dict[str, Any]] = None

    # Risk assessment
    risk_score: float = 0.0
    confidence: float = 0.0

    # Response
    recommended_actions: List[str] = field(default_factory=list)
    auto_remediation: bool = False


@dataclass
class ContainerProfileBaseline:
    """Baseline profile for container behavior."""
    container_image: str
    profile_id: str
    created_timestamp: datetime

    # Resource baselines
    avg_cpu_percent: float
    max_cpu_percent: float
    avg_memory_percent: float
    max_memory_percent: float

    # Process baselines
    allowed_processes: Set[str] = field(default_factory=set)
    allowed_process_patterns: List[str] = field(default_factory=list)

    # Network baselines
    allowed_outbound_hosts: Set[str] = field(default_factory=set)
    allowed_inbound_ports: Set[int] = field(default_factory=set)

    # File baselines
    allowed_file_paths: Set[str] = field(default_factory=set)
    readonly_paths: Set[str] = field(default_factory=set)

    # Learning period
    learning_period_days: int = 7
    confidence_score: float = 0.0


class ContainerRuntimeMonitor:
    """
    Comprehensive container runtime security monitoring.

    Features:
    - Real-time resource and behavior monitoring
    - Anomaly detection and threat analysis
    - Behavioral baselining and drift detection
    - MITRE ATT&CK technique mapping
    - Automated response and remediation
    """

    def __init__(self, config: RuntimeSecurityConfig):
        """Initialize runtime security monitor."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.docker_client = None

        # Monitoring state
        self.monitoring_active = False
        self.monitored_containers: Dict[str, Dict[str, Any]] = {}
        self.container_baselines: Dict[str, ContainerProfileBaseline] = {}

        # Event tracking
        self.security_events: deque = deque(maxlen=10000)
        self.alert_cooldowns: Dict[str, datetime] = {}

        # Metrics storage
        self.metrics_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))

        # Pattern matchers
        self.suspicious_process_regex = [re.compile(pattern) for pattern in config.suspicious_process_patterns]
        self.suspicious_network_regex = [re.compile(pattern) for pattern in config.suspicious_network_patterns]
        self.sensitive_file_regex = [re.compile(pattern) for pattern in config.sensitive_file_patterns]

        # Callback handlers
        self.event_handlers: List[Callable[[SecurityEvent], None]] = []

    async def initialize(self) -> bool:
        """Initialize the runtime monitor."""
        try:
            # Initialize Docker client
            self.docker_client = docker.from_env()
            self.docker_client.ping()

            # Load existing baselines
            await self._load_container_baselines()

            # Create monitoring directories
            monitoring_dir = Path("/tmp/nova_forge_runtime_monitoring")
            monitoring_dir.mkdir(exist_ok=True)

            self.logger.info("Container runtime monitor initialized successfully")
            return True

        except Exception as e:
            self.logger.error(f"Failed to initialize runtime monitor: {e}")
            return False

    async def start_monitoring(self, container_filters: Optional[Dict[str, Any]] = None):
        """Start runtime monitoring for containers."""
        if self.monitoring_active:
            self.logger.warning("Monitoring is already active")
            return

        self.monitoring_active = True
        self.logger.info("Starting container runtime monitoring")

        try:
            # Start monitoring tasks
            tasks = [
                asyncio.create_task(self._monitor_containers(container_filters)),
                asyncio.create_task(self._analyze_security_events()),
                asyncio.create_task(self._cleanup_old_data())
            ]

            await asyncio.gather(*tasks)

        except Exception as e:
            self.logger.error(f"Runtime monitoring failed: {e}")
        finally:
            self.monitoring_active = False

    async def stop_monitoring(self):
        """Stop runtime monitoring."""
        self.monitoring_active = False
        self.logger.info("Stopping container runtime monitoring")

        # Save baselines
        await self._save_container_baselines()

    async def _monitor_containers(self, container_filters: Optional[Dict[str, Any]]):
        """Monitor containers continuously."""
        while self.monitoring_active:
            try:
                # Get running containers
                containers = self.docker_client.containers.list(filters=container_filters)

                for container in containers:
                    await self._monitor_single_container(container)

                await asyncio.sleep(self.config.monitoring_interval)

            except Exception as e:
                self.logger.error(f"Container monitoring error: {e}")
                await asyncio.sleep(10)

    async def _monitor_single_container(self, container):
        """Monitor a single container for security events."""
        try:
            container_id = container.id
            container_name = container.name
            image_name = container.image.tags[0] if container.image.tags else container.image.id

            # Collect metrics
            metrics = await self._collect_container_metrics(container)

            # Store metrics
            self.metrics_history[container_id].append(metrics)

            # Get or create baseline
            baseline = await self._get_or_create_baseline(container)

            # Detect anomalies
            await self._detect_resource_anomalies(metrics, baseline)
            await self._detect_process_anomalies(container, baseline)
            await self._detect_network_anomalies(container, baseline)
            await self._detect_file_anomalies(container, baseline)

            # Update monitoring state
            self.monitored_containers[container_id] = {
                "name": container_name,
                "image": image_name,
                "last_monitored": datetime.now(timezone.utc),
                "baseline_id": baseline.profile_id if baseline else None
            }

        except Exception as e:
            self.logger.debug(f"Error monitoring container {container.name}: {e}")

    async def _collect_container_metrics(self, container) -> ContainerMetrics:
        """Collect comprehensive metrics from a container."""
        try:
            # Get container stats
            stats = container.stats(stream=False)

            # CPU metrics
            cpu_delta = stats['cpu_stats']['cpu_usage']['total_usage'] - \
                       stats['precpu_stats']['cpu_usage']['total_usage']
            system_delta = stats['cpu_stats']['system_cpu_usage'] - \
                          stats['precpu_stats']['system_cpu_usage']
            cpu_percent = (cpu_delta / system_delta) * len(stats['cpu_stats']['cpu_usage']['percpu_usage']) * 100.0

            # Memory metrics
            memory_usage = stats['memory_stats']['usage']
            memory_limit = stats['memory_stats']['limit']
            memory_percent = (memory_usage / memory_limit) * 100.0

            # Network metrics
            network_stats = stats.get('networks', {})
            network_rx_bytes = sum(net['rx_bytes'] for net in network_stats.values())
            network_tx_bytes = sum(net['tx_bytes'] for net in network_stats.values())
            network_rx_packets = sum(net['rx_packets'] for net in network_stats.values())
            network_tx_packets = sum(net['tx_packets'] for net in network_stats.values())

            # File system metrics
            blkio_stats = stats.get('blkio_stats', {})
            fs_read_bytes = sum(stat['value'] for stat in blkio_stats.get('io_service_bytes_recursive', [])
                               if stat['op'] == 'Read')
            fs_write_bytes = sum(stat['value'] for stat in blkio_stats.get('io_service_bytes_recursive', [])
                                if stat['op'] == 'Write')

            # Process information
            running_processes = await self._get_container_processes(container)

            return ContainerMetrics(
                container_id=container.id,
                container_name=container.name,
                image_name=container.image.tags[0] if container.image.tags else container.image.id,
                timestamp=datetime.now(timezone.utc),
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                memory_usage=memory_usage,
                memory_limit=memory_limit,
                network_rx_bytes=network_rx_bytes,
                network_tx_bytes=network_tx_bytes,
                network_rx_packets=network_rx_packets,
                network_tx_packets=network_tx_packets,
                process_count=len(running_processes),
                running_processes=running_processes,
                fs_read_bytes=fs_read_bytes,
                fs_write_bytes=fs_write_bytes
            )

        except Exception as e:
            self.logger.debug(f"Error collecting metrics: {e}")
            return None

    async def _get_container_processes(self, container) -> List[Dict[str, Any]]:
        """Get running processes in a container."""
        try:
            top_result = container.top()
            processes = []

            for process in top_result['Processes']:
                process_info = {
                    'pid': process[1],
                    'command': ' '.join(process[7:]),
                    'user': process[0],
                    'cpu': process[2],
                    'mem': process[3],
                    'start_time': process[4]
                }
                processes.append(process_info)

            return processes

        except Exception as e:
            self.logger.debug(f"Error getting container processes: {e}")
            return []

    async def _get_or_create_baseline(self, container) -> Optional[ContainerProfileBaseline]:
        """Get existing baseline or create new one for container."""
        image_name = container.image.tags[0] if container.image.tags else container.image.id

        # Check if baseline exists
        for baseline in self.container_baselines.values():
            if baseline.container_image == image_name:
                return baseline

        # Create new baseline
        baseline_id = f"baseline_{hashlib.md5(image_name.encode()).hexdigest()}"
        baseline = ContainerProfileBaseline(
            container_image=image_name,
            profile_id=baseline_id,
            created_timestamp=datetime.now(timezone.utc),
            avg_cpu_percent=0.0,
            max_cpu_percent=0.0,
            avg_memory_percent=0.0,
            max_memory_percent=0.0
        )

        self.container_baselines[baseline_id] = baseline

        # Start learning period
        await self._start_baseline_learning(container, baseline)

        return baseline

    async def _start_baseline_learning(self, container, baseline: ContainerProfileBaseline):
        """Start learning baseline behavior for a container."""
        self.logger.info(f"Starting baseline learning for {container.name}")

        # This would implement the learning logic
        # For now, we'll set some reasonable defaults
        baseline.avg_cpu_percent = 10.0
        baseline.max_cpu_percent = 50.0
        baseline.avg_memory_percent = 20.0
        baseline.max_memory_percent = 60.0

    async def _detect_resource_anomalies(self, metrics: ContainerMetrics, baseline: Optional[ContainerProfileBaseline]):
        """Detect resource usage anomalies."""
        if not metrics or not baseline:
            return

        # CPU anomaly detection
        if metrics.cpu_percent > self.config.cpu_threshold:
            await self._create_security_event(
                event_type="resource",
                severity="HIGH" if metrics.cpu_percent > 90 else "MEDIUM",
                container_id=metrics.container_id,
                container_name=metrics.container_name,
                image_name=metrics.image_name,
                title="High CPU Usage Detected",
                description=f"Container CPU usage ({metrics.cpu_percent:.1f}%) exceeds threshold ({self.config.cpu_threshold}%)",
                details={
                    "cpu_percent": metrics.cpu_percent,
                    "threshold": self.config.cpu_threshold,
                    "baseline_avg": baseline.avg_cpu_percent,
                    "baseline_max": baseline.max_cpu_percent
                },
                threat_category="resource_exhaustion",
                attack_techniques=["T1496"],  # Resource Hijacking
                recommended_actions=[
                    "Investigate running processes",
                    "Check for cryptocurrency mining",
                    "Review container resource limits"
                ]
            )

        # Memory anomaly detection
        if metrics.memory_percent > self.config.memory_threshold:
            await self._create_security_event(
                event_type="resource",
                severity="HIGH" if metrics.memory_percent > 95 else "MEDIUM",
                container_id=metrics.container_id,
                container_name=metrics.container_name,
                image_name=metrics.image_name,
                title="High Memory Usage Detected",
                description=f"Container memory usage ({metrics.memory_percent:.1f}%) exceeds threshold ({self.config.memory_threshold}%)",
                details={
                    "memory_percent": metrics.memory_percent,
                    "memory_usage": metrics.memory_usage,
                    "memory_limit": metrics.memory_limit,
                    "threshold": self.config.memory_threshold
                },
                threat_category="resource_exhaustion",
                recommended_actions=[
                    "Check for memory leaks",
                    "Review application memory usage",
                    "Consider increasing memory limits"
                ]
            )

    async def _detect_process_anomalies(self, container, baseline: Optional[ContainerProfileBaseline]):
        """Detect suspicious process activities."""
        try:
            processes = await self._get_container_processes(container)

            for process in processes:
                command = process.get('command', '')

                # Check for suspicious process patterns
                for pattern in self.suspicious_process_regex:
                    if pattern.search(command):
                        await self._create_security_event(
                            event_type="process",
                            severity="HIGH",
                            container_id=container.id,
                            container_name=container.name,
                            image_name=container.image.tags[0] if container.image.tags else container.image.id,
                            title="Suspicious Process Detected",
                            description=f"Suspicious command pattern detected: {command}",
                            details={
                                "command": command,
                                "pid": process.get('pid'),
                                "user": process.get('user'),
                                "pattern_matched": pattern.pattern
                            },
                            process_info=process,
                            threat_category="execution",
                            attack_techniques=["T1059"],  # Command and Scripting Interpreter
                            recommended_actions=[
                                "Investigate process origin",
                                "Check for unauthorized access",
                                "Review container security policies"
                            ]
                        )

                # Check if process is in baseline (if learning is complete)
                if baseline and baseline.confidence_score > 0.8:
                    process_name = command.split()[0] if command else ""
                    if process_name and process_name not in baseline.allowed_processes:
                        # Check if it matches allowed patterns
                        pattern_matched = any(re.search(pattern, command)
                                            for pattern in baseline.allowed_process_patterns)

                        if not pattern_matched:
                            await self._create_security_event(
                                event_type="process",
                                severity="MEDIUM",
                                container_id=container.id,
                                container_name=container.name,
                                image_name=container.image.tags[0] if container.image.tags else container.image.id,
                                title="Unexpected Process Detected",
                                description=f"Process not in baseline: {command}",
                                details={
                                    "command": command,
                                    "baseline_processes": list(baseline.allowed_processes)
                                },
                                process_info=process,
                                threat_category="execution",
                                recommended_actions=[
                                    "Verify if process is legitimate",
                                    "Update baseline if necessary",
                                    "Check for container compromise"
                                ]
                            )

        except Exception as e:
            self.logger.debug(f"Error detecting process anomalies: {e}")

    async def _detect_network_anomalies(self, container, baseline: Optional[ContainerProfileBaseline]):
        """Detect suspicious network activities."""
        try:
            # Get network connections (this would require more advanced tooling in practice)
            # For now, we'll implement basic checks

            # Check for network patterns that might indicate compromise
            container_logs = container.logs(tail=100).decode('utf-8', errors='ignore')

            for pattern in self.suspicious_network_regex:
                matches = pattern.findall(container_logs)
                for match in matches:
                    await self._create_security_event(
                        event_type="network",
                        severity="HIGH",
                        container_id=container.id,
                        container_name=container.name,
                        image_name=container.image.tags[0] if container.image.tags else container.image.id,
                        title="Suspicious Network Activity Detected",
                        description=f"Suspicious network pattern in logs: {match}",
                        details={
                            "pattern_matched": pattern.pattern,
                            "match": match
                        },
                        threat_category="command_and_control",
                        attack_techniques=["T1071"],  # Application Layer Protocol
                        recommended_actions=[
                            "Block suspicious domains",
                            "Investigate network connections",
                            "Check for data exfiltration"
                        ]
                    )

        except Exception as e:
            self.logger.debug(f"Error detecting network anomalies: {e}")

    async def _detect_file_anomalies(self, container, baseline: Optional[ContainerProfileBaseline]):
        """Detect suspicious file system activities."""
        try:
            # Check container logs for file access patterns
            container_logs = container.logs(tail=100).decode('utf-8', errors='ignore')

            for pattern in self.sensitive_file_regex:
                matches = pattern.findall(container_logs)
                for match in matches:
                    await self._create_security_event(
                        event_type="file",
                        severity="HIGH",
                        container_id=container.id,
                        container_name=container.name,
                        image_name=container.image.tags[0] if container.image.tags else container.image.id,
                        title="Sensitive File Access Detected",
                        description=f"Access to sensitive file detected: {match}",
                        details={
                            "file_path": match,
                            "pattern_matched": pattern.pattern
                        },
                        file_info={"path": match},
                        threat_category="credential_access",
                        attack_techniques=["T1555"],  # Credentials from Password Stores
                        recommended_actions=[
                            "Verify legitimate access",
                            "Check file permissions",
                            "Review container privileges"
                        ]
                    )

        except Exception as e:
            self.logger.debug(f"Error detecting file anomalies: {e}")

    async def _create_security_event(
        self,
        event_type: str,
        severity: str,
        container_id: str,
        container_name: str,
        image_name: str,
        title: str,
        description: str,
        details: Optional[Dict[str, Any]] = None,
        threat_category: str = "",
        attack_techniques: Optional[List[str]] = None,
        process_info: Optional[Dict[str, Any]] = None,
        network_info: Optional[Dict[str, Any]] = None,
        file_info: Optional[Dict[str, Any]] = None,
        recommended_actions: Optional[List[str]] = None
    ):
        """Create and process a security event."""

        # Check cooldown
        cooldown_key = f"{container_id}_{event_type}_{title}"
        now = datetime.now(timezone.utc)

        if cooldown_key in self.alert_cooldowns:
            if (now - self.alert_cooldowns[cooldown_key]).total_seconds() < self.config.alert_cooldown:
                return

        # Create event
        event = SecurityEvent(
            event_id=f"event_{int(time.time())}_{len(self.security_events)}",
            event_type=event_type,
            severity=severity,
            timestamp=now,
            container_id=container_id,
            container_name=container_name,
            image_name=image_name,
            title=title,
            description=description,
            details=details or {},
            threat_category=threat_category,
            attack_techniques=attack_techniques or [],
            process_info=process_info,
            network_info=network_info,
            file_info=file_info,
            recommended_actions=recommended_actions or [],
            risk_score=self._calculate_event_risk_score(severity, threat_category),
            confidence=0.8  # Default confidence
        )

        # Store event
        self.security_events.append(event)

        # Update cooldown
        self.alert_cooldowns[cooldown_key] = now

        # Process event
        await self._process_security_event(event)

        self.logger.warning(f"Security event: {title} - {container_name} ({severity})")

    def _calculate_event_risk_score(self, severity: str, threat_category: str) -> float:
        """Calculate risk score for a security event."""
        severity_scores = {
            "CRITICAL": 9.0,
            "HIGH": 7.0,
            "MEDIUM": 5.0,
            "LOW": 3.0
        }

        category_multipliers = {
            "execution": 1.2,
            "credential_access": 1.3,
            "command_and_control": 1.1,
            "data_exfiltration": 1.4,
            "resource_exhaustion": 0.8
        }

        base_score = severity_scores.get(severity, 3.0)
        multiplier = category_multipliers.get(threat_category, 1.0)

        return min(base_score * multiplier, 10.0)

    async def _process_security_event(self, event: SecurityEvent):
        """Process and respond to a security event."""
        # Call registered event handlers
        for handler in self.event_handlers:
            try:
                await asyncio.get_event_loop().run_in_executor(None, handler, event)
            except Exception as e:
                self.logger.error(f"Event handler failed: {e}")

        # Send alerts
        await self._send_alerts(event)

        # Auto-remediation for critical events
        if event.severity == "CRITICAL" and event.auto_remediation:
            await self._auto_remediate_event(event)

    async def _send_alerts(self, event: SecurityEvent):
        """Send alerts through configured channels."""
        for channel in self.config.alert_channels:
            try:
                if channel == "log":
                    self.logger.critical(f"SECURITY ALERT: {event.title} - {event.description}")
                elif channel == "webhook" and self.config.webhook_url:
                    await self._send_webhook_alert(event)
            except Exception as e:
                self.logger.error(f"Failed to send alert via {channel}: {e}")

    async def _send_webhook_alert(self, event: SecurityEvent):
        """Send alert via webhook."""
        import aiohttp

        payload = {
            "event_id": event.event_id,
            "title": event.title,
            "severity": event.severity,
            "container_name": event.container_name,
            "image_name": event.image_name,
            "description": event.description,
            "timestamp": event.timestamp.isoformat(),
            "threat_category": event.threat_category,
            "risk_score": event.risk_score
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.config.webhook_url, json=payload) as response:
                if response.status == 200:
                    self.logger.info("Webhook alert sent successfully")
                else:
                    self.logger.error(f"Webhook alert failed: {response.status}")

    async def _auto_remediate_event(self, event: SecurityEvent):
        """Automatically remediate critical security events."""
        self.logger.info(f"Auto-remediating event: {event.event_id}")

        try:
            if event.threat_category == "execution" and event.severity == "CRITICAL":
                # Consider stopping the container for critical execution threats
                container = self.docker_client.containers.get(event.container_id)
                self.logger.warning(f"Stopping container {event.container_name} due to critical threat")
                # container.stop()  # Uncomment to enable auto-stopping

        except Exception as e:
            self.logger.error(f"Auto-remediation failed: {e}")

    async def _analyze_security_events(self):
        """Analyze security events for patterns and trends."""
        while self.monitoring_active:
            try:
                # Analyze events for patterns
                await self._detect_attack_patterns()
                await self._update_threat_intelligence()

                await asyncio.sleep(300)  # Analyze every 5 minutes

            except Exception as e:
                self.logger.error(f"Event analysis error: {e}")
                await asyncio.sleep(60)

    async def _detect_attack_patterns(self):
        """Detect multi-stage attack patterns."""
        # This would implement correlation logic to detect complex attacks
        # For now, we'll implement basic pattern detection

        recent_events = [event for event in self.security_events
                        if (datetime.now(timezone.utc) - event.timestamp).total_seconds() < 3600]

        # Group events by container
        container_events = defaultdict(list)
        for event in recent_events:
            container_events[event.container_id].append(event)

        # Look for suspicious patterns
        for container_id, events in container_events.items():
            if len(events) >= 3:
                # Multiple events in short timeframe
                event_types = {event.event_type for event in events}
                if len(event_types) >= 2:
                    self.logger.warning(f"Multiple event types detected for container {container_id}: {event_types}")

    async def _update_threat_intelligence(self):
        """Update threat intelligence based on observed events."""
        # This would implement learning from events to improve detection
        pass

    async def _cleanup_old_data(self):
        """Clean up old metrics and events."""
        while self.monitoring_active:
            try:
                cutoff_time = datetime.now(timezone.utc) - timedelta(days=self.config.metrics_retention_days)

                # Clean up old events
                self.security_events = deque([
                    event for event in self.security_events
                    if event.timestamp > cutoff_time
                ], maxlen=self.security_events.maxlen)

                # Clean up old metrics
                for container_id in list(self.metrics_history.keys()):
                    old_metrics = deque([
                        metrics for metrics in self.metrics_history[container_id]
                        if metrics.timestamp > cutoff_time
                    ], maxlen=self.metrics_history[container_id].maxlen)
                    self.metrics_history[container_id] = old_metrics

                await asyncio.sleep(3600)  # Clean up every hour

            except Exception as e:
                self.logger.error(f"Cleanup error: {e}")
                await asyncio.sleep(3600)

    async def _load_container_baselines(self):
        """Load existing container baselines."""
        try:
            baseline_file = Path("/tmp/nova_forge_runtime_monitoring/baselines.json")
            if baseline_file.exists():
                async with aiofiles.open(baseline_file, 'r') as f:
                    content = await f.read()
                    baselines_data = json.loads(content)

                    for baseline_data in baselines_data:
                        baseline = ContainerProfileBaseline(**baseline_data)
                        self.container_baselines[baseline.profile_id] = baseline

                self.logger.info(f"Loaded {len(self.container_baselines)} container baselines")

        except Exception as e:
            self.logger.debug(f"No existing baselines found: {e}")

    async def _save_container_baselines(self):
        """Save container baselines to disk."""
        try:
            baseline_file = Path("/tmp/nova_forge_runtime_monitoring/baselines.json")
            baseline_file.parent.mkdir(exist_ok=True)

            baselines_data = [asdict(baseline) for baseline in self.container_baselines.values()]

            async with aiofiles.open(baseline_file, 'w') as f:
                await f.write(json.dumps(baselines_data, indent=2, default=str))

            self.logger.info(f"Saved {len(self.container_baselines)} container baselines")

        except Exception as e:
            self.logger.error(f"Failed to save baselines: {e}")

    def add_event_handler(self, handler: Callable[[SecurityEvent], None]):
        """Add a custom event handler."""
        self.event_handlers.append(handler)

    def get_security_events(
        self,
        container_id: Optional[str] = None,
        severity: Optional[str] = None,
        hours: int = 24
    ) -> List[SecurityEvent]:
        """Get security events based on filters."""
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)

        filtered_events = [
            event for event in self.security_events
            if event.timestamp > cutoff_time
        ]

        if container_id:
            filtered_events = [e for e in filtered_events if e.container_id == container_id]

        if severity:
            filtered_events = [e for e in filtered_events if e.severity == severity]

        return filtered_events

    def get_container_metrics(self, container_id: str, hours: int = 1) -> List[ContainerMetrics]:
        """Get container metrics for a specific time period."""
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)

        if container_id in self.metrics_history:
            return [
                metrics for metrics in self.metrics_history[container_id]
                if metrics.timestamp > cutoff_time
            ]

        return []


async def main():
    """Main CLI interface for runtime monitoring."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Container Runtime Security Monitor")
    parser.add_argument("--monitoring-interval", type=int, default=30,
                       help="Monitoring interval in seconds")
    parser.add_argument("--cpu-threshold", type=float, default=80.0,
                       help="CPU usage threshold percentage")
    parser.add_argument("--memory-threshold", type=float, default=80.0,
                       help="Memory usage threshold percentage")
    parser.add_argument("--webhook-url", help="Webhook URL for alerts")
    parser.add_argument("--container-filter", help="Container name filter")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Create configuration
    config = RuntimeSecurityConfig(
        monitoring_interval=args.monitoring_interval,
        cpu_threshold=args.cpu_threshold,
        memory_threshold=args.memory_threshold,
        webhook_url=args.webhook_url
    )

    # Initialize monitor
    monitor = ContainerRuntimeMonitor(config)

    if not await monitor.initialize():
        print("Failed to initialize runtime monitor")
        exit(1)

    # Set up container filters
    container_filters = {}
    if args.container_filter:
        container_filters["name"] = args.container_filter

    try:
        print(f"Starting runtime monitoring with {args.monitoring_interval}s interval")
        await monitor.start_monitoring(container_filters)

    except KeyboardInterrupt:
        print("\nStopping runtime monitoring...")
        await monitor.stop_monitoring()

    except Exception as e:
        print(f"Runtime monitoring failed: {e}")
        exit(1)


if __name__ == "__main__":
    asyncio.run(main())