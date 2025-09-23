"""
Database Health Check System
Provides comprehensive health monitoring for PostgreSQL connections
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Callable
from enum import Enum

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse
import asyncpg
from sqlalchemy import text

from .connection_pool import ConnectionPoolManager, PoolState, get_pool

logger = logging.getLogger(__name__)

# Create health check router for FastAPI
health_router = APIRouter(prefix="/health", tags=["health"])


class HealthStatus(Enum):
    """Overall health status"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class CheckType(Enum):
    """Types of health checks"""
    CONNECTIVITY = "connectivity"
    PERFORMANCE = "performance"
    REPLICATION = "replication"
    DISK_SPACE = "disk_space"
    LOCKS = "locks"
    LONG_QUERIES = "long_queries"
    CONNECTION_SATURATION = "connection_saturation"
    CACHE_HIT_RATIO = "cache_hit_ratio"


@dataclass
class HealthCheckResult:
    """Result of a health check"""
    check_type: CheckType
    status: HealthStatus
    message: str
    duration_ms: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "check_type": self.check_type.value,
            "status": self.status.value,
            "message": self.message,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details,
            "error": self.error
        }


@dataclass
class HealthReport:
    """Complete health report"""
    overall_status: HealthStatus
    checks: List[HealthCheckResult]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_ms: float = 0.0
    pool_metrics: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "overall_status": self.overall_status.value,
            "timestamp": self.timestamp.isoformat(),
            "duration_ms": self.duration_ms,
            "checks": [check.to_dict() for check in self.checks],
            "pool_metrics": self.pool_metrics
        }


