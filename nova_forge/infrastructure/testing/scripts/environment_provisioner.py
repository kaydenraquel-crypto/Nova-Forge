#!/usr/bin/env python3
"""
Nova Forge Test Environment Provisioner

Automated test environment provisioning and management system.
Handles dynamic creation, configuration, and lifecycle management of test environments.
"""

import asyncio
import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import aiohttp
import redis
import yaml
from kubernetes import client, config
from kubernetes.client.rest import ApiException

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TestEnvironmentProvisioner:
    """Manages automated test environment provisioning and lifecycle."""

    def __init__(self, config_path: str = "config/provisioner.yaml"):
        """Initialize the provisioner with configuration."""
        self.config = self._load_config(config_path)
        self.k8s_client = self._init_kubernetes_client()
        self.redis_client = self._init_redis_client()
        self.environment_registry = {}
        self.provision_queue = asyncio.Queue()
        self.cleanup_queue = asyncio.Queue()

    def _load_config(self, config_path: str) -> Dict:
        """Load provisioner configuration."""
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Config file {config_path} not found, using defaults")
            return self._default_config()

    def _default_config(self) -> Dict:
        """Return default configuration."""
        return {
            "provisioning": {
                "timeout": 300,
                "max_environments": 20,
                "default_ttl": 3600,
                "resource_quotas": {
                    "cpu": "2",
                    "memory": "4Gi",
                    "storage": "10Gi"
                }
            },
            "templates": {
                "standard": {
                    "cpu_request": "100m",
                    "cpu_limit": "1000m",
                    "memory_request": "256Mi",
                    "memory_limit": "2Gi"
                },
                "performance": {
                    "cpu_request": "500m",
                    "cpu_limit": "2000m",
                    "memory_request": "1Gi",
                    "memory_limit": "4Gi"
                }
            },
            "monitoring": {
                "health_check_interval": 60,
                "metrics_collection": True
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

    async def provision_environment(
        self,
        test_id: str,
        template: str = "standard",
        ttl: Optional[int] = None,
        custom_config: Optional[Dict] = None
    ) -> Dict:
        """
        Provision a new test environment.

        Args:
            test_id: Unique identifier for the test
            template: Environment template to use
            ttl: Time to live in seconds
            custom_config: Custom configuration overrides

        Returns:
            Environment metadata including connection details
        """
        environment_id = f"test-env-{test_id}-{uuid.uuid4().hex[:8]}"

        logger.info(f"Provisioning environment {environment_id} for test {test_id}")

        try:
            # Check environment limits
            if await self._check_environment_limits():
                raise Exception("Maximum number of environments reached")

            # Create namespace
            namespace_name = f"nova-forge-{environment_id}"
            await self._create_namespace(namespace_name, environment_id, test_id)

            # Apply resource quotas
            await self._apply_resource_quotas(namespace_name, template)

            # Deploy environment services
            services = await self._deploy_environment_services(
                namespace_name, template, custom_config
            )

            # Configure networking
            await self._configure_networking(namespace_name)

            # Set up monitoring
            await self._setup_monitoring(namespace_name, environment_id)

            # Register environment
            environment_metadata = {
                "environment_id": environment_id,
                "test_id": test_id,
                "namespace": namespace_name,
                "template": template,
                "status": "ready",
                "created_at": datetime.utcnow().isoformat(),
                "expires_at": (
                    datetime.utcnow() +
                    timedelta(seconds=ttl or self.config["provisioning"]["default_ttl"])
                ).isoformat(),
                "services": services,
                "custom_config": custom_config or {}
            }

            await self._register_environment(environment_id, environment_metadata)

            # Schedule cleanup
            await self._schedule_cleanup(environment_id, ttl)

            logger.info(f"Environment {environment_id} provisioned successfully")
            return environment_metadata

        except Exception as e:
            logger.error(f"Failed to provision environment {environment_id}: {e}")
            await self._cleanup_failed_provision(environment_id)
            raise

    async def _check_environment_limits(self) -> bool:
        """Check if environment limits are exceeded."""
        active_envs = await self._get_active_environments()
        max_envs = self.config["provisioning"]["max_environments"]
        return len(active_envs) >= max_envs

    async def _create_namespace(self, namespace_name: str, environment_id: str, test_id: str):
        """Create Kubernetes namespace for the environment."""
        namespace_body = client.V1Namespace(
            metadata=client.V1ObjectMeta(
                name=namespace_name,
                labels={
                    "app": "nova-forge-test-environment",
                    "environment-id": environment_id,
                    "test-id": test_id,
                    "managed-by": "test-provisioner"
                },
                annotations={
                    "test-environment/created-at": datetime.utcnow().isoformat(),
                    "test-environment/provisioner": "nova-forge-provisioner"
                }
            )
        )

        v1 = client.CoreV1Api(self.k8s_client)
        try:
            v1.create_namespace(body=namespace_body)
            logger.info(f"Created namespace {namespace_name}")
        except ApiException as e:
            if e.status != 409:  # Ignore if already exists
                raise

    async def _apply_resource_quotas(self, namespace_name: str, template: str):
        """Apply resource quotas to the namespace."""
        template_config = self.config["templates"].get(template, self.config["templates"]["standard"])

        quota_body = client.V1ResourceQuota(
            metadata=client.V1ObjectMeta(name="test-env-quota"),
            spec=client.V1ResourceQuotaSpec(
                hard={
                    "requests.cpu": template_config.get("cpu_request", "100m"),
                    "limits.cpu": template_config.get("cpu_limit", "1000m"),
                    "requests.memory": template_config.get("memory_request", "256Mi"),
                    "limits.memory": template_config.get("memory_limit", "2Gi"),
                    "pods": "10",
                    "persistentvolumeclaims": "5"
                }
            )
        )

        v1 = client.CoreV1Api(self.k8s_client)
        try:
            v1.create_namespaced_resource_quota(
                namespace=namespace_name,
                body=quota_body
            )
            logger.info(f"Applied resource quotas to {namespace_name}")
        except ApiException as e:
            if e.status != 409:  # Ignore if already exists
                raise

    async def _deploy_environment_services(
        self,
        namespace_name: str,
        template: str,
        custom_config: Optional[Dict]
    ) -> Dict:
        """Deploy services required for the test environment."""
        services = {}

        # Deploy test database
        db_service = await self._deploy_test_database(namespace_name, template)
        services["database"] = db_service

        # Deploy test Redis cache
        cache_service = await self._deploy_test_cache(namespace_name, template)
        services["cache"] = cache_service

        # Deploy application services based on template
        if template == "performance":
            perf_service = await self._deploy_performance_tools(namespace_name)
            services["performance_tools"] = perf_service

        # Deploy custom services if specified
        if custom_config and "services" in custom_config:
            custom_services = await self._deploy_custom_services(
                namespace_name, custom_config["services"]
            )
            services.update(custom_services)

        return services

    async def _deploy_test_database(self, namespace_name: str, template: str) -> Dict:
        """Deploy PostgreSQL database for testing."""
        db_name = "test-db"

        # Create ConfigMap for database init scripts
        config_map = client.V1ConfigMap(
            metadata=client.V1ObjectMeta(name=f"{db_name}-config"),
            data={
                "init.sql": """
                    CREATE DATABASE test_database;
                    CREATE USER test_user WITH ENCRYPTED PASSWORD 'test_password';
                    GRANT ALL PRIVILEGES ON DATABASE test_database TO test_user;
                """
            }
        )

        # Create StatefulSet for PostgreSQL
        stateful_set = client.V1StatefulSet(
            metadata=client.V1ObjectMeta(name=db_name),
            spec=client.V1StatefulSetSpec(
                service_name=db_name,
                replicas=1,
                selector=client.V1LabelSelector(
                    match_labels={"app": db_name}
                ),
                template=client.V1PodTemplateSpec(
                    metadata=client.V1ObjectMeta(labels={"app": db_name}),
                    spec=client.V1PodSpec(
                        containers=[
                            client.V1Container(
                                name="postgres",
                                image="postgres:15-alpine",
                                env=[
                                    client.V1EnvVar(name="POSTGRES_DB", value="test_database"),
                                    client.V1EnvVar(name="POSTGRES_USER", value="test_user"),
                                    client.V1EnvVar(name="POSTGRES_PASSWORD", value="test_password")
                                ],
                                ports=[client.V1ContainerPort(container_port=5432)],
                                volume_mounts=[
                                    client.V1VolumeMount(
                                        name="postgres-storage",
                                        mount_path="/var/lib/postgresql/data"
                                    )
                                ]
                            )
                        ],
                        volumes=[
                            client.V1Volume(
                                name="postgres-storage",
                                empty_dir=client.V1EmptyDirVolumeSource()
                            )
                        ]
                    )
                )
            )
        )

        # Create Service
        service = client.V1Service(
            metadata=client.V1ObjectMeta(name=db_name),
            spec=client.V1ServiceSpec(
                selector={"app": db_name},
                ports=[client.V1ServicePort(port=5432, target_port=5432)]
            )
        )

        v1 = client.CoreV1Api(self.k8s_client)
        apps_v1 = client.AppsV1Api(self.k8s_client)

        try:
            v1.create_namespaced_config_map(namespace=namespace_name, body=config_map)
            apps_v1.create_namespaced_stateful_set(namespace=namespace_name, body=stateful_set)
            v1.create_namespaced_service(namespace=namespace_name, body=service)

            # Wait for database to be ready
            await self._wait_for_service_ready(namespace_name, db_name)

            return {
                "type": "postgresql",
                "host": f"{db_name}.{namespace_name}.svc.cluster.local",
                "port": 5432,
                "database": "test_database",
                "username": "test_user",
                "password": "test_password"
            }
        except ApiException as e:
            logger.error(f"Failed to deploy test database: {e}")
            raise

    async def _deploy_test_cache(self, namespace_name: str, template: str) -> Dict:
        """Deploy Redis cache for testing."""
        cache_name = "test-cache"

        # Create Deployment for Redis
        deployment = client.V1Deployment(
            metadata=client.V1ObjectMeta(name=cache_name),
            spec=client.V1DeploymentSpec(
                replicas=1,
                selector=client.V1LabelSelector(
                    match_labels={"app": cache_name}
                ),
                template=client.V1PodTemplateSpec(
                    metadata=client.V1ObjectMeta(labels={"app": cache_name}),
                    spec=client.V1PodSpec(
                        containers=[
                            client.V1Container(
                                name="redis",
                                image="redis:7-alpine",
                                ports=[client.V1ContainerPort(container_port=6379)],
                                command=["redis-server", "--appendonly", "yes"]
                            )
                        ]
                    )
                )
            )
        )

        # Create Service
        service = client.V1Service(
            metadata=client.V1ObjectMeta(name=cache_name),
            spec=client.V1ServiceSpec(
                selector={"app": cache_name},
                ports=[client.V1ServicePort(port=6379, target_port=6379)]
            )
        )

        v1 = client.CoreV1Api(self.k8s_client)
        apps_v1 = client.AppsV1Api(self.k8s_client)

        try:
            apps_v1.create_namespaced_deployment(namespace=namespace_name, body=deployment)
            v1.create_namespaced_service(namespace=namespace_name, body=service)

            # Wait for cache to be ready
            await self._wait_for_service_ready(namespace_name, cache_name)

            return {
                "type": "redis",
                "host": f"{cache_name}.{namespace_name}.svc.cluster.local",
                "port": 6379
            }
        except ApiException as e:
            logger.error(f"Failed to deploy test cache: {e}")
            raise

    async def _wait_for_service_ready(self, namespace_name: str, service_name: str, timeout: int = 120):
        """Wait for a service to be ready."""
        v1 = client.CoreV1Api(self.k8s_client)

        for _ in range(timeout):
            try:
                pods = v1.list_namespaced_pod(
                    namespace=namespace_name,
                    label_selector=f"app={service_name}"
                )

                if pods.items:
                    pod = pods.items[0]
                    if pod.status.phase == "Running":
                        logger.info(f"Service {service_name} is ready")
                        return

                await asyncio.sleep(1)
            except ApiException:
                await asyncio.sleep(1)

        raise TimeoutError(f"Service {service_name} not ready within {timeout} seconds")

    async def _configure_networking(self, namespace_name: str):
        """Configure networking policies for the environment."""
        # Create NetworkPolicy for isolation
        network_policy = client.V1NetworkPolicy(
            metadata=client.V1ObjectMeta(name="test-env-isolation"),
            spec=client.V1NetworkPolicySpec(
                pod_selector=client.V1LabelSelector(),
                policy_types=["Ingress", "Egress"],
                ingress=[
                    client.V1NetworkPolicyIngressRule(
                        _from=[
                            client.V1NetworkPolicyPeer(
                                namespace_selector=client.V1LabelSelector(
                                    match_labels={"name": "nova-forge-testing"}
                                )
                            )
                        ]
                    )
                ],
                egress=[
                    # Allow DNS
                    client.V1NetworkPolicyEgressRule(
                        ports=[client.V1NetworkPolicyPort(protocol="UDP", port=53)],
                        to=[]
                    ),
                    # Allow external HTTPS
                    client.V1NetworkPolicyEgressRule(
                        ports=[
                            client.V1NetworkPolicyPort(protocol="TCP", port=80),
                            client.V1NetworkPolicyPort(protocol="TCP", port=443)
                        ],
                        to=[]
                    )
                ]
            )
        )

        networking_v1 = client.NetworkingV1Api(self.k8s_client)
        try:
            networking_v1.create_namespaced_network_policy(
                namespace=namespace_name,
                body=network_policy
            )
            logger.info(f"Configured networking for {namespace_name}")
        except ApiException as e:
            if e.status != 409:  # Ignore if already exists
                logger.warning(f"Failed to create network policy: {e}")

    async def _setup_monitoring(self, namespace_name: str, environment_id: str):
        """Set up monitoring for the environment."""
        # Create ServiceMonitor for Prometheus
        service_monitor = {
            "apiVersion": "monitoring.coreos.com/v1",
            "kind": "ServiceMonitor",
            "metadata": {
                "name": f"test-env-{environment_id}",
                "namespace": namespace_name,
                "labels": {
                    "app": "test-environment",
                    "environment-id": environment_id
                }
            },
            "spec": {
                "selector": {
                    "matchLabels": {
                        "app": "test-environment"
                    }
                },
                "endpoints": [
                    {
                        "port": "metrics",
                        "path": "/metrics",
                        "interval": "30s"
                    }
                ]
            }
        }

        # Store monitoring configuration
        await self._store_monitoring_config(environment_id, service_monitor)

    async def _register_environment(self, environment_id: str, metadata: Dict):
        """Register environment in the registry."""
        self.environment_registry[environment_id] = metadata

        # Store in Redis for persistence
        self.redis_client.hset(
            "test_environments",
            environment_id,
            json.dumps(metadata)
        )

        # Set TTL
        expires_at = datetime.fromisoformat(metadata["expires_at"])
        ttl = int((expires_at - datetime.utcnow()).total_seconds())
        self.redis_client.expire(f"test_env:{environment_id}", ttl)

    async def _schedule_cleanup(self, environment_id: str, ttl: Optional[int]):
        """Schedule environment cleanup."""
        cleanup_time = time.time() + (ttl or self.config["provisioning"]["default_ttl"])

        # Add to cleanup queue
        await self.cleanup_queue.put({
            "environment_id": environment_id,
            "cleanup_time": cleanup_time
        })

    async def cleanup_environment(self, environment_id: str, force: bool = False) -> bool:
        """
        Clean up a test environment.

        Args:
            environment_id: ID of environment to clean up
            force: Force cleanup even if environment is in use

        Returns:
            True if cleanup was successful
        """
        logger.info(f"Cleaning up environment {environment_id}")

        try:
            # Get environment metadata
            metadata = await self._get_environment_metadata(environment_id)
            if not metadata:
                logger.warning(f"Environment {environment_id} not found")
                return True

            namespace_name = metadata["namespace"]

            # Check if environment is in use (unless forced)
            if not force and await self._is_environment_in_use(environment_id):
                logger.info(f"Environment {environment_id} is in use, skipping cleanup")
                return False

            # Delete namespace (this will delete all resources)
            v1 = client.CoreV1Api(self.k8s_client)
            try:
                v1.delete_namespace(name=namespace_name)
                logger.info(f"Deleted namespace {namespace_name}")
            except ApiException as e:
                if e.status != 404:  # Ignore if already deleted
                    raise

            # Remove from registry
            self.environment_registry.pop(environment_id, None)
            self.redis_client.hdel("test_environments", environment_id)
            self.redis_client.delete(f"test_env:{environment_id}")

            logger.info(f"Environment {environment_id} cleaned up successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to cleanup environment {environment_id}: {e}")
            return False

    async def _get_environment_metadata(self, environment_id: str) -> Optional[Dict]:
        """Get environment metadata from registry."""
        if environment_id in self.environment_registry:
            return self.environment_registry[environment_id]

        # Try to get from Redis
        data = self.redis_client.hget("test_environments", environment_id)
        if data:
            return json.loads(data)

        return None

    async def _is_environment_in_use(self, environment_id: str) -> bool:
        """Check if environment is currently in use."""
        # Check for active test processes
        active_tests = self.redis_client.smembers(f"active_tests:{environment_id}")
        return len(active_tests) > 0

    async def _get_active_environments(self) -> List[Dict]:
        """Get list of active environments."""
        environments = []
        env_data = self.redis_client.hgetall("test_environments")

        for env_id, data in env_data.items():
            metadata = json.loads(data)
            # Check if environment has expired
            expires_at = datetime.fromisoformat(metadata["expires_at"])
            if expires_at > datetime.utcnow():
                environments.append(metadata)

        return environments

    async def cleanup_expired_environments(self):
        """Clean up expired environments."""
        logger.info("Checking for expired environments")

        active_envs = await self._get_active_environments()
        current_time = datetime.utcnow()

        for env in active_envs:
            expires_at = datetime.fromisoformat(env["expires_at"])
            if expires_at <= current_time:
                logger.info(f"Environment {env['environment_id']} has expired, cleaning up")
                await self.cleanup_environment(env["environment_id"], force=True)

    async def get_environment_health(self, environment_id: str) -> Dict:
        """Get health status of an environment."""
        metadata = await self._get_environment_metadata(environment_id)
        if not metadata:
            return {"status": "not_found"}

        namespace_name = metadata["namespace"]
        v1 = client.CoreV1Api(self.k8s_client)

        try:
            # Check pod status
            pods = v1.list_namespaced_pod(namespace=namespace_name)
            pod_status = {}

            for pod in pods.items:
                pod_status[pod.metadata.name] = {
                    "phase": pod.status.phase,
                    "ready": all(
                        condition.status == "True"
                        for condition in (pod.status.conditions or [])
                        if condition.type == "Ready"
                    )
                }

            # Check service endpoints
            services = v1.list_namespaced_service(namespace=namespace_name)
            service_status = {}

            for service in services.items:
                endpoints = v1.read_namespaced_endpoints(
                    name=service.metadata.name,
                    namespace=namespace_name
                )
                service_status[service.metadata.name] = {
                    "endpoints": len(endpoints.subsets or [])
                }

            return {
                "status": "healthy",
                "pods": pod_status,
                "services": service_status,
                "last_checked": datetime.utcnow().isoformat()
            }

        except ApiException as e:
            logger.error(f"Failed to get health for environment {environment_id}: {e}")
            return {"status": "error", "error": str(e)}

    async def run_cleanup_worker(self):
        """Background worker for environment cleanup."""
        logger.info("Starting cleanup worker")

        while True:
            try:
                # Check for scheduled cleanups
                cleanup_item = await asyncio.wait_for(
                    self.cleanup_queue.get(),
                    timeout=60.0
                )

                current_time = time.time()
                if current_time >= cleanup_item["cleanup_time"]:
                    await self.cleanup_environment(
                        cleanup_item["environment_id"],
                        force=True
                    )
                else:
                    # Put back in queue for later
                    await self.cleanup_queue.put(cleanup_item)
                    await asyncio.sleep(10)

            except asyncio.TimeoutError:
                # Check for expired environments periodically
                await self.cleanup_expired_environments()
            except Exception as e:
                logger.error(f"Error in cleanup worker: {e}")
                await asyncio.sleep(5)


async def main():
    """Main function for running the provisioner."""
    provisioner = TestEnvironmentProvisioner()

    # Start cleanup worker
    cleanup_task = asyncio.create_task(provisioner.run_cleanup_worker())

    try:
        # Keep the provisioner running
        await cleanup_task
    except KeyboardInterrupt:
        logger.info("Shutting down provisioner")
        cleanup_task.cancel()


if __name__ == "__main__":
    asyncio.run(main())