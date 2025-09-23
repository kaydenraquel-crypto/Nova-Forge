"""
Health Check Framework for Nova Forge

Provides a comprehensive health check framework for monitoring system components,
services, and connectors with customizable checks and result aggregation.
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Union
import json

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    """Health status levels for components."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class HealthCheckResult:
    """Result of a health check execution."""
    check_name: str
    status: HealthStatus
    message: str
    timestamp: datetime
    critical: bool = False
    duration_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary."""
        return {
            "check_name": self.check_name,
            "status": self.status.value,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "critical": self.critical,
            "duration_ms": self.duration_ms,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HealthCheckResult":
        """Create result from dictionary."""
        return cls(
            check_name=data["check_name"],
            status=HealthStatus(data["status"]),
            message=data["message"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            critical=data.get("critical", False),
            duration_ms=data.get("duration_ms", 0.0),
            metadata=data.get("metadata", {})
        )


class HealthCheck:
    """
    Base health check implementation.

    Supports both synchronous and asynchronous check functions.
    """

    def __init__(
        self,
        name: str,
        description: str,
        check_function: Callable,
        timeout: float = 30.0,
        critical: bool = False,
        interval: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.name = name
        self.description = description
        self.check_function = check_function
        self.timeout = timeout
        self.critical = critical
        self.interval = interval
        self.metadata = metadata or {}

        self._last_result: Optional[HealthCheckResult] = None
        self._last_execution: Optional[datetime] = None

    async def execute(self) -> HealthCheckResult:
        """Execute the health check and return result."""
        start_time = time.time()
        execution_time = datetime.now()

        try:
            # Execute check with timeout
            if asyncio.iscoroutinefunction(self.check_function):
                result = await asyncio.wait_for(
                    self.check_function(),
                    timeout=self.timeout
                )
            else:
                # Run sync function in thread pool
                result = await asyncio.get_event_loop().run_in_executor(
                    None, self.check_function
                )

            duration_ms = (time.time() - start_time) * 1000

            # Handle different result types
            if isinstance(result, HealthCheckResult):
                result.duration_ms = duration_ms
                self._last_result = result
                self._last_execution = execution_time
                return result

            elif isinstance(result, bool):
                status = HealthStatus.HEALTHY if result else HealthStatus.UNHEALTHY
                message = "Check passed" if result else "Check failed"

            elif isinstance(result, dict):
                status = HealthStatus(result.get("status", "unknown"))
                message = result.get("message", "No message provided")
                metadata = result.get("metadata", {})

            else:
                # Treat any other truthy value as healthy
                status = HealthStatus.HEALTHY if result else HealthStatus.UNHEALTHY
                message = str(result) if result else "Check failed"
                metadata = {}

            health_result = HealthCheckResult(
                check_name=self.name,
                status=status,
                message=message,
                timestamp=execution_time,
                critical=self.critical,
                duration_ms=duration_ms,
                metadata={**self.metadata, **metadata} if 'metadata' in locals() else self.metadata
            )

            self._last_result = health_result
            self._last_execution = execution_time

            return health_result

        except asyncio.TimeoutError:
            duration_ms = (time.time() - start_time) * 1000
            result = HealthCheckResult(
                check_name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Health check timed out after {self.timeout}s",
                timestamp=execution_time,
                critical=self.critical,
                duration_ms=duration_ms,
                metadata=self.metadata
            )

            self._last_result = result
            self._last_execution = execution_time

            return result

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(f"Health check '{self.name}' failed: {e}")

            result = HealthCheckResult(
                check_name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Health check error: {str(e)}",
                timestamp=execution_time,
                critical=self.critical,
                duration_ms=duration_ms,
                metadata={**self.metadata, "error": str(e)}
            )

            self._last_result = result
            self._last_execution = execution_time

            return result

    def should_execute(self) -> bool:
        """Check if health check should be executed based on interval."""
        if self.interval is None:
            return True

        if self._last_execution is None:
            return True

        next_execution = self._last_execution + timedelta(seconds=self.interval)
        return datetime.now() >= next_execution

    @property
    def last_result(self) -> Optional[HealthCheckResult]:
        """Get the last execution result."""
        return self._last_result

    @property
    def last_execution(self) -> Optional[datetime]:
        """Get the last execution time."""
        return self._last_execution


class CompositeHealthCheck:
    """
    Composite health check that aggregates multiple health checks.
    """

    def __init__(
        self,
        name: str,
        description: str,
        health_checks: List[HealthCheck],
        critical: bool = False,
        aggregation_strategy: str = "all_pass"  # "all_pass", "majority_pass", "any_pass"
    ):
        self.name = name
        self.description = description
        self.health_checks = health_checks
        self.critical = critical
        self.aggregation_strategy = aggregation_strategy

        self._last_results: List[HealthCheckResult] = []
        self._last_execution: Optional[datetime] = None

    async def execute(self) -> HealthCheckResult:
        """Execute all health checks and aggregate results."""
        execution_time = datetime.now()
        start_time = time.time()

        try:
            # Execute all health checks concurrently
            tasks = [check.execute() for check in self.health_checks]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results and handle exceptions
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    error_result = HealthCheckResult(
                        check_name=self.health_checks[i].name,
                        status=HealthStatus.UNHEALTHY,
                        message=f"Health check failed: {str(result)}",
                        timestamp=execution_time,
                        critical=self.health_checks[i].critical
                    )
                    processed_results.append(error_result)
                else:
                    processed_results.append(result)

            self._last_results = processed_results
            self._last_execution = execution_time

            # Aggregate results based on strategy
            overall_status = self._aggregate_status(processed_results)
            duration_ms = (time.time() - start_time) * 1000

            # Create summary message
            healthy_count = sum(1 for r in processed_results if r.status == HealthStatus.HEALTHY)
            total_count = len(processed_results)
            message = f"Composite check: {healthy_count}/{total_count} checks passed"

            return HealthCheckResult(
                check_name=self.name,
                status=overall_status,
                message=message,
                timestamp=execution_time,
                critical=self.critical,
                duration_ms=duration_ms,
                metadata={
                    "sub_check_results": [r.to_dict() for r in processed_results],
                    "aggregation_strategy": self.aggregation_strategy
                }
            )

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(f"Composite health check '{self.name}' failed: {e}")

            return HealthCheckResult(
                check_name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Composite check error: {str(e)}",
                timestamp=execution_time,
                critical=self.critical,
                duration_ms=duration_ms,
                metadata={"error": str(e)}
            )

    def _aggregate_status(self, results: List[HealthCheckResult]) -> HealthStatus:
        """Aggregate health check results based on strategy."""
        if not results:
            return HealthStatus.UNKNOWN

        healthy_count = sum(1 for r in results if r.status == HealthStatus.HEALTHY)
        degraded_count = sum(1 for r in results if r.status == HealthStatus.DEGRADED)
        unhealthy_count = sum(1 for r in results if r.status == HealthStatus.UNHEALTHY)
        critical_failures = sum(1 for r in results if r.status == HealthStatus.UNHEALTHY and r.critical)

        total_count = len(results)

        # Critical failures always result in unhealthy status
        if critical_failures > 0:
            return HealthStatus.UNHEALTHY

        if self.aggregation_strategy == "all_pass":
            if healthy_count == total_count:
                return HealthStatus.HEALTHY
            elif unhealthy_count > 0:
                return HealthStatus.UNHEALTHY
            else:
                return HealthStatus.DEGRADED

        elif self.aggregation_strategy == "majority_pass":
            if healthy_count > total_count / 2:
                return HealthStatus.HEALTHY if degraded_count == 0 else HealthStatus.DEGRADED
            elif unhealthy_count > total_count / 2:
                return HealthStatus.UNHEALTHY
            else:
                return HealthStatus.DEGRADED

        elif self.aggregation_strategy == "any_pass":
            if healthy_count > 0:
                return HealthStatus.HEALTHY if unhealthy_count == 0 and degraded_count == 0 else HealthStatus.DEGRADED
            elif degraded_count > 0:
                return HealthStatus.DEGRADED
            else:
                return HealthStatus.UNHEALTHY

        return HealthStatus.UNKNOWN

    @property
    def last_results(self) -> List[HealthCheckResult]:
        """Get the last execution results."""
        return self._last_results

    @property
    def last_execution(self) -> Optional[datetime]:
        """Get the last execution time."""
        return self._last_execution


class HealthCheckRegistry:
    """
    Registry for managing health checks across the system.
    """

    def __init__(self):
        self._checks: Dict[str, Union[HealthCheck, CompositeHealthCheck]] = {}
        self._tags: Dict[str, List[str]] = {}  # tag -> check names
        self._groups: Dict[str, List[str]] = {}  # group -> check names

    def register(
        self,
        check: Union[HealthCheck, CompositeHealthCheck],
        tags: Optional[List[str]] = None,
        group: Optional[str] = None
    ) -> None:
        """Register a health check."""
        self._checks[check.name] = check

        # Register tags
        if tags:
            for tag in tags:
                if tag not in self._tags:
                    self._tags[tag] = []
                self._tags[tag].append(check.name)

        # Register group
        if group:
            if group not in self._groups:
                self._groups[group] = []
            self._groups[group].append(check.name)

        logger.info(f"Registered health check: {check.name}")

    def unregister(self, check_name: str) -> None:
        """Unregister a health check."""
        if check_name in self._checks:
            del self._checks[check_name]

            # Remove from tags
            for tag, names in self._tags.items():
                if check_name in names:
                    names.remove(check_name)

            # Remove from groups
            for group, names in self._groups.items():
                if check_name in names:
                    names.remove(check_name)

            logger.info(f"Unregistered health check: {check_name}")

    def get_check(self, name: str) -> Optional[Union[HealthCheck, CompositeHealthCheck]]:
        """Get a health check by name."""
        return self._checks.get(name)

    def get_checks_by_tag(self, tag: str) -> List[Union[HealthCheck, CompositeHealthCheck]]:
        """Get all health checks with a specific tag."""
        check_names = self._tags.get(tag, [])
        return [self._checks[name] for name in check_names if name in self._checks]

    def get_checks_by_group(self, group: str) -> List[Union[HealthCheck, CompositeHealthCheck]]:
        """Get all health checks in a specific group."""
        check_names = self._groups.get(group, [])
        return [self._checks[name] for name in check_names if name in self._checks]

    def list_checks(self) -> List[str]:
        """List all registered health check names."""
        return list(self._checks.keys())

    def list_tags(self) -> List[str]:
        """List all available tags."""
        return list(self._tags.keys())

    def list_groups(self) -> List[str]:
        """List all available groups."""
        return list(self._groups.keys())

    async def execute_all(self) -> List[HealthCheckResult]:
        """Execute all registered health checks."""
        tasks = [check.execute() for check in self._checks.values()]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                check_name = list(self._checks.keys())[i]
                error_result = HealthCheckResult(
                    check_name=check_name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"Health check failed: {str(result)}",
                    timestamp=datetime.now(),
                    critical=False
                )
                processed_results.append(error_result)
            else:
                processed_results.append(result)

        return processed_results

    async def execute_by_tag(self, tag: str) -> List[HealthCheckResult]:
        """Execute all health checks with a specific tag."""
        checks = self.get_checks_by_tag(tag)
        tasks = [check.execute() for check in checks]
        return await asyncio.gather(*tasks)

    async def execute_by_group(self, group: str) -> List[HealthCheckResult]:
        """Execute all health checks in a specific group."""
        checks = self.get_checks_by_group(group)
        tasks = [check.execute() for check in checks]
        return await asyncio.gather(*tasks)


# Global health check registry
_health_registry: Optional[HealthCheckRegistry] = None


def get_health_registry() -> HealthCheckRegistry:
    """Get the global health check registry."""
    global _health_registry
    if _health_registry is None:
        _health_registry = HealthCheckRegistry()
    return _health_registry


# Built-in health check functions
async def ping_check(host: str, timeout: float = 5.0) -> Dict[str, Any]:
    """Simple ping check for network connectivity."""
    import subprocess
    import platform

    try:
        # Use appropriate ping command based on platform
        if platform.system().lower() == "windows":
            cmd = ["ping", "-n", "1", "-w", str(int(timeout * 1000)), host]
        else:
            cmd = ["ping", "-c", "1", "-W", str(int(timeout)), host]

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)

        if process.returncode == 0:
            return {
                "status": "healthy",
                "message": f"Ping to {host} successful"
            }
        else:
            return {
                "status": "unhealthy",
                "message": f"Ping to {host} failed: {stderr.decode()}"
            }

    except asyncio.TimeoutError:
        return {
            "status": "unhealthy",
            "message": f"Ping to {host} timed out after {timeout}s"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"Ping check error: {str(e)}"
        }


async def http_check(url: str, timeout: float = 10.0, expected_status: int = 200) -> Dict[str, Any]:
    """HTTP endpoint health check."""
    import httpx

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)

            if response.status_code == expected_status:
                return {
                    "status": "healthy",
                    "message": f"HTTP check successful: {response.status_code}",
                    "metadata": {
                        "status_code": response.status_code,
                        "response_time_ms": response.elapsed.total_seconds() * 1000
                    }
                }
            else:
                return {
                    "status": "degraded" if 200 <= response.status_code < 500 else "unhealthy",
                    "message": f"HTTP check failed: expected {expected_status}, got {response.status_code}",
                    "metadata": {"status_code": response.status_code}
                }

    except httpx.TimeoutException:
        return {
            "status": "unhealthy",
            "message": f"HTTP check timed out after {timeout}s"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"HTTP check error: {str(e)}"
        }


async def database_check(connection_string: str, query: str = "SELECT 1") -> Dict[str, Any]:
    """Database connectivity health check."""
    try:
        import asyncpg

        conn = await asyncpg.connect(connection_string)
        try:
            await conn.fetchval(query)
            return {
                "status": "healthy",
                "message": "Database connection successful"
            }
        finally:
            await conn.close()

    except ImportError:
        return {
            "status": "unhealthy",
            "message": "Database check error: asyncpg not available"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"Database check error: {str(e)}"
        }


async def redis_check(redis_url: str = "redis://localhost:6379") -> Dict[str, Any]:
    """Redis connectivity health check."""
    try:
        import redis.asyncio as redis

        client = redis.from_url(redis_url)
        try:
            await client.ping()
            return {
                "status": "healthy",
                "message": "Redis connection successful"
            }
        finally:
            await client.close()

    except ImportError:
        return {
            "status": "unhealthy",
            "message": "Redis check error: redis not available"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"Redis check error: {str(e)}"
        }


def disk_usage_check(path: str = "/", threshold: float = 0.9) -> Dict[str, Any]:
    """Disk usage health check."""
    import shutil

    try:
        total, used, free = shutil.disk_usage(path)
        usage_percent = used / total

        if usage_percent < threshold:
            return {
                "status": "healthy",
                "message": f"Disk usage OK: {usage_percent:.1%}",
                "metadata": {
                    "usage_percent": usage_percent,
                    "free_gb": free / (1024**3),
                    "total_gb": total / (1024**3)
                }
            }
        else:
            return {
                "status": "degraded" if usage_percent < 0.95 else "unhealthy",
                "message": f"High disk usage: {usage_percent:.1%}",
                "metadata": {
                    "usage_percent": usage_percent,
                    "free_gb": free / (1024**3),
                    "total_gb": total / (1024**3)
                }
            }

    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"Disk usage check error: {str(e)}"
        }


def memory_usage_check(threshold: float = 0.9) -> Dict[str, Any]:
    """Memory usage health check."""
    try:
        import psutil

        memory = psutil.virtual_memory()
        usage_percent = memory.percent / 100

        if usage_percent < threshold:
            return {
                "status": "healthy",
                "message": f"Memory usage OK: {usage_percent:.1%}",
                "metadata": {
                    "usage_percent": usage_percent,
                    "available_gb": memory.available / (1024**3),
                    "total_gb": memory.total / (1024**3)
                }
            }
        else:
            return {
                "status": "degraded" if usage_percent < 0.95 else "unhealthy",
                "message": f"High memory usage: {usage_percent:.1%}",
                "metadata": {
                    "usage_percent": usage_percent,
                    "available_gb": memory.available / (1024**3),
                    "total_gb": memory.total / (1024**3)
                }
            }

    except ImportError:
        return {
            "status": "unhealthy",
            "message": "Memory check error: psutil not available"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"Memory check error: {str(e)}"
        }