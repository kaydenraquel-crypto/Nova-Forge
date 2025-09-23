# PostgreSQL Connection Pool Architecture

## Overview

The PostgreSQL connection pool implementation provides a robust, scalable, and production-ready database connectivity layer for Nova Forge. This architecture ensures efficient resource utilization, automatic failure recovery, and comprehensive health monitoring.

## Design Goals

1. **High Performance**: Minimize connection overhead and optimize query execution
2. **Resilience**: Automatic reconnection, health monitoring, and graceful degradation
3. **Scalability**: Support for connection pooling at multiple layers
4. **Observability**: Comprehensive metrics and health checks
5. **Flexibility**: Support for both asyncpg and SQLAlchemy async patterns

## Architecture Components

```
┌─────────────────────────────────────────────────────────────────┐
│                     Application Layer                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │   FastAPI    │  │  LangGraph   │  │   Workers    │          │
│  │  Endpoints   │  │   Workflows  │  │   (Celery)   │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
│         │                  │                  │                   │
│  ┌──────▼──────────────────▼──────────────────▼───────┐          │
│  │            Connection Pool Manager                  │          │
│  │  ┌────────────┐              ┌────────────┐       │          │
│  │  │  AsyncPG   │              │ SQLAlchemy │       │          │
│  │  │    Pool    │              │   Async    │       │          │
│  │  └────────────┘              └────────────┘       │          │
│  └──────────────────────┬──────────────────────────────┘          │
│                         │                                          │
│  ┌──────────────────────▼──────────────────────────────┐          │
│  │              Health Check System                     │          │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐   │          │
│  │  │Connectivity│  │Performance │  │ Replication│   │          │
│  │  └────────────┘  └────────────┘  └────────────┘   │          │
│  └──────────────────────────────────────────────────────┘          │
│                                                                   │
├─────────────────────────────────────────────────────────────────┤
│                     Optional: PgBouncer Layer                     │
├─────────────────────────────────────────────────────────────────┤
│                     PostgreSQL Database                           │
└─────────────────────────────────────────────────────────────────┘
```

## Module Structure

### 1. connection_pool.py

The core connection pool manager implementing both asyncpg and SQLAlchemy async patterns.

**Key Classes:**

- `ConnectionPoolManager`: Main pool manager with dual-pool support
- `PoolConfig`: Configuration dataclass with environment variable support
- `PoolMetrics`: Real-time metrics collection
- `PoolState`: Connection pool lifecycle states

**Features:**

- **Dual Pool Support**: Both raw asyncpg and SQLAlchemy ORM
- **Automatic Reconnection**: Exponential backoff retry logic
- **Connection Lifecycle**: Proper acquisition, usage, and release
- **Metrics Collection**: Request counts, wait times, peak usage
- **State Management**: INITIALIZING → READY → DEGRADED → UNHEALTHY → CLOSED

### 2. pool_config.yaml

Comprehensive configuration management with environment-specific settings.

**Configuration Hierarchy:**

```yaml
default:           # Base configuration
  ├── development  # Local development overrides
  ├── staging      # Staging environment
  └── production   # Production optimizations
```

**Key Settings:**

- **Pool Sizing**: Min/max connections, query limits
- **Timeouts**: Connection, command, query, health check
- **Performance**: Statement caching, SSL, server settings
- **Monitoring**: Metrics, alerts, logging

### 3. health_checks.py

Comprehensive health monitoring system with multiple check types.

**Health Check Types:**

1. **Connectivity**: Basic database reachability
2. **Performance**: Query response time monitoring
3. **Replication**: Lag monitoring for read replicas
4. **Connection Saturation**: Pool usage analysis
5. **Cache Hit Ratio**: Buffer cache effectiveness
6. **Long Queries**: Detection of slow queries
7. **Custom Checks**: Extensible check framework

**FastAPI Integration:**

```python
/health            # Basic connectivity check
/health/detailed   # All health checks
/health/history    # Historical health data
```

## Connection Strategies

### 1. Direct Connection (Development)

```python
config = PoolConfig(
    host="localhost",
    min_size=2,
    max_size=10
)
pool = await initialize_pool(config)
```

