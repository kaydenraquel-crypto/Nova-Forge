"""
Test Environment Setup for Nova Forge Integration Tests

Comprehensive test environment management including Docker containers,
database setup, configuration management, and test isolation.
"""

import asyncio
import json
import logging
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import uuid4

import docker
import yaml
from docker.models.containers import Container


class EnvironmentType(str, Enum):
    """Types of test environments."""
    UNIT = "unit"
    INTEGRATION = "integration"
    PERFORMANCE = "performance"
    SECURITY = "security"
    E2E = "e2e"
    STAGING = "staging"


class ServiceMode(str, Enum):
    """Service deployment modes."""
    DOCKER = "docker"
    KUBERNETES = "kubernetes"
    MOCK = "mock"
    EXTERNAL = "external"
    EMBEDDED = "embedded"


class DatabaseType(str, Enum):
    """Database types for testing."""
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    REDIS = "redis"
    MONGODB = "mongodb"


@dataclass
class ServiceConfig:
    """Configuration for a service in the test environment."""
    service_name: str
    image: str
    tag: str = "latest"
    ports: Dict[str, int] = field(default_factory=dict)
    environment: Dict[str, str] = field(default_factory=dict)
    volumes: Dict[str, str] = field(default_factory=dict)
    depends_on: List[str] = field(default_factory=list)
    health_check: Optional[Dict[str, Any]] = None
    resource_limits: Dict[str, str] = field(default_factory=dict)
    mode: ServiceMode = ServiceMode.DOCKER
    startup_timeout: int = 120
    ready_check: Optional[str] = None


@dataclass
class DatabaseConfig:
    """Database configuration for testing."""
    db_type: DatabaseType
    database_name: str
    username: str = "test_user"
    password: str = field(default_factory=lambda: os.environ.get("TEST_DB_PASSWORD", "test_password_placeholder"))
    host: str = "localhost"
    port: int = 5432
    connection_params: Dict[str, Any] = field(default_factory=dict)
    initialization_scripts: List[str] = field(default_factory=list)
    test_data_scripts: List[str] = field(default_factory=list)


@dataclass
class TestEnvironmentConfig:
    """Complete test environment configuration."""
    environment_id: str
    name: str
    description: str
    environment_type: EnvironmentType
    services: List[ServiceConfig] = field(default_factory=list)
    databases: List[DatabaseConfig] = field(default_factory=list)
    network_config: Dict[str, Any] = field(default_factory=dict)
    volume_config: Dict[str, Any] = field(default_factory=dict)
    environment_variables: Dict[str, str] = field(default_factory=dict)
    configuration_files: Dict[str, str] = field(default_factory=dict)
    setup_scripts: List[str] = field(default_factory=list)
    teardown_scripts: List[str] = field(default_factory=list)
    isolation_level: str = "high"
    cleanup_policy: str = "always"  # always, on_failure, never
    resource_limits: Dict[str, str] = field(default_factory=dict)


