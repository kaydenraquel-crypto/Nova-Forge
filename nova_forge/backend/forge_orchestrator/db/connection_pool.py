"""
PostgreSQL Connection Pool Implementation
Provides robust connection pooling with health checks and automatic reconnection
"""

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, AsyncIterator
from enum import Enum

import asyncpg
from asyncpg import Pool, Connection, Record
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, AsyncEngine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, QueuePool
from sqlalchemy import event, text

logger = logging.getLogger(__name__)


class PoolState(Enum):
    """Connection pool state"""
    INITIALIZING = "initializing"
    READY = "ready"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    SHUTTING_DOWN = "shutting_down"
    CLOSED = "closed"


class ConnectionState(Enum):
    """Individual connection state"""
    IDLE = "idle"
    IN_USE = "in_use"
    TESTING = "testing"
    STALE = "stale"
    FAILED = "failed"


@dataclass
class PoolMetrics:
    """Connection pool metrics"""
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    waiting_requests: int = 0
    total_requests: int = 0
    failed_connections: int = 0
    reconnect_attempts: int = 0
    average_wait_time: float = 0.0
    peak_connections: int = 0
    last_health_check: Optional[datetime] = None
    uptime: timedelta = timedelta(0)

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary"""
        return {
            "total_connections": self.total_connections,
            "active_connections": self.active_connections,
            "idle_connections": self.idle_connections,
            "waiting_requests": self.waiting_requests,
            "total_requests": self.total_requests,
            "failed_connections": self.failed_connections,
            "reconnect_attempts": self.reconnect_attempts,
            "average_wait_time": self.average_wait_time,
            "peak_connections": self.peak_connections,
            "last_health_check": self.last_health_check.isoformat() if self.last_health_check else None,
            "uptime": str(self.uptime)
        }


@dataclass
class PoolConfig:
    """Connection pool configuration"""
    # Database connection settings
    host: str = "localhost"
    port: int = 5432
    database: str = "nova_forge"
    user: str = "nova"
    password: str = ""

    # Pool sizing
    min_size: int = 5
    max_size: int = 20
    max_queries: int = 50000
    max_inactive_connection_lifetime: float = 300.0

    # Timeouts
    connection_timeout: float = 10.0
    command_timeout: float = 10.0
    query_timeout: float = 60.0

    # Health check settings
    health_check_interval: float = 30.0
    health_check_timeout: float = 5.0
    max_failed_health_checks: int = 3

    # Retry settings
    max_reconnect_attempts: int = 5
    reconnect_interval: float = 1.0
    reconnect_backoff_multiplier: float = 2.0
    max_reconnect_interval: float = 60.0

    # Performance settings
    enable_statement_cache: bool = True
    statement_cache_size: int = 1024
    enable_ssl: bool = False
    server_settings: Dict[str, str] = field(default_factory=dict)

    def get_dsn(self) -> str:
        """Get PostgreSQL DSN"""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"

    def get_async_dsn(self) -> str:
        """Get async PostgreSQL DSN for SQLAlchemy"""
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


class ConnectionPoolManager:
    """
    Manages PostgreSQL connection pools with health monitoring and automatic recovery
    """

    def __init__(self, config: PoolConfig):
        self.config = config
        self.asyncpg_pool: Optional[Pool] = None
        self.sqlalchemy_engine: Optional[AsyncEngine] = None
        self.session_factory: Optional[sessionmaker] = None
        self.state = PoolState.INITIALIZING
        self.metrics = PoolMetrics()
        self.start_time = datetime.now(datetime.timezone.utc)

        # Health monitoring
        self._health_check_task: Optional[asyncio.Task] = None
        self._consecutive_health_failures = 0
        self._reconnect_lock = asyncio.Lock()

        # Connection tracking
        self._active_connections: Dict[str, datetime] = {}
        self._connection_waiters: List[asyncio.Future] = []

    async def initialize(self) -> None:
        """Initialize connection pools"""
        logger.info("Initializing PostgreSQL connection pools")

        try:
            # Initialize asyncpg pool
            await self._create_asyncpg_pool()

            # Initialize SQLAlchemy async engine
            await self._create_sqlalchemy_engine()

            # Start health monitoring
            self._health_check_task = asyncio.create_task(self._health_monitor())

            self.state = PoolState.READY
            logger.info("Connection pools initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize connection pools: {e}")
            self.state = PoolState.UNHEALTHY
            raise

    async def _create_asyncpg_pool(self) -> None:
        """Create asyncpg connection pool"""
        try:
            self.asyncpg_pool = await asyncpg.create_pool(
                host=self.config.host,
                port=self.config.port,
                database=self.config.database,
                user=self.config.user,
                password=self.config.password,
                min_size=self.config.min_size,
                max_size=self.config.max_size,
                max_queries=self.config.max_queries,
                max_inactive_connection_lifetime=self.config.max_inactive_connection_lifetime,
                timeout=self.config.connection_timeout,
                command_timeout=self.config.command_timeout,
                server_settings=self.config.server_settings,
            )

            # Test the pool
            async with self.asyncpg_pool.acquire() as conn:
                await conn.fetchval("SELECT 1")

            logger.info(f"AsyncPG pool created (min={self.config.min_size}, max={self.config.max_size})")

        except Exception as e:
            logger.error(f"Failed to create asyncpg pool: {e}")
            raise

    async def _create_sqlalchemy_engine(self) -> None:
        """Create SQLAlchemy async engine"""
        try:
            # Create engine with custom pool settings
            self.sqlalchemy_engine = create_async_engine(
                self.config.get_async_dsn(),
                pool_size=self.config.min_size,
                max_overflow=self.config.max_size - self.config.min_size,
                pool_timeout=self.config.connection_timeout,
                pool_recycle=int(self.config.max_inactive_connection_lifetime),
                pool_pre_ping=True,  # Enable connection health checks
                echo=False,
                future=True,
            )

            # Create session factory
            self.session_factory = sessionmaker(
                self.sqlalchemy_engine,
                class_=AsyncSession,
                expire_on_commit=False,
            )

            # Test the engine
            async with self.sqlalchemy_engine.connect() as conn:
                await conn.execute(text("SELECT 1"))

            logger.info("SQLAlchemy async engine created")

        except Exception as e:
            logger.error(f"Failed to create SQLAlchemy engine: {e}")
            raise

    @asynccontextmanager
    async def get_connection(self) -> AsyncIterator[Connection]:
        """Get a connection from asyncpg pool"""
        if self.state not in [PoolState.READY, PoolState.DEGRADED]:
            raise RuntimeError(f"Pool is not ready: {self.state}")

        if not self.asyncpg_pool:
            raise RuntimeError("AsyncPG pool not initialized")

        conn_id = str(id(asyncio.current_task()))
        start_time = time.time()

        try:
            self.metrics.total_requests += 1
            self.metrics.waiting_requests += 1

            async with self.asyncpg_pool.acquire(timeout=self.config.connection_timeout) as conn:
                wait_time = time.time() - start_time
                self.metrics.average_wait_time = (
                    (self.metrics.average_wait_time * (self.metrics.total_requests - 1) + wait_time)
                    / self.metrics.total_requests
                )

                self.metrics.waiting_requests -= 1
                self.metrics.active_connections += 1
                self._active_connections[conn_id] = datetime.now(datetime.timezone.utc)

                # Update peak connections
                if self.metrics.active_connections > self.metrics.peak_connections:
                    self.metrics.peak_connections = self.metrics.active_connections

                yield conn

        except asyncio.TimeoutError:
            self.metrics.failed_connections += 1
            logger.error(f"Connection acquisition timed out after {self.config.connection_timeout}s")
            raise
        except Exception as e:
            self.metrics.failed_connections += 1
            logger.error(f"Failed to acquire connection: {e}")
            raise
        finally:
            if conn_id in self._active_connections:
                del self._active_connections[conn_id]
                self.metrics.active_connections -= 1
            self.metrics.waiting_requests = max(0, self.metrics.waiting_requests)

    @asynccontextmanager
    async def get_session(self) -> AsyncIterator[AsyncSession]:
        """Get a SQLAlchemy async session"""
        if self.state not in [PoolState.READY, PoolState.DEGRADED]:
            raise RuntimeError(f"Pool is not ready: {self.state}")

        if not self.session_factory:
            raise RuntimeError("SQLAlchemy session factory not initialized")

        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    async def execute(self, query: str, *args, timeout: Optional[float] = None) -> List[Record]:
        """Execute a query and return results"""
        timeout = timeout or self.config.query_timeout

        async with self.get_connection() as conn:
            return await asyncio.wait_for(
                conn.fetch(query, *args),
                timeout=timeout
            )

    async def execute_one(self, query: str, *args, timeout: Optional[float] = None) -> Optional[Record]:
        """Execute a query and return single result"""
        timeout = timeout or self.config.query_timeout

        async with self.get_connection() as conn:
            return await asyncio.wait_for(
                conn.fetchrow(query, *args),
                timeout=timeout
            )

    async def execute_scalar(self, query: str, *args, timeout: Optional[float] = None) -> Any:
        """Execute a query and return scalar result"""
        timeout = timeout or self.config.query_timeout

        async with self.get_connection() as conn:
            return await asyncio.wait_for(
                conn.fetchval(query, *args),
                timeout=timeout
            )

    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on connection pools"""
        health_status = {
            "state": self.state.value,
            "timestamp": datetime.now(datetime.timezone.utc).isoformat(),
            "checks": {},
            "metrics": self.metrics.to_dict()
        }

        # Check asyncpg pool
        if self.asyncpg_pool:
            try:
                async with asyncio.timeout(self.config.health_check_timeout):
                    async with self.asyncpg_pool.acquire() as conn:
                        result = await conn.fetchval("SELECT 1")
                        health_status["checks"]["asyncpg"] = {
                            "status": "healthy",
                            "response_time": 0,
                            "pool_size": self.asyncpg_pool.get_size(),
                            "idle_size": self.asyncpg_pool.get_idle_size()
                        }
            except Exception as e:
                health_status["checks"]["asyncpg"] = {
                    "status": "unhealthy",
                    "error": str(e)
                }

        # Check SQLAlchemy engine
        if self.sqlalchemy_engine:
            try:
                async with asyncio.timeout(self.config.health_check_timeout):
                    async with self.sqlalchemy_engine.connect() as conn:
                        await conn.execute(text("SELECT 1"))
                        health_status["checks"]["sqlalchemy"] = {
                            "status": "healthy",
                            "response_time": 0
                        }
            except Exception as e:
                health_status["checks"]["sqlalchemy"] = {
                    "status": "unhealthy",
                    "error": str(e)
                }

        # Update metrics
        self.metrics.last_health_check = datetime.now(datetime.timezone.utc)
        self.metrics.uptime = datetime.now(datetime.timezone.utc) - self.start_time

        # Update overall health state
        all_healthy = all(
            check.get("status") == "healthy"
            for check in health_status["checks"].values()
        )

        if all_healthy:
            self._consecutive_health_failures = 0
            if self.state == PoolState.DEGRADED:
                self.state = PoolState.READY
                logger.info("Connection pool recovered to healthy state")
        else:
            self._consecutive_health_failures += 1
            if self._consecutive_health_failures >= self.config.max_failed_health_checks:
                if self.state == PoolState.READY:
                    self.state = PoolState.DEGRADED
                    logger.warning("Connection pool degraded due to health check failures")

        return health_status

    async def _health_monitor(self) -> None:
        """Background task to monitor connection pool health"""
        logger.info("Starting connection pool health monitor")

        while self.state not in [PoolState.SHUTTING_DOWN, PoolState.CLOSED]:
            try:
                await asyncio.sleep(self.config.health_check_interval)

                health_status = await self.health_check()

                # Log health status if degraded or unhealthy
                if self.state in [PoolState.DEGRADED, PoolState.UNHEALTHY]:
                    logger.warning(f"Pool health check: {health_status}")

                # Attempt reconnection if unhealthy
                if self.state == PoolState.UNHEALTHY:
                    await self._attempt_reconnect()

            except Exception as e:
                logger.error(f"Error in health monitor: {e}")

    async def _attempt_reconnect(self) -> None:
        """Attempt to reconnect to database"""
        async with self._reconnect_lock:
            if self.state != PoolState.UNHEALTHY:
                return

            logger.info("Attempting to reconnect to database")
            self.metrics.reconnect_attempts += 1

            try:
                # Close existing pools
                await self._close_pools()

                # Wait before reconnecting
                await asyncio.sleep(self.config.reconnect_interval)

                # Recreate pools
                await self._create_asyncpg_pool()
                await self._create_sqlalchemy_engine()

                self.state = PoolState.READY
                logger.info("Successfully reconnected to database")

            except Exception as e:
                logger.error(f"Reconnection attempt failed: {e}")

                # Calculate next reconnect interval with backoff
                next_interval = min(
                    self.config.reconnect_interval * (
                        self.config.reconnect_backoff_multiplier ** self.metrics.reconnect_attempts
                    ),
                    self.config.max_reconnect_interval
                )

                logger.info(f"Next reconnect attempt in {next_interval}s")
                await asyncio.sleep(next_interval)

    async def _close_pools(self) -> None:
        """Close connection pools"""
        if self.asyncpg_pool:
            await self.asyncpg_pool.close()
            self.asyncpg_pool = None

        if self.sqlalchemy_engine:
            await self.sqlalchemy_engine.dispose()
            self.sqlalchemy_engine = None
            self.session_factory = None

    async def shutdown(self) -> None:
        """Gracefully shutdown connection pools"""
        logger.info("Shutting down connection pools")
        self.state = PoolState.SHUTTING_DOWN

        # Cancel health monitor
        if self._health_check_task:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass

        # Wait for active connections to complete (with timeout)
        wait_start = time.time()
        while self._active_connections and (time.time() - wait_start) < 30:
            logger.info(f"Waiting for {len(self._active_connections)} active connections")
            await asyncio.sleep(1)

        # Force close if connections still active
        if self._active_connections:
            logger.warning(f"Force closing {len(self._active_connections)} active connections")

        # Close pools
        await self._close_pools()

        self.state = PoolState.CLOSED
        logger.info("Connection pools shut down successfully")


# Global connection pool instance
_connection_pool: Optional[ConnectionPoolManager] = None


async def get_pool() -> ConnectionPoolManager:
    """Get the global connection pool instance"""
    global _connection_pool
    if _connection_pool is None:
        raise RuntimeError("Connection pool not initialized")
    return _connection_pool


async def initialize_pool(config: PoolConfig) -> ConnectionPoolManager:
    """Initialize the global connection pool"""
    global _connection_pool
    if _connection_pool is not None:
        raise RuntimeError("Connection pool already initialized")

    _connection_pool = ConnectionPoolManager(config)
    await _connection_pool.initialize()
    return _connection_pool


async def shutdown_pool() -> None:
    """Shutdown the global connection pool"""
    global _connection_pool
    if _connection_pool:
        await _connection_pool.shutdown()
        _connection_pool = None