### 2. PgBouncer Integration (Production)

```yaml
pgbouncer:
  enabled: true
  pool_mode: transaction  # Optimal for high concurrency
  default_pool_size: 25
  max_client_conn: 100
```

### 3. Read Replica Support

```python
# Primary for writes
primary_pool = ConnectionPoolManager(primary_config)

# Replica for reads
replica_pool = ConnectionPoolManager(replica_config)

# Route queries appropriately
async def execute_read(query):
    return await replica_pool.execute(query)

async def execute_write(query):
    return await primary_pool.execute(query)
```

## Usage Patterns

### 1. Direct Query Execution

```python
# Simple query
result = await pool.execute_scalar("SELECT COUNT(*) FROM users")

# Parameterized query
users = await pool.execute(
    "SELECT * FROM users WHERE created_at > $1",
    datetime.utcnow() - timedelta(days=7)
)

# Single row
user = await pool.execute_one(
    "SELECT * FROM users WHERE id = $1",
    user_id
)
```

### 2. Context Manager Pattern

```python
async with pool.get_connection() as conn:
    # Connection automatically returned to pool
    result = await conn.fetch("SELECT * FROM tasks")

    # Transaction support
    async with conn.transaction():
        await conn.execute("INSERT INTO logs ...")
        await conn.execute("UPDATE stats ...")
```

### 3. SQLAlchemy Async Sessions

```python
async with pool.get_session() as session:
    # ORM queries
    users = await session.execute(
        select(User).where(User.active == True)
    )

    # Automatic commit on success, rollback on error
    new_user = User(name="Alice")
    session.add(new_user)
    # Commits automatically when context exits
```

## Performance Optimizations

### 1. Connection Pooling

- **Pre-warming**: Maintain minimum connections ready
- **Lazy Expansion**: Only create connections as needed
- **Idle Timeout**: Close unused connections after inactivity
- **Query Limits**: Reset connections after N queries

### 2. Statement Caching

```python
# Prepared statements cached automatically
for user_id in user_ids:
    # Same query plan reused
    await pool.execute_one(
        "SELECT * FROM users WHERE id = $1",
        user_id
    )
```

### 3. Batch Operations

```python
# Efficient bulk inserts
await pool.executemany(
    "INSERT INTO metrics (name, value, timestamp) VALUES ($1, $2, $3)",
    metrics_data
)
```

## Monitoring & Metrics

### 1. Pool Metrics

```python
metrics = pool.metrics.to_dict()
# {
#     "total_connections": 20,
#     "active_connections": 5,
#     "idle_connections": 15,
#     "waiting_requests": 0,
#     "average_wait_time": 0.5,
#     "peak_connections": 18
# }
```

### 2. Prometheus Integration

```yaml
monitoring:
  prometheus:
    enabled: true
    port: 9090
    path: /metrics
```

### 3. Alert Thresholds

```python
checker.thresholds = {
    "connection_usage_critical": 0.9,  # 90% pool usage
    "query_time_critical": 5000,       # 5 second queries
    "cache_hit_ratio_warning": 0.8,    # 80% cache hits
}
```

## Error Handling

### 1. Connection Failures

```python
try:
    async with pool.get_connection() as conn:
        result = await conn.fetch(query)
except asyncio.TimeoutError:
    # Connection acquisition timeout
    logger.error("Failed to acquire connection")
except asyncpg.PostgresError as e:
    # Database-specific errors
    logger.error(f"Database error: {e}")
```

### 2. Automatic Recovery

```python
# Pool automatically attempts reconnection
# with exponential backoff
reconnect_intervals = [1, 2, 4, 8, 16, 32, 60]  # seconds
```

### 3. Circuit Breaker Pattern

```python
if pool.state == PoolState.UNHEALTHY:
    # Fast fail without attempting connection
    raise ServiceUnavailable("Database unavailable")
```

## Security Considerations

### 1. Connection Security

- **SSL/TLS**: Encrypted connections in production
- **Authentication**: Password or certificate-based
- **Network Security**: VPC/firewall restrictions

### 2. Query Safety

