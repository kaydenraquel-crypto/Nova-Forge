"""
Environment Provisioning Automation and Health Monitoring for Nova Forge.

This module provides comprehensive test environment provisioning, configuration
management, and health monitoring capabilities for automated testing infrastructure.
"""

import asyncio
import json
import logging
import time
import docker
import psutil
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Callable, Union

import aiofiles
import aiohttp
import yaml


class EnvironmentType(Enum):
    """Types of test environments."""
    UNIT = "unit"
    INTEGRATION = "integration"
    E2E = "e2e"
    PERFORMANCE = "performance"
    STAGING = "staging"
    PRODUCTION_LIKE = "production_like"


class EnvironmentStatus(Enum):
    """Environment status states."""
    CREATING = "creating"
    READY = "ready"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"
    DESTROYING = "destroying"
    DESTROYED = "destroyed"


class HealthStatus(Enum):
    """Health check status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class ServiceConfig:
    """Configuration for a service in the environment."""
    name: str
    image: str
    ports: Dict[str, int] = None
    environment: Dict[str, str] = None
    volumes: List[str] = None
    depends_on: List[str] = None
    health_check: Dict[str, Any] = None
    resources: Dict[str, Any] = None

    def __post_init__(self):
        if self.ports is None:
            self.ports = {}
        if self.environment is None:
            self.environment = {}
        if self.volumes is None:
            self.volumes = []
        if self.depends_on is None:
            self.depends_on = []
        if self.health_check is None:
            self.health_check = {}
        if self.resources is None:
            self.resources = {}


@dataclass
class EnvironmentConfig:
    """Configuration for a test environment."""
    name: str
    environment_type: EnvironmentType
    services: List[ServiceConfig]
    network_name: str = None
    cleanup_timeout: int = 300  # seconds
    startup_timeout: int = 600  # seconds
    health_check_interval: int = 30  # seconds
    max_retry_attempts: int = 3
    environment_variables: Dict[str, str] = None
    volumes: List[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.network_name is None:
            self.network_name = f"{self.name}_network"
        if self.environment_variables is None:
            self.environment_variables = {}
        if self.volumes is None:
            self.volumes = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class HealthCheckResult:
    """Result of a health check."""
    service_name: str
    status: HealthStatus
    response_time: float
    message: str
    timestamp: datetime
    details: Dict[str, Any] = None

    def __post_init__(self):
        if self.details is None:
            self.details = {}


@dataclass
class EnvironmentState:
    """Current state of a test environment."""
    name: str
    status: EnvironmentStatus
    created_at: datetime
    last_updated: datetime
    services: Dict[str, Dict[str, Any]]
    health_checks: List[HealthCheckResult]
    resource_usage: Dict[str, Any]
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class HealthChecker:
    """Health monitoring for environment services."""

    def __init__(self):
        self.checks: Dict[str, Callable] = {
            'http': self._http_health_check,
            'tcp': self._tcp_health_check,
            'command': self._command_health_check,
            'docker': self._docker_health_check
        }

    async def check_service_health(self, service_name: str,
                                 health_config: Dict[str, Any]) -> HealthCheckResult:
        """Perform health check for a service."""
        start_time = time.time()
        check_type = health_config.get('type', 'http')

        try:
            if check_type in self.checks:
                status, message, details = await self.checks[check_type](service_name, health_config)
            else:
                status = HealthStatus.UNKNOWN
                message = f"Unknown health check type: {check_type}"
                details = {}

            response_time = time.time() - start_time

            return HealthCheckResult(
                service_name=service_name,
                status=status,
                response_time=response_time,
                message=message,
                timestamp=datetime.now(timezone.utc),
                details=details
            )

        except Exception as e:
            response_time = time.time() - start_time
            return HealthCheckResult(
                service_name=service_name,
                status=HealthStatus.UNHEALTHY,
                response_time=response_time,
                message=f"Health check error: {str(e)}",
                timestamp=datetime.now(timezone.utc),
                details={'error': str(e)}
            )

    async def _http_health_check(self, service_name: str,
                               config: Dict[str, Any]) -> tuple[HealthStatus, str, Dict[str, Any]]:
        """Perform HTTP health check."""
        url = config.get('url', f"http://localhost:8080/health")
        timeout = config.get('timeout', 10)
        expected_status = config.get('expected_status', 200)

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
                async with session.get(url) as response:
                    status_code = response.status
                    response_text = await response.text()

                    if status_code == expected_status:
                        return HealthStatus.HEALTHY, "HTTP health check passed", {
                            'status_code': status_code,
                            'response_size': len(response_text)
                        }
                    else:
                        return HealthStatus.UNHEALTHY, f"Unexpected status code: {status_code}", {
                            'status_code': status_code,
                            'expected_status': expected_status,
                            'response': response_text[:500]  # Truncate response
                        }

        except asyncio.TimeoutError:
            return HealthStatus.UNHEALTHY, "HTTP health check timeout", {'timeout': timeout}
        except Exception as e:
            return HealthStatus.UNHEALTHY, f"HTTP health check failed: {str(e)}", {'error': str(e)}

    async def _tcp_health_check(self, service_name: str,
                              config: Dict[str, Any]) -> tuple[HealthStatus, str, Dict[str, Any]]:
        """Perform TCP port health check."""
        host = config.get('host', 'localhost')
        port = config.get('port', 80)
        timeout = config.get('timeout', 10)

        try:
            future = asyncio.open_connection(host, port)
            reader, writer = await asyncio.wait_for(future, timeout=timeout)
            writer.close()
            await writer.wait_closed()

            return HealthStatus.HEALTHY, "TCP port is accessible", {
                'host': host,
                'port': port
            }

        except asyncio.TimeoutError:
            return HealthStatus.UNHEALTHY, "TCP connection timeout", {
                'host': host,
                'port': port,
                'timeout': timeout
            }
        except Exception as e:
            return HealthStatus.UNHEALTHY, f"TCP connection failed: {str(e)}", {
                'host': host,
                'port': port,
                'error': str(e)
            }

    async def _command_health_check(self, service_name: str,
                                  config: Dict[str, Any]) -> tuple[HealthStatus, str, Dict[str, Any]]:
        """Perform command-based health check."""
        command = config.get('command', 'echo "healthy"')
        timeout = config.get('timeout', 30)

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)

            if process.returncode == 0:
                return HealthStatus.HEALTHY, "Command executed successfully", {
                    'return_code': process.returncode,
                    'stdout': stdout.decode()[:500],
                    'stderr': stderr.decode()[:500]
                }
            else:
                return HealthStatus.UNHEALTHY, f"Command failed with code {process.returncode}", {
                    'return_code': process.returncode,
                    'stdout': stdout.decode()[:500],
                    'stderr': stderr.decode()[:500]
                }

        except asyncio.TimeoutError:
            return HealthStatus.UNHEALTHY, "Command execution timeout", {'timeout': timeout}
        except Exception as e:
            return HealthStatus.UNHEALTHY, f"Command execution failed: {str(e)}", {'error': str(e)}

    async def _docker_health_check(self, service_name: str,
                                 config: Dict[str, Any]) -> tuple[HealthStatus, str, Dict[str, Any]]:
        """Perform Docker container health check."""
        container_name = config.get('container_name', service_name)

        try:
            client = docker.from_env()
            container = client.containers.get(container_name)

            container_status = container.status
            container_health = getattr(container.attrs.get('State', {}), 'Health', {})

            if container_status == 'running':
                if container_health:
                    health_status = container_health.get('Status', 'unknown')
                    if health_status == 'healthy':
                        return HealthStatus.HEALTHY, "Container is healthy", {
                            'container_status': container_status,
                            'health_status': health_status
                        }
                    else:
                        return HealthStatus.UNHEALTHY, f"Container health: {health_status}", {
                            'container_status': container_status,
                            'health_status': health_status
                        }
                else:
                    return HealthStatus.HEALTHY, "Container is running (no health check defined)", {
                        'container_status': container_status
                    }
            else:
                return HealthStatus.UNHEALTHY, f"Container not running: {container_status}", {
                    'container_status': container_status
                }

        except docker.errors.NotFound:
            return HealthStatus.UNHEALTHY, "Container not found", {'container_name': container_name}
        except Exception as e:
            return HealthStatus.UNHEALTHY, f"Docker health check failed: {str(e)}", {'error': str(e)}


class ResourceMonitor:
    """Monitor resource usage for environment services."""

    def __init__(self):
        self.docker_client = docker.from_env()

    def get_system_resources(self) -> Dict[str, Any]:
        """Get overall system resource usage."""
        return {
            'cpu_percent': psutil.cpu_percent(interval=1),
            'memory': {
                'total': psutil.virtual_memory().total,
                'available': psutil.virtual_memory().available,
                'percent': psutil.virtual_memory().percent,
                'used': psutil.virtual_memory().used
            },
            'disk': {
                'total': psutil.disk_usage('/').total,
                'used': psutil.disk_usage('/').used,
                'free': psutil.disk_usage('/').free,
                'percent': psutil.disk_usage('/').percent
            },
            'network': {
                'bytes_sent': psutil.net_io_counters().bytes_sent,
                'bytes_recv': psutil.net_io_counters().bytes_recv
            },
            'timestamp': datetime.now(timezone.utc).isoformat()
        }

    def get_container_resources(self, container_name: str) -> Dict[str, Any]:
        """Get resource usage for a specific container."""
        try:
            container = self.docker_client.containers.get(container_name)
            stats = container.stats(stream=False)

            # Calculate CPU percentage
            cpu_delta = stats['cpu_stats']['cpu_usage']['total_usage'] - \
                       stats['precpu_stats']['cpu_usage']['total_usage']
            system_delta = stats['cpu_stats']['system_cpu_usage'] - \
                          stats['precpu_stats']['system_cpu_usage']
            cpu_percent = (cpu_delta / system_delta) * len(stats['cpu_stats']['cpu_usage']['percpu_usage']) * 100

            # Memory usage
            memory_usage = stats['memory_stats']['usage']
            memory_limit = stats['memory_stats']['limit']
            memory_percent = (memory_usage / memory_limit) * 100

            return {
                'container_name': container_name,
                'cpu_percent': cpu_percent,
                'memory': {
                    'usage': memory_usage,
                    'limit': memory_limit,
                    'percent': memory_percent
                },
                'network': stats.get('networks', {}),
                'block_io': stats.get('blkio_stats', {}),
                'timestamp': datetime.now(timezone.utc).isoformat()
            }

        except docker.errors.NotFound:
            return {'error': f"Container {container_name} not found"}
        except Exception as e:
            return {'error': str(e)}


class EnvironmentProvisioner:
    """Main environment provisioning and management system."""

    def __init__(self, work_dir: Path = Path("test_environments")):
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True)

        self.docker_client = docker.from_env()
        self.health_checker = HealthChecker()
        self.resource_monitor = ResourceMonitor()

        self.environments: Dict[str, EnvironmentState] = {}
        self.running_health_checks: Dict[str, asyncio.Task] = {}

    async def create_environment(self, config: EnvironmentConfig) -> EnvironmentState:
        """Create a new test environment."""
        logging.info(f"Creating environment: {config.name}")

        # Initialize environment state
        env_state = EnvironmentState(
            name=config.name,
            status=EnvironmentStatus.CREATING,
            created_at=datetime.now(timezone.utc),
            last_updated=datetime.now(timezone.utc),
            services={},
            health_checks=[],
            resource_usage={}
        )

        self.environments[config.name] = env_state

        try:
            # Create network
            await self._create_network(config)

            # Create and start services
            await self._create_services(config, env_state)

            # Wait for services to be ready
            await self._wait_for_services(config, env_state)

            # Start health monitoring
            await self._start_health_monitoring(config)

            env_state.status = EnvironmentStatus.READY
            env_state.last_updated = datetime.now(timezone.utc)

            logging.info(f"Environment {config.name} created successfully")

        except Exception as e:
            env_state.status = EnvironmentStatus.ERROR
            env_state.last_updated = datetime.now(timezone.utc)
            logging.error(f"Failed to create environment {config.name}: {str(e)}")
            raise

        return env_state

    async def destroy_environment(self, environment_name: str):
        """Destroy a test environment."""
        if environment_name not in self.environments:
            raise ValueError(f"Environment {environment_name} not found")

        env_state = self.environments[environment_name]
        env_state.status = EnvironmentStatus.DESTROYING
        env_state.last_updated = datetime.now(timezone.utc)

        logging.info(f"Destroying environment: {environment_name}")

        try:
            # Stop health monitoring
            if environment_name in self.running_health_checks:
                self.running_health_checks[environment_name].cancel()
                del self.running_health_checks[environment_name]

            # Stop and remove services
            await self._destroy_services(environment_name, env_state)

            # Remove network
            await self._remove_network(environment_name)

            env_state.status = EnvironmentStatus.DESTROYED
            env_state.last_updated = datetime.now(timezone.utc)

            logging.info(f"Environment {environment_name} destroyed successfully")

        except Exception as e:
            env_state.status = EnvironmentStatus.ERROR
            env_state.last_updated = datetime.now(timezone.utc)
            logging.error(f"Failed to destroy environment {environment_name}: {str(e)}")
            raise

    async def _create_network(self, config: EnvironmentConfig):
        """Create Docker network for the environment."""
        try:
            # Check if network already exists
            existing_networks = self.docker_client.networks.list(names=[config.network_name])
            if existing_networks:
                logging.info(f"Network {config.network_name} already exists")
                return

            # Create network
            self.docker_client.networks.create(
                config.network_name,
                driver="bridge",
                labels={"environment": config.name, "type": config.environment_type.value}
            )
            logging.info(f"Created network: {config.network_name}")

        except Exception as e:
            logging.error(f"Failed to create network {config.network_name}: {str(e)}")
            raise

    async def _create_services(self, config: EnvironmentConfig, env_state: EnvironmentState):
        """Create and start services for the environment."""
        for service_config in config.services:
            try:
                logging.info(f"Creating service: {service_config.name}")

                # Prepare container configuration
                container_config = {
                    'image': service_config.image,
                    'name': f"{config.name}_{service_config.name}",
                    'network': config.network_name,
                    'detach': True,
                    'labels': {
                        'environment': config.name,
                        'service': service_config.name,
                        'type': config.environment_type.value
                    }
                }

                # Add port mappings
                if service_config.ports:
                    container_config['ports'] = service_config.ports

                # Add environment variables
                environment = {}
                environment.update(config.environment_variables)
                environment.update(service_config.environment)
                if environment:
                    container_config['environment'] = environment

                # Add volumes
                if service_config.volumes:
                    container_config['volumes'] = service_config.volumes

                # Add resource constraints
                if service_config.resources:
                    if 'mem_limit' in service_config.resources:
                        container_config['mem_limit'] = service_config.resources['mem_limit']
                    if 'cpu_quota' in service_config.resources:
                        container_config['cpu_quota'] = service_config.resources['cpu_quota']

                # Create and start container
                container = self.docker_client.containers.run(**container_config)

                # Store service information
                env_state.services[service_config.name] = {
                    'container_id': container.id,
                    'container_name': container.name,
                    'status': 'running',
                    'created_at': datetime.now(timezone.utc).isoformat(),
                    'ports': service_config.ports,
                    'health_check': service_config.health_check
                }

                logging.info(f"Service {service_config.name} created successfully")

            except Exception as e:
                logging.error(f"Failed to create service {service_config.name}: {str(e)}")
                raise

    async def _wait_for_services(self, config: EnvironmentConfig, env_state: EnvironmentState):
        """Wait for services to be ready."""
        timeout = config.startup_timeout
        start_time = time.time()

        while time.time() - start_time < timeout:
            all_healthy = True

            for service_config in config.services:
                if service_config.health_check:
                    health_result = await self.health_checker.check_service_health(
                        service_config.name,
                        service_config.health_check
                    )

                    if health_result.status != HealthStatus.HEALTHY:
                        all_healthy = False
                        break

            if all_healthy:
                logging.info(f"All services in environment {config.name} are ready")
                return

            await asyncio.sleep(5)  # Wait 5 seconds before next check

        raise TimeoutError(f"Services in environment {config.name} did not become ready within {timeout} seconds")

    async def _start_health_monitoring(self, config: EnvironmentConfig):
        """Start continuous health monitoring for the environment."""
        async def monitor_health():
            while True:
                try:
                    env_state = self.environments[config.name]
                    health_results = []

                    for service_config in config.services:
                        if service_config.health_check:
                            health_result = await self.health_checker.check_service_health(
                                service_config.name,
                                service_config.health_check
                            )
                            health_results.append(health_result)

                    # Update environment state
                    env_state.health_checks = health_results
                    env_state.resource_usage = self.resource_monitor.get_system_resources()
                    env_state.last_updated = datetime.now(timezone.utc)

                    # Check for unhealthy services
                    unhealthy_services = [hr for hr in health_results if hr.status == HealthStatus.UNHEALTHY]
                    if unhealthy_services:
                        logging.warning(f"Unhealthy services in {config.name}: {[s.service_name for s in unhealthy_services]}")

                    await asyncio.sleep(config.health_check_interval)

                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logging.error(f"Health monitoring error for {config.name}: {str(e)}")
                    await asyncio.sleep(config.health_check_interval)

        # Start monitoring task
        task = asyncio.create_task(monitor_health())
        self.running_health_checks[config.name] = task

    async def _destroy_services(self, environment_name: str, env_state: EnvironmentState):
        """Destroy services for an environment."""
        for service_name, service_info in env_state.services.items():
            try:
                container_id = service_info['container_id']
                container = self.docker_client.containers.get(container_id)

                logging.info(f"Stopping service: {service_name}")
                container.stop(timeout=30)
                container.remove()

                logging.info(f"Service {service_name} destroyed")

            except docker.errors.NotFound:
                logging.warning(f"Container for service {service_name} not found")
            except Exception as e:
                logging.error(f"Failed to destroy service {service_name}: {str(e)}")

    async def _remove_network(self, environment_name: str):
        """Remove Docker network for the environment."""
        try:
            env_state = self.environments[environment_name]
            network_name = f"{environment_name}_network"

            networks = self.docker_client.networks.list(names=[network_name])
            if networks:
                networks[0].remove()
                logging.info(f"Removed network: {network_name}")

        except Exception as e:
            logging.error(f"Failed to remove network for {environment_name}: {str(e)}")

    def get_environment_status(self, environment_name: str) -> Optional[EnvironmentState]:
        """Get current status of an environment."""
        return self.environments.get(environment_name)

    def list_environments(self) -> List[EnvironmentState]:
        """List all managed environments."""
        return list(self.environments.values())

    async def save_environment_config(self, config: EnvironmentConfig, file_path: Path):
        """Save environment configuration to file."""
        config_data = {
            'name': config.name,
            'environment_type': config.environment_type.value,
            'services': [asdict(service) for service in config.services],
            'network_name': config.network_name,
            'cleanup_timeout': config.cleanup_timeout,
            'startup_timeout': config.startup_timeout,
            'health_check_interval': config.health_check_interval,
            'max_retry_attempts': config.max_retry_attempts,
            'environment_variables': config.environment_variables,
            'volumes': config.volumes,
            'metadata': config.metadata
        }

        async with aiofiles.open(file_path, 'w') as f:
            await f.write(yaml.dump(config_data, indent=2))

    async def load_environment_config(self, file_path: Path) -> EnvironmentConfig:
        """Load environment configuration from file."""
        async with aiofiles.open(file_path, 'r') as f:
            content = await f.read()
            config_data = yaml.safe_load(content)

        # Convert services back to ServiceConfig objects
        services = []
        for service_data in config_data.get('services', []):
            services.append(ServiceConfig(**service_data))

        config_data['services'] = services
        config_data['environment_type'] = EnvironmentType(config_data['environment_type'])

        return EnvironmentConfig(**config_data)


# Factory functions for common environment configurations
def create_integration_environment() -> EnvironmentConfig:
    """Create configuration for integration testing environment."""
    services = [
        ServiceConfig(
            name="postgres",
            image="postgres:13",
            ports={"5432/tcp": 5432},
            environment={
                "POSTGRES_DB": "forge_test",
                "POSTGRES_USER": "test_user",
                "POSTGRES_PASSWORD": "test_password"
            },
            health_check={
                "type": "command",
                "command": "pg_isready -U test_user -d forge_test",
                "timeout": 30
            }
        ),
        ServiceConfig(
            name="redis",
            image="redis:6-alpine",
            ports={"6379/tcp": 6379},
            health_check={
                "type": "tcp",
                "host": "localhost",
                "port": 6379,
                "timeout": 10
            }
        ),
        ServiceConfig(
            name="forge_api",
            image="nova_forge:test",
            ports={"8000/tcp": 8000},
            environment={
                "DATABASE_URL": "postgresql://test_user:test_password@postgres:5432/forge_test",
                "REDIS_URL": "redis://redis:6379/0",
                "ENVIRONMENT": "test"
            },
            depends_on=["postgres", "redis"],
            health_check={
                "type": "http",
                "url": "http://localhost:8000/health",
                "timeout": 15,
                "expected_status": 200
            }
        )
    ]

    return EnvironmentConfig(
        name="integration_test",
        environment_type=EnvironmentType.INTEGRATION,
        services=services,
        startup_timeout=300,
        health_check_interval=30
    )


def create_performance_environment() -> EnvironmentConfig:
    """Create configuration for performance testing environment."""
    services = [
        ServiceConfig(
            name="postgres",
            image="postgres:13",
            ports={"5432/tcp": 5432},
            environment={
                "POSTGRES_DB": "forge_perf",
                "POSTGRES_USER": "perf_user",
                "POSTGRES_PASSWORD": "perf_password"
            },
            resources={
                "mem_limit": "2g",
                "cpu_quota": 200000  # 2 CPU cores
            },
            health_check={
                "type": "command",
                "command": "pg_isready -U perf_user -d forge_perf",
                "timeout": 30
            }
        ),
        ServiceConfig(
            name="redis",
            image="redis:6-alpine",
            ports={"6379/tcp": 6379},
            resources={
                "mem_limit": "512m"
            },
            health_check={
                "type": "tcp",
                "host": "localhost",
                "port": 6379,
                "timeout": 10
            }
        ),
        ServiceConfig(
            name="forge_api",
            image="nova_forge:performance",
            ports={"8000/tcp": 8000},
            environment={
                "DATABASE_URL": "postgresql://perf_user:perf_password@postgres:5432/forge_perf",
                "REDIS_URL": "redis://redis:6379/0",
                "ENVIRONMENT": "performance",
                "WORKERS": "4"
            },
            resources={
                "mem_limit": "4g",
                "cpu_quota": 400000  # 4 CPU cores
            },
            depends_on=["postgres", "redis"],
            health_check={
                "type": "http",
                "url": "http://localhost:8000/health",
                "timeout": 15,
                "expected_status": 200
            }
        )
    ]

    return EnvironmentConfig(
        name="performance_test",
        environment_type=EnvironmentType.PERFORMANCE,
        services=services,
        startup_timeout=600,
        health_check_interval=15
    )