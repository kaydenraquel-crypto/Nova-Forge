"""
Advanced Data Provisioning System for Nova Forge Phase 3.

This module provides comprehensive data provisioning and cleanup automation
including environment-specific data seeding, automated cleanup,
relationship management, and intelligent data lifecycle management.
"""

import asyncio
import json
import logging
import yaml
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import shutil

import asyncpg
import redis
import pymongo
from sqlalchemy import create_engine, text
from elasticsearch import Elasticsearch


class ProvisioningMode(Enum):
    """Data provisioning modes."""
    SEED = "seed"
    REFRESH = "refresh"
    CLEANUP = "cleanup"
    MIGRATE = "migrate"
    SYNC = "sync"
    BACKUP = "backup"
    RESTORE = "restore"


class DataStore(Enum):
    """Supported data store types."""
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    MONGODB = "mongodb"
    REDIS = "redis"
    ELASTICSEARCH = "elasticsearch"
    FILE_SYSTEM = "file_system"
    S3 = "s3"
    SQLITE = "sqlite"


class ProvisioningStatus(Enum):
    """Provisioning operation status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


@dataclass
class DataStoreConfig:
    """Configuration for a data store."""
    name: str
    store_type: DataStore
    connection_string: str
    database_name: Optional[str] = None
    credentials: Dict[str, str] = None
    options: Dict[str, Any] = None
    enabled: bool = True

    def __post_init__(self):
        if self.credentials is None:
            self.credentials = {}
        if self.options is None:
            self.options = {}


@dataclass
class ProvisioningTask:
    """Individual data provisioning task."""
    task_id: str
    name: str
    mode: ProvisioningMode
    target_store: str
    data_source: Optional[str] = None
    data_filter: Optional[Dict[str, Any]] = None
    dependencies: List[str] = None
    priority: int = 1
    timeout_seconds: int = 300
    retry_count: int = 0
    max_retries: int = 3
    enabled: bool = True

    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = []


@dataclass
class ProvisioningExecution:
    """Result of a provisioning task execution."""
    task: ProvisioningTask
    status: ProvisioningStatus
    start_time: datetime
    end_time: Optional[datetime] = None
    records_processed: int = 0
    error_message: Optional[str] = None
    execution_details: Dict[str, Any] = None

    def __post_init__(self):
        if self.execution_details is None:
            self.execution_details = {}

    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate execution duration."""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'task': asdict(self.task),
            'status': self.status.value,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration_seconds': self.duration_seconds
        }


