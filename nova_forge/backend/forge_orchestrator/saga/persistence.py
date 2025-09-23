"""
Persistence Layer for Saga Pattern
Handles storage and retrieval of saga state and history
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field, asdict
from abc import ABC, abstractmethod
from enum import Enum
import asyncpg
import aioredis
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, AsyncEngine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update, delete, and_, or_
import pickle


logger = logging.getLogger(__name__)


@dataclass
class SagaRecord:
    """Record of a saga execution"""
    saga_id: str
    name: str
    status: str
    context: Any  # SagaContext from orchestrator
    created_at: datetime
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    version: int = 1

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'saga_id': self.saga_id,
            'name': self.name,
            'status': self.status,
            'context': self._serialize_context(self.context),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'metadata': self.metadata,
            'version': self.version
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'SagaRecord':
        """Create from dictionary"""
        return SagaRecord(
            saga_id=data['saga_id'],
            name=data['name'],
            status=data['status'],
            context=SagaRecord._deserialize_context(data['context']),
            created_at=datetime.fromisoformat(data['created_at']),
            updated_at=datetime.fromisoformat(data['updated_at']) if data.get('updated_at') else None,
            completed_at=datetime.fromisoformat(data['completed_at']) if data.get('completed_at') else None,
            metadata=data.get('metadata', {}),
            version=data.get('version', 1)
        )

    @staticmethod
    def _serialize_context(context: Any) -> str:
        """Serialize context to string"""
        try:
            # Try JSON first
            if hasattr(context, '__dict__'):
                return json.dumps(context.__dict__, default=str)
            else:
                return json.dumps(context, default=str)
        except:
            # Fall back to pickle for complex objects
            return pickle.dumps(context).hex()

    @staticmethod
    def _deserialize_context(data: str) -> Any:
        """Deserialize context from string"""
        try:
            # Try JSON first
            return json.loads(data)
        except:
            # Fall back to pickle
            return pickle.loads(bytes.fromhex(data))


@dataclass
class StepRecord:
    """Record of a saga step execution"""
    saga_id: str
    step_name: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    retry_count: int = 0
    compensated: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'saga_id': self.saga_id,
            'step_name': self.step_name,
            'status': self.status,
            'started_at': self.started_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'result': self._serialize_result(self.result),
            'error': self.error,
            'retry_count': self.retry_count,
            'compensated': self.compensated,
            'metadata': self.metadata
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'StepRecord':
        """Create from dictionary"""
        return StepRecord(
            saga_id=data['saga_id'],
            step_name=data['step_name'],
            status=data['status'],
            started_at=datetime.fromisoformat(data['started_at']),
            completed_at=datetime.fromisoformat(data['completed_at']) if data.get('completed_at') else None,
            result=StepRecord._deserialize_result(data.get('result')),
            error=data.get('error'),
            retry_count=data.get('retry_count', 0),
            compensated=data.get('compensated', False),
            metadata=data.get('metadata', {})
        )

    @staticmethod
    def _serialize_result(result: Any) -> Optional[str]:
        """Serialize step result"""
        if result is None:
            return None
        try:
            return json.dumps(result, default=str)
        except:
            return pickle.dumps(result).hex()

    @staticmethod
    def _deserialize_result(data: Optional[str]) -> Any:
        """Deserialize step result"""
        if data is None:
            return None
        try:
            return json.loads(data)
        except:
            return pickle.loads(bytes.fromhex(data))


class PersistenceBackend(ABC):
    """Abstract base for persistence backends"""

    @abstractmethod
    async def save_saga(self, record: SagaRecord) -> bool:
        """Save a saga record"""
        pass

    @abstractmethod
    async def get_saga(self, saga_id: str) -> Optional[SagaRecord]:
        """Get a saga record by ID"""
        pass

    @abstractmethod
    async def update_saga(self, record: SagaRecord) -> bool:
        """Update a saga record"""
        pass

    @abstractmethod
    async def delete_saga(self, saga_id: str) -> bool:
        """Delete a saga record"""
        pass

    @abstractmethod
    async def save_step(self, record: StepRecord) -> bool:
        """Save a step record"""
        pass

    @abstractmethod
    async def get_steps(self, saga_id: str) -> List[StepRecord]:
        """Get all steps for a saga"""
        pass

    @abstractmethod
    async def update_step(self, record: StepRecord) -> bool:
        """Update a step record"""
        pass

    @abstractmethod
    async def query_sagas(self, **criteria) -> List[SagaRecord]:
        """Query sagas by criteria"""
        pass


class RedisPersistence(PersistenceBackend):
    """Redis-based persistence for high performance"""

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        ttl_seconds: int = 86400,  # 24 hours default
        key_prefix: str = "saga"
    ):
        self.redis_url = redis_url
        self.ttl_seconds = ttl_seconds
        self.key_prefix = key_prefix
        self.redis: Optional[aioredis.Redis] = None

    async def connect(self) -> None:
        """Connect to Redis"""
        self.redis = await aioredis.from_url(
            self.redis_url,
            encoding="utf-8",
            decode_responses=False
        )

    async def disconnect(self) -> None:
        """Disconnect from Redis"""
        if self.redis:
            await self.redis.close()

    def _saga_key(self, saga_id: str) -> str:
        """Generate Redis key for saga"""
        return f"{self.key_prefix}:saga:{saga_id}"

    def _step_key(self, saga_id: str, step_name: str) -> str:
        """Generate Redis key for step"""
        return f"{self.key_prefix}:step:{saga_id}:{step_name}"

    def _index_key(self, index_type: str, value: str) -> str:
        """Generate Redis key for index"""
        return f"{self.key_prefix}:index:{index_type}:{value}"

    async def save_saga(self, record: SagaRecord) -> bool:
        """Save saga to Redis"""
        try:
            key = self._saga_key(record.saga_id)
            data = json.dumps(record.to_dict())

            await self.redis.setex(key, self.ttl_seconds, data)

            # Add to status index
            status_key = self._index_key("status", record.status)
            await self.redis.sadd(status_key, record.saga_id)
            await self.redis.expire(status_key, self.ttl_seconds)

            # Add to name index
            name_key = self._index_key("name", record.name)
            await self.redis.sadd(name_key, record.saga_id)
            await self.redis.expire(name_key, self.ttl_seconds)

            return True

        except Exception as e:
            logger.error(f"Failed to save saga {record.saga_id}: {e}")
            return False

    async def get_saga(self, saga_id: str) -> Optional[SagaRecord]:
        """Get saga from Redis"""
        try:
            key = self._saga_key(saga_id)
            data = await self.redis.get(key)

            if not data:
                return None

            return SagaRecord.from_dict(json.loads(data))

        except Exception as e:
            logger.error(f"Failed to get saga {saga_id}: {e}")
            return None

    async def update_saga(self, record: SagaRecord) -> bool:
        """Update saga in Redis"""
        record.updated_at = datetime.now(datetime.timezone.utc)
        record.version += 1
        return await self.save_saga(record)

    async def delete_saga(self, saga_id: str) -> bool:
        """Delete saga from Redis"""
        try:
            # Get saga to remove from indices
            saga = await self.get_saga(saga_id)
            if saga:
                # Remove from status index
                status_key = self._index_key("status", saga.status)
                await self.redis.srem(status_key, saga_id)

                # Remove from name index
                name_key = self._index_key("name", saga.name)
                await self.redis.srem(name_key, saga_id)

            # Delete saga key
            key = self._saga_key(saga_id)
            await self.redis.delete(key)

            # Delete all step keys
            pattern = f"{self.key_prefix}:step:{saga_id}:*"
            cursor = 0
            while True:
                cursor, keys = await self.redis.scan(cursor, match=pattern)
                if keys:
                    await self.redis.delete(*keys)
                if cursor == 0:
                    break

            return True

        except Exception as e:
            logger.error(f"Failed to delete saga {saga_id}: {e}")
            return False

    async def save_step(self, record: StepRecord) -> bool:
        """Save step to Redis"""
        try:
            key = self._step_key(record.saga_id, record.step_name)
            data = json.dumps(record.to_dict())

            await self.redis.setex(key, self.ttl_seconds, data)

            # Add to saga's step list
            step_list_key = f"{self.key_prefix}:steps:{record.saga_id}"
            await self.redis.sadd(step_list_key, record.step_name)
            await self.redis.expire(step_list_key, self.ttl_seconds)

            return True

        except Exception as e:
            logger.error(f"Failed to save step {record.step_name}: {e}")
            return False

    async def get_steps(self, saga_id: str) -> List[StepRecord]:
        """Get all steps for a saga"""
        try:
            # Get step names
            step_list_key = f"{self.key_prefix}:steps:{saga_id}"
            step_names = await self.redis.smembers(step_list_key)

            steps = []
            for step_name in step_names:
                key = self._step_key(saga_id, step_name.decode() if isinstance(step_name, bytes) else step_name)
                data = await self.redis.get(key)
                if data:
                    steps.append(StepRecord.from_dict(json.loads(data)))

            return steps

        except Exception as e:
            logger.error(f"Failed to get steps for saga {saga_id}: {e}")
            return []

    async def update_step(self, record: StepRecord) -> bool:
        """Update step in Redis"""
        return await self.save_step(record)

    async def query_sagas(self, **criteria) -> List[SagaRecord]:
        """Query sagas by criteria"""
        try:
            saga_ids = set()

            # Query by status
            if 'status' in criteria:
                status_key = self._index_key("status", criteria['status'])
                ids = await self.redis.smembers(status_key)
                saga_ids.update(id.decode() if isinstance(id, bytes) else id for id in ids)

            # Query by name
            if 'name' in criteria:
                name_key = self._index_key("name", criteria['name'])
                ids = await self.redis.smembers(name_key)
                if saga_ids:
                    saga_ids &= set(id.decode() if isinstance(id, bytes) else id for id in ids)
                else:
                    saga_ids.update(id.decode() if isinstance(id, bytes) else id for id in ids)

            # Get all matching sagas
            sagas = []
            for saga_id in saga_ids:
                saga = await self.get_saga(saga_id)
                if saga:
                    sagas.append(saga)

            return sagas

        except Exception as e:
            logger.error(f"Failed to query sagas: {e}")
            return []


class PostgreSQLPersistence(PersistenceBackend):
    """PostgreSQL-based persistence for durability"""

    def __init__(
        self,
        database_url: str,
        pool_size: int = 10,
        max_overflow: int = 20
    ):
        self.database_url = database_url
        self.pool_size = pool_size
        self.max_overflow = max_overflow
        self.engine: Optional[AsyncEngine] = None
        self.session_factory: Optional[sessionmaker] = None

    async def connect(self) -> None:
        """Connect to PostgreSQL"""
        self.engine = create_async_engine(
            self.database_url,
            pool_size=self.pool_size,
            max_overflow=self.max_overflow,
            echo=False
        )

        self.session_factory = sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )

        # Create tables if not exist
        await self._create_tables()

    async def disconnect(self) -> None:
        """Disconnect from PostgreSQL"""
        if self.engine:
            await self.engine.dispose()

    async def _create_tables(self) -> None:
        """Create necessary tables"""
        async with self.engine.begin() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS sagas (
                    saga_id VARCHAR(255) PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    status VARCHAR(50) NOT NULL,
                    context TEXT,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP,
                    completed_at TIMESTAMP,
                    metadata JSONB,
                    version INTEGER DEFAULT 1
                )
            """)

            await conn.execute("""
                CREATE TABLE IF NOT EXISTS saga_steps (
                    id SERIAL PRIMARY KEY,
                    saga_id VARCHAR(255) NOT NULL,
                    step_name VARCHAR(255) NOT NULL,
                    status VARCHAR(50) NOT NULL,
                    started_at TIMESTAMP NOT NULL,
                    completed_at TIMESTAMP,
                    result TEXT,
                    error TEXT,
                    retry_count INTEGER DEFAULT 0,
                    compensated BOOLEAN DEFAULT FALSE,
                    metadata JSONB,
                    UNIQUE(saga_id, step_name),
                    FOREIGN KEY (saga_id) REFERENCES sagas(saga_id) ON DELETE CASCADE
                )
            """)

            # Create indices
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_sagas_status ON sagas(status)")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_sagas_name ON sagas(name)")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_sagas_created ON sagas(created_at)")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_steps_saga ON saga_steps(saga_id)")

    async def save_saga(self, record: SagaRecord) -> bool:
        """Save saga to PostgreSQL"""
        try:
            async with self.session_factory() as session:
                await session.execute("""
                    INSERT INTO sagas (saga_id, name, status, context, created_at, updated_at, completed_at, metadata, version)
                    VALUES (:saga_id, :name, :status, :context, :created_at, :updated_at, :completed_at, :metadata, :version)
                """, record.to_dict())

                await session.commit()
                return True

        except Exception as e:
            logger.error(f"Failed to save saga {record.saga_id}: {e}")
            return False

    async def get_saga(self, saga_id: str) -> Optional[SagaRecord]:
        """Get saga from PostgreSQL"""
        try:
            async with self.session_factory() as session:
                result = await session.execute("""
                    SELECT * FROM sagas WHERE saga_id = :saga_id
                """, {"saga_id": saga_id})

                row = result.fetchone()
                if row:
                    return SagaRecord.from_dict(dict(row))

                return None

        except Exception as e:
            logger.error(f"Failed to get saga {saga_id}: {e}")
            return None

    async def update_saga(self, record: SagaRecord) -> bool:
        """Update saga in PostgreSQL"""
        try:
            record.updated_at = datetime.now(datetime.timezone.utc)
            record.version += 1

            async with self.session_factory() as session:
                await session.execute("""
                    UPDATE sagas
                    SET name = :name, status = :status, context = :context,
                        updated_at = :updated_at, completed_at = :completed_at,
                        metadata = :metadata, version = :version
                    WHERE saga_id = :saga_id
                """, record.to_dict())

                await session.commit()
                return True

        except Exception as e:
            logger.error(f"Failed to update saga {record.saga_id}: {e}")
            return False

    async def delete_saga(self, saga_id: str) -> bool:
        """Delete saga from PostgreSQL"""
        try:
            async with self.session_factory() as session:
                await session.execute("""
                    DELETE FROM sagas WHERE saga_id = :saga_id
                """, {"saga_id": saga_id})

                await session.commit()
                return True

        except Exception as e:
            logger.error(f"Failed to delete saga {saga_id}: {e}")
            return False

    async def save_step(self, record: StepRecord) -> bool:
        """Save step to PostgreSQL"""
        try:
            async with self.session_factory() as session:
                await session.execute("""
                    INSERT INTO saga_steps (saga_id, step_name, status, started_at, completed_at, result, error, retry_count, compensated, metadata)
                    VALUES (:saga_id, :step_name, :status, :started_at, :completed_at, :result, :error, :retry_count, :compensated, :metadata)
                    ON CONFLICT (saga_id, step_name) DO UPDATE
                    SET status = :status, completed_at = :completed_at, result = :result,
                        error = :error, retry_count = :retry_count, compensated = :compensated,
                        metadata = :metadata
                """, record.to_dict())

                await session.commit()
                return True

        except Exception as e:
            logger.error(f"Failed to save step {record.step_name}: {e}")
            return False

    async def get_steps(self, saga_id: str) -> List[StepRecord]:
        """Get all steps for a saga"""
        try:
            async with self.session_factory() as session:
                result = await session.execute("""
                    SELECT * FROM saga_steps WHERE saga_id = :saga_id ORDER BY started_at
                """, {"saga_id": saga_id})

                steps = []
                for row in result:
                    steps.append(StepRecord.from_dict(dict(row)))

                return steps

        except Exception as e:
            logger.error(f"Failed to get steps for saga {saga_id}: {e}")
            return []

    async def update_step(self, record: StepRecord) -> bool:
        """Update step in PostgreSQL"""
        return await self.save_step(record)

    async def query_sagas(self, **criteria) -> List[SagaRecord]:
        """Query sagas by criteria"""
        try:
            async with self.session_factory() as session:
                query = "SELECT * FROM sagas WHERE 1=1"
                params = {}

                if 'status' in criteria:
                    query += " AND status = :status"
                    params['status'] = criteria['status']

                if 'name' in criteria:
                    query += " AND name = :name"
                    params['name'] = criteria['name']

                if 'created_after' in criteria:
                    query += " AND created_at >= :created_after"
                    params['created_after'] = criteria['created_after']

                if 'created_before' in criteria:
                    query += " AND created_at <= :created_before"
                    params['created_before'] = criteria['created_before']

                query += " ORDER BY created_at DESC"

                if 'limit' in criteria:
                    query += f" LIMIT {criteria['limit']}"

                result = await session.execute(query, params)

                sagas = []
                for row in result:
                    sagas.append(SagaRecord.from_dict(dict(row)))

                return sagas

        except Exception as e:
            logger.error(f"Failed to query sagas: {e}")
            return []


