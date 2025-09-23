"""
Advanced Connection Pooling for Nova Forge Connectors

Provides high-performance connection pooling with load balancing,
connection reuse, and automatic scaling.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from contextlib import asynccontextmanager
from collections import deque
import random

from connectors.mcp_core.client import MCPClient

logger = logging.getLogger(__name__)


class PoolStrategy(Enum):
    """Connection pool selection strategy"""
    ROUND_ROBIN = "round_robin"
    LEAST_CONNECTIONS = "least_connections"
    LEAST_RESPONSE_TIME = "least_response_time"
    RANDOM = "random"
    WEIGHTED = "weighted"


@dataclass
class PooledConnection:
    """Wrapper for pooled connections with metadata"""
    client: MCPClient
    connection_id: str
    created_at: datetime
    last_used: Optional[datetime] = None
    use_count: int = 0
    total_requests: int = 0
    total_errors: int = 0
    average_response_time: float = 0.0
    in_use: bool = False
    health_score: float = 1.0

    def update_usage(self, response_time: float, success: bool = True) -> None:
        """Update connection usage statistics"""
        self.last_used = datetime.now()
        self.use_count += 1
        self.total_requests += 1

        if not success:
            self.total_errors += 1
            self.health_score *= 0.9  # Decrease health score on error
        else:
            # Update average response time
            alpha = 0.1  # Exponential moving average factor
            self.average_response_time = (
                alpha * response_time +
                (1 - alpha) * self.average_response_time
            )
            # Improve health score on success
            self.health_score = min(1.0, self.health_score * 1.05)

    def get_score(self) -> float:
        """Calculate connection score for selection"""
        age_penalty = (datetime.now() - self.created_at).seconds / 3600  # Hours
        error_penalty = self.total_errors / max(1, self.total_requests)

        score = (
            self.health_score * 10 +
            (1.0 / (self.average_response_time + 0.1)) -
            error_penalty * 5 -
            age_penalty * 0.1
        )

        return max(0, score)


class ConnectionPool:
    """
    Advanced connection pool with dynamic scaling and load balancing.

    Features:
    - Multiple selection strategies
    - Automatic scaling based on load
    - Connection health monitoring
    - Connection recycling
    - Performance metrics
    """

    def __init__(
        self,
        endpoint: str,
        min_size: int = 2,
        max_size: int = 10,
        strategy: PoolStrategy = PoolStrategy.LEAST_RESPONSE_TIME,
        connection_timeout: float = 30.0,
        idle_timeout: float = 300.0,
        max_connection_age: float = 3600.0,
        scale_threshold: float = 0.8,
        health_check_interval: float = 30.0
    ):
        """
        Initialize connection pool.

        Args:
            endpoint: MCP server endpoint
            min_size: Minimum pool size
            max_size: Maximum pool size
            strategy: Connection selection strategy
            connection_timeout: Connection timeout in seconds
            idle_timeout: Idle connection timeout
            max_connection_age: Maximum connection age before recycling
            scale_threshold: Load threshold for scaling
            health_check_interval: Health check interval
        """
        self.endpoint = endpoint
        self.min_size = min_size
        self.max_size = max_size
        self.strategy = strategy
        self.connection_timeout = connection_timeout
        self.idle_timeout = idle_timeout
        self.max_connection_age = max_connection_age
        self.scale_threshold = scale_threshold
        self.health_check_interval = health_check_interval

        # Connection management
        self.connections: List[PooledConnection] = []
        self.available: deque[PooledConnection] = deque()
        self.in_use: Set[PooledConnection] = set()

        # Metrics
        self.total_connections_created = 0
        self.total_connections_destroyed = 0
        self.total_requests = 0
        self.total_errors = 0
        self.waiting_requests = 0

        # Round-robin index
        self._round_robin_index = 0

        # Lock for thread safety
        self._lock = asyncio.Lock()
        self._condition = asyncio.Condition(self._lock)

        # Background tasks
        self._running = False
        self._tasks: Set[asyncio.Task] = set()

        logger.info(f"ConnectionPool initialized (size: {min_size}-{max_size})")

    async def initialize(self) -> None:
        """Initialize the connection pool"""
        async with self._lock:
            # Create minimum connections
            for i in range(self.min_size):
                conn = await self._create_connection(f"pool_{i}")
                if conn:
                    self.connections.append(conn)
                    self.available.append(conn)

            # Start background tasks
            self._running = True
            self._tasks.add(asyncio.create_task(self._health_check_loop()))
            self._tasks.add(asyncio.create_task(self._scaler_loop()))
            self._tasks.add(asyncio.create_task(self._recycler_loop()))

            logger.info(f"Pool initialized with {len(self.connections)} connections")

    async def _create_connection(self, connection_id: str) -> Optional[PooledConnection]:
        """Create a new pooled connection"""
        try:
            client = MCPClient(
                server_url=self.endpoint,
                client_name=connection_id
            )

            connected = await asyncio.wait_for(
                client.connect(),
                timeout=self.connection_timeout
            )

            if connected:
                self.total_connections_created += 1
                return PooledConnection(
                    client=client,
                    connection_id=connection_id,
                    created_at=datetime.now()
                )

        except asyncio.TimeoutError:
            logger.error(f"Connection timeout for {connection_id}")
        except Exception as e:
            logger.error(f"Failed to create connection {connection_id}: {e}")

        return None

    async def _destroy_connection(self, conn: PooledConnection) -> None:
        """Destroy a pooled connection"""
        try:
            await conn.client.disconnect()
            self.total_connections_destroyed += 1
            logger.debug(f"Destroyed connection {conn.connection_id}")
        except Exception as e:
            logger.error(f"Error destroying connection: {e}")

    @asynccontextmanager
    async def acquire(self, timeout: Optional[float] = None):
        """
        Acquire a connection from the pool.

        Args:
            timeout: Acquisition timeout

        Yields:
            MCPClient connection
        """
        conn = await self._acquire_connection(timeout)
        if not conn:
            raise ConnectionError("Failed to acquire connection from pool")

        start_time = time.time()
        success = True

        try:
            yield conn.client
        except Exception as e:
            success = False
            self.total_errors += 1
            raise
        finally:
            response_time = time.time() - start_time
            conn.update_usage(response_time, success)
            await self._release_connection(conn)

    async def _acquire_connection(self, timeout: Optional[float]) -> Optional[PooledConnection]:
        """Acquire a connection using the configured strategy"""
        deadline = time.time() + timeout if timeout else None

        async with self._condition:
            while True:
                # Check deadline
                if deadline and time.time() > deadline:
                    return None

                # Try to get an available connection
                conn = self._select_connection()
                if conn:
                    self.available.remove(conn)
                    self.in_use.add(conn)
                    conn.in_use = True
                    self.total_requests += 1
                    return conn

                # No connection available, wait
                self.waiting_requests += 1
                try:
                    wait_time = min(1.0, deadline - time.time()) if deadline else 1.0
                    await asyncio.wait_for(
                        self._condition.wait(),
                        timeout=wait_time
                    )
                except asyncio.TimeoutError:
                    continue
                finally:
                    self.waiting_requests -= 1

    async def _release_connection(self, conn: PooledConnection) -> None:
        """Release a connection back to the pool"""
        async with self._condition:
            if conn in self.in_use:
                self.in_use.remove(conn)
                conn.in_use = False

                # Check if connection should be recycled
                if self._should_recycle(conn):
                    await self._recycle_connection(conn)
                else:
                    self.available.append(conn)

                # Notify waiting requests
                self._condition.notify()

    def _select_connection(self) -> Optional[PooledConnection]:
        """Select a connection based on strategy"""
        if not self.available:
            return None

        if self.strategy == PoolStrategy.ROUND_ROBIN:
            return self._select_round_robin()
        elif self.strategy == PoolStrategy.LEAST_CONNECTIONS:
            return self._select_least_connections()
        elif self.strategy == PoolStrategy.LEAST_RESPONSE_TIME:
            return self._select_least_response_time()
        elif self.strategy == PoolStrategy.RANDOM:
            return random.choice(list(self.available))
        elif self.strategy == PoolStrategy.WEIGHTED:
            return self._select_weighted()
        else:
            return self.available[0]

    def _select_round_robin(self) -> Optional[PooledConnection]:
        """Round-robin selection"""
        if not self.available:
            return None

        conn = list(self.available)[self._round_robin_index % len(self.available)]
        self._round_robin_index += 1
        return conn

    def _select_least_connections(self) -> Optional[PooledConnection]:
        """Select connection with least usage"""
        return min(self.available, key=lambda c: c.use_count)

    def _select_least_response_time(self) -> Optional[PooledConnection]:
        """Select connection with lowest response time"""
        return min(self.available, key=lambda c: c.average_response_time)

    def _select_weighted(self) -> Optional[PooledConnection]:
        """Select connection based on weighted score"""
        if not self.available:
            return None

        # Calculate weights
        connections = list(self.available)
        scores = [conn.get_score() for conn in connections]
        total_score = sum(scores)

        if total_score == 0:
            return random.choice(connections)

        # Weighted random selection
        r = random.uniform(0, total_score)
        cumsum = 0
        for conn, score in zip(connections, scores):
            cumsum += score
            if r <= cumsum:
                return conn

        return connections[-1]

    def _should_recycle(self, conn: PooledConnection) -> bool:
        """Check if connection should be recycled"""
        # Check age
        age = (datetime.now() - conn.created_at).seconds
        if age > self.max_connection_age:
            return True

        # Check health
        if conn.health_score < 0.5:
            return True

        # Check error rate
        if conn.total_requests > 100 and conn.total_errors / conn.total_requests > 0.1:
            return True

        return False

    async def _recycle_connection(self, conn: PooledConnection) -> None:
        """Recycle a connection"""
        logger.info(f"Recycling connection {conn.connection_id}")

        # Remove from pool
        if conn in self.connections:
            self.connections.remove(conn)

        # Destroy old connection
        await self._destroy_connection(conn)

        # Create new connection
        new_conn = await self._create_connection(conn.connection_id)
        if new_conn:
            self.connections.append(new_conn)
            self.available.append(new_conn)

    # Background tasks

    async def _health_check_loop(self) -> None:
        """Periodic health check of connections"""
        while self._running:
            try:
                await asyncio.sleep(self.health_check_interval)

                async with self._lock:
                    for conn in list(self.connections):
                        if not conn.in_use:
                            try:
                                # Simple health check
                                is_connected = await conn.client.is_connected()
                                if not is_connected:
                                    await self._recycle_connection(conn)
                            except Exception as e:
                                logger.error(f"Health check failed: {e}")
                                await self._recycle_connection(conn)

            except Exception as e:
                logger.error(f"Health check loop error: {e}")

    async def _scaler_loop(self) -> None:
        """Auto-scaling based on load"""
        while self._running:
            try:
                await asyncio.sleep(10)  # Check every 10 seconds

                async with self._lock:
                    # Calculate load
                    load = len(self.in_use) / max(1, len(self.connections))

                    # Scale up if needed
                    if load > self.scale_threshold and len(self.connections) < self.max_size:
                        new_id = f"pool_{self.total_connections_created}"
                        new_conn = await self._create_connection(new_id)
                        if new_conn:
                            self.connections.append(new_conn)
                            self.available.append(new_conn)
                            logger.info(f"Scaled up pool to {len(self.connections)} connections")

                    # Scale down if needed
                    elif load < 0.3 and len(self.connections) > self.min_size:
                        # Find least used connection
                        idle_conns = [c for c in self.available if not c.in_use]
                        if idle_conns:
                            conn_to_remove = min(idle_conns, key=lambda c: c.use_count)
                            self.connections.remove(conn_to_remove)
                            self.available.remove(conn_to_remove)
                            await self._destroy_connection(conn_to_remove)
                            logger.info(f"Scaled down pool to {len(self.connections)} connections")

            except Exception as e:
                logger.error(f"Scaler loop error: {e}")

    async def _recycler_loop(self) -> None:
        """Recycle old or unhealthy connections"""
        while self._running:
            try:
                await asyncio.sleep(60)  # Check every minute

                async with self._lock:
                    for conn in list(self.available):
                        if self._should_recycle(conn):
                            await self._recycle_connection(conn)

                        # Check idle timeout
                        elif conn.last_used:
                            idle_time = (datetime.now() - conn.last_used).seconds
                            if idle_time > self.idle_timeout:
                                await self._recycle_connection(conn)

            except Exception as e:
                logger.error(f"Recycler loop error: {e}")

    # Pool management

    async def shutdown(self) -> None:
        """Shutdown the connection pool"""
        logger.info("Shutting down connection pool")
        self._running = False

        # Cancel background tasks
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

        # Destroy all connections
        async with self._lock:
            for conn in self.connections:
                await self._destroy_connection(conn)
            self.connections.clear()
            self.available.clear()
            self.in_use.clear()

        logger.info("Connection pool shutdown complete")

    def get_metrics(self) -> Dict[str, Any]:
        """Get pool metrics"""
        return {
            "pool_size": len(self.connections),
            "available": len(self.available),
            "in_use": len(self.in_use),
            "waiting_requests": self.waiting_requests,
            "total_created": self.total_connections_created,
            "total_destroyed": self.total_connections_destroyed,
            "total_requests": self.total_requests,
            "total_errors": self.total_errors,
            "error_rate": self.total_errors / max(1, self.total_requests),
            "utilization": len(self.in_use) / max(1, len(self.connections)),
            "strategy": self.strategy.value
        }

    def __repr__(self) -> str:
        """String representation"""
        return (f"ConnectionPool("
                f"size={len(self.connections)}, "
                f"available={len(self.available)}, "
                f"in_use={len(self.in_use)})")