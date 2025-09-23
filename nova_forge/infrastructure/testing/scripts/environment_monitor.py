#!/usr/bin/env python3
"""
Nova Forge Test Environment Monitor

Real-time monitoring and health checking for test environments.
Provides metrics collection, alerting, and optimization recommendations.
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import aiohttp
import redis
import yaml
from kubernetes import client, config
from kubernetes.client.rest import ApiException
from prometheus_client import CollectorRegistry, Gauge, push_to_gateway

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TestEnvironmentMonitor:
    """Monitors test environment health, performance, and resource usage."""

    def __init__(self, config_path: str = "config/monitor.yaml"):
        """Initialize the monitor with configuration."""
        self.config = self._load_config(config_path)
        self.k8s_client = self._init_kubernetes_client()
        self.redis_client = self._init_redis_client()
        self.metrics_registry = CollectorRegistry()
        self._init_metrics()

    def _load_config(self, config_path: str) -> Dict:
        """Load monitor configuration."""
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Config file {config_path} not found, using defaults")
            return self._default_config()

    def _default_config(self) -> Dict:
        """Return default configuration."""
        return {
            "monitoring": {
                "interval": 30,
                "health_check_timeout": 10,
                "resource_threshold": {
                    "cpu_usage": 80,
                    "memory_usage": 80,
                    "disk_usage": 85
                }
            },
            "alerting": {
                "enabled": True,
                "channels": ["slack", "email"],
                "escalation_timeout": 300
            },
            "metrics": {
                "pushgateway_url": os.getenv('PROMETHEUS_PUSHGATEWAY', 'http://pushgateway:9091'),
                "collection_enabled": True
            },
            "optimization": {
                "auto_scale": True,
                "resource_recommendations": True,
                "performance_tuning": True
            }
        }

    def _init_kubernetes_client(self):
        """Initialize Kubernetes client."""
        try:
            config.load_incluster_config()
        except:
            config.load_kube_config()
        return client.ApiClient()

    def _init_redis_client(self):
        """Initialize Redis client for state management."""
        redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
        return redis.from_url(redis_url)

    def _init_metrics(self):
        """Initialize Prometheus metrics."""
        self.metrics = {
            'environment_health': Gauge(
                'test_environment_health_score',
                'Health score of test environment',
                ['environment_id', 'namespace'],
                registry=self.metrics_registry
            ),
            'resource_usage_cpu': Gauge(
                'test_environment_cpu_usage_percent',
                'CPU usage percentage of test environment',
                ['environment_id', 'namespace', 'pod'],
                registry=self.metrics_registry
            ),
            'resource_usage_memory': Gauge(
                'test_environment_memory_usage_percent',
                'Memory usage percentage of test environment',
                ['environment_id', 'namespace', 'pod'],
                registry=self.metrics_registry
            ),
            'test_execution_duration': Gauge(
                'test_environment_execution_duration_seconds',
                'Duration of test execution',
                ['environment_id', 'test_id', 'status'],
                registry=self.metrics_registry
            ),
            'environment_uptime': Gauge(
                'test_environment_uptime_seconds',
                'Uptime of test environment',
                ['environment_id', 'namespace'],
                registry=self.metrics_registry
            )
        }

    async def monitor_environments(self):
        """Main monitoring loop for all test environments."""
        logger.info("Starting test environment monitoring")

        while True:
            try:
                # Get list of active environments
                environments = await self._get_active_environments()

                # Monitor each environment
                monitoring_tasks = [
                    self._monitor_environment(env) for env in environments
                ]

                if monitoring_tasks:
                    await asyncio.gather(*monitoring_tasks, return_exceptions=True)

                # Push metrics to Prometheus
                await self._push_metrics()

                # Wait for next monitoring cycle
                await asyncio.sleep(self.config["monitoring"]["interval"])

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(10)

    async def _get_active_environments(self) -> List[Dict]:
        """Get list of active test environments."""
        environments = []
        env_data = self.redis_client.hgetall("test_environments")

        for env_id, data in env_data.items():
            try:
                metadata = json.loads(data)
                # Check if environment has expired
                expires_at = datetime.fromisoformat(metadata["expires_at"])
                if expires_at > datetime.utcnow():
                    environments.append(metadata)
            except Exception as e:
                logger.warning(f"Failed to parse environment data for {env_id}: {e}")

        return environments

    async def _monitor_environment(self, environment: Dict):
        """Monitor a single test environment."""
        environment_id = environment["environment_id"]
        namespace = environment["namespace"]

        try:
            # Check health
            health_score = await self._check_environment_health(environment)
            self.metrics['environment_health'].labels(
                environment_id=environment_id,
                namespace=namespace
            ).set(health_score)

            # Monitor resource usage
            await self._monitor_resource_usage(environment)

            # Check service availability
            await self._check_service_availability(environment)

            # Monitor test execution
            await self._monitor_test_execution(environment)

            # Calculate uptime
            await self._calculate_uptime(environment)

            # Generate optimization recommendations
            await self._generate_optimization_recommendations(environment)

            # Check for alerts
            await self._check_alerts(environment, health_score)

        except Exception as e:
            logger.error(f"Failed to monitor environment {environment_id}: {e}")

    async def _check_environment_health(self, environment: Dict) -> float:
        """Calculate health score for an environment."""
        environment_id = environment["environment_id"]
        namespace = environment["namespace"]

        health_score = 100.0
        v1 = client.CoreV1Api(self.k8s_client)

        try:
            # Check pod health
            pods = v1.list_namespaced_pod(namespace=namespace)
            total_pods = len(pods.items)
            healthy_pods = 0

            for pod in pods.items:
                if pod.status.phase == "Running":
                    # Check readiness
                    ready_conditions = [
                        condition for condition in (pod.status.conditions or [])
                        if condition.type == "Ready" and condition.status == "True"
                    ]
                    if ready_conditions:
                        healthy_pods += 1

            if total_pods > 0:
                pod_health_ratio = healthy_pods / total_pods
                health_score *= pod_health_ratio
            else:
                health_score = 0

            # Check service endpoints
            services = v1.list_namespaced_service(namespace=namespace)
            service_health_ratio = 1.0

            for service in services.items:
                try:
                    endpoints = v1.read_namespaced_endpoints(
                        name=service.metadata.name,
                        namespace=namespace
                    )
                    if not endpoints.subsets:
                        service_health_ratio *= 0.8  # Reduce score for services without endpoints
                except ApiException:
                    service_health_ratio *= 0.5  # Reduce score for unavailable services

            health_score *= service_health_ratio

            # Store health data
            health_data = {
                "score": health_score,
                "total_pods": total_pods,
                "healthy_pods": healthy_pods,
                "timestamp": datetime.utcnow().isoformat()
            }

            self.redis_client.hset(
                f"health:{environment_id}",
                "latest",
                json.dumps(health_data)
            )

            return health_score

        except ApiException as e:
            logger.error(f"Failed to check health for {environment_id}: {e}")
            return 0.0

    async def _monitor_resource_usage(self, environment: Dict):
        """Monitor resource usage for an environment."""
        environment_id = environment["environment_id"]
        namespace = environment["namespace"]

        try:
            # Get metrics from Kubernetes metrics server
            metrics_v1beta1 = client.MetricsV1beta1Api(self.k8s_client)

            # Get pod metrics
            pod_metrics = metrics_v1beta1.list_namespaced_pod_metrics(namespace=namespace)

            for pod_metric in pod_metrics.items:
                pod_name = pod_metric.metadata.name

                for container in pod_metric.containers:
                    # CPU usage
                    cpu_usage = self._parse_cpu_usage(container.usage.get('cpu', '0'))
                    self.metrics['resource_usage_cpu'].labels(
                        environment_id=environment_id,
                        namespace=namespace,
                        pod=pod_name
                    ).set(cpu_usage)

                    # Memory usage
                    memory_usage = self._parse_memory_usage(container.usage.get('memory', '0'))
                    self.metrics['resource_usage_memory'].labels(
                        environment_id=environment_id,
                        namespace=namespace,
                        pod=pod_name
                    ).set(memory_usage)

            # Store resource usage data
            resource_data = {
                "cpu_usage": cpu_usage,
                "memory_usage": memory_usage,
                "timestamp": datetime.utcnow().isoformat()
            }

            self.redis_client.lpush(
                f"resources:{environment_id}",
                json.dumps(resource_data)
            )

            # Keep only last 100 entries
            self.redis_client.ltrim(f"resources:{environment_id}", 0, 99)

        except Exception as e:
            logger.warning(f"Failed to get resource metrics for {environment_id}: {e}")

    def _parse_cpu_usage(self, cpu_str: str) -> float:
        """Parse CPU usage string to percentage."""
        if cpu_str.endswith('n'):
            return float(cpu_str[:-1]) / 1000000000  # nanocores to cores
        elif cpu_str.endswith('m'):
            return float(cpu_str[:-1]) / 1000  # millicores to cores
        else:
            return float(cpu_str)

    def _parse_memory_usage(self, memory_str: str) -> float:
        """Parse memory usage string to MB."""
        if memory_str.endswith('Ki'):
            return float(memory_str[:-2]) / 1024  # KiB to MB
        elif memory_str.endswith('Mi'):
            return float(memory_str[:-2])  # MiB to MB
        elif memory_str.endswith('Gi'):
            return float(memory_str[:-2]) * 1024  # GiB to MB
        else:
            return float(memory_str) / (1024 * 1024)  # Bytes to MB

    async def _check_service_availability(self, environment: Dict):
        """Check availability of services in the environment."""
        environment_id = environment["environment_id"]
        namespace = environment["namespace"]
        services = environment.get("services", {})

        availability_data = {}

        for service_name, service_config in services.items():
            try:
                # Test service connectivity
                host = service_config.get("host", "")
                port = service_config.get("port", 80)

                if host and port:
                    # Simple TCP connection test
                    try:
                        reader, writer = await asyncio.wait_for(
                            asyncio.open_connection(host, port),
                            timeout=self.config["monitoring"]["health_check_timeout"]
                        )
                        writer.close()
                        await writer.wait_closed()
                        availability_data[service_name] = True
                    except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
                        availability_data[service_name] = False
                else:
                    availability_data[service_name] = None  # Unknown

            except Exception as e:
                logger.warning(f"Failed to check availability for {service_name}: {e}")
                availability_data[service_name] = False

        # Store availability data
        availability_record = {
            "services": availability_data,
            "timestamp": datetime.utcnow().isoformat()
        }

        self.redis_client.lpush(
            f"availability:{environment_id}",
            json.dumps(availability_record)
        )

        # Keep only last 100 entries
        self.redis_client.ltrim(f"availability:{environment_id}", 0, 99)

    async def _monitor_test_execution(self, environment: Dict):
        """Monitor test execution within the environment."""
        environment_id = environment["environment_id"]

        # Get active tests for this environment
        active_tests = self.redis_client.smembers(f"active_tests:{environment_id}")

        for test_id in active_tests:
            test_data = self.redis_client.hgetall(f"test:{test_id}")

            if test_data:
                start_time = datetime.fromisoformat(test_data.get('start_time', ''))
                current_time = datetime.utcnow()
                duration = (current_time - start_time).total_seconds()

                self.metrics['test_execution_duration'].labels(
                    environment_id=environment_id,
                    test_id=test_id,
                    status=test_data.get('status', 'unknown')
                ).set(duration)

    async def _calculate_uptime(self, environment: Dict):
        """Calculate environment uptime."""
        environment_id = environment["environment_id"]
        namespace = environment["namespace"]

        created_at = datetime.fromisoformat(environment["created_at"])
        current_time = datetime.utcnow()
        uptime_seconds = (current_time - created_at).total_seconds()

        self.metrics['environment_uptime'].labels(
            environment_id=environment_id,
            namespace=namespace
        ).set(uptime_seconds)

    async def _generate_optimization_recommendations(self, environment: Dict):
        """Generate optimization recommendations for the environment."""
        environment_id = environment["environment_id"]

        if not self.config["optimization"]["resource_recommendations"]:
            return

        recommendations = []

        # Analyze resource usage patterns
        resource_history = self.redis_client.lrange(f"resources:{environment_id}", 0, 99)

        if len(resource_history) >= 10:  # Need sufficient data
            cpu_usage_values = []
            memory_usage_values = []

            for entry in resource_history:
                data = json.loads(entry)
                cpu_usage_values.append(data.get("cpu_usage", 0))
                memory_usage_values.append(data.get("memory_usage", 0))

            avg_cpu = sum(cpu_usage_values) / len(cpu_usage_values)
            avg_memory = sum(memory_usage_values) / len(memory_usage_values)

            # Generate recommendations based on usage patterns
            if avg_cpu < 20:
                recommendations.append({
                    "type": "resource_optimization",
                    "message": "CPU usage is consistently low, consider reducing CPU requests",
                    "impact": "cost_reduction",
                    "confidence": 0.8
                })
            elif avg_cpu > 80:
                recommendations.append({
                    "type": "resource_optimization",
                    "message": "CPU usage is consistently high, consider increasing CPU limits",
                    "impact": "performance_improvement",
                    "confidence": 0.9
                })

            if avg_memory < 30:
                recommendations.append({
                    "type": "resource_optimization",
                    "message": "Memory usage is consistently low, consider reducing memory requests",
                    "impact": "cost_reduction",
                    "confidence": 0.8
                })
            elif avg_memory > 80:
                recommendations.append({
                    "type": "resource_optimization",
                    "message": "Memory usage is consistently high, consider increasing memory limits",
                    "impact": "performance_improvement",
                    "confidence": 0.9
                })

            # Store recommendations
            if recommendations:
                recommendation_data = {
                    "recommendations": recommendations,
                    "generated_at": datetime.utcnow().isoformat(),
                    "data_points": len(resource_history)
                }

                self.redis_client.hset(
                    f"recommendations:{environment_id}",
                    "latest",
                    json.dumps(recommendation_data)
                )

    async def _check_alerts(self, environment: Dict, health_score: float):
        """Check if any alerts should be triggered."""
        environment_id = environment["environment_id"]

        if not self.config["alerting"]["enabled"]:
            return

        alerts = []

        # Health score alert
        if health_score < 50:
            alerts.append({
                "type": "health",
                "severity": "critical",
                "message": f"Environment {environment_id} health score is critically low: {health_score:.1f}%"
            })
        elif health_score < 70:
            alerts.append({
                "type": "health",
                "severity": "warning",
                "message": f"Environment {environment_id} health score is low: {health_score:.1f}%"
            })

        # Resource usage alerts
        resource_data = self.redis_client.lrange(f"resources:{environment_id}", 0, 4)
        if len(resource_data) >= 5:
            recent_cpu = []
            recent_memory = []

            for entry in resource_data:
                data = json.loads(entry)
                recent_cpu.append(data.get("cpu_usage", 0))
                recent_memory.append(data.get("memory_usage", 0))

            avg_cpu = sum(recent_cpu) / len(recent_cpu)
            avg_memory = sum(recent_memory) / len(recent_memory)

            cpu_threshold = self.config["monitoring"]["resource_threshold"]["cpu_usage"]
            memory_threshold = self.config["monitoring"]["resource_threshold"]["memory_usage"]

            if avg_cpu > cpu_threshold:
                alerts.append({
                    "type": "resource",
                    "severity": "warning",
                    "message": f"Environment {environment_id} CPU usage is high: {avg_cpu:.1f}%"
                })

            if avg_memory > memory_threshold:
                alerts.append({
                    "type": "resource",
                    "severity": "warning",
                    "message": f"Environment {environment_id} memory usage is high: {avg_memory:.1f}%"
                })

        # Store and process alerts
        if alerts:
            await self._process_alerts(environment_id, alerts)

    async def _process_alerts(self, environment_id: str, alerts: List[Dict]):
        """Process and send alerts."""
        alert_data = {
            "environment_id": environment_id,
            "alerts": alerts,
            "timestamp": datetime.utcnow().isoformat()
        }

        # Store alert
        self.redis_client.lpush(
            f"alerts:{environment_id}",
            json.dumps(alert_data)
        )

        # Keep only last 50 alerts
        self.redis_client.ltrim(f"alerts:{environment_id}", 0, 49)

        # Send notifications
        for channel in self.config["alerting"]["channels"]:
            await self._send_alert_notification(channel, alert_data)

    async def _send_alert_notification(self, channel: str, alert_data: Dict):
        """Send alert notification to specified channel."""
        try:
            if channel == "slack":
                await self._send_slack_alert(alert_data)
            elif channel == "email":
                await self._send_email_alert(alert_data)
            else:
                logger.warning(f"Unknown alert channel: {channel}")
        except Exception as e:
            logger.error(f"Failed to send alert to {channel}: {e}")

    async def _send_slack_alert(self, alert_data: Dict):
        """Send alert to Slack."""
        slack_webhook = os.getenv('SLACK_WEBHOOK_URL')
        if not slack_webhook:
            logger.warning("Slack webhook URL not configured")
            return

        message = {
            "text": f"🚨 Test Environment Alert",
            "attachments": [
                {
                    "color": "danger" if any(alert["severity"] == "critical" for alert in alert_data["alerts"]) else "warning",
                    "fields": [
                        {
                            "title": "Environment ID",
                            "value": alert_data["environment_id"],
                            "short": True
                        },
                        {
                            "title": "Timestamp",
                            "value": alert_data["timestamp"],
                            "short": True
                        },
                        {
                            "title": "Alerts",
                            "value": "\n".join([f"• {alert['message']}" for alert in alert_data["alerts"]]),
                            "short": False
                        }
                    ]
                }
            ]
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(slack_webhook, json=message) as response:
                if response.status != 200:
                    logger.error(f"Failed to send Slack alert: {response.status}")

    async def _push_metrics(self):
        """Push metrics to Prometheus pushgateway."""
        if not self.config["metrics"]["collection_enabled"]:
            return

        pushgateway_url = self.config["metrics"]["pushgateway_url"]
        if not pushgateway_url:
            return

        try:
            push_to_gateway(
                pushgateway_url,
                job='test-environment-monitor',
                registry=self.metrics_registry
            )
        except Exception as e:
            logger.error(f"Failed to push metrics to Prometheus: {e}")

    async def get_environment_metrics(self, environment_id: str) -> Dict:
        """Get comprehensive metrics for an environment."""
        metrics = {}

        # Health data
        health_data = self.redis_client.hget(f"health:{environment_id}", "latest")
        if health_data:
            metrics["health"] = json.loads(health_data)

        # Resource usage history
        resource_history = self.redis_client.lrange(f"resources:{environment_id}", 0, 99)
        metrics["resource_usage"] = [json.loads(entry) for entry in resource_history]

        # Availability history
        availability_history = self.redis_client.lrange(f"availability:{environment_id}", 0, 99)
        metrics["availability"] = [json.loads(entry) for entry in availability_history]

        # Recent alerts
        recent_alerts = self.redis_client.lrange(f"alerts:{environment_id}", 0, 9)
        metrics["alerts"] = [json.loads(entry) for entry in recent_alerts]

        # Recommendations
        recommendations = self.redis_client.hget(f"recommendations:{environment_id}", "latest")
        if recommendations:
            metrics["recommendations"] = json.loads(recommendations)

        return metrics


async def main():
    """Main function for running the monitor."""
    monitor = TestEnvironmentMonitor()

    try:
        await monitor.monitor_environments()
    except KeyboardInterrupt:
        logger.info("Shutting down monitor")


if __name__ == "__main__":
    asyncio.run(main())