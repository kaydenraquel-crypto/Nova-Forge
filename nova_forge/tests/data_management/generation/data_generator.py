"""
Advanced Test Data Generator for Nova Forge Phase 3.

This module provides comprehensive test data generation capabilities including
synthetic data generation, relationship management, data privacy compliance,
and intelligent data provisioning with realistic test datasets.
"""

import asyncio
import json
import logging
import random
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable, Type
from dataclasses import dataclass, asdict
from enum import Enum
import statistics

from faker import Faker
from pydantic import BaseModel, Field
import numpy as np


class DataType(Enum):
    """Types of data that can be generated."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    EMAIL = "email"
    PHONE = "phone"
    URL = "url"
    UUID = "uuid"
    JSON = "json"
    ARRAY = "array"
    OBJECT = "object"
    REFERENCE = "reference"


class PrivacyLevel(Enum):
    """Privacy sensitivity levels for data."""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"
    PERSONAL = "personal"
    SENSITIVE = "sensitive"


class DataPattern(Enum):
    """Data generation patterns."""
    RANDOM = "random"
    SEQUENTIAL = "sequential"
    GAUSSIAN = "gaussian"
    UNIFORM = "uniform"
    WEIGHTED = "weighted"
    TEMPLATE = "template"
    REALISTIC = "realistic"


@dataclass
class FieldDefinition:
    """Definition for a data field."""
    name: str
    data_type: DataType
    privacy_level: PrivacyLevel = PrivacyLevel.PUBLIC
    pattern: DataPattern = DataPattern.RANDOM
    constraints: Dict[str, Any] = None
    nullable: bool = False
    null_probability: float = 0.0
    unique: bool = False
    references: Optional[str] = None  # For foreign key relationships
    generation_function: Optional[str] = None
    description: str = ""

    def __post_init__(self):
        if self.constraints is None:
            self.constraints = {}


@dataclass
class EntityDefinition:
    """Definition for a data entity/table."""
    name: str
    fields: List[FieldDefinition]
    relationships: Dict[str, str] = None
    count_range: tuple = (10, 100)
    privacy_level: PrivacyLevel = PrivacyLevel.PUBLIC
    data_classification: str = "test_data"
    retention_days: int = 30
    description: str = ""

    def __post_init__(self):
        if self.relationships is None:
            self.relationships = {}


@dataclass
class DataConstraint:
    """Data constraint definition."""
    field_name: str
    constraint_type: str
    parameters: Dict[str, Any]
    error_message: str = ""

    def __post_init__(self):
        if not self.error_message:
            self.error_message = f"Constraint violation for {self.field_name}"


@dataclass
class GenerationContext:
    """Context for data generation session."""
    session_id: str
    timestamp: datetime
    target_environment: str
    privacy_mode: bool = True
    anonymize_personal_data: bool = True
    seed: Optional[int] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class TestDataGenerator:
    """
    Advanced test data generator with privacy compliance and relationship management.

    Provides comprehensive data generation capabilities including realistic
    synthetic data, relationship constraints, privacy-aware generation,
    and intelligent data provisioning.
    """

    def __init__(self, work_dir: Path = Path("test_data_generation"), seed: Optional[int] = None):
        """
        Initialize test data generator.

        Args:
            work_dir: Working directory for data artifacts
            seed: Random seed for reproducible generation
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True, parents=True)

        # Initialize Faker with multiple locales for realistic data
        self.fake = Faker(['en_US', 'en_GB', 'de_DE', 'fr_FR', 'es_ES'])
        if seed:
            Faker.seed(seed)
            random.seed(seed)
            np.random.seed(seed)

        # Entity definitions and data storage
        self.entities: Dict[str, EntityDefinition] = {}
        self.generated_data: Dict[str, List[Dict[str, Any]]] = {}
        self.data_relationships: Dict[str, Dict[str, List[Any]]] = {}

        # Generation functions registry
        self.generation_functions: Dict[str, Callable] = {}
        self.privacy_handlers: Dict[PrivacyLevel, Callable] = {}

        # Statistics and tracking
        self.generation_stats: Dict[str, Any] = {}

        # Setup logging
        self._setup_logging()

        # Register default generation functions
        self._register_default_functions()

        # Load entity definitions
        self._load_entity_definitions()

    def _setup_logging(self):
        """Setup data generator logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"data_generator.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "data_generation.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _register_default_functions(self):
        """Register default data generation functions."""
        # Basic data types
        self.generation_functions.update({
            'random_string': self._generate_random_string,
            'random_integer': self._generate_random_integer,
            'random_float': self._generate_random_float,
            'random_boolean': self._generate_random_boolean,
            'random_date': self._generate_random_date,
            'random_datetime': self._generate_random_datetime,
            'random_email': self._generate_random_email,
            'random_phone': self._generate_random_phone,
            'random_url': self._generate_random_url,
            'random_uuid': self._generate_random_uuid,

            # Realistic data
            'realistic_name': self._generate_realistic_name,
            'realistic_address': self._generate_realistic_address,
            'realistic_company': self._generate_realistic_company,
            'realistic_text': self._generate_realistic_text,
            'realistic_username': self._generate_realistic_username,

            # Nova Forge specific
            'task_title': self._generate_task_title,
            'task_description': self._generate_task_description,
            'agent_name': self._generate_agent_name,
            'workflow_name': self._generate_workflow_name,
            'api_endpoint': self._generate_api_endpoint,
            'log_message': self._generate_log_message
        })

        # Privacy handlers
        self.privacy_handlers.update({
            PrivacyLevel.PUBLIC: self._handle_public_data,
            PrivacyLevel.INTERNAL: self._handle_internal_data,
            PrivacyLevel.CONFIDENTIAL: self._handle_confidential_data,
            PrivacyLevel.RESTRICTED: self._handle_restricted_data,
            PrivacyLevel.PERSONAL: self._handle_personal_data,
            PrivacyLevel.SENSITIVE: self._handle_sensitive_data
        })

    def _load_entity_definitions(self):
        """Load entity definitions from configuration."""
        config_file = self.work_dir / "entity_definitions.json"

        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    config = json.load(f)

                for entity_name, entity_config in config.get('entities', {}).items():
                    fields = []
                    for field_config in entity_config.get('fields', []):
                        field = FieldDefinition(
                            name=field_config['name'],
                            data_type=DataType(field_config['data_type']),
                            privacy_level=PrivacyLevel(field_config.get('privacy_level', 'public')),
                            pattern=DataPattern(field_config.get('pattern', 'random')),
                            constraints=field_config.get('constraints', {}),
                            nullable=field_config.get('nullable', False),
                            null_probability=field_config.get('null_probability', 0.0),
                            unique=field_config.get('unique', False),
                            references=field_config.get('references'),
                            generation_function=field_config.get('generation_function'),
                            description=field_config.get('description', '')
                        )
                        fields.append(field)

                    entity = EntityDefinition(
                        name=entity_name,
                        fields=fields,
                        relationships=entity_config.get('relationships', {}),
                        count_range=tuple(entity_config.get('count_range', [10, 100])),
                        privacy_level=PrivacyLevel(entity_config.get('privacy_level', 'public')),
                        data_classification=entity_config.get('data_classification', 'test_data'),
                        retention_days=entity_config.get('retention_days', 30),
                        description=entity_config.get('description', '')
                    )

                    self.entities[entity_name] = entity

                self.logger.info(f"Loaded {len(self.entities)} entity definitions")

            except Exception as e:
                self.logger.error(f"Failed to load entity definitions: {str(e)}")
                self._create_default_entities()
        else:
            self._create_default_entities()

    def _create_default_entities(self):
        """Create default entity definitions for Nova Forge."""
        # Users entity
        users_entity = EntityDefinition(
            name="users",
            fields=[
                FieldDefinition("id", DataType.UUID, unique=True, generation_function="random_uuid"),
                FieldDefinition("username", DataType.STRING, unique=True, generation_function="realistic_username"),
                FieldDefinition("email", DataType.EMAIL, privacy_level=PrivacyLevel.PERSONAL, generation_function="random_email"),
                FieldDefinition("first_name", DataType.STRING, privacy_level=PrivacyLevel.PERSONAL, generation_function="realistic_name"),
                FieldDefinition("last_name", DataType.STRING, privacy_level=PrivacyLevel.PERSONAL, generation_function="realistic_name"),
                FieldDefinition("created_at", DataType.DATETIME, generation_function="random_datetime"),
                FieldDefinition("is_active", DataType.BOOLEAN, generation_function="random_boolean"),
                FieldDefinition("role", DataType.STRING, constraints={"values": ["admin", "user", "viewer"]}),
            ],
            count_range=(50, 200),
            privacy_level=PrivacyLevel.PERSONAL
        )

        # Tasks entity
        tasks_entity = EntityDefinition(
            name="tasks",
            fields=[
                FieldDefinition("id", DataType.UUID, unique=True, generation_function="random_uuid"),
                FieldDefinition("title", DataType.STRING, generation_function="task_title"),
                FieldDefinition("description", DataType.STRING, generation_function="task_description"),
                FieldDefinition("status", DataType.STRING, constraints={"values": ["pending", "in_progress", "completed", "failed"]}),
                FieldDefinition("priority", DataType.STRING, constraints={"values": ["low", "medium", "high", "critical"]}),
                FieldDefinition("assigned_to", DataType.UUID, references="users.id"),
                FieldDefinition("created_by", DataType.UUID, references="users.id"),
                FieldDefinition("created_at", DataType.DATETIME, generation_function="random_datetime"),
                FieldDefinition("updated_at", DataType.DATETIME, generation_function="random_datetime"),
                FieldDefinition("due_date", DataType.DATETIME, generation_function="random_datetime", nullable=True),
                FieldDefinition("estimated_hours", DataType.FLOAT, constraints={"min": 0.5, "max": 40.0}),
                FieldDefinition("actual_hours", DataType.FLOAT, constraints={"min": 0.0, "max": 100.0}, nullable=True),
            ],
            count_range=(100, 500),
            relationships={"users": "many_to_one"}
        )

        # Agents entity
        agents_entity = EntityDefinition(
            name="agents",
            fields=[
                FieldDefinition("id", DataType.UUID, unique=True, generation_function="random_uuid"),
                FieldDefinition("name", DataType.STRING, generation_function="agent_name"),
                FieldDefinition("type", DataType.STRING, constraints={"values": ["ai", "human", "hybrid"]}),
                FieldDefinition("capabilities", DataType.ARRAY, constraints={"item_type": "string"}),
                FieldDefinition("status", DataType.STRING, constraints={"values": ["active", "inactive", "maintenance"]}),
                FieldDefinition("created_at", DataType.DATETIME, generation_function="random_datetime"),
                FieldDefinition("last_active", DataType.DATETIME, generation_function="random_datetime"),
                FieldDefinition("configuration", DataType.JSON),
            ],
            count_range=(20, 50)
        )

        # Workflows entity
        workflows_entity = EntityDefinition(
            name="workflows",
            fields=[
                FieldDefinition("id", DataType.UUID, unique=True, generation_function="random_uuid"),
                FieldDefinition("name", DataType.STRING, generation_function="workflow_name"),
                FieldDefinition("description", DataType.STRING, generation_function="realistic_text"),
                FieldDefinition("version", DataType.STRING, constraints={"pattern": r"^\d+\.\d+\.\d+$"}),
                FieldDefinition("status", DataType.STRING, constraints={"values": ["draft", "active", "deprecated"]}),
                FieldDefinition("created_by", DataType.UUID, references="users.id"),
                FieldDefinition("created_at", DataType.DATETIME, generation_function="random_datetime"),
                FieldDefinition("steps", DataType.ARRAY, constraints={"item_type": "object"}),
            ],
            count_range=(30, 100),
            relationships={"users": "many_to_one"}
        )

        self.entities.update({
            "users": users_entity,
            "tasks": tasks_entity,
            "agents": agents_entity,
            "workflows": workflows_entity
        })

    def register_entity(self, entity: EntityDefinition):
        """Register a new entity definition."""
        self.entities[entity.name] = entity
        self.logger.info(f"Registered entity: {entity.name}")

    def register_generation_function(self, name: str, func: Callable):
        """Register a custom generation function."""
        self.generation_functions[name] = func
        self.logger.info(f"Registered generation function: {name}")

    async def generate_entity_data(self, entity_name: str, count: Optional[int] = None,
                                 context: Optional[GenerationContext] = None) -> List[Dict[str, Any]]:
        """
        Generate data for a specific entity.

        Args:
            entity_name: Name of the entity to generate
            count: Number of records to generate
            context: Generation context

        Returns:
            Generated data records
        """
        entity = self.entities.get(entity_name)
        if not entity:
            raise ValueError(f"Entity '{entity_name}' not found")

        if context is None:
            context = GenerationContext(
                session_id=str(uuid.uuid4()),
                timestamp=datetime.now(timezone.utc),
                target_environment="test"
            )

        if count is None:
            count = random.randint(*entity.count_range)

        self.logger.info(f"Generating {count} records for entity: {entity_name}")

        start_time = datetime.now()
        generated_records = []

        # Track unique values for unique fields
        unique_values = {field.name: set() for field in entity.fields if field.unique}

        for i in range(count):
            record = await self._generate_single_record(entity, context, unique_values, i)
            generated_records.append(record)

        generation_time = (datetime.now() - start_time).total_seconds()

        # Store generated data
        self.generated_data[entity_name] = generated_records

        # Update statistics
        self.generation_stats[entity_name] = {
            'records_generated': count,
            'generation_time_seconds': generation_time,
            'records_per_second': count / generation_time if generation_time > 0 else 0,
            'timestamp': context.timestamp.isoformat()
        }

        self.logger.info(f"Generated {count} records for {entity_name} in {generation_time:.2f}s")

        return generated_records

    async def _generate_single_record(self, entity: EntityDefinition,
                                    context: GenerationContext,
                                    unique_values: Dict[str, Set],
                                    record_index: int) -> Dict[str, Any]:
        """Generate a single data record."""
        record = {}

        for field in entity.fields:
            # Check if field should be null
            if field.nullable and random.random() < field.null_probability:
                record[field.name] = None
                continue

            # Generate field value
            value = await self._generate_field_value(field, context, unique_values, record_index)

            # Handle unique constraint
            if field.unique and value in unique_values[field.name]:
                # Retry generation for unique fields
                retry_count = 0
                while value in unique_values[field.name] and retry_count < 10:
                    value = await self._generate_field_value(field, context, unique_values, record_index + retry_count * 1000)
                    retry_count += 1

                if value in unique_values[field.name]:
                    # Fallback to UUID for uniqueness
                    value = str(uuid.uuid4())

                unique_values[field.name].add(value)

            # Handle references
            if field.references:
                value = await self._resolve_reference(field.references, value)

            # Apply privacy handling
            if context.privacy_mode:
                value = await self._apply_privacy_handling(field, value, context)

            record[field.name] = value

        return record

    async def _generate_field_value(self, field: FieldDefinition,
                                  context: GenerationContext,
                                  unique_values: Dict[str, Set],
                                  record_index: int) -> Any:
        """Generate value for a specific field."""
        # Use custom generation function if specified
        if field.generation_function and field.generation_function in self.generation_functions:
            func = self.generation_functions[field.generation_function]
            return func(field, context, record_index)

        # Use pattern-based generation
        if field.pattern == DataPattern.SEQUENTIAL:
            return self._generate_sequential_value(field, record_index)
        elif field.pattern == DataPattern.GAUSSIAN:
            return self._generate_gaussian_value(field)
        elif field.pattern == DataPattern.WEIGHTED:
            return self._generate_weighted_value(field)
        elif field.pattern == DataPattern.TEMPLATE:
            return self._generate_template_value(field, record_index)

        # Default generation based on data type
        return self._generate_default_value(field)

    def _generate_default_value(self, field: FieldDefinition) -> Any:
        """Generate default value based on field data type."""
        constraints = field.constraints

        if field.data_type == DataType.STRING:
            if 'values' in constraints:
                return random.choice(constraints['values'])
            length = constraints.get('length', 10)
            return self.fake.text(max_nb_chars=length)

        elif field.data_type == DataType.INTEGER:
            min_val = constraints.get('min', 0)
            max_val = constraints.get('max', 1000)
            return random.randint(min_val, max_val)

        elif field.data_type == DataType.FLOAT:
            min_val = constraints.get('min', 0.0)
            max_val = constraints.get('max', 100.0)
            precision = constraints.get('precision', 2)
            return round(random.uniform(min_val, max_val), precision)

        elif field.data_type == DataType.BOOLEAN:
            return random.choice([True, False])

        elif field.data_type == DataType.DATE:
            start_date = constraints.get('start_date', datetime.now() - timedelta(days=365))
            end_date = constraints.get('end_date', datetime.now())
            return self.fake.date_between(start_date=start_date, end_date=end_date)

        elif field.data_type == DataType.DATETIME:
            start_date = constraints.get('start_date', datetime.now() - timedelta(days=365))
            end_date = constraints.get('end_date', datetime.now())
            return self.fake.date_time_between(start_date=start_date, end_date=end_date)

        elif field.data_type == DataType.EMAIL:
            return self.fake.email()

        elif field.data_type == DataType.PHONE:
            return self.fake.phone_number()

        elif field.data_type == DataType.URL:
            return self.fake.url()

        elif field.data_type == DataType.UUID:
            return str(uuid.uuid4())

        elif field.data_type == DataType.ARRAY:
            item_count = constraints.get('item_count', random.randint(1, 5))
            item_type = constraints.get('item_type', 'string')

            if item_type == 'string':
                return [self.fake.word() for _ in range(item_count)]
            elif item_type == 'integer':
                return [random.randint(1, 100) for _ in range(item_count)]
            else:
                return []

        elif field.data_type == DataType.JSON:
            return {
                'property1': self.fake.word(),
                'property2': random.randint(1, 100),
                'property3': random.choice([True, False])
            }

        else:
            return None

    def _generate_sequential_value(self, field: FieldDefinition, record_index: int) -> Any:
        """Generate sequential value."""
        if field.data_type == DataType.INTEGER:
            start_value = field.constraints.get('start', 1)
            increment = field.constraints.get('increment', 1)
            return start_value + (record_index * increment)
        elif field.data_type == DataType.STRING:
            prefix = field.constraints.get('prefix', field.name)
            return f"{prefix}_{record_index + 1:06d}"
        else:
            return self._generate_default_value(field)

    def _generate_gaussian_value(self, field: FieldDefinition) -> Any:
        """Generate value using Gaussian distribution."""
        if field.data_type in [DataType.INTEGER, DataType.FLOAT]:
            mean = field.constraints.get('mean', 50)
            std_dev = field.constraints.get('std_dev', 15)
            value = np.random.normal(mean, std_dev)

            if field.data_type == DataType.INTEGER:
                return int(max(0, round(value)))
            else:
                return max(0.0, round(value, 2))
        else:
            return self._generate_default_value(field)

    def _generate_weighted_value(self, field: FieldDefinition) -> Any:
        """Generate value using weighted selection."""
        weights = field.constraints.get('weights', {})
        if weights:
            values = list(weights.keys())
            weight_values = list(weights.values())
            return random.choices(values, weights=weight_values)[0]
        else:
            return self._generate_default_value(field)

    def _generate_template_value(self, field: FieldDefinition, record_index: int) -> str:
        """Generate value using template."""
        template = field.constraints.get('template', '{index}')
        return template.format(
            index=record_index,
            name=self.fake.name(),
            word=self.fake.word(),
            company=self.fake.company(),
            random=random.randint(1, 1000)
        )

    # Nova Forge specific generation functions
    def _generate_task_title(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate realistic task title."""
        actions = ["Implement", "Fix", "Update", "Optimize", "Refactor", "Test", "Deploy", "Configure"]
        subjects = ["authentication", "API endpoint", "database", "user interface", "workflow", "integration", "security"]
        return f"{random.choice(actions)} {random.choice(subjects)} {self.fake.word()}"

    def _generate_task_description(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate realistic task description."""
        return self.fake.text(max_nb_chars=200)

    def _generate_agent_name(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate agent name."""
        prefixes = ["AI", "Bot", "Agent", "Assistant", "Worker"]
        suffixes = ["Alpha", "Beta", "Prime", "Core", "Pro", "Max"]
        return f"{random.choice(prefixes)}-{random.choice(suffixes)}-{record_index + 1:03d}"

    def _generate_workflow_name(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate workflow name."""
        workflows = ["Data Processing", "User Onboarding", "Content Review", "Quality Assurance", "Deployment"]
        return f"{random.choice(workflows)} Workflow v{random.randint(1, 5)}.{random.randint(0, 9)}"

    def _generate_api_endpoint(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate API endpoint."""
        resources = ["users", "tasks", "agents", "workflows", "reports"]
        actions = ["list", "create", "update", "delete", "search"]
        return f"/api/v1/{random.choice(resources)}/{random.choice(actions)}"

    def _generate_log_message(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate log message."""
        levels = ["INFO", "WARN", "ERROR", "DEBUG"]
        components = ["AuthService", "TaskManager", "WorkflowEngine", "DataProcessor"]
        messages = ["Operation completed", "Processing request", "Validation failed", "Connection established"]
        return f"[{random.choice(levels)}] {random.choice(components)}: {random.choice(messages)}"

    # Additional realistic data generators
    def _generate_realistic_name(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate realistic name."""
        if 'first' in field.name.lower():
            return self.fake.first_name()
        elif 'last' in field.name.lower():
            return self.fake.last_name()
        else:
            return self.fake.name()

    def _generate_realistic_address(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate realistic address."""
        return self.fake.address()

    def _generate_realistic_company(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate realistic company name."""
        return self.fake.company()

    def _generate_realistic_text(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate realistic text."""
        max_chars = field.constraints.get('max_chars', 100)
        return self.fake.text(max_nb_chars=max_chars)

    def _generate_realistic_username(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate realistic username."""
        return self.fake.user_name()

    # Basic type generators
    def _generate_random_string(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate random string."""
        length = field.constraints.get('length', 10)
        return self.fake.text(max_nb_chars=length)

    def _generate_random_integer(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> int:
        """Generate random integer."""
        min_val = field.constraints.get('min', 0)
        max_val = field.constraints.get('max', 1000)
        return random.randint(min_val, max_val)

    def _generate_random_float(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> float:
        """Generate random float."""
        min_val = field.constraints.get('min', 0.0)
        max_val = field.constraints.get('max', 100.0)
        precision = field.constraints.get('precision', 2)
        return round(random.uniform(min_val, max_val), precision)

    def _generate_random_boolean(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> bool:
        """Generate random boolean."""
        return random.choice([True, False])

    def _generate_random_date(self, field: FieldDefinition, context: GenerationContext, record_index: int):
        """Generate random date."""
        start_date = field.constraints.get('start_date', datetime.now() - timedelta(days=365))
        end_date = field.constraints.get('end_date', datetime.now())
        return self.fake.date_between(start_date=start_date, end_date=end_date)

    def _generate_random_datetime(self, field: FieldDefinition, context: GenerationContext, record_index: int):
        """Generate random datetime."""
        start_date = field.constraints.get('start_date', datetime.now() - timedelta(days=365))
        end_date = field.constraints.get('end_date', datetime.now())
        return self.fake.date_time_between(start_date=start_date, end_date=end_date)

    def _generate_random_email(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate random email."""
        return self.fake.email()

    def _generate_random_phone(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate random phone."""
        return self.fake.phone_number()

    def _generate_random_url(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate random URL."""
        return self.fake.url()

    def _generate_random_uuid(self, field: FieldDefinition, context: GenerationContext, record_index: int) -> str:
        """Generate random UUID."""
        return str(uuid.uuid4())

    async def _resolve_reference(self, reference: str, value: Any) -> Any:
        """Resolve foreign key reference."""
        if '.' in reference:
            entity_name, field_name = reference.split('.', 1)

            # Check if referenced entity data exists
            if entity_name in self.generated_data:
                referenced_records = self.generated_data[entity_name]
                if referenced_records:
                    # Pick random record and return the referenced field
                    random_record = random.choice(referenced_records)
                    return random_record.get(field_name, value)

        return value

    async def _apply_privacy_handling(self, field: FieldDefinition, value: Any,
                                    context: GenerationContext) -> Any:
        """Apply privacy handling based on field privacy level."""
        if field.privacy_level in self.privacy_handlers:
            handler = self.privacy_handlers[field.privacy_level]
            return handler(value, field, context)
        return value

    def _handle_public_data(self, value: Any, field: FieldDefinition, context: GenerationContext) -> Any:
        """Handle public data - no changes needed."""
        return value

    def _handle_internal_data(self, value: Any, field: FieldDefinition, context: GenerationContext) -> Any:
        """Handle internal data - minimal masking."""
        return value

    def _handle_confidential_data(self, value: Any, field: FieldDefinition, context: GenerationContext) -> Any:
        """Handle confidential data - partial masking."""
        if isinstance(value, str) and context.anonymize_personal_data:
            if len(value) > 4:
                return value[:2] + '*' * (len(value) - 4) + value[-2:]
        return value

    def _handle_restricted_data(self, value: Any, field: FieldDefinition, context: GenerationContext) -> Any:
        """Handle restricted data - heavy masking."""
        if context.anonymize_personal_data:
            if isinstance(value, str):
                return '*' * len(value)
            elif isinstance(value, (int, float)):
                return 0
        return value

    def _handle_personal_data(self, value: Any, field: FieldDefinition, context: GenerationContext) -> Any:
        """Handle personal data - anonymization."""
        if context.anonymize_personal_data:
            if field.data_type == DataType.EMAIL:
                return f"user{random.randint(1000, 9999)}@example.com"
            elif field.data_type == DataType.PHONE:
                return "+1-555-" + ''.join([str(random.randint(0, 9)) for _ in range(7)])
            elif isinstance(value, str):
                return f"anonymized_{field.name}_{random.randint(1000, 9999)}"
        return value

    def _handle_sensitive_data(self, value: Any, field: FieldDefinition, context: GenerationContext) -> Any:
        """Handle sensitive data - complete anonymization."""
        if context.anonymize_personal_data:
            return f"REDACTED_{field.name.upper()}"
        return value

    async def generate_all_entities(self, context: Optional[GenerationContext] = None) -> Dict[str, List[Dict[str, Any]]]:
        """
        Generate data for all registered entities.

        Args:
            context: Generation context

        Returns:
            Dictionary of generated data by entity name
        """
        if context is None:
            context = GenerationContext(
                session_id=str(uuid.uuid4()),
                timestamp=datetime.now(timezone.utc),
                target_environment="test"
            )

        self.logger.info(f"Generating data for {len(self.entities)} entities")

        # Sort entities by dependencies (entities with references come after their dependencies)
        sorted_entities = self._sort_entities_by_dependencies()

        all_generated_data = {}

        for entity_name in sorted_entities:
            entity_data = await self.generate_entity_data(entity_name, context=context)
            all_generated_data[entity_name] = entity_data

        self.logger.info(f"Generated data for all entities in session {context.session_id}")

        return all_generated_data

    def _sort_entities_by_dependencies(self) -> List[str]:
        """Sort entities by their dependencies."""
        # Simple topological sort for entity dependencies
        sorted_entities = []
        processed = set()

        def process_entity(entity_name: str):
            if entity_name in processed:
                return

            entity = self.entities[entity_name]

            # Process dependencies first
            for field in entity.fields:
                if field.references and '.' in field.references:
                    referenced_entity = field.references.split('.')[0]
                    if referenced_entity in self.entities and referenced_entity != entity_name:
                        process_entity(referenced_entity)

            sorted_entities.append(entity_name)
            processed.add(entity_name)

        for entity_name in self.entities.keys():
            process_entity(entity_name)

        return sorted_entities

    async def export_data(self, output_dir: Path, format_type: str = "json") -> Dict[str, str]:
        """
        Export generated data to files.

        Args:
            output_dir: Output directory
            format_type: Export format (json, csv, sql)

        Returns:
            Dictionary of exported file paths
        """
        output_dir.mkdir(exist_ok=True, parents=True)

        exported_files = {}

        for entity_name, data in self.generated_data.items():
            if format_type == "json":
                file_path = output_dir / f"{entity_name}.json"
                with open(file_path, 'w') as f:
                    json.dump(data, f, indent=2, default=str)

            elif format_type == "csv":
                import pandas as pd
                file_path = output_dir / f"{entity_name}.csv"
                df = pd.DataFrame(data)
                df.to_csv(file_path, index=False)

            elif format_type == "sql":
                file_path = output_dir / f"{entity_name}.sql"
                self._export_sql(entity_name, data, file_path)

            exported_files[entity_name] = str(file_path)

        self.logger.info(f"Exported data for {len(exported_files)} entities to {output_dir}")

        return exported_files

    def _export_sql(self, entity_name: str, data: List[Dict[str, Any]], file_path: Path):
        """Export data as SQL INSERT statements."""
        if not data:
            return

        with open(file_path, 'w') as f:
            # Write table creation (simplified)
            sample_record = data[0]
            columns = list(sample_record.keys())

            f.write(f"-- Data for table {entity_name}\n")
            f.write(f"DELETE FROM {entity_name};\n\n")

            # Write INSERT statements
            for record in data:
                values = []
                for column in columns:
                    value = record.get(column)
                    if value is None:
                        values.append("NULL")
                    elif isinstance(value, str):
                        values.append(f"'{value.replace(\"'\", \"''\")}'")
                    elif isinstance(value, datetime):
                        values.append(f"'{value.isoformat()}'")
                    else:
                        values.append(str(value))

                columns_str = ", ".join(columns)
                values_str = ", ".join(values)
                f.write(f"INSERT INTO {entity_name} ({columns_str}) VALUES ({values_str});\n")

    def get_generation_statistics(self) -> Dict[str, Any]:
        """Get data generation statistics."""
        total_records = sum(stats.get('records_generated', 0) for stats in self.generation_stats.values())
        total_time = sum(stats.get('generation_time_seconds', 0) for stats in self.generation_stats.values())

        return {
            'entities_generated': len(self.generation_stats),
            'total_records': total_records,
            'total_generation_time_seconds': total_time,
            'average_records_per_second': total_records / total_time if total_time > 0 else 0,
            'entity_statistics': self.generation_stats
        }

    def export_entity_definitions(self, output_path: Path):
        """Export entity definitions to configuration file."""
        config = {
            'entities': {
                name: {
                    'fields': [
                        {
                            'name': field.name,
                            'data_type': field.data_type.value,
                            'privacy_level': field.privacy_level.value,
                            'pattern': field.pattern.value,
                            'constraints': field.constraints,
                            'nullable': field.nullable,
                            'null_probability': field.null_probability,
                            'unique': field.unique,
                            'references': field.references,
                            'generation_function': field.generation_function,
                            'description': field.description
                        }
                        for field in entity.fields
                    ],
                    'relationships': entity.relationships,
                    'count_range': list(entity.count_range),
                    'privacy_level': entity.privacy_level.value,
                    'data_classification': entity.data_classification,
                    'retention_days': entity.retention_days,
                    'description': entity.description
                }
                for name, entity in self.entities.items()
            }
        }

        with open(output_path, 'w') as f:
            json.dump(config, f, indent=2)

        self.logger.info(f"Entity definitions exported to {output_path}")

    async def cleanup(self):
        """Cleanup data generator resources."""
        self.logger.info("Cleaning up test data generator")

        # Save entity definitions
        config_file = self.work_dir / "entity_definitions.json"
        self.export_entity_definitions(config_file)

        # Save generation statistics
        stats_file = self.work_dir / "generation_statistics.json"
        with open(stats_file, 'w') as f:
            json.dump(self.get_generation_statistics(), f, indent=2, default=str)


# Factory function
def create_test_data_generator(work_dir: str = "test_data_generation",
                             seed: Optional[int] = None) -> TestDataGenerator:
    """
    Create test data generator.

    Args:
        work_dir: Working directory
        seed: Random seed for reproducible generation

    Returns:
        Configured test data generator
    """
    return TestDataGenerator(Path(work_dir), seed)


# CLI integration
async def main():
    """Main CLI entry point for test data generation."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Test Data Generator")
    parser.add_argument("--entities", nargs="+", help="Entities to generate (default: all)")
    parser.add_argument("--count", type=int, help="Number of records per entity")
    parser.add_argument("--output-dir", default="generated_data", help="Output directory")
    parser.add_argument("--format", choices=["json", "csv", "sql"], default="json", help="Output format")
    parser.add_argument("--work-dir", default="test_data_generation", help="Working directory")
    parser.add_argument("--seed", type=int, help="Random seed for reproducible generation")

    args = parser.parse_args()

    # Create generator
    generator = create_test_data_generator(args.work_dir, args.seed)

    try:
        if args.entities:
            # Generate specific entities
            for entity_name in args.entities:
                if entity_name in generator.entities:
                    await generator.generate_entity_data(entity_name, args.count)
                else:
                    print(f"Entity '{entity_name}' not found")
        else:
            # Generate all entities
            await generator.generate_all_entities()

        # Export data
        output_dir = Path(args.output_dir)
        exported_files = await generator.export_data(output_dir, args.format)

        # Print statistics
        stats = generator.get_generation_statistics()
        print(f"\nData Generation Complete:")
        print(f"Entities: {stats['entities_generated']}")
        print(f"Total Records: {stats['total_records']}")
        print(f"Generation Time: {stats['total_generation_time_seconds']:.2f}s")
        print(f"Records/Second: {stats['average_records_per_second']:.1f}")

        print(f"\nExported Files:")
        for entity, file_path in exported_files.items():
            print(f"  {entity}: {file_path}")

    finally:
        await generator.cleanup()


if __name__ == "__main__":
    asyncio.run(main())