class SagaPersistence:
    """Main persistence interface for sagas"""

    def __init__(
        self,
        backend: Optional[PersistenceBackend] = None,
        cache_backend: Optional[PersistenceBackend] = None
    ):
        self.backend = backend or PostgreSQLPersistence("postgresql+asyncpg://user:pass@localhost/saga")
        self.cache_backend = cache_backend  # Optional Redis cache

    async def save_saga(self, record: SagaRecord) -> bool:
        """Save a saga record"""
        # Save to cache if available
        if self.cache_backend:
            await self.cache_backend.save_saga(record)

        # Save to primary backend
        return await self.backend.save_saga(record)

    async def get_saga(self, saga_id: str) -> Optional[SagaRecord]:
        """Get a saga record"""
        # Try cache first
        if self.cache_backend:
            record = await self.cache_backend.get_saga(saga_id)
            if record:
                return record

        # Fall back to primary backend
        record = await self.backend.get_saga(saga_id)

        # Update cache
        if record and self.cache_backend:
            await self.cache_backend.save_saga(record)

        return record

    async def update_saga_status(
        self,
        saga_id: str,
        status: str,
        context: Optional[Any] = None
    ) -> bool:
        """Update saga status"""
        record = await self.get_saga(saga_id)
        if not record:
            return False

        record.status = status
        if context:
            record.context = context

        if status in ['completed', 'failed', 'compensated', 'cancelled']:
            record.completed_at = datetime.now(datetime.timezone.utc)

        return await self.update_saga(record)

    async def update_saga(self, record: SagaRecord) -> bool:
        """Update a saga record"""
        # Update cache
        if self.cache_backend:
            await self.cache_backend.update_saga(record)

        # Update primary backend
        return await self.backend.update_saga(record)

    async def delete_saga(self, saga_id: str) -> bool:
        """Delete a saga record"""
        # Delete from cache
        if self.cache_backend:
            await self.cache_backend.delete_saga(saga_id)

        # Delete from primary backend
        return await self.backend.delete_saga(saga_id)

    async def save_step(self, record: StepRecord) -> bool:
        """Save a step record"""
        # Save to cache
        if self.cache_backend:
            await self.cache_backend.save_step(record)

        # Save to primary backend
        return await self.backend.save_step(record)

    async def update_step_status(
        self,
        saga_id: str,
        step_name: str,
        status: str,
        result: Optional[Any] = None,
        error: Optional[str] = None
    ) -> bool:
        """Update step status"""
        steps = await self.get_steps(saga_id)
        step = next((s for s in steps if s.step_name == step_name), None)

        if not step:
            # Create new step record
            step = StepRecord(
                saga_id=saga_id,
                step_name=step_name,
                status=status,
                started_at=datetime.now(datetime.timezone.utc)
            )

        step.status = status
        step.completed_at = datetime.now(datetime.timezone.utc) if status in ['completed', 'failed', 'compensated'] else None
        step.result = result
        step.error = error

        return await self.update_step(step)

    async def get_steps(self, saga_id: str) -> List[StepRecord]:
        """Get all steps for a saga"""
        # Try cache first
        if self.cache_backend:
            steps = await self.cache_backend.get_steps(saga_id)
            if steps:
                return steps

        # Fall back to primary backend
        return await self.backend.get_steps(saga_id)

    async def update_step(self, record: StepRecord) -> bool:
        """Update a step record"""
        # Update cache
        if self.cache_backend:
            await self.cache_backend.update_step(record)

        # Update primary backend
        return await self.backend.update_step(record)

    async def query_sagas(self, **criteria) -> List[SagaRecord]:
        """Query sagas by criteria"""
        return await self.backend.query_sagas(**criteria)

    async def cleanup_old_sagas(self, older_than_days: int = 30) -> int:
        """Clean up old completed sagas"""
        cutoff_date = datetime.now(datetime.timezone.utc) - timedelta(days=older_than_days)

        sagas = await self.query_sagas(
            created_before=cutoff_date,
            status__in=['completed', 'compensated', 'failed']
        )

        count = 0
        for saga in sagas:
            if await self.delete_saga(saga.saga_id):
                count += 1

        logger.info(f"Cleaned up {count} old sagas")
        return count