@dataclass
class ProvisioningPlan:
    """Complete data provisioning plan."""
    plan_id: str
    name: str
    description: str
    environment: str
    tasks: List[ProvisioningTask]
    data_stores: List[DataStoreConfig]
    schedules: Dict[str, str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.schedules is None:
            self.schedules = {}
        if self.metadata is None:
            self.metadata = {}


class DataProvisioner:
    """
    Advanced data provisioning system for test environment management.

    Provides comprehensive data provisioning capabilities including
    environment-specific seeding, automated cleanup, relationship management,
    and intelligent lifecycle management across multiple data stores.
    """

    def __init__(self, work_dir: Path = Path("data_provisioning")):
        """
        Initialize data provisioner.

        Args:
            work_dir: Working directory for provisioning artifacts
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True, parents=True)

        # Configuration storage
        self.data_stores: Dict[str, DataStoreConfig] = {}
        self.provisioning_plans: Dict[str, ProvisioningPlan] = {}

        # Connection pools
        self.connections: Dict[str, Any] = {}

        # Execution tracking
        self.execution_history: List[ProvisioningExecution] = []
        self.active_executions: Dict[str, ProvisioningExecution] = {}

        # Callbacks
        self.task_callbacks: Dict[ProvisioningStatus, List[Callable]] = {
            status: [] for status in ProvisioningStatus
        }

        # Setup logging
        self._setup_logging()

        # Load configuration
        self._load_configuration()

    def _setup_logging(self):
        """Setup data provisioner logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"data_provisioner.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "data_provisioning.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _load_configuration(self):
        """Load data provisioning configuration."""
        # Load data stores
        stores_config_file = self.work_dir / "data_stores.yaml"
        if stores_config_file.exists():
            try:
                with open(stores_config_file, 'r') as f:
                    stores_config = yaml.safe_load(f)

                for store_name, store_config in stores_config.get('data_stores', {}).items():
                    data_store = DataStoreConfig(
                        name=store_name,
                        store_type=DataStore(store_config['type']),
                        connection_string=store_config['connection_string'],
                        database_name=store_config.get('database_name'),
                        credentials=store_config.get('credentials', {}),
                        options=store_config.get('options', {}),
                        enabled=store_config.get('enabled', True)
                    )
                    self.data_stores[store_name] = data_store

                self.logger.info(f"Loaded {len(self.data_stores)} data store configurations")

            except Exception as e:
                self.logger.error(f"Failed to load data stores configuration: {str(e)}")
                self._create_default_data_stores()
        else:
            self._create_default_data_stores()

        # Load provisioning plans
        plans_config_file = self.work_dir / "provisioning_plans.yaml"
        if plans_config_file.exists():
            try:
                with open(plans_config_file, 'r') as f:
                    plans_config = yaml.safe_load(f)

                for plan_name, plan_config in plans_config.get('plans', {}).items():
                    tasks = []
                    for task_config in plan_config.get('tasks', []):
                        task = ProvisioningTask(
                            task_id=task_config['task_id'],
                            name=task_config['name'],
                            mode=ProvisioningMode(task_config['mode']),
                            target_store=task_config['target_store'],
                            data_source=task_config.get('data_source'),
                            data_filter=task_config.get('data_filter'),
                            dependencies=task_config.get('dependencies', []),
                            priority=task_config.get('priority', 1),
                            timeout_seconds=task_config.get('timeout_seconds', 300),
                            max_retries=task_config.get('max_retries', 3),
                            enabled=task_config.get('enabled', True)
                        )
                        tasks.append(task)

                    plan = ProvisioningPlan(
                        plan_id=plan_config['plan_id'],
                        name=plan_name,
                        description=plan_config.get('description', ''),
                        environment=plan_config.get('environment', 'test'),
                        tasks=tasks,
                        data_stores=[self.data_stores[store_name] for store_name in plan_config.get('data_stores', [])],
                        schedules=plan_config.get('schedules', {}),
                        metadata=plan_config.get('metadata', {})
                    )
                    self.provisioning_plans[plan_name] = plan

                self.logger.info(f"Loaded {len(self.provisioning_plans)} provisioning plans")

            except Exception as e:
                self.logger.error(f"Failed to load provisioning plans: {str(e)}")

    def _create_default_data_stores(self):
        """Create default data store configurations."""
        self.data_stores = {
            'nova_postgres': DataStoreConfig(
                name='nova_postgres',
                store_type=DataStore.POSTGRESQL,
                connection_string='postgresql://nova:password@localhost:5432/nova_forge',
                database_name='nova_forge',
                credentials={'username': 'nova', 'password': 'password'},
                options={'pool_size': 10, 'max_overflow': 20}
            ),
            'nova_redis': DataStoreConfig(
                name='nova_redis',
                store_type=DataStore.REDIS,
                connection_string='redis://localhost:6379/0',
                options={'max_connections': 10}
            ),
            'nova_mongo': DataStoreConfig(
                name='nova_mongo',
                store_type=DataStore.MONGODB,
                connection_string='mongodb://localhost:27017',
                database_name='nova_forge',
                options={'max_pool_size': 10}
            ),
            'test_files': DataStoreConfig(
                name='test_files',
                store_type=DataStore.FILE_SYSTEM,
                connection_string=str(self.work_dir / "test_files"),
                options={'backup_enabled': True}
            )
        }

    def add_data_store(self, data_store: DataStoreConfig):
        """Add a data store configuration."""
        self.data_stores[data_store.name] = data_store
        self.logger.info(f"Added data store: {data_store.name}")

    def add_provisioning_plan(self, plan: ProvisioningPlan):
        """Add a provisioning plan."""
        self.provisioning_plans[plan.name] = plan
        self.logger.info(f"Added provisioning plan: {plan.name}")

    def add_task_callback(self, status: ProvisioningStatus, callback: Callable):
        """Add callback for task status changes."""
        self.task_callbacks[status].append(callback)

    async def connect_to_store(self, store_name: str) -> Any:
        """
        Connect to a data store.

        Args:
            store_name: Name of the data store

        Returns:
            Connection object
        """
        if store_name in self.connections:
            return self.connections[store_name]

        store_config = self.data_stores.get(store_name)
        if not store_config or not store_config.enabled:
            raise ValueError(f"Data store '{store_name}' not found or disabled")

        try:
            if store_config.store_type == DataStore.POSTGRESQL:
                connection = await asyncpg.connect(store_config.connection_string)
            elif store_config.store_type == DataStore.REDIS:
                connection = redis.from_url(store_config.connection_string)
            elif store_config.store_type == DataStore.MONGODB:
                client = pymongo.MongoClient(store_config.connection_string)
                connection = client[store_config.database_name]
            elif store_config.store_type == DataStore.ELASTICSEARCH:
                connection = Elasticsearch([store_config.connection_string])
            elif store_config.store_type == DataStore.FILE_SYSTEM:
                path = Path(store_config.connection_string)
                path.mkdir(exist_ok=True, parents=True)
                connection = path
            else:
                # Use SQLAlchemy for other SQL databases
                engine = create_engine(store_config.connection_string)
                connection = engine.connect()

            self.connections[store_name] = connection
            self.logger.info(f"Connected to data store: {store_name}")

            return connection

        except Exception as e:
            self.logger.error(f"Failed to connect to {store_name}: {str(e)}")
            raise

    async def execute_provisioning_plan(self, plan_name: str,
                                      mode_filter: Optional[List[ProvisioningMode]] = None) -> List[ProvisioningExecution]:
        """
        Execute a provisioning plan.

        Args:
            plan_name: Name of the provisioning plan
            mode_filter: Optional filter for specific provisioning modes

        Returns:
            List of task execution results
        """
        plan = self.provisioning_plans.get(plan_name)
        if not plan:
            raise ValueError(f"Provisioning plan '{plan_name}' not found")

        self.logger.info(f"Executing provisioning plan: {plan_name}")

        # Filter tasks by mode if specified
        tasks_to_execute = plan.tasks
        if mode_filter:
            tasks_to_execute = [task for task in tasks_to_execute if task.mode in mode_filter]

        # Sort tasks by priority and dependencies
        sorted_tasks = self._sort_tasks_by_dependencies(tasks_to_execute)

        executions = []

        for task in sorted_tasks:
            if not task.enabled:
                self.logger.info(f"Skipping disabled task: {task.name}")
                continue

            execution = await self._execute_provisioning_task(task)
            executions.append(execution)

            # Stop execution if critical task fails
            if execution.status == ProvisioningStatus.FAILED and task.priority <= 1:
                self.logger.error(f"Critical task failed, stopping execution: {task.name}")
                break

        self.logger.info(f"Provisioning plan execution completed: {plan_name}")

        return executions

    def _sort_tasks_by_dependencies(self, tasks: List[ProvisioningTask]) -> List[ProvisioningTask]:
        """Sort tasks by dependencies and priority."""
        task_map = {task.task_id: task for task in tasks}
        sorted_tasks = []
        processed = set()

        def process_task(task_id: str):
            if task_id in processed or task_id not in task_map:
                return

            task = task_map[task_id]

            # Process dependencies first
            for dep_id in task.dependencies:
                process_task(dep_id)

            sorted_tasks.append(task)
            processed.add(task_id)

        # Process all tasks
        for task in sorted(tasks, key=lambda t: t.priority):
            process_task(task.task_id)

        return sorted_tasks

    async def _execute_provisioning_task(self, task: ProvisioningTask) -> ProvisioningExecution:
        """Execute a single provisioning task."""
        execution = ProvisioningExecution(
            task=task,
            status=ProvisioningStatus.RUNNING,
            start_time=datetime.now(timezone.utc)
        )

        self.active_executions[task.task_id] = execution
        await self._trigger_task_callbacks(execution)

        try:
            self.logger.info(f"Executing task: {task.name} ({task.mode.value})")

            # Connect to target store
            connection = await self.connect_to_store(task.target_store)

            # Execute based on mode
            if task.mode == ProvisioningMode.SEED:
                await self._execute_seed_task(task, connection, execution)
            elif task.mode == ProvisioningMode.CLEANUP:
                await self._execute_cleanup_task(task, connection, execution)
            elif task.mode == ProvisioningMode.REFRESH:
                await self._execute_refresh_task(task, connection, execution)
            elif task.mode == ProvisioningMode.BACKUP:
                await self._execute_backup_task(task, connection, execution)
            elif task.mode == ProvisioningMode.RESTORE:
                await self._execute_restore_task(task, connection, execution)
            elif task.mode == ProvisioningMode.MIGRATE:
                await self._execute_migrate_task(task, connection, execution)
            elif task.mode == ProvisioningMode.SYNC:
                await self._execute_sync_task(task, connection, execution)

            execution.status = ProvisioningStatus.COMPLETED
            execution.end_time = datetime.now(timezone.utc)

            self.logger.info(f"Task completed: {task.name} - {execution.records_processed} records processed")

        except Exception as e:
            execution.status = ProvisioningStatus.FAILED
            execution.end_time = datetime.now(timezone.utc)
            execution.error_message = str(e)

            self.logger.error(f"Task failed: {task.name} - {str(e)}")

            # Retry if configured
            if task.retry_count < task.max_retries:
                task.retry_count += 1
                self.logger.info(f"Retrying task: {task.name} (attempt {task.retry_count + 1})")
                await asyncio.sleep(2 ** task.retry_count)  # Exponential backoff
                return await self._execute_provisioning_task(task)

        finally:
            self.active_executions.pop(task.task_id, None)
            self.execution_history.append(execution)
            await self._trigger_task_callbacks(execution)

        return execution

    async def _execute_seed_task(self, task: ProvisioningTask, connection: Any,
                               execution: ProvisioningExecution):
        """Execute data seeding task."""
        if not task.data_source:
            raise ValueError(f"Seed task {task.name} requires data_source")

        # Load data from source
        data = await self._load_data_from_source(task.data_source, task.data_filter)

        # Insert data into target store
        store_config = self.data_stores[task.target_store]

        if store_config.store_type == DataStore.POSTGRESQL:
            await self._seed_postgresql(connection, data, execution)
        elif store_config.store_type == DataStore.REDIS:
            await self._seed_redis(connection, data, execution)
        elif store_config.store_type == DataStore.MONGODB:
            await self._seed_mongodb(connection, data, execution)
        elif store_config.store_type == DataStore.FILE_SYSTEM:
            await self._seed_filesystem(connection, data, execution)
        else:
            raise ValueError(f"Seeding not implemented for {store_config.store_type}")

    async def _execute_cleanup_task(self, task: ProvisioningTask, connection: Any,
                                  execution: ProvisioningExecution):
        """Execute data cleanup task."""
        store_config = self.data_stores[task.target_store]

        if store_config.store_type == DataStore.POSTGRESQL:
            await self._cleanup_postgresql(connection, task, execution)
        elif store_config.store_type == DataStore.REDIS:
            await self._cleanup_redis(connection, task, execution)
        elif store_config.store_type == DataStore.MONGODB:
            await self._cleanup_mongodb(connection, task, execution)
        elif store_config.store_type == DataStore.FILE_SYSTEM:
            await self._cleanup_filesystem(connection, task, execution)
        else:
            raise ValueError(f"Cleanup not implemented for {store_config.store_type}")

    async def _execute_refresh_task(self, task: ProvisioningTask, connection: Any,
                                  execution: ProvisioningExecution):
        """Execute data refresh task (cleanup + seed)."""
        # First cleanup
        await self._execute_cleanup_task(task, connection, execution)

        # Then seed
        if task.data_source:
            await self._execute_seed_task(task, connection, execution)

    async def _execute_backup_task(self, task: ProvisioningTask, connection: Any,
                                 execution: ProvisioningExecution):
        """Execute data backup task."""
        backup_dir = self.work_dir / "backups" / task.target_store
        backup_dir.mkdir(exist_ok=True, parents=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = backup_dir / f"backup_{timestamp}"

        store_config = self.data_stores[task.target_store]

        if store_config.store_type == DataStore.FILE_SYSTEM:
            # Copy entire directory
            if connection.exists():
                shutil.copytree(connection, backup_path)
                execution.records_processed = len(list(backup_path.rglob('*')))
        else:
            # Export data to JSON format
            data = await self._export_data_from_store(connection, store_config, task.data_filter)
            backup_file = backup_path.with_suffix('.json')
            with open(backup_file, 'w') as f:
                json.dump(data, f, indent=2, default=str)
            execution.records_processed = len(data) if isinstance(data, list) else 1

        execution.execution_details['backup_path'] = str(backup_path)

    async def _execute_restore_task(self, task: ProvisioningTask, connection: Any,
                                  execution: ProvisioningExecution):
        """Execute data restore task."""
        if 'backup_path' not in task.data_filter:
            raise ValueError("Restore task requires backup_path in data_filter")

        backup_path = Path(task.data_filter['backup_path'])
        if not backup_path.exists():
            raise ValueError(f"Backup path does not exist: {backup_path}")

        store_config = self.data_stores[task.target_store]

        if store_config.store_type == DataStore.FILE_SYSTEM:
            # Restore directory
            if backup_path.is_dir():
                if connection.exists():
                    shutil.rmtree(connection)
                shutil.copytree(backup_path, connection)
                execution.records_processed = len(list(connection.rglob('*')))
        else:
            # Restore from JSON
            backup_file = backup_path.with_suffix('.json') if backup_path.is_dir() else backup_path
            with open(backup_file, 'r') as f:
                data = json.load(f)

            # First cleanup existing data
            await self._execute_cleanup_task(task, connection, execution)

            # Then restore data
            await self._restore_data_to_store(connection, store_config, data, execution)

    async def _execute_migrate_task(self, task: ProvisioningTask, connection: Any,
                                  execution: ProvisioningExecution):
        """Execute data migration task."""
        if not task.data_source:
            raise ValueError("Migration task requires data_source")

        # Load data from source store
        source_connection = await self.connect_to_store(task.data_source)
        source_config = self.data_stores[task.data_source]

        data = await self._export_data_from_store(source_connection, source_config, task.data_filter)

        # Import data to target store
        target_config = self.data_stores[task.target_store]
        await self._restore_data_to_store(connection, target_config, data, execution)

    async def _execute_sync_task(self, task: ProvisioningTask, connection: Any,
                               execution: ProvisioningExecution):
        """Execute data synchronization task."""
        if not task.data_source:
            raise ValueError("Sync task requires data_source")

        # This would implement incremental sync logic
        # For now, just perform a refresh
        await self._execute_refresh_task(task, connection, execution)

    async def _load_data_from_source(self, data_source: str,
                                   data_filter: Optional[Dict[str, Any]] = None) -> Any:
        """Load data from specified source."""
        if data_source.startswith('file://'):
            # Load from file
            file_path = Path(data_source[7:])
            with open(file_path, 'r') as f:
                if file_path.suffix == '.json':
                    return json.load(f)
                elif file_path.suffix in ['.yaml', '.yml']:
                    return yaml.safe_load(f)
                else:
                    return f.read()

        elif data_source in self.data_stores:
            # Load from data store
            connection = await self.connect_to_store(data_source)
            store_config = self.data_stores[data_source]
            return await self._export_data_from_store(connection, store_config, data_filter)

        else:
            raise ValueError(f"Unknown data source: {data_source}")

    async def _export_data_from_store(self, connection: Any, store_config: DataStoreConfig,
                                    data_filter: Optional[Dict[str, Any]] = None) -> Any:
        """Export data from a data store."""
        if store_config.store_type == DataStore.POSTGRESQL:
            tables = data_filter.get('tables', []) if data_filter else []
            data = {}

            if tables:
                for table in tables:
                    result = await connection.fetch(f"SELECT * FROM {table}")
                    data[table] = [dict(row) for row in result]
            else:
                # Export all tables
                result = await connection.fetch(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
                )
                for row in result:
                    table_name = row['table_name']
                    table_data = await connection.fetch(f"SELECT * FROM {table_name}")
                    data[table_name] = [dict(row) for row in table_data]

            return data

        elif store_config.store_type == DataStore.REDIS:
            keys = connection.keys(data_filter.get('pattern', '*') if data_filter else '*')
            data = {}
            for key in keys:
                data[key.decode()] = connection.get(key).decode()
            return data

        elif store_config.store_type == DataStore.MONGODB:
            collections = data_filter.get('collections', []) if data_filter else []
            data = {}

            if collections:
                for collection_name in collections:
                    collection = connection[collection_name]
                    documents = list(collection.find())
                    data[collection_name] = documents
            else:
                # Export all collections
                for collection_name in connection.list_collection_names():
                    collection = connection[collection_name]
                    documents = list(collection.find())
                    data[collection_name] = documents

            return data

        elif store_config.store_type == DataStore.FILE_SYSTEM:
            files = {}
            for file_path in connection.rglob('*'):
                if file_path.is_file():
                    relative_path = file_path.relative_to(connection)
                    with open(file_path, 'r') as f:
                        try:
                            files[str(relative_path)] = f.read()
                        except Exception:
                            files[str(relative_path)] = f"<binary file: {file_path.suffix}>"
            return files

        else:
            raise ValueError(f"Export not implemented for {store_config.store_type}")

    async def _restore_data_to_store(self, connection: Any, store_config: DataStoreConfig,
                                   data: Any, execution: ProvisioningExecution):
        """Restore data to a data store."""
        if store_config.store_type == DataStore.POSTGRESQL:
            records_count = 0
            for table_name, records in data.items():
                if records:
                    # Generate INSERT statements
                    sample_record = records[0]
                    columns = list(sample_record.keys())
                    placeholders = ', '.join([f'${i+1}' for i in range(len(columns))])

                    insert_sql = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({placeholders})"

                    for record in records:
                        values = [record[col] for col in columns]
                        await connection.execute(insert_sql, *values)
                        records_count += 1

            execution.records_processed = records_count

        elif store_config.store_type == DataStore.REDIS:
            records_count = 0
            for key, value in data.items():
                connection.set(key, value)
                records_count += 1
            execution.records_processed = records_count

        elif store_config.store_type == DataStore.MONGODB:
            records_count = 0
            for collection_name, documents in data.items():
                if documents:
                    collection = connection[collection_name]
                    collection.insert_many(documents)
                    records_count += len(documents)
            execution.records_processed = records_count

        elif store_config.store_type == DataStore.FILE_SYSTEM:
            records_count = 0
            for file_path, content in data.items():
                full_path = connection / file_path
                full_path.parent.mkdir(exist_ok=True, parents=True)
                with open(full_path, 'w') as f:
                    f.write(content)
                records_count += 1
            execution.records_processed = records_count

    # Store-specific implementation methods
    async def _seed_postgresql(self, connection: Any, data: Any, execution: ProvisioningExecution):
        """Seed PostgreSQL database."""
        await self._restore_data_to_store(connection, self.data_stores['nova_postgres'], data, execution)

    async def _seed_redis(self, connection: Any, data: Any, execution: ProvisioningExecution):
        """Seed Redis database."""
        records_count = 0
        if isinstance(data, dict):
            for key, value in data.items():
                connection.set(key, json.dumps(value) if not isinstance(value, str) else value)
                records_count += 1
        execution.records_processed = records_count

    async def _seed_mongodb(self, connection: Any, data: Any, execution: ProvisioningExecution):
        """Seed MongoDB database."""
        await self._restore_data_to_store(connection, self.data_stores['nova_mongo'], data, execution)

    async def _seed_filesystem(self, connection: Any, data: Any, execution: ProvisioningExecution):
        """Seed file system."""
        await self._restore_data_to_store(connection, self.data_stores['test_files'], data, execution)

    async def _cleanup_postgresql(self, connection: Any, task: ProvisioningTask,
                                execution: ProvisioningExecution):
        """Cleanup PostgreSQL database."""
        tables = task.data_filter.get('tables', []) if task.data_filter else []

        if tables:
            for table in tables:
                result = await connection.execute(f"DELETE FROM {table}")
                execution.records_processed += result
        else:
            # Cleanup all user tables
            result = await connection.fetch(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
            )
            for row in result:
                table_name = row['table_name']
                await connection.execute(f"DELETE FROM {table_name}")

    async def _cleanup_redis(self, connection: Any, task: ProvisioningTask,
                           execution: ProvisioningExecution):
        """Cleanup Redis database."""
        pattern = task.data_filter.get('pattern', '*') if task.data_filter else '*'
        keys = connection.keys(pattern)
        if keys:
            execution.records_processed = connection.delete(*keys)

    async def _cleanup_mongodb(self, connection: Any, task: ProvisioningTask,
                             execution: ProvisioningExecution):
        """Cleanup MongoDB database."""
        collections = task.data_filter.get('collections', []) if task.data_filter else []

        if collections:
            for collection_name in collections:
                result = connection[collection_name].delete_many({})
                execution.records_processed += result.deleted_count
        else:
            # Cleanup all collections
            for collection_name in connection.list_collection_names():
                result = connection[collection_name].delete_many({})
                execution.records_processed += result.deleted_count

    async def _cleanup_filesystem(self, connection: Any, task: ProvisioningTask,
                                execution: ProvisioningExecution):
        """Cleanup file system."""
        if connection.exists():
            for item in connection.iterdir():
                if item.is_file():
                    item.unlink()
                    execution.records_processed += 1
                elif item.is_dir():
                    shutil.rmtree(item)
                    execution.records_processed += 1

    async def _trigger_task_callbacks(self, execution: ProvisioningExecution):
        """Trigger callbacks for task status changes."""
        callbacks = self.task_callbacks.get(execution.status, [])
        for callback in callbacks:
            try:
                callback(execution)
            except Exception as e:
                self.logger.error(f"Task callback failed: {str(e)}")

    def get_execution_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Get provisioning execution statistics."""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)

        recent_executions = [
            execution for execution in self.execution_history
            if execution.start_time >= cutoff_date
        ]

        if not recent_executions:
            return {'error': 'No recent execution data available'}

        total_executions = len(recent_executions)
        successful_executions = len([e for e in recent_executions if e.status == ProvisioningStatus.COMPLETED])
        failed_executions = len([e for e in recent_executions if e.status == ProvisioningStatus.FAILED])

        # Calculate statistics by mode
        mode_stats = {}
        for mode in ProvisioningMode:
            mode_executions = [e for e in recent_executions if e.task.mode == mode]
            if mode_executions:
                mode_stats[mode.value] = {
                    'total_executions': len(mode_executions),
                    'success_rate': len([e for e in mode_executions if e.status == ProvisioningStatus.COMPLETED]) / len(mode_executions),
                    'avg_duration_seconds': sum(e.duration_seconds or 0 for e in mode_executions) / len(mode_executions),
                    'total_records_processed': sum(e.records_processed for e in mode_executions)
                }

        return {
            'period_days': days,
            'total_executions': total_executions,
            'success_rate': successful_executions / total_executions if total_executions > 0 else 0,
            'failed_executions': failed_executions,
            'mode_statistics': mode_stats,
            'total_records_processed': sum(e.records_processed for e in recent_executions)
        }

    async def cleanup_all_connections(self):
        """Cleanup all data store connections."""
        self.logger.info("Cleaning up data store connections")

        for store_name, connection in self.connections.items():
            try:
                store_config = self.data_stores[store_name]

                if store_config.store_type == DataStore.POSTGRESQL:
                    await connection.close()
                elif store_config.store_type == DataStore.REDIS:
                    connection.close()
                elif store_config.store_type == DataStore.MONGODB:
                    connection.client.close()

            except Exception as e:
                self.logger.error(f"Failed to cleanup connection for {store_name}: {str(e)}")

        self.connections.clear()

    def export_configuration(self, output_dir: Path):
        """Export data provisioning configuration."""
        output_dir.mkdir(exist_ok=True, parents=True)

        # Export data stores
        stores_config = {
            'data_stores': {
                name: {
                    'type': store.store_type.value,
                    'connection_string': store.connection_string,
                    'database_name': store.database_name,
                    'credentials': store.credentials,
                    'options': store.options,
                    'enabled': store.enabled
                }
                for name, store in self.data_stores.items()
            }
        }

        with open(output_dir / "data_stores.yaml", 'w') as f:
            yaml.dump(stores_config, f, default_flow_style=False, indent=2)

        # Export provisioning plans
        plans_config = {
            'plans': {
                name: {
                    'plan_id': plan.plan_id,
                    'description': plan.description,
                    'environment': plan.environment,
                    'data_stores': [store.name for store in plan.data_stores],
                    'schedules': plan.schedules,
                    'metadata': plan.metadata,
                    'tasks': [
                        {
                            'task_id': task.task_id,
                            'name': task.name,
                            'mode': task.mode.value,
                            'target_store': task.target_store,
                            'data_source': task.data_source,
                            'data_filter': task.data_filter,
                            'dependencies': task.dependencies,
                            'priority': task.priority,
                            'timeout_seconds': task.timeout_seconds,
                            'max_retries': task.max_retries,
                            'enabled': task.enabled
                        }
                        for task in plan.tasks
                    ]
                }
                for name, plan in self.provisioning_plans.items()
            }
        }

        with open(output_dir / "provisioning_plans.yaml", 'w') as f:
            yaml.dump(plans_config, f, default_flow_style=False, indent=2)

        self.logger.info(f"Configuration exported to {output_dir}")

    async def cleanup(self):
        """Cleanup data provisioner resources."""
        self.logger.info("Cleaning up data provisioner")

        # Cleanup connections
        await self.cleanup_all_connections()

        # Save execution history
        history_file = self.work_dir / "execution_history.json"
        history_data = [execution.to_dict() for execution in self.execution_history[-100:]]  # Keep last 100

        with open(history_file, 'w') as f:
            json.dump(history_data, f, indent=2, default=str)

        # Export configuration
        self.export_configuration(self.work_dir)


# Factory function
def create_data_provisioner(work_dir: str = "data_provisioning") -> DataProvisioner:
    """
    Create data provisioner.

    Args:
        work_dir: Working directory

    Returns:
        Configured data provisioner
    """
    return DataProvisioner(Path(work_dir))


# CLI integration
async def main():
    """Main CLI entry point for data provisioning."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Data Provisioner")
    parser.add_argument("--plan", required=True, help="Provisioning plan name")
    parser.add_argument("--mode", choices=["seed", "cleanup", "refresh", "backup", "restore"],
                       help="Filter by provisioning mode")
    parser.add_argument("--work-dir", default="data_provisioning", help="Working directory")

    args = parser.parse_args()

    # Create provisioner
    provisioner = create_data_provisioner(args.work_dir)

    try:
        # Execute provisioning plan
        mode_filter = [ProvisioningMode(args.mode)] if args.mode else None
        executions = await provisioner.execute_provisioning_plan(args.plan, mode_filter)

        # Print results
        print(f"\nProvisioning Plan Execution Results:")
        print(f"Plan: {args.plan}")
        print(f"Total Tasks: {len(executions)}")

        successful = len([e for e in executions if e.status == ProvisioningStatus.COMPLETED])
        failed = len([e for e in executions if e.status == ProvisioningStatus.FAILED])

        print(f"Successful: {successful}")
        print(f"Failed: {failed}")
        print(f"Success Rate: {(successful/len(executions)*100):.1f}%" if executions else "N/A")

        for execution in executions:
            status = execution.status.value.upper()
            duration = execution.duration_seconds or 0
            print(f"{execution.task.name}: {status} ({execution.records_processed} records, {duration:.1f}s)")

            if execution.error_message:
                print(f"  Error: {execution.error_message}")

        # Exit with appropriate code
        if failed > 0:
            exit(1)
        else:
            exit(0)

    finally:
        await provisioner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())