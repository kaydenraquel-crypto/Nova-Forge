"""
PostgreSQL-based state store for Nova Forge workflow state management.

Provides ACID-compliant, persistent state storage with advanced querying,
indexing, and transaction support for complex workflow scenarios.
"""

from typing import Dict, List, Optional, Any, Tuple
import asyncio
import json
import logging
from datetime import datetime, timedelta
import asyncpg
from asyncpg import Pool, Connection

from ..state_machine import WorkflowState
from ..state_serializer import StateSerializer, SerializationFormat

logger = logging.getLogger(__name__)


class PostgresStateStore:
    """
    PostgreSQL-based state store with ACID guarantees.

    Provides persistent, transactional state storage with advanced
    querying capabilities and full-text search support.
    """

    def __init__(self,
                 connection_string: str,
                 table_name: str = "workflow_states",
                 schema_name: str = "nova_forge",
                 pool_size: int = 10,
                 enable_partitioning: bool = True):
        self.connection_string = connection_string
        self.table_name = table_name
        self.schema_name = schema_name
        self.pool_size = pool_size
        self.enable_partitioning = enable_partitioning

        self.pool: Optional[Pool] = None
        self.serializer = StateSerializer(SerializationFormat.JSON)  # JSON for PostgreSQL compatibility

    async def connect(self) -> None:
        """Connect to PostgreSQL and setup schema."""
        try:
            # Create connection pool
            self.pool = await asyncpg.create_pool(
                self.connection_string,
                min_size=1,
                max_size=self.pool_size,
                command_timeout=60
            )

            # Setup schema and tables
            await self._setup_schema()

            logger.info("Connected to PostgreSQL state store")

        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise

    async def disconnect(self) -> None:
        """Disconnect from PostgreSQL."""
        if self.pool:
            await self.pool.close()
            self.pool = None
            logger.info("Disconnected from PostgreSQL state store")

    async def store_state(self,
                         workflow_id: str,
                         state: WorkflowState,
                         metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Store workflow state in PostgreSQL.

        Args:
            workflow_id: Workflow identifier
            state: WorkflowState to store
            metadata: Additional metadata

        Returns:
            Success status
        """
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            # Serialize state
            serialization_result = self.serializer.serialize(state)
            state_data = serialization_result.data.decode('utf-8')

            # Prepare SQL
            query = f"""
                INSERT INTO {self.schema_name}.{self.table_name}
                (workflow_id, state_type, state_version, state_data, metadata,
                 created_at, updated_at, expires_at, data_size, checksum)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT (workflow_id)
                DO UPDATE SET
                    state_type = EXCLUDED.state_type,
                    state_version = EXCLUDED.state_version,
                    state_data = EXCLUDED.state_data,
                    metadata = EXCLUDED.metadata,
                    updated_at = EXCLUDED.updated_at,
                    expires_at = EXCLUDED.expires_at,
                    data_size = EXCLUDED.data_size,
                    checksum = EXCLUDED.checksum
            """

            # Calculate checksum for integrity
            import hashlib
            checksum = hashlib.sha256(serialization_result.data).hexdigest()

            # Execute query
            async with self.pool.acquire() as conn:
                await conn.execute(
                    query,
                    workflow_id,
                    state.state_type.value,
                    state.version,
                    state_data,
                    json.dumps(metadata or {}),
                    state.created_at,
                    state.updated_at,
                    state.expires_at,
                    serialization_result.compressed_size,
                    checksum
                )

            logger.debug(f"Stored state for workflow {workflow_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to store state for workflow {workflow_id}: {e}")
            return False

    async def retrieve_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """
        Retrieve workflow state from PostgreSQL.

        Args:
            workflow_id: Workflow identifier

        Returns:
            WorkflowState or None if not found
        """
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            query = f"""
                SELECT state_data, checksum, updated_at
                FROM {self.schema_name}.{self.table_name}
                WHERE workflow_id = $1
                AND (expires_at IS NULL OR expires_at > NOW())
            """

            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(query, workflow_id)

                if not row:
                    return None

                # Verify checksum
                state_data = row['state_data'].encode('utf-8')
                expected_checksum = row['checksum']

                import hashlib
                actual_checksum = hashlib.sha256(state_data).hexdigest()

                if actual_checksum != expected_checksum:
                    logger.warning(f"Checksum mismatch for workflow {workflow_id}")
                    return None

                # Deserialize state
                state = self.serializer.deserialize(state_data)

                logger.debug(f"Retrieved state for workflow {workflow_id}")
                return state

        except Exception as e:
            logger.error(f"Failed to retrieve state for workflow {workflow_id}: {e}")
            return None

    async def delete_state(self, workflow_id: str) -> bool:
        """
        Delete workflow state from PostgreSQL.

        Args:
            workflow_id: Workflow identifier

        Returns:
            Success status
        """
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            query = f"""
                DELETE FROM {self.schema_name}.{self.table_name}
                WHERE workflow_id = $1
            """

            async with self.pool.acquire() as conn:
                result = await conn.execute(query, workflow_id)

                # Check if any rows were deleted
                deleted_count = int(result.split()[-1])

                logger.debug(f"Deleted state for workflow {workflow_id}")
                return deleted_count > 0

        except Exception as e:
            logger.error(f"Failed to delete state for workflow {workflow_id}: {e}")
            return False

    async def list_workflows(self,
                           state_type_filter: Optional[str] = None,
                           limit: int = 100,
                           offset: int = 0,
                           sort_by: str = "updated_at",
                           sort_order: str = "DESC") -> List[Dict[str, Any]]:
        """
        List workflows with advanced filtering and sorting.

        Args:
            state_type_filter: Filter by state type
            limit: Maximum number of results
            offset: Offset for pagination
            sort_by: Column to sort by
            sort_order: Sort order (ASC/DESC)

        Returns:
            List of workflow metadata
        """
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            # Build query with filters
            where_conditions = ["(expires_at IS NULL OR expires_at > NOW())"]
            params = []

            if state_type_filter:
                where_conditions.append(f"state_type = ${len(params) + 1}")
                params.append(state_type_filter)

            where_clause = " AND ".join(where_conditions)

            # Validate sort parameters
            valid_sort_columns = ['workflow_id', 'state_type', 'state_version', 'created_at', 'updated_at']
            if sort_by not in valid_sort_columns:
                sort_by = 'updated_at'

            if sort_order.upper() not in ['ASC', 'DESC']:
                sort_order = 'DESC'

            query = f"""
                SELECT workflow_id, state_type, state_version, metadata,
                       created_at, updated_at, expires_at, data_size
                FROM {self.schema_name}.{self.table_name}
                WHERE {where_clause}
                ORDER BY {sort_by} {sort_order}
                LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}
            """

            params.extend([limit, offset])

            async with self.pool.acquire() as conn:
                rows = await conn.fetch(query, *params)

                workflows = []
                for row in rows:
                    workflow_data = {
                        'workflow_id': row['workflow_id'],
                        'state_type': row['state_type'],
                        'state_version': row['state_version'],
                        'metadata': json.loads(row['metadata']) if row['metadata'] else {},
                        'created_at': row['created_at'].isoformat(),
                        'updated_at': row['updated_at'].isoformat(),
                        'expires_at': row['expires_at'].isoformat() if row['expires_at'] else None,
                        'data_size': row['data_size']
                    }
                    workflows.append(workflow_data)

                return workflows

        except Exception as e:
            logger.error(f"Failed to list workflows: {e}")
            return []

    async def search_workflows(self,
                             search_query: str,
                             search_fields: List[str] = None,
                             limit: int = 100) -> List[Dict[str, Any]]:
        """
        Search workflows using full-text search.

        Args:
            search_query: Search query string
            search_fields: Fields to search in
            limit: Maximum number of results

        Returns:
            List of matching workflows
        """
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            search_fields = search_fields or ['workflow_id', 'metadata']

            # Build full-text search query
            if 'metadata' in search_fields:
                query = f"""
                    SELECT workflow_id, state_type, state_version, metadata,
                           created_at, updated_at, ts_rank(search_vector, plainto_tsquery($1)) as rank
                    FROM {self.schema_name}.{self.table_name}
                    WHERE search_vector @@ plainto_tsquery($1)
                    OR workflow_id ILIKE $2
                    ORDER BY rank DESC, updated_at DESC
                    LIMIT $3
                """

                search_pattern = f"%{search_query}%"
                params = [search_query, search_pattern, limit]
            else:
                # Simple pattern matching
                query = f"""
                    SELECT workflow_id, state_type, state_version, metadata,
                           created_at, updated_at
                    FROM {self.schema_name}.{self.table_name}
                    WHERE workflow_id ILIKE $1
                    ORDER BY updated_at DESC
                    LIMIT $2
                """

                search_pattern = f"%{search_query}%"
                params = [search_pattern, limit]

            async with self.pool.acquire() as conn:
                rows = await conn.fetch(query, *params)

                results = []
                for row in rows:
                    result = {
                        'workflow_id': row['workflow_id'],
                        'state_type': row['state_type'],
                        'state_version': row['state_version'],
                        'metadata': json.loads(row['metadata']) if row['metadata'] else {},
                        'created_at': row['created_at'].isoformat(),
                        'updated_at': row['updated_at'].isoformat()
                    }

                    if 'rank' in row:
                        result['relevance_score'] = float(row['rank'])

                    results.append(result)

                return results

        except Exception as e:
            logger.error(f"Failed to search workflows: {e}")
            return []

    async def get_state_history(self,
                              workflow_id: str,
                              limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get state change history for a workflow.

        Args:
            workflow_id: Workflow identifier
            limit: Maximum number of history entries

        Returns:
            List of state history entries
        """
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            query = f"""
                SELECT state_version, state_type, updated_at, metadata
                FROM {self.schema_name}.{self.table_name}_history
                WHERE workflow_id = $1
                ORDER BY updated_at DESC
                LIMIT $2
            """

            async with self.pool.acquire() as conn:
                rows = await conn.fetch(query, workflow_id, limit)

                history = []
                for row in rows:
                    entry = {
                        'state_version': row['state_version'],
                        'state_type': row['state_type'],
                        'updated_at': row['updated_at'].isoformat(),
                        'metadata': json.loads(row['metadata']) if row['metadata'] else {}
                    }
                    history.append(entry)

                return history

        except Exception as e:
            logger.error(f"Failed to get state history for workflow {workflow_id}: {e}")
            return []

    async def execute_transaction(self, operations: List[callable]) -> bool:
        """
        Execute multiple operations in a transaction.

        Args:
            operations: List of async functions to execute

        Returns:
            Success status
        """
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            async with self.pool.acquire() as conn:
                async with conn.transaction():
                    for operation in operations:
                        await operation(conn)

            return True

        except Exception as e:
            logger.error(f"Transaction failed: {e}")
            return False

    async def get_state_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics about stored states."""
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            async with self.pool.acquire() as conn:
                # Get basic counts
                total_query = f"SELECT COUNT(*) FROM {self.schema_name}.{self.table_name}"
                total_count = await conn.fetchval(total_query)

                # Get state type distribution
                type_query = f"""
                    SELECT state_type, COUNT(*) as count
                    FROM {self.schema_name}.{self.table_name}
                    GROUP BY state_type
                """
                type_rows = await conn.fetch(type_query)
                state_type_distribution = {row['state_type']: row['count'] for row in type_rows}

                # Get size statistics
                size_query = f"""
                    SELECT
                        AVG(data_size) as avg_size,
                        MIN(data_size) as min_size,
                        MAX(data_size) as max_size,
                        SUM(data_size) as total_size
                    FROM {self.schema_name}.{self.table_name}
                """
                size_row = await conn.fetchrow(size_query)

                # Get recent activity
                recent_query = f"""
                    SELECT COUNT(*)
                    FROM {self.schema_name}.{self.table_name}
                    WHERE updated_at > NOW() - INTERVAL '1 hour'
                """
                recent_count = await conn.fetchval(recent_query)

                return {
                    'total_states': total_count,
                    'state_type_distribution': state_type_distribution,
                    'average_state_size': float(size_row['avg_size']) if size_row['avg_size'] else 0,
                    'min_state_size': size_row['min_size'] or 0,
                    'max_state_size': size_row['max_size'] or 0,
                    'total_storage_bytes': size_row['total_size'] or 0,
                    'recent_updates': recent_count,
                    'database_info': await self._get_database_info(conn)
                }

        except Exception as e:
            logger.error(f"Failed to get state statistics: {e}")
            return {}

    async def cleanup_expired_states(self) -> int:
        """Clean up expired states and return count of cleaned items."""
        try:
            if not self.pool:
                raise RuntimeError("PostgreSQL pool not connected")

            query = f"""
                DELETE FROM {self.schema_name}.{self.table_name}
                WHERE expires_at IS NOT NULL AND expires_at < NOW()
            """

            async with self.pool.acquire() as conn:
                result = await conn.execute(query)
                cleaned_count = int(result.split()[-1])

                if cleaned_count > 0:
                    logger.info(f"Cleaned up {cleaned_count} expired states")

                return cleaned_count

        except Exception as e:
            logger.error(f"Failed to cleanup expired states: {e}")
            return 0

    async def _setup_schema(self) -> None:
        """Setup database schema and tables."""
        try:
            async with self.pool.acquire() as conn:
                # Create schema
                await conn.execute(f"CREATE SCHEMA IF NOT EXISTS {self.schema_name}")

                # Create main table
                create_table_sql = f"""
                    CREATE TABLE IF NOT EXISTS {self.schema_name}.{self.table_name} (
                        workflow_id VARCHAR(255) PRIMARY KEY,
                        state_type VARCHAR(50) NOT NULL,
                        state_version INTEGER NOT NULL DEFAULT 1,
                        state_data JSONB NOT NULL,
                        metadata JSONB DEFAULT '{{}}',
                        created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                        updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                        expires_at TIMESTAMP WITH TIME ZONE,
                        data_size INTEGER DEFAULT 0,
                        checksum VARCHAR(64),
                        search_vector tsvector
                    )
                """
                await conn.execute(create_table_sql)

                # Create history table for audit trail
                create_history_sql = f"""
                    CREATE TABLE IF NOT EXISTS {self.schema_name}.{self.table_name}_history (
                        id SERIAL PRIMARY KEY,
                        workflow_id VARCHAR(255) NOT NULL,
                        state_type VARCHAR(50) NOT NULL,
                        state_version INTEGER NOT NULL,
                        state_data JSONB NOT NULL,
                        metadata JSONB DEFAULT '{{}}',
                        updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                        operation VARCHAR(20) NOT NULL
                    )
                """
                await conn.execute(create_history_sql)

                # Create indexes
                indexes = [
                    f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_state_type ON {self.schema_name}.{self.table_name}(state_type)",
                    f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_updated_at ON {self.schema_name}.{self.table_name}(updated_at)",
                    f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_expires_at ON {self.schema_name}.{self.table_name}(expires_at)",
                    f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_search_vector ON {self.schema_name}.{self.table_name} USING GIN(search_vector)",
                    f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_history_workflow_id ON {self.schema_name}.{self.table_name}_history(workflow_id, updated_at)"
                ]

                for index_sql in indexes:
                    await conn.execute(index_sql)

                # Create triggers for search vector and history
                await self._create_triggers(conn)

                # Setup partitioning if enabled
                if self.enable_partitioning:
                    await self._setup_partitioning(conn)

            logger.info("PostgreSQL schema setup completed")

        except Exception as e:
            logger.error(f"Failed to setup schema: {e}")
            raise

    async def _create_triggers(self, conn: Connection) -> None:
        """Create database triggers for search and history."""
        try:
            # Trigger for updating search vector
            search_trigger_sql = f"""
                CREATE OR REPLACE FUNCTION {self.schema_name}.update_search_vector()
                RETURNS TRIGGER AS $$
                BEGIN
                    NEW.search_vector := to_tsvector('english',
                        COALESCE(NEW.workflow_id, '') || ' ' ||
                        COALESCE(NEW.metadata::text, '')
                    );
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql;

                DROP TRIGGER IF EXISTS trigger_update_search_vector ON {self.schema_name}.{self.table_name};
                CREATE TRIGGER trigger_update_search_vector
                BEFORE INSERT OR UPDATE ON {self.schema_name}.{self.table_name}
                FOR EACH ROW EXECUTE FUNCTION {self.schema_name}.update_search_vector();
            """
            await conn.execute(search_trigger_sql)

            # Trigger for history tracking
            history_trigger_sql = f"""
                CREATE OR REPLACE FUNCTION {self.schema_name}.track_state_history()
                RETURNS TRIGGER AS $$
                BEGIN
                    IF TG_OP = 'INSERT' THEN
                        INSERT INTO {self.schema_name}.{self.table_name}_history
                        (workflow_id, state_type, state_version, state_data, metadata, operation)
                        VALUES (NEW.workflow_id, NEW.state_type, NEW.state_version,
                               NEW.state_data, NEW.metadata, 'INSERT');
                        RETURN NEW;
                    ELSIF TG_OP = 'UPDATE' THEN
                        INSERT INTO {self.schema_name}.{self.table_name}_history
                        (workflow_id, state_type, state_version, state_data, metadata, operation)
                        VALUES (NEW.workflow_id, NEW.state_type, NEW.state_version,
                               NEW.state_data, NEW.metadata, 'UPDATE');
                        RETURN NEW;
                    ELSIF TG_OP = 'DELETE' THEN
                        INSERT INTO {self.schema_name}.{self.table_name}_history
                        (workflow_id, state_type, state_version, state_data, metadata, operation)
                        VALUES (OLD.workflow_id, OLD.state_type, OLD.state_version,
                               OLD.state_data, OLD.metadata, 'DELETE');
                        RETURN OLD;
                    END IF;
                    RETURN NULL;
                END;
                $$ LANGUAGE plpgsql;

                DROP TRIGGER IF EXISTS trigger_track_history ON {self.schema_name}.{self.table_name};
                CREATE TRIGGER trigger_track_history
                AFTER INSERT OR UPDATE OR DELETE ON {self.schema_name}.{self.table_name}
                FOR EACH ROW EXECUTE FUNCTION {self.schema_name}.track_state_history();
            """
            await conn.execute(history_trigger_sql)

        except Exception as e:
            logger.warning(f"Failed to create triggers: {e}")

    async def _setup_partitioning(self, conn: Connection) -> None:
        """Setup table partitioning for better performance."""
        try:
            # This would setup range partitioning by date
            # Implementation depends on specific requirements
            pass
        except Exception as e:
            logger.warning(f"Failed to setup partitioning: {e}")

    async def _get_database_info(self, conn: Connection) -> Dict[str, Any]:
        """Get database server information."""
        try:
            version_query = "SELECT version()"
            version = await conn.fetchval(version_query)

            size_query = f"""
                SELECT pg_size_pretty(pg_total_relation_size('{self.schema_name}.{self.table_name}')) as table_size
            """
            table_size = await conn.fetchval(size_query)

            return {
                'postgresql_version': version,
                'table_size': table_size,
                'schema_name': self.schema_name,
                'table_name': self.table_name
            }
        except Exception as e:
            logger.warning(f"Failed to get database info: {e}")
            return {}