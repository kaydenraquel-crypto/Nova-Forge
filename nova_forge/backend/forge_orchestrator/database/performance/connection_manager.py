"""Advanced connection pooling and management for Nova Forge."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional, Union

from sqlalchemy import create_engine, event, Engine, Connection, pool
from sqlalchemy.engine.events import PoolEvents
from sqlalchemy.pool import QueuePool, StaticPool, NullPool
from sqlalchemy.orm import sessionmaker

logger = logging.getLogger("nova_forge.database.performance")


@dataclass
class ConnectionPoolConfig:
    """Configuration for database connection pooling."""

    # Pool size configuration
    pool_size: int = 20
    max_overflow: int = 30
    pool_timeout: int = 30
    pool_recycle: int = 3600  # 1 hour
    pool_pre_ping: bool = True

    # Connection retry configuration
    connect_retries: int = 3
    retry_delay: float = 1.0

    # Pool monitoring
    enable_pool_logging: bool = False
    log_pool_stats_interval: int = 300  # 5 minutes

    # Performance optimization
    pool_reset_on_return: str = "commit"  # commit, rollback, none
    isolation_level: Optional[str] = None

    # SQLite specific optimizations
    sqlite_journal_mode: str = "WAL"
    sqlite_synchronous: str = "NORMAL"
    sqlite_cache_size: int = -2000  # 2MB
    sqlite_temp_store: str = "MEMORY"


class ConnectionPoolMonitor:
    """Monitors connection pool health and performance."""

    def __init__(self, engine: Engine, config: ConnectionPoolConfig):
        self.engine = engine
        self.config = config
        self.pool_stats: Dict[str, Any] = {}
        self.last_stats_time = time.time()

    def get_pool_status(self) -> Dict[str, Any]:
        """Get current pool status and statistics."""
        pool = self.engine.pool

        status = {
            "pool_size": getattr(pool, "size", lambda: 0)(),
            "checked_in": getattr(pool, "checkedin", lambda: 0)(),
            "checked_out": getattr(pool, "checkedout", lambda: 0)(),
            "overflow": getattr(pool, "overflow", lambda: 0)(),
            "invalid": getattr(pool, "invalid", lambda: 0)(),
            "timestamp": time.time(),
        }

        # Calculate utilization
        total_connections = status["checked_in"] + status["checked_out"]
        if total_connections > 0:
            status["utilization"] = status["checked_out"] / total_connections
        else:
            status["utilization"] = 0.0

        return status

    def should_scale_pool(self) -> tuple[bool, str]:
        """Determine if pool should be scaled up or down."""
        status = self.get_pool_status()

        # High utilization - consider scaling up
        if status["utilization"] > 0.8 and status["overflow"] > 0:
            return True, "scale_up"

        # Low utilization - consider scaling down
        if status["utilization"] < 0.2 and status["pool_size"] > 5:
            return True, "scale_down"

        return False, "no_action"


class ConnectionManager:
    """Advanced connection manager with pooling, monitoring, and optimization."""

    def __init__(self, database_url: str, config: Optional[ConnectionPoolConfig] = None):
        self.database_url = database_url
        self.config = config or ConnectionPoolConfig()
        self.engine: Optional[Engine] = None
        self.session_factory: Optional[sessionmaker] = None
        self.monitor: Optional[ConnectionPoolMonitor] = None
        self._stats_task: Optional[asyncio.Task] = None

    def create_engine(self) -> Engine:
        """Create optimized database engine with advanced pooling."""

        # Determine pool class based on database type
        if "sqlite" in self.database_url.lower():
            poolclass = StaticPool if ":memory:" in self.database_url else QueuePool
            connect_args = self._get_sqlite_connect_args()
        else:
            poolclass = QueuePool
            connect_args = {}

        # Create engine with optimized settings
        engine = create_engine(
            self.database_url,
            poolclass=poolclass,
            pool_size=self.config.pool_size,
            max_overflow=self.config.max_overflow,
            pool_timeout=self.config.pool_timeout,
            pool_recycle=self.config.pool_recycle,
            pool_pre_ping=self.config.pool_pre_ping,
            pool_reset_on_return=self.config.pool_reset_on_return,
            isolation_level=self.config.isolation_level,
            connect_args=connect_args,
            echo=self.config.enable_pool_logging,
        )

        # Set up event listeners for pool monitoring
        self._setup_pool_events(engine)

        return engine

    def _get_sqlite_connect_args(self) -> Dict[str, Any]:
        """Get SQLite-specific connection arguments for optimization."""
        return {
            "check_same_thread": False,
            "timeout": 30,
            # SQLite PRAGMA settings for performance
            "isolation_level": None,  # Allows autocommit mode
        }

    def _setup_pool_events(self, engine: Engine) -> None:
        """Set up SQLAlchemy pool event listeners for monitoring."""

        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            """Set SQLite PRAGMA settings for optimization."""
            if "sqlite" in self.database_url.lower():
                cursor = dbapi_connection.cursor()
                # Enable WAL mode for better concurrency
                cursor.execute(f"PRAGMA journal_mode={self.config.sqlite_journal_mode}")
                cursor.execute(f"PRAGMA synchronous={self.config.sqlite_synchronous}")
                cursor.execute(f"PRAGMA cache_size={self.config.sqlite_cache_size}")
                cursor.execute(f"PRAGMA temp_store={self.config.sqlite_temp_store}")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        @event.listens_for(engine.pool, "connect")
        def pool_connect_event(dbapi_connection, connection_record):
            """Log pool connection events."""
            if self.config.enable_pool_logging:
                logger.debug("New database connection established")

        @event.listens_for(engine.pool, "checkout")
        def pool_checkout_event(dbapi_connection, connection_record, connection_proxy):
            """Log pool checkout events."""
            if self.config.enable_pool_logging:
                logger.debug("Connection checked out from pool")

        @event.listens_for(engine.pool, "checkin")
        def pool_checkin_event(dbapi_connection, connection_record):
            """Log pool checkin events."""
            if self.config.enable_pool_logging:
                logger.debug("Connection checked back into pool")

    def initialize(self) -> Engine:
        """Initialize the connection manager and return the engine."""
        self.engine = self.create_engine()
        self.session_factory = sessionmaker(bind=self.engine)
        self.monitor = ConnectionPoolMonitor(self.engine, self.config)

        logger.info(
            f"Database connection manager initialized with pool_size={self.config.pool_size}, "
            f"max_overflow={self.config.max_overflow}"
        )

        return self.engine

    def get_session(self):
        """Get a database session."""
        if not self.session_factory:
            raise RuntimeError("Connection manager not initialized")
        return self.session_factory()

    def get_pool_stats(self) -> Dict[str, Any]:
        """Get current pool statistics."""
        if not self.monitor:
            return {}
        return self.monitor.get_pool_status()

    def health_check(self) -> Dict[str, Any]:
        """Perform connection pool health check."""
        if not self.engine:
            return {"status": "not_initialized", "healthy": False}

        try:
            with self.engine.connect() as conn:
                conn.execute("SELECT 1")

            pool_stats = self.get_pool_stats()

            return {
                "status": "healthy",
                "healthy": True,
                "pool_stats": pool_stats,
                "timestamp": time.time(),
            }
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {
                "status": "unhealthy",
                "healthy": False,
                "error": str(e),
                "timestamp": time.time(),
            }

    def optimize_pool_size(self) -> Dict[str, Any]:
        """Analyze and recommend pool size optimizations."""
        if not self.monitor:
            return {"error": "Monitor not initialized"}

        should_scale, action = self.monitor.should_scale_pool()
        stats = self.get_pool_stats()

        recommendations = []

        if should_scale:
            if action == "scale_up":
                recommendations.append({
                    "action": "increase_pool_size",
                    "current_size": self.config.pool_size,
                    "recommended_size": min(self.config.pool_size + 5, 50),
                    "reason": "High utilization and overflow detected"
                })
            elif action == "scale_down":
                recommendations.append({
                    "action": "decrease_pool_size",
                    "current_size": self.config.pool_size,
                    "recommended_size": max(self.config.pool_size - 5, 5),
                    "reason": "Low utilization detected"
                })

        return {
            "current_stats": stats,
            "should_scale": should_scale,
            "action": action,
            "recommendations": recommendations,
        }

    def close(self) -> None:
        """Close the connection manager and clean up resources."""
        if self._stats_task:
            self._stats_task.cancel()

        if self.engine:
            self.engine.dispose()
            logger.info("Database connection manager closed")