- **Parameterized Queries**: Prevent SQL injection
- **Query Timeouts**: Prevent resource exhaustion
- **Connection Limits**: Prevent DoS attacks

### 3. Credential Management

```python
# Use environment variables
config = PoolConfig(
    password=os.environ.get("DB_PASSWORD"),
    # Or use secrets manager
    password=await get_secret("db-password")
)
```

## Deployment Patterns

### 1. Local Development

```bash
# Simple configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=nova_forge_dev
DB_USER=developer
DB_PASSWORD=dev_password
```

### 2. Container Deployment

```dockerfile
# Health check in Docker
HEALTHCHECK --interval=30s --timeout=3s \
  CMD python -c "import asyncio; from db.health_checks import health_check; asyncio.run(health_check())"
```

### 3. Kubernetes Deployment

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 30

readinessProbe:
  httpGet:
    path: /health/detailed
    port: 8000
  initialDelaySeconds: 5
  periodSeconds: 10
```

## Testing Strategy

### 1. Unit Tests

```python
@pytest.mark.asyncio
async def test_connection_pool():
    config = PoolConfig(min_size=1, max_size=5)
    pool = ConnectionPoolManager(config)
    await pool.initialize()

    result = await pool.execute_scalar("SELECT 1")
    assert result == 1

    await pool.shutdown()
```

### 2. Load Testing

```python
async def load_test():
    tasks = []
    for _ in range(100):
        tasks.append(pool.execute("SELECT * FROM users"))

    results = await asyncio.gather(*tasks)
    assert len(results) == 100
```

### 3. Chaos Testing

```python
# Simulate connection failures
async def chaos_test():
    # Kill connections randomly
    await pool.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity")

    # Verify automatic recovery
    await asyncio.sleep(5)
    assert pool.state == PoolState.READY
```

## Migration from SQLite

### 1. Connection String Changes

```python
# Before (SQLite)
DATABASE_URL = "sqlite:///nova_forge.db"

# After (PostgreSQL)
DATABASE_URL = "postgresql://user:pass@localhost/nova_forge"
```

### 2. Query Syntax Updates

```python
# SQLite
query = "SELECT datetime('now')"

# PostgreSQL
query = "SELECT NOW()"
```

### 3. Transaction Handling

```python
# PostgreSQL supports true concurrent transactions
async with pool.get_connection() as conn:
    async with conn.transaction(isolation='serializable'):
        # Serializable isolation level
        await conn.execute(...)
```

## Future Enhancements

### 1. Advanced Pooling

- **Adaptive Pool Sizing**: Dynamic adjustment based on load
- **Connection Warming**: Pre-execute queries on new connections
- **Geographic Distribution**: Multi-region connection routing

### 2. Enhanced Monitoring

- **Query Plan Analysis**: Automatic EXPLAIN on slow queries
- **Anomaly Detection**: ML-based performance monitoring
- **Distributed Tracing**: OpenTelemetry integration

### 3. Performance Features

- **Query Result Caching**: Redis integration for read caching
- **Prepared Statement Management**: Centralized plan caching
- **Connection Multiplexing**: Advanced pgBouncer integration

## Troubleshooting Guide

### Common Issues

1. **"Connection pool exhausted"**
   - Increase `max_size` in configuration
   - Check for connection leaks
   - Review query timeout settings

2. **"Connection timeout"**
   - Check network connectivity
   - Verify PostgreSQL is running
   - Review firewall rules

3. **"Too many connections"**
   - Check PostgreSQL `max_connections` setting
   - Consider using PgBouncer
   - Review connection pool settings

### Debug Logging

```python
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("forge_orchestrator.db")
```

### Performance Profiling

```python
# Enable query timing
async with pool.get_connection() as conn:
    await conn.execute("SET log_statement = 'all'")
    await conn.execute("SET log_duration = on")
```

## Conclusion

This PostgreSQL connection pool architecture provides Nova Forge with a production-ready database layer that balances performance, reliability, and maintainability. The dual-pool approach (asyncpg + SQLAlchemy) offers flexibility for both raw performance and ORM convenience, while the comprehensive health monitoring ensures system reliability.