class DatabaseHealthChecker:
    """
    Comprehensive database health checking system
    """

    def __init__(
        self,
        pool: Optional[ConnectionPoolManager] = None,
        check_interval: float = 30.0,
        enable_background_checks: bool = True
    ):
        self.pool = pool
        self.check_interval = check_interval
        self.enable_background_checks = enable_background_checks

        # Health check history
        self.check_history: List[HealthReport] = []
        self.max_history_size = 100

        # Background task
        self._background_task: Optional[asyncio.Task] = None

        # Custom check functions
        self.custom_checks: Dict[str, Callable] = {}

        # Alert callbacks
        self.alert_callbacks: List[Callable] = []

        # Thresholds
        self.thresholds = {
            "query_time_warning": 1000,      # ms
            "query_time_critical": 5000,     # ms
            "connection_usage_warning": 0.7,  # 70%
            "connection_usage_critical": 0.9, # 90%
            "cache_hit_ratio_warning": 0.8,  # 80%
            "disk_space_warning": 0.8,       # 80%
            "replication_lag_warning": 10,   # seconds
            "lock_wait_warning": 100,        # ms
        }

    async def start(self) -> None:
        """Start background health monitoring"""
        if self.enable_background_checks and not self._background_task:
            self._background_task = asyncio.create_task(self._background_monitor())
            logger.info("Started database health monitoring")

    async def stop(self) -> None:
        """Stop background health monitoring"""
        if self._background_task:
            self._background_task.cancel()
            try:
                await self._background_task
            except asyncio.CancelledError:
                pass
            logger.info("Stopped database health monitoring")

    async def check_connectivity(self) -> HealthCheckResult:
        """Check basic database connectivity"""
        start_time = time.time()

        try:
            if not self.pool:
                self.pool = await get_pool()

            result = await self.pool.execute_scalar("SELECT 1", timeout=5.0)

            duration_ms = (time.time() - start_time) * 1000

            if result == 1:
                return HealthCheckResult(
                    check_type=CheckType.CONNECTIVITY,
                    status=HealthStatus.HEALTHY,
                    message="Database is reachable",
                    duration_ms=duration_ms
                )
            else:
                return HealthCheckResult(
                    check_type=CheckType.CONNECTIVITY,
                    status=HealthStatus.UNHEALTHY,
                    message="Unexpected response from database",
                    duration_ms=duration_ms,
                    error=f"Expected 1, got {result}"
                )

        except asyncio.TimeoutError:
            duration_ms = (time.time() - start_time) * 1000
            return HealthCheckResult(
                check_type=CheckType.CONNECTIVITY,
                status=HealthStatus.UNHEALTHY,
                message="Database connection timeout",
                duration_ms=duration_ms,
                error="Query timed out after 5 seconds"
            )
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return HealthCheckResult(
                check_type=CheckType.CONNECTIVITY,
                status=HealthStatus.UNHEALTHY,
                message="Database connection failed",
                duration_ms=duration_ms,
                error=str(e)
            )

    async def check_performance(self) -> HealthCheckResult:
        """Check database query performance"""
        start_time = time.time()

        try:
            if not self.pool:
                self.pool = await get_pool()

            # Run a simple benchmark query
            query_start = time.time()
            await self.pool.execute(
                "SELECT COUNT(*) FROM pg_stat_activity WHERE state = 'active'",
                timeout=2.0
            )
            query_time_ms = (time.time() - query_start) * 1000

            duration_ms = (time.time() - start_time) * 1000

            if query_time_ms < self.thresholds["query_time_warning"]:
                status = HealthStatus.HEALTHY
                message = f"Query performance is good ({query_time_ms:.2f}ms)"
            elif query_time_ms < self.thresholds["query_time_critical"]:
                status = HealthStatus.DEGRADED
                message = f"Query performance is degraded ({query_time_ms:.2f}ms)"
            else:
                status = HealthStatus.UNHEALTHY
                message = f"Query performance is poor ({query_time_ms:.2f}ms)"

            return HealthCheckResult(
                check_type=CheckType.PERFORMANCE,
                status=status,
                message=message,
                duration_ms=duration_ms,
                details={"query_time_ms": query_time_ms}
            )

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return HealthCheckResult(
                check_type=CheckType.PERFORMANCE,
                status=HealthStatus.UNHEALTHY,
                message="Performance check failed",
                duration_ms=duration_ms,
                error=str(e)
            )

    async def check_connection_saturation(self) -> HealthCheckResult:
        """Check connection pool saturation"""
        start_time = time.time()

        try:
            if not self.pool:
                self.pool = await get_pool()

            # Get connection statistics
            stats = await self.pool.execute_one("""
                SELECT
                    COUNT(*) as total,
                    COUNT(*) FILTER (WHERE state = 'active') as active,
                    COUNT(*) FILTER (WHERE state = 'idle') as idle,
                    COUNT(*) FILTER (WHERE wait_event_type IS NOT NULL) as waiting
                FROM pg_stat_activity
                WHERE datname = current_database()
            """)

            max_connections = await self.pool.execute_scalar(
                "SELECT setting::int FROM pg_settings WHERE name = 'max_connections'"
            )

            duration_ms = (time.time() - start_time) * 1000

            if stats:
                total_connections = stats["total"]
                active_connections = stats["active"]
                usage_ratio = total_connections / max_connections

                details = {
                    "total_connections": total_connections,
                    "active_connections": active_connections,
                    "idle_connections": stats["idle"],
                    "waiting_connections": stats["waiting"],
                    "max_connections": max_connections,
                    "usage_percentage": usage_ratio * 100
                }

                if usage_ratio < self.thresholds["connection_usage_warning"]:
                    status = HealthStatus.HEALTHY
                    message = f"Connection usage is normal ({usage_ratio*100:.1f}%)"
                elif usage_ratio < self.thresholds["connection_usage_critical"]:
                    status = HealthStatus.DEGRADED
                    message = f"Connection usage is high ({usage_ratio*100:.1f}%)"
                else:
                    status = HealthStatus.UNHEALTHY
                    message = f"Connection pool is nearly exhausted ({usage_ratio*100:.1f}%)"

                return HealthCheckResult(
                    check_type=CheckType.CONNECTION_SATURATION,
                    status=status,
                    message=message,
                    duration_ms=duration_ms,
                    details=details
                )

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return HealthCheckResult(
                check_type=CheckType.CONNECTION_SATURATION,
                status=HealthStatus.UNKNOWN,
                message="Connection saturation check failed",
                duration_ms=duration_ms,
                error=str(e)
            )

    async def check_replication(self) -> HealthCheckResult:
        """Check replication status and lag"""
        start_time = time.time()

        try:
            if not self.pool:
                self.pool = await get_pool()

            # Check if this is a replica
            is_replica = await self.pool.execute_scalar(
                "SELECT pg_is_in_recovery()"
            )

            if not is_replica:
                duration_ms = (time.time() - start_time) * 1000
                return HealthCheckResult(
                    check_type=CheckType.REPLICATION,
                    status=HealthStatus.HEALTHY,
                    message="This is a primary database (not a replica)",
                    duration_ms=duration_ms,
                    details={"is_primary": True}
                )

            # Check replication lag
            lag_query = """
                SELECT
                    EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp())) as lag_seconds,
                    pg_last_wal_receive_lsn() as receive_lsn,
                    pg_last_wal_replay_lsn() as replay_lsn,
                    pg_last_wal_receive_lsn() = pg_last_wal_replay_lsn() as is_caught_up
            """
            lag_info = await self.pool.execute_one(lag_query)

            duration_ms = (time.time() - start_time) * 1000

            if lag_info:
                lag_seconds = lag_info["lag_seconds"] or 0
                is_caught_up = lag_info["is_caught_up"]

                details = {
                    "is_replica": True,
                    "lag_seconds": lag_seconds,
                    "is_caught_up": is_caught_up,
                    "receive_lsn": str(lag_info["receive_lsn"]),
                    "replay_lsn": str(lag_info["replay_lsn"])
                }

                if lag_seconds < self.thresholds["replication_lag_warning"]:
                    status = HealthStatus.HEALTHY
                    message = f"Replication lag is minimal ({lag_seconds:.2f}s)"
                else:
                    status = HealthStatus.DEGRADED
                    message = f"Replication lag is high ({lag_seconds:.2f}s)"

                return HealthCheckResult(
                    check_type=CheckType.REPLICATION,
                    status=status,
                    message=message,
                    duration_ms=duration_ms,
                    details=details
                )

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return HealthCheckResult(
                check_type=CheckType.REPLICATION,
                status=HealthStatus.UNKNOWN,
                message="Replication check failed",
                duration_ms=duration_ms,
                error=str(e)
            )

    async def check_cache_hit_ratio(self) -> HealthCheckResult:
        """Check database cache hit ratio"""
        start_time = time.time()

        try:
            if not self.pool:
                self.pool = await get_pool()

            # Get cache hit ratio
            cache_stats = await self.pool.execute_one("""
                SELECT
                    sum(heap_blks_hit) / NULLIF(sum(heap_blks_hit) + sum(heap_blks_read), 0) as cache_hit_ratio,
                    sum(heap_blks_hit) as blocks_hit,
                    sum(heap_blks_read) as blocks_read
                FROM pg_statio_user_tables
            """)

            duration_ms = (time.time() - start_time) * 1000

            if cache_stats and cache_stats["cache_hit_ratio"] is not None:
                hit_ratio = float(cache_stats["cache_hit_ratio"])

                details = {
                    "cache_hit_ratio": hit_ratio * 100,
                    "blocks_hit": cache_stats["blocks_hit"],
                    "blocks_read": cache_stats["blocks_read"]
                }

                if hit_ratio >= self.thresholds["cache_hit_ratio_warning"]:
                    status = HealthStatus.HEALTHY
                    message = f"Cache hit ratio is good ({hit_ratio*100:.1f}%)"
                else:
                    status = HealthStatus.DEGRADED
                    message = f"Cache hit ratio is low ({hit_ratio*100:.1f}%)"

                return HealthCheckResult(
                    check_type=CheckType.CACHE_HIT_RATIO,
                    status=status,
                    message=message,
                    duration_ms=duration_ms,
                    details=details
                )
            else:
                return HealthCheckResult(
                    check_type=CheckType.CACHE_HIT_RATIO,
                    status=HealthStatus.UNKNOWN,
                    message="No cache statistics available",
                    duration_ms=duration_ms
                )

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return HealthCheckResult(
                check_type=CheckType.CACHE_HIT_RATIO,
                status=HealthStatus.UNKNOWN,
                message="Cache hit ratio check failed",
                duration_ms=duration_ms,
                error=str(e)
            )

    async def check_long_running_queries(self) -> HealthCheckResult:
        """Check for long-running queries"""
        start_time = time.time()

        try:
            if not self.pool:
                self.pool = await get_pool()

            # Find long-running queries
            long_queries = await self.pool.execute("""
                SELECT
                    pid,
                    now() - query_start as duration,
                    state,
                    substring(query, 1, 100) as query_snippet
                FROM pg_stat_activity
                WHERE state != 'idle'
                    AND query_start IS NOT NULL
                    AND now() - query_start > interval '5 seconds'
                ORDER BY duration DESC
                LIMIT 10
            """)

            duration_ms = (time.time() - start_time) * 1000

            if long_queries:
                query_list = []
                for query in long_queries:
                    query_list.append({
                        "pid": query["pid"],
                        "duration": str(query["duration"]),
                        "state": query["state"],
                        "query": query["query_snippet"]
                    })

                status = HealthStatus.DEGRADED
                message = f"Found {len(long_queries)} long-running queries"
                details = {"long_queries": query_list}
            else:
                status = HealthStatus.HEALTHY
                message = "No long-running queries detected"
                details = {"long_queries": []}

            return HealthCheckResult(
                check_type=CheckType.LONG_QUERIES,
                status=status,
                message=message,
                duration_ms=duration_ms,
                details=details
            )

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return HealthCheckResult(
                check_type=CheckType.LONG_QUERIES,
                status=HealthStatus.UNKNOWN,
                message="Long query check failed",
                duration_ms=duration_ms,
                error=str(e)
            )

    async def check_all(self) -> HealthReport:
        """Run all health checks"""
        start_time = time.time()
        checks = []

        # Run all checks
        check_tasks = [
            self.check_connectivity(),
            self.check_performance(),
            self.check_connection_saturation(),
            self.check_replication(),
            self.check_cache_hit_ratio(),
            self.check_long_running_queries(),
        ]

        # Add custom checks
        for name, check_func in self.custom_checks.items():
            check_tasks.append(check_func())

        # Execute all checks concurrently
        results = await asyncio.gather(*check_tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                checks.append(HealthCheckResult(
                    check_type=CheckType.CONNECTIVITY,
                    status=HealthStatus.UNHEALTHY,
                    message="Check failed with exception",
                    duration_ms=0,
                    error=str(result)
                ))
            else:
                checks.append(result)

        # Determine overall status
        statuses = [check.status for check in checks]
        if all(s == HealthStatus.HEALTHY for s in statuses):
            overall_status = HealthStatus.HEALTHY
        elif any(s == HealthStatus.UNHEALTHY for s in statuses):
            overall_status = HealthStatus.UNHEALTHY
        else:
            overall_status = HealthStatus.DEGRADED

        # Get pool metrics if available
        pool_metrics = None
        if self.pool:
            pool_metrics = self.pool.metrics.to_dict()

        duration_ms = (time.time() - start_time) * 1000

        report = HealthReport(
            overall_status=overall_status,
            checks=checks,
            duration_ms=duration_ms,
            pool_metrics=pool_metrics
        )

        # Store in history
        self.check_history.append(report)
        if len(self.check_history) > self.max_history_size:
            self.check_history.pop(0)

        # Trigger alerts if needed
        if overall_status != HealthStatus.HEALTHY:
            await self._trigger_alerts(report)

        return report

    async def _trigger_alerts(self, report: HealthReport) -> None:
        """Trigger alert callbacks for unhealthy states"""
        for callback in self.alert_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(report)
                else:
                    callback(report)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")

    async def _background_monitor(self) -> None:
        """Background monitoring task"""
        logger.info("Starting background health monitoring")

        while True:
            try:
                await asyncio.sleep(self.check_interval)
                report = await self.check_all()

                if report.overall_status != HealthStatus.HEALTHY:
                    logger.warning(f"Health check status: {report.overall_status.value}")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in background health monitor: {e}")

    def register_custom_check(self, name: str, check_func: Callable) -> None:
        """Register a custom health check"""
        self.custom_checks[name] = check_func

    def register_alert_callback(self, callback: Callable) -> None:
        """Register an alert callback"""
        self.alert_callbacks.append(callback)

    def get_history(self, limit: int = 10) -> List[HealthReport]:
        """Get health check history"""
        return self.check_history[-limit:]


# Global health checker instance
_health_checker: Optional[DatabaseHealthChecker] = None


def get_health_checker() -> DatabaseHealthChecker:
    """Get the global health checker instance"""
    global _health_checker
    if _health_checker is None:
        _health_checker = DatabaseHealthChecker()
    return _health_checker


# FastAPI endpoints
@health_router.get("/", response_model=Dict[str, Any])
async def health_check():
    """Basic health check endpoint"""
    checker = get_health_checker()
    result = await checker.check_connectivity()

    if result.status == HealthStatus.HEALTHY:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=result.to_dict()
        )
    else:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=result.to_dict()
        )


@health_router.get("/detailed", response_model=Dict[str, Any])
async def detailed_health_check():
    """Detailed health check with all checks"""
    checker = get_health_checker()
    report = await checker.check_all()

    if report.overall_status == HealthStatus.HEALTHY:
        status_code = status.HTTP_200_OK
    elif report.overall_status == HealthStatus.DEGRADED:
        status_code = status.HTTP_200_OK  # Still return 200 for degraded
    else:
        status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(
        status_code=status_code,
        content=report.to_dict()
    )


@health_router.get("/history", response_model=List[Dict[str, Any]])
async def health_history(limit: int = 10):
    """Get health check history"""
    checker = get_health_checker()
    history = checker.get_history(limit)

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=[report.to_dict() for report in history]
    )