class TestEnvironmentSetup:
    """
    Comprehensive test environment setup and management for Nova Forge.

    Handles Docker containers, database initialization, configuration management,
    service discovery, and test isolation for all integration test scenarios.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._default_config()
        self.logger = logging.getLogger(self.__class__.__name__)

        # Docker client
        try:
            self.docker_client = docker.from_env()
            self.logger.info("Docker client initialized successfully")
        except Exception as e:
            self.logger.warning(f"Failed to initialize Docker client: {e}")
            self.docker_client = None

        # Environment tracking
        self.active_environments: Dict[str, Dict[str, Any]] = {}
        self.container_registry: Dict[str, Container] = {}
        self.network_registry: Dict[str, Any] = {}

        # Base directories
        self.base_dir = Path(self.config.get("base_dir", tempfile.mkdtemp(prefix="nova_forge_test_env_")))
        self.base_dir.mkdir(parents=True, exist_ok=True)

        self._initialize_environment_configs()

    def _default_config(self) -> Dict[str, Any]:
        """Default configuration for test environment setup."""
        return {
            "base_dir": None,  # Will use temp directory
            "docker_network_prefix": "nova_forge_test_",
            "container_prefix": "nova_forge_test_",
            "default_timeout": 120,
            "cleanup_on_exit": True,
            "preserve_logs": True,
            "parallel_startup": True,
            "health_check_interval": 5,
            "max_startup_retries": 3,
            "resource_monitoring": True,
            "network_isolation": True,
            "volume_cleanup": True
        }

    def _initialize_environment_configs(self):
        """Initialize predefined test environment configurations."""
        self.environment_configs = {}

        # Basic Integration Environment
        basic_integration = TestEnvironmentConfig(
            environment_id="basic_integration",
            name="Basic Integration Environment",
            description="Minimal environment for basic integration testing",
            environment_type=EnvironmentType.INTEGRATION,
            services=[
                ServiceConfig(
                    service_name="postgres",
                    image="postgres",
                    tag="13",
                    ports={"5432": 5432},
                    environment={
                        "POSTGRES_DB": "nova_forge_test",
                        "POSTGRES_USER": "test_user",
                        "POSTGRES_PASSWORD": "test_password",
                        "POSTGRES_HOST_AUTH_METHOD": "trust"
                    },
                    health_check={
                        "test": ["CMD-SHELL", "pg_isready -U test_user -d nova_forge_test"],
                        "interval": "5s",
                        "timeout": "3s",
                        "retries": 5
                    }
                ),
                ServiceConfig(
                    service_name="redis",
                    image="redis",
                    tag="6",
                    ports={"6379": 6379},
                    health_check={
                        "test": ["CMD", "redis-cli", "ping"],
                        "interval": "5s",
                        "timeout": "3s",
                        "retries": 5
                    }
                )
            ],
            databases=[
                DatabaseConfig(
                    db_type=DatabaseType.POSTGRESQL,
                    database_name="nova_forge_test",
                    username="test_user",
                    password=os.environ.get("TEST_DB_PASSWORD", "test_password_placeholder"),
                    port=5432,
                    initialization_scripts=["init_basic_schema.sql"]
                )
            ],
            environment_variables={
                "ENVIRONMENT": "test",
                "LOG_LEVEL": "DEBUG",
                "DATABASE_URL": "postgresql://test_user:test_password@localhost:5432/nova_forge_test"
            }
        )
        self.environment_configs["basic_integration"] = basic_integration

        # Full Stack Environment
        full_stack = TestEnvironmentConfig(
            environment_id="full_stack",
            name="Full Stack Environment",
            description="Complete Nova Forge stack for comprehensive testing",
            environment_type=EnvironmentType.INTEGRATION,
            services=[
                ServiceConfig(
                    service_name="postgres",
                    image="postgres",
                    tag="13",
                    ports={"5432": 5432},
                    environment={
                        "POSTGRES_DB": "nova_forge_test",
                        "POSTGRES_USER": "test_user",
                        "POSTGRES_PASSWORD": "test_password",
                        "POSTGRES_HOST_AUTH_METHOD": "trust"
                    },
                    health_check={
                        "test": ["CMD-SHELL", "pg_isready -U test_user -d nova_forge_test"],
                        "interval": "5s",
                        "timeout": "3s",
                        "retries": 5
                    }
                ),
                ServiceConfig(
                    service_name="redis",
                    image="redis",
                    tag="6",
                    ports={"6379": 6379},
                    health_check={
                        "test": ["CMD", "redis-cli", "ping"],
                        "interval": "5s",
                        "timeout": "3s",
                        "retries": 5
                    }
                ),
                ServiceConfig(
                    service_name="minio",
                    image="minio/minio",
                    tag="latest",
                    ports={"9000": 9000, "9001": 9001},
                    environment={
                        "MINIO_ROOT_USER": "minioadmin",
                        "MINIO_ROOT_PASSWORD": "minioadmin",
                        "MINIO_DOMAIN": "localhost"
                    },
                    health_check={
                        "test": ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"],
                        "interval": "10s",
                        "timeout": "5s",
                        "retries": 3
                    }
                ),
                ServiceConfig(
                    service_name="rabbitmq",
                    image="rabbitmq",
                    tag="3-management",
                    ports={"5672": 5672, "15672": 15672},
                    environment={
                        "RABBITMQ_DEFAULT_USER": "test_user",
                        "RABBITMQ_DEFAULT_PASS": "test_password"
                    },
                    health_check={
                        "test": ["CMD", "rabbitmq-diagnostics", "check_port_connectivity"],
                        "interval": "10s",
                        "timeout": "5s",
                        "retries": 3
                    }
                ),
                ServiceConfig(
                    service_name="elasticsearch",
                    image="elasticsearch",
                    tag="7.17.0",
                    ports={"9200": 9200, "9300": 9300},
                    environment={
                        "discovery.type": "single-node",
                        "ES_JAVA_OPTS": "-Xms512m -Xmx512m",
                        "xpack.security.enabled": "false"
                    },
                    health_check={
                        "test": ["CMD-SHELL", "curl -f http://localhost:9200/_cluster/health || exit 1"],
                        "interval": "10s",
                        "timeout": "5s",
                        "retries": 5
                    }
                )
            ],
            databases=[
                DatabaseConfig(
                    db_type=DatabaseType.POSTGRESQL,
                    database_name="nova_forge_test",
                    username="test_user",
                    password=os.environ.get("TEST_DB_PASSWORD", "test_password_placeholder"),
                    port=5432,
                    initialization_scripts=["init_full_schema.sql", "create_test_data.sql"]
                )
            ],
            environment_variables={
                "ENVIRONMENT": "test",
                "LOG_LEVEL": "DEBUG",
                "DATABASE_URL": "postgresql://test_user:test_password@localhost:5432/nova_forge_test",
                "REDIS_URL": "redis://localhost:6379",
                "MINIO_ENDPOINT": "localhost:9000",
                "RABBITMQ_URL": "amqp://test_user:test_password@localhost:5672",
                "ELASTICSEARCH_URL": "http://localhost:9200"
            }
        )
        self.environment_configs["full_stack"] = full_stack

        # Performance Testing Environment
        performance_env = TestEnvironmentConfig(
            environment_id="performance",
            name="Performance Testing Environment",
            description="High-performance environment for load and stress testing",
            environment_type=EnvironmentType.PERFORMANCE,
            services=[
                ServiceConfig(
                    service_name="postgres",
                    image="postgres",
                    tag="13",
                    ports={"5432": 5432},
                    environment={
                        "POSTGRES_DB": "nova_forge_perf",
                        "POSTGRES_USER": "perf_user",
                        "POSTGRES_PASSWORD": "perf_password",
                        "POSTGRES_SHARED_PRELOAD_LIBRARIES": "pg_stat_statements",
                        "POSTGRES_MAX_CONNECTIONS": "200"
                    },
                    resource_limits={
                        "memory": "2g",
                        "cpus": "2"
                    }
                ),
                ServiceConfig(
                    service_name="redis",
                    image="redis",
                    tag="6",
                    ports={"6379": 6379},
                    resource_limits={
                        "memory": "1g",
                        "cpus": "1"
                    }
                ),
                ServiceConfig(
                    service_name="grafana",
                    image="grafana/grafana",
                    tag="latest",
                    ports={"3000": 3000},
                    environment={
                        "GF_SECURITY_ADMIN_PASSWORD": "admin",
                        "GF_INSTALL_PLUGINS": "grafana-clock-panel"
                    }
                ),
                ServiceConfig(
                    service_name="prometheus",
                    image="prom/prometheus",
                    tag="latest",
                    ports={"9090": 9090},
                    volumes={
                        "./prometheus.yml": "/etc/prometheus/prometheus.yml"
                    }
                )
            ],
            resource_limits={
                "memory": "8g",
                "cpus": "4"
            }
        )
        self.environment_configs["performance"] = performance_env

        # Security Testing Environment
        security_env = TestEnvironmentConfig(
            environment_id="security",
            name="Security Testing Environment",
            description="Isolated environment for security and vulnerability testing",
            environment_type=EnvironmentType.SECURITY,
            services=[
                ServiceConfig(
                    service_name="postgres",
                    image="postgres",
                    tag="13",
                    ports={"5432": 5432},
                    environment={
                        "POSTGRES_DB": "nova_forge_sec",
                        "POSTGRES_USER": "sec_user",
                        "POSTGRES_PASSWORD": "sec_password"
                    }
                ),
                ServiceConfig(
                    service_name="vault",
                    image="vault",
                    tag="latest",
                    ports={"8200": 8200},
                    environment={
                        "VAULT_DEV_ROOT_TOKEN_ID": "test-token",
                        "VAULT_DEV_LISTEN_ADDRESS": "0.0.0.0:8200"
                    }
                ),
                ServiceConfig(
                    service_name="owasp-zap",
                    image="owasp/zap2docker-stable",
                    tag="latest",
                    ports={"8080": 8080},
                    mode=ServiceMode.DOCKER
                )
            ],
            isolation_level="maximum",
            network_config={
                "driver": "bridge",
                "internal": True,
                "enable_ipv6": False
            }
        )
        self.environment_configs["security"] = security_env

    async def setup_environment(self, environment_id: str) -> Dict[str, Any]:
        """Setup a complete test environment."""
        config = self.environment_configs.get(environment_id)
        if not config:
            raise ValueError(f"Environment configuration {environment_id} not found")

        self.logger.info(f"Setting up test environment: {config.name}")

        start_time = datetime.now()
        environment_dir = self.base_dir / environment_id
        environment_dir.mkdir(parents=True, exist_ok=True)

        environment_state = {
            "config": config,
            "start_time": start_time,
            "environment_dir": environment_dir,
            "containers": {},
            "networks": {},
            "volumes": {},
            "databases": {},
            "status": "initializing"
        }

        self.active_environments[environment_id] = environment_state

        try:
            # Create network if needed
            if config.network_config and self.docker_client:
                network = await self._create_network(environment_id, config.network_config)
                environment_state["networks"]["default"] = network

            # Create volumes if needed
            for volume_name, volume_config in config.volume_config.items():
                if self.docker_client:
                    volume = await self._create_volume(f"{environment_id}_{volume_name}", volume_config)
                    environment_state["volumes"][volume_name] = volume

            # Generate configuration files
            await self._generate_configuration_files(config, environment_dir)

            # Start services
            if config.services:
                containers = await self._start_services(config, environment_id, environment_state)
                environment_state["containers"].update(containers)

            # Wait for services to be ready
            await self._wait_for_services_ready(config, environment_state)

            # Initialize databases
            if config.databases:
                db_connections = await self._initialize_databases(config, environment_state)
                environment_state["databases"].update(db_connections)

            # Run setup scripts
            if config.setup_scripts:
                await self._run_setup_scripts(config, environment_dir)

            # Set environment variables
            await self._set_environment_variables(config)

            environment_state["status"] = "ready"
            setup_duration = (datetime.now() - start_time).total_seconds()

            self.logger.info(f"Environment {environment_id} setup completed in {setup_duration:.2f} seconds")

            return {
                "environment_id": environment_id,
                "status": "ready",
                "setup_duration": setup_duration,
                "services": list(environment_state["containers"].keys()),
                "databases": list(environment_state["databases"].keys()),
                "environment_dir": str(environment_dir)
            }

        except Exception as e:
            environment_state["status"] = "failed"
            environment_state["error"] = str(e)
            self.logger.error(f"Failed to setup environment {environment_id}: {e}")

            # Cleanup on failure if configured
            if config.cleanup_policy in ["always", "on_failure"]:
                await self.teardown_environment(environment_id)

            raise

    async def _create_network(self, environment_id: str, network_config: Dict[str, Any]):
        """Create Docker network for the environment."""
        if not self.docker_client:
            return None

        network_name = f"{self.config['docker_network_prefix']}{environment_id}"

        try:
            # Check if network already exists
            try:
                network = self.docker_client.networks.get(network_name)
                self.logger.info(f"Using existing network: {network_name}")
                return network
            except docker.errors.NotFound:
                pass

            # Create new network
            network = self.docker_client.networks.create(
                name=network_name,
                driver=network_config.get("driver", "bridge"),
                internal=network_config.get("internal", False),
                enable_ipv6=network_config.get("enable_ipv6", False),
                labels={"nova_forge_test": "true", "environment_id": environment_id}
            )

            self.logger.info(f"Created network: {network_name}")
            return network

        except Exception as e:
            self.logger.error(f"Failed to create network {network_name}: {e}")
            raise

    async def _create_volume(self, volume_name: str, volume_config: Dict[str, Any]):
        """Create Docker volume."""
        if not self.docker_client:
            return None

        try:
            volume = self.docker_client.volumes.create(
                name=volume_name,
                driver=volume_config.get("driver", "local"),
                driver_opts=volume_config.get("driver_opts", {}),
                labels={"nova_forge_test": "true"}
            )

            self.logger.info(f"Created volume: {volume_name}")
            return volume

        except Exception as e:
            self.logger.error(f"Failed to create volume {volume_name}: {e}")
            raise

    async def _generate_configuration_files(self, config: TestEnvironmentConfig, environment_dir: Path):
        """Generate configuration files for the environment."""
        config_dir = environment_dir / "config"
        config_dir.mkdir(exist_ok=True)

        # Generate service configurations
        for service_config in config.services:
            if service_config.service_name == "prometheus":
                await self._generate_prometheus_config(config_dir, config)
            elif service_config.service_name == "grafana":
                await self._generate_grafana_config(config_dir, config)

        # Generate custom configuration files
        for file_name, content in config.configuration_files.items():
            config_file = config_dir / file_name
            with open(config_file, 'w') as f:
                f.write(content)

        self.logger.debug(f"Generated configuration files in {config_dir}")

    async def _generate_prometheus_config(self, config_dir: Path, env_config: TestEnvironmentConfig):
        """Generate Prometheus configuration."""
        prometheus_config = {
            "global": {
                "scrape_interval": "15s",
                "evaluation_interval": "15s"
            },
            "scrape_configs": [
                {
                    "job_name": "prometheus",
                    "static_configs": [{"targets": ["localhost:9090"]}]
                }
            ]
        }

        # Add scrape configs for other services
        for service in env_config.services:
            if service.service_name in ["forge_orchestrator", "workflow_engine", "monitoring_service"]:
                metrics_port = service.ports.get("metrics", service.ports.get("8000", 8000))
                prometheus_config["scrape_configs"].append({
                    "job_name": service.service_name,
                    "static_configs": [{"targets": [f"localhost:{metrics_port}"]}]
                })

        config_file = config_dir / "prometheus.yml"
        with open(config_file, 'w') as f:
            yaml.dump(prometheus_config, f, default_flow_style=False)

    async def _generate_grafana_config(self, config_dir: Path, env_config: TestEnvironmentConfig):
        """Generate Grafana configuration."""
        grafana_config = {
            "apiVersion": 1,
            "datasources": [
                {
                    "name": "Prometheus",
                    "type": "prometheus",
                    "url": "http://localhost:9090",
                    "access": "proxy",
                    "isDefault": True
                }
            ]
        }

        config_file = config_dir / "grafana-datasources.yml"
        with open(config_file, 'w') as f:
            yaml.dump(grafana_config, f, default_flow_style=False)

    async def _start_services(
        self,
        config: TestEnvironmentConfig,
        environment_id: str,
        environment_state: Dict[str, Any]
    ) -> Dict[str, Container]:
        """Start all services in the environment."""
        if not self.docker_client:
            self.logger.warning("Docker client not available, skipping service startup")
            return {}

        containers = {}
        network = environment_state.get("networks", {}).get("default")

        # Sort services by dependencies
        sorted_services = self._sort_services_by_dependencies(config.services)

        # Start services
        if self.config.get("parallel_startup", True):
            # Group services by dependency level for parallel startup
            dependency_levels = self._group_services_by_dependency_level(sorted_services)

            for level_services in dependency_levels:
                tasks = []
                for service_config in level_services:
                    task = self._start_single_service(service_config, environment_id, network)
                    tasks.append((service_config.service_name, task))

                # Wait for all services in this level to start
                for service_name, task in tasks:
                    try:
                        container = await task
                        containers[service_name] = container
                        self.container_registry[f"{environment_id}_{service_name}"] = container
                    except Exception as e:
                        self.logger.error(f"Failed to start service {service_name}: {e}")
                        raise
        else:
            # Sequential startup
            for service_config in sorted_services:
                try:
                    container = await self._start_single_service(service_config, environment_id, network)
                    containers[service_config.service_name] = container
                    self.container_registry[f"{environment_id}_{service_config.service_name}"] = container
                except Exception as e:
                    self.logger.error(f"Failed to start service {service_config.service_name}: {e}")
                    raise

        return containers

    def _sort_services_by_dependencies(self, services: List[ServiceConfig]) -> List[ServiceConfig]:
        """Sort services by their dependencies using topological sort."""
        service_map = {service.service_name: service for service in services}
        visited = set()
        temp_visited = set()
        result = []

        def visit(service_name: str):
            if service_name in temp_visited:
                raise ValueError(f"Circular dependency detected involving {service_name}")
            if service_name in visited:
                return

            temp_visited.add(service_name)
            service = service_map.get(service_name)
            if service:
                for dep in service.depends_on:
                    if dep in service_map:
                        visit(dep)
                result.append(service)
            visited.add(service_name)
            temp_visited.remove(service_name)

        for service in services:
            visit(service.service_name)

        return result

    def _group_services_by_dependency_level(self, services: List[ServiceConfig]) -> List[List[ServiceConfig]]:
        """Group services by dependency level for parallel startup."""
        levels = []
        remaining_services = services.copy()

        while remaining_services:
            current_level = []
            for service in remaining_services[:]:
                # Check if all dependencies are in previous levels
                deps_satisfied = all(
                    any(s.service_name == dep for level in levels for s in level)
                    for dep in service.depends_on
                    if dep != service.service_name
                )

                if not service.depends_on or deps_satisfied:
                    current_level.append(service)
                    remaining_services.remove(service)

            if not current_level and remaining_services:
                # This shouldn't happen with proper dependency sorting
                self.logger.warning("Dependency resolution issue, starting remaining services")
                current_level = remaining_services[:]
                remaining_services.clear()

            if current_level:
                levels.append(current_level)

        return levels

    async def _start_single_service(
        self,
        service_config: ServiceConfig,
        environment_id: str,
        network
    ) -> Container:
        """Start a single service container."""
        container_name = f"{self.config['container_prefix']}{environment_id}_{service_config.service_name}"

        try:
            # Check if container already exists
            try:
                container = self.docker_client.containers.get(container_name)
                if container.status == "running":
                    self.logger.info(f"Using existing running container: {container_name}")
                    return container
                else:
                    container.remove(force=True)
            except docker.errors.NotFound:
                pass

            # Prepare container arguments
            container_args = {
                "image": f"{service_config.image}:{service_config.tag}",
                "name": container_name,
                "environment": service_config.environment,
                "detach": True,
                "labels": {"nova_forge_test": "true", "environment_id": environment_id},
                "remove": False  # We'll handle cleanup manually
            }

            # Add port mappings
            if service_config.ports:
                container_args["ports"] = service_config.ports

            # Add volume mappings
            if service_config.volumes:
                container_args["volumes"] = service_config.volumes

            # Add network
            if network:
                container_args["network"] = network.name

            # Add resource limits
            if service_config.resource_limits:
                container_args["mem_limit"] = service_config.resource_limits.get("memory")
                container_args["cpu_count"] = service_config.resource_limits.get("cpus")

            # Special handling for specific services
            if service_config.service_name == "minio":
                container_args["command"] = ["server", "/data", "--console-address", ":9001"]

            # Start container
            container = self.docker_client.containers.run(**container_args)

            self.logger.info(f"Started container: {container_name}")

            # Wait for container to be ready
            await self._wait_for_container_ready(container, service_config)

            return container

        except Exception as e:
            self.logger.error(f"Failed to start container {container_name}: {e}")
            raise

    async def _wait_for_container_ready(self, container: Container, service_config: ServiceConfig):
        """Wait for a container to be ready."""
        timeout = service_config.startup_timeout
        interval = self.config.get("health_check_interval", 5)
        start_time = time.time()

        while time.time() - start_time < timeout:
            # Refresh container state
            container.reload()

            if container.status != "running":
                raise Exception(f"Container {container.name} is not running (status: {container.status})")

            # Check health if health check is configured
            if service_config.health_check:
                try:
                    # For Docker health checks, we check the health status
                    health_status = container.attrs.get("State", {}).get("Health", {}).get("Status")
                    if health_status == "healthy":
                        self.logger.info(f"Container {container.name} is healthy")
                        return
                    elif health_status == "unhealthy":
                        raise Exception(f"Container {container.name} health check failed")
                except Exception as e:
                    self.logger.debug(f"Health check error for {container.name}: {e}")

            # Custom ready check
            if service_config.ready_check:
                try:
                    # Execute custom ready check command
                    result = container.exec_run(service_config.ready_check)
                    if result.exit_code == 0:
                        self.logger.info(f"Container {container.name} ready check passed")
                        return
                except Exception as e:
                    self.logger.debug(f"Ready check error for {container.name}: {e}")

            # Wait before next check
            await asyncio.sleep(interval)

        # If no health check is configured, assume ready after a short delay
        if not service_config.health_check and not service_config.ready_check:
            await asyncio.sleep(5)  # Give service time to start
            self.logger.info(f"Container {container.name} assumed ready (no health check)")
            return

        raise Exception(f"Container {container.name} failed to become ready within {timeout} seconds")

    async def _wait_for_services_ready(self, config: TestEnvironmentConfig, environment_state: Dict[str, Any]):
        """Wait for all services to be ready."""
        self.logger.info("Waiting for all services to be ready...")

        containers = environment_state.get("containers", {})
        ready_services = set()
        timeout = self.config.get("default_timeout", 120)
        start_time = time.time()

        while len(ready_services) < len(containers) and time.time() - start_time < timeout:
            for service_name, container in containers.items():
                if service_name in ready_services:
                    continue

                try:
                    container.reload()
                    if container.status == "running":
                        # Additional service-specific readiness checks
                        if await self._check_service_readiness(service_name, container):
                            ready_services.add(service_name)
                            self.logger.info(f"Service {service_name} is ready")
                except Exception as e:
                    self.logger.debug(f"Readiness check failed for {service_name}: {e}")

            if len(ready_services) < len(containers):
                await asyncio.sleep(2)

        if len(ready_services) < len(containers):
            not_ready = set(containers.keys()) - ready_services
            raise Exception(f"Services not ready within timeout: {not_ready}")

        self.logger.info("All services are ready")

    async def _check_service_readiness(self, service_name: str, container: Container) -> bool:
        """Check if a specific service is ready."""
        try:
            if service_name == "postgres":
                result = container.exec_run("pg_isready -U test_user")
                return result.exit_code == 0
            elif service_name == "redis":
                result = container.exec_run("redis-cli ping")
                return result.exit_code == 0 and b"PONG" in result.output
            elif service_name == "elasticsearch":
                result = container.exec_run("curl -f http://localhost:9200/_cluster/health")
                return result.exit_code == 0
            elif service_name == "rabbitmq":
                result = container.exec_run("rabbitmq-diagnostics check_port_connectivity")
                return result.exit_code == 0
            else:
                # For other services, assume ready if container is running
                return True
        except Exception:
            return False

    async def _initialize_databases(
        self,
        config: TestEnvironmentConfig,
        environment_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Initialize databases with schemas and test data."""
        db_connections = {}

        for db_config in config.databases:
            try:
                connection = await self._initialize_single_database(db_config, environment_state)
                db_connections[db_config.database_name] = connection
            except Exception as e:
                self.logger.error(f"Failed to initialize database {db_config.database_name}: {e}")
                raise

        return db_connections

    async def _initialize_single_database(
        self,
        db_config: DatabaseConfig,
        environment_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Initialize a single database."""
        if db_config.db_type == DatabaseType.POSTGRESQL:
            return await self._initialize_postgresql(db_config, environment_state)
        elif db_config.db_type == DatabaseType.REDIS:
            return await self._initialize_redis(db_config, environment_state)
        else:
            self.logger.warning(f"Database type {db_config.db_type} not supported yet")
            return {}

    async def _initialize_postgresql(self, db_config: DatabaseConfig, environment_state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize PostgreSQL database."""
        try:
            import asyncpg

            # Connect to database
            connection = await asyncpg.connect(
                host=db_config.host,
                port=db_config.port,
                database=db_config.database_name,
                user=db_config.username,
                password=db_config.password,
                **db_config.connection_params
            )

            # Run initialization scripts
            for script_name in db_config.initialization_scripts:
                script_path = Path(__file__).parent / "sql" / script_name
                if script_path.exists():
                    with open(script_path, 'r') as f:
                        sql_content = f.read()
                    await connection.execute(sql_content)
                    self.logger.info(f"Executed initialization script: {script_name}")

            # Run test data scripts
            for script_name in db_config.test_data_scripts:
                script_path = Path(__file__).parent / "sql" / script_name
                if script_path.exists():
                    with open(script_path, 'r') as f:
                        sql_content = f.read()
                    await connection.execute(sql_content)
                    self.logger.info(f"Executed test data script: {script_name}")

            await connection.close()

            return {
                "type": "postgresql",
                "host": db_config.host,
                "port": db_config.port,
                "database": db_config.database_name,
                "username": db_config.username,
                "connection_url": f"postgresql://{db_config.username}:{db_config.password}@{db_config.host}:{db_config.port}/{db_config.database_name}"
            }

        except ImportError:
            self.logger.warning("asyncpg not installed, skipping PostgreSQL initialization")
            return {}
        except Exception as e:
            self.logger.error(f"Failed to initialize PostgreSQL: {e}")
            raise

    async def _initialize_redis(self, db_config: DatabaseConfig, environment_state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize Redis database."""
        try:
            import aioredis

            # Connect to Redis
            redis = aioredis.from_url(f"redis://{db_config.host}:{db_config.port}")

            # Test connection
            await redis.ping()

            # Set some initial test data if needed
            await redis.set("test_key", "test_value")

            await redis.close()

            return {
                "type": "redis",
                "host": db_config.host,
                "port": db_config.port,
                "connection_url": f"redis://{db_config.host}:{db_config.port}"
            }

        except ImportError:
            self.logger.warning("aioredis not installed, skipping Redis initialization")
            return {}
        except Exception as e:
            self.logger.error(f"Failed to initialize Redis: {e}")
            raise

    async def _run_setup_scripts(self, config: TestEnvironmentConfig, environment_dir: Path):
        """Run environment setup scripts."""
        for script in config.setup_scripts:
            script_path = environment_dir / script
            if script_path.exists():
                try:
                    result = subprocess.run(
                        [str(script_path)],
                        cwd=environment_dir,
                        capture_output=True,
                        text=True,
                        timeout=300
                    )
                    if result.returncode == 0:
                        self.logger.info(f"Setup script {script} completed successfully")
                    else:
                        self.logger.error(f"Setup script {script} failed: {result.stderr}")
                except Exception as e:
                    self.logger.error(f"Failed to run setup script {script}: {e}")

    async def _set_environment_variables(self, config: TestEnvironmentConfig):
        """Set environment variables for the test environment."""
        for key, value in config.environment_variables.items():
            os.environ[key] = value
            self.logger.debug(f"Set environment variable: {key}")

    async def teardown_environment(self, environment_id: str):
        """Teardown a test environment."""
        environment_state = self.active_environments.get(environment_id)
        if not environment_state:
            self.logger.warning(f"Environment {environment_id} not found for teardown")
            return

        self.logger.info(f"Tearing down environment: {environment_id}")

        config = environment_state["config"]

        try:
            # Run teardown scripts
            if config.teardown_scripts:
                environment_dir = environment_state["environment_dir"]
                for script in config.teardown_scripts:
                    script_path = environment_dir / script
                    if script_path.exists():
                        try:
                            subprocess.run([str(script_path)], cwd=environment_dir, timeout=60)
                        except Exception as e:
                            self.logger.warning(f"Teardown script {script} failed: {e}")

            # Stop and remove containers
            containers = environment_state.get("containers", {})
            for service_name, container in containers.items():
                try:
                    container.stop(timeout=10)
                    container.remove()
                    self.logger.info(f"Stopped and removed container: {service_name}")

                    # Remove from registry
                    registry_key = f"{environment_id}_{service_name}"
                    if registry_key in self.container_registry:
                        del self.container_registry[registry_key]

                except Exception as e:
                    self.logger.warning(f"Failed to stop container {service_name}: {e}")

            # Remove volumes
            if self.config.get("volume_cleanup", True):
                volumes = environment_state.get("volumes", {})
                for volume_name, volume in volumes.items():
                    try:
                        volume.remove()
                        self.logger.info(f"Removed volume: {volume_name}")
                    except Exception as e:
                        self.logger.warning(f"Failed to remove volume {volume_name}: {e}")

            # Remove networks
            networks = environment_state.get("networks", {})
            for network_name, network in networks.items():
                try:
                    network.remove()
                    self.logger.info(f"Removed network: {network_name}")
                except Exception as e:
                    self.logger.warning(f"Failed to remove network {network_name}: {e}")

            # Clean up environment directory
            environment_dir = environment_state.get("environment_dir")
            if environment_dir and environment_dir.exists():
                if config.cleanup_policy in ["always", "on_failure"]:
                    shutil.rmtree(environment_dir, ignore_errors=True)
                    self.logger.info(f"Cleaned up environment directory: {environment_dir}")
                elif self.config.get("preserve_logs", True):
                    # Move logs to a preserved location
                    preserved_dir = self.base_dir / "preserved" / environment_id
                    preserved_dir.mkdir(parents=True, exist_ok=True)
                    if environment_dir != preserved_dir:
                        shutil.move(str(environment_dir), str(preserved_dir))

        except Exception as e:
            self.logger.error(f"Error during environment teardown: {e}")

        finally:
            # Remove from active environments
            if environment_id in self.active_environments:
                del self.active_environments[environment_id]

        self.logger.info(f"Environment {environment_id} teardown completed")

    async def teardown_all_environments(self):
        """Teardown all active environments."""
        environment_ids = list(self.active_environments.keys())
        for environment_id in environment_ids:
            await self.teardown_environment(environment_id)

    def get_environment_status(self, environment_id: str) -> Dict[str, Any]:
        """Get status information for an environment."""
        environment_state = self.active_environments.get(environment_id)
        if not environment_state:
            return {"error": "Environment not found"}

        containers = environment_state.get("containers", {})
        container_status = {}

        for service_name, container in containers.items():
            try:
                container.reload()
                container_status[service_name] = {
                    "status": container.status,
                    "health": container.attrs.get("State", {}).get("Health", {}).get("Status", "unknown"),
                    "started_at": container.attrs.get("State", {}).get("StartedAt"),
                    "ports": container.attrs.get("NetworkSettings", {}).get("Ports", {})
                }
            except Exception as e:
                container_status[service_name] = {"status": "error", "error": str(e)}

        return {
            "environment_id": environment_id,
            "status": environment_state["status"],
            "start_time": environment_state["start_time"].isoformat(),
            "services": container_status,
            "databases": list(environment_state.get("databases", {}).keys()),
            "environment_dir": str(environment_state.get("environment_dir", ""))
        }

    def get_all_environment_status(self) -> Dict[str, Any]:
        """Get status for all active environments."""
        return {
            environment_id: self.get_environment_status(environment_id)
            for environment_id in self.active_environments.keys()
        }

    def get_available_environments(self) -> List[Dict[str, Any]]:
        """Get list of available environment configurations."""
        return [
            {
                "environment_id": config.environment_id,
                "name": config.name,
                "description": config.description,
                "type": config.environment_type.value,
                "services_count": len(config.services),
                "databases_count": len(config.databases),
                "active": config.environment_id in self.active_environments
            }
            for config in self.environment_configs.values()
        ]


# CLI interface for environment management
async def main():
    """Main entry point for test environment setup."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Test Environment Setup")
    parser.add_argument("--action", choices=["setup", "teardown", "status", "list"], required=True)
    parser.add_argument("--environment", help="Environment ID to operate on")
    parser.add_argument("--all", action="store_true", help="Apply action to all environments")

    args = parser.parse_args()

    setup = TestEnvironmentSetup()

    try:
        if args.action == "list":
            environments = setup.get_available_environments()
            print("Available Test Environments:")
            for env in environments:
                status = "ACTIVE" if env["active"] else "INACTIVE"
                print(f"  {env['environment_id']}: {env['name']} [{status}]")
                print(f"    Type: {env['type']}, Services: {env['services_count']}, Databases: {env['databases_count']}")

        elif args.action == "setup":
            if args.environment:
                result = await setup.setup_environment(args.environment)
                print(f"Environment setup completed:")
                print(f"  Environment ID: {result['environment_id']}")
                print(f"  Status: {result['status']}")
                print(f"  Setup Duration: {result['setup_duration']:.2f}s")
                print(f"  Services: {', '.join(result['services'])}")
                print(f"  Databases: {', '.join(result['databases'])}")
            else:
                print("Environment ID required for setup action")

        elif args.action == "teardown":
            if args.all:
                await setup.teardown_all_environments()
                print("All environments torn down")
            elif args.environment:
                await setup.teardown_environment(args.environment)
                print(f"Environment {args.environment} torn down")
            else:
                print("Environment ID or --all required for teardown action")

        elif args.action == "status":
            if args.environment:
                status = setup.get_environment_status(args.environment)
                print(f"Environment Status for {args.environment}:")
                print(json.dumps(status, indent=2, default=str))
            else:
                status = setup.get_all_environment_status()
                print("All Environment Status:")
                print(json.dumps(status, indent=2, default=str))

    except Exception as e:
        print(f"Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))