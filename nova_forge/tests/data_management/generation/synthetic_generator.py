"""
Synthetic Data Generator with Relationship Management for Nova Forge.

This module provides comprehensive synthetic data generation capabilities
with support for complex relationships, constraints, and realistic data patterns.
"""

import json
import random
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Union
from pathlib import Path

import faker
import numpy as np
from faker.providers import BaseProvider


class DataType(Enum):
    """Supported data types for generation."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    EMAIL = "email"
    URL = "url"
    UUID = "uuid"
    PHONE = "phone"
    ADDRESS = "address"
    NAME = "name"
    COMPANY = "company"
    TEXT = "text"
    JSON = "json"
    ENUM = "enum"
    FOREIGN_KEY = "foreign_key"
    COMPUTED = "computed"


class RelationshipType(Enum):
    """Types of relationships between entities."""
    ONE_TO_ONE = "one_to_one"
    ONE_TO_MANY = "one_to_many"
    MANY_TO_ONE = "many_to_one"
    MANY_TO_MANY = "many_to_many"


@dataclass
class FieldConstraint:
    """Constraints for field generation."""
    min_value: Optional[Union[int, float]] = None
    max_value: Optional[Union[int, float]] = None
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    pattern: Optional[str] = None
    choices: Optional[List[Any]] = None
    nullable: bool = False
    unique: bool = False
    custom_validator: Optional[Callable] = None


@dataclass
class FieldDefinition:
    """Definition of a field to be generated."""
    name: str
    data_type: DataType
    constraints: FieldConstraint = field(default_factory=FieldConstraint)
    generator_args: Dict[str, Any] = field(default_factory=dict)
    description: str = ""
    tags: Set[str] = field(default_factory=set)


@dataclass
class Relationship:
    """Definition of a relationship between entities."""
    name: str
    source_entity: str
    target_entity: str
    relationship_type: RelationshipType
    source_field: str
    target_field: str
    cascade_delete: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EntityDefinition:
    """Definition of an entity to be generated."""
    name: str
    fields: List[FieldDefinition]
    relationships: List[Relationship] = field(default_factory=list)
    count: int = 100
    description: str = ""
    tags: Set[str] = field(default_factory=set)
    custom_generators: Dict[str, Callable] = field(default_factory=dict)


class NovaForgeProvider(BaseProvider):
    """Custom Faker provider for Nova Forge specific data."""

    def task_status(self) -> str:
        """Generate task status."""
        return self.random_element(['pending', 'in_progress', 'completed', 'failed', 'cancelled'])

    def task_priority(self) -> str:
        """Generate task priority."""
        return self.random_element(['low', 'medium', 'high', 'critical'])

    def agent_type(self) -> str:
        """Generate agent type."""
        return self.random_element(['trader', 'analyzer', 'optimizer', 'monitor', 'orchestrator'])

    def trading_strategy(self) -> str:
        """Generate trading strategy name."""
        strategies = [
            'momentum', 'mean_reversion', 'arbitrage', 'pairs_trading',
            'scalping', 'swing_trading', 'trend_following', 'statistical_arbitrage'
        ]
        return self.random_element(strategies)

    def market_symbol(self) -> str:
        """Generate market symbol."""
        symbols = ['AAPL', 'GOOGL', 'MSFT', 'AMZN', 'TSLA', 'META', 'NVDA', 'AMD', 'INTC', 'NFLX']
        return self.random_element(symbols)

    def execution_mode(self) -> str:
        """Generate execution mode."""
        return self.random_element(['sync', 'async', 'batch', 'streaming'])

    def resource_type(self) -> str:
        """Generate resource type."""
        return self.random_element(['cpu', 'memory', 'disk', 'network', 'gpu'])

    def log_level(self) -> str:
        """Generate log level."""
        return self.random_element(['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'])

    def workflow_state(self) -> str:
        """Generate workflow state."""
        return self.random_element(['created', 'running', 'paused', 'completed', 'failed', 'cancelled'])


class BaseGenerator(ABC):
    """Abstract base class for data generators."""

    def __init__(self, seed: Optional[int] = None):
        self.seed = seed
        self.fake = faker.Faker()
        if seed:
            faker.Faker.seed(seed)
            random.seed(seed)
            np.random.seed(seed)

        # Add custom provider
        self.fake.add_provider(NovaForgeProvider)

    @abstractmethod
    def generate(self, field_def: FieldDefinition, context: Dict[str, Any] = None) -> Any:
        """Generate a single value for the field."""
        pass


class PrimitiveGenerator(BaseGenerator):
    """Generator for primitive data types."""

    def generate(self, field_def: FieldDefinition, context: Dict[str, Any] = None) -> Any:
        """Generate primitive data value."""
        constraints = field_def.constraints
        data_type = field_def.data_type

        # Handle nullable fields
        if constraints.nullable and random.random() < 0.1:  # 10% chance of null
            return None

        # Handle choices
        if constraints.choices:
            return random.choice(constraints.choices)

        # Generate based on data type
        if data_type == DataType.STRING:
            return self._generate_string(constraints, field_def.generator_args)
        elif data_type == DataType.INTEGER:
            return self._generate_integer(constraints)
        elif data_type == DataType.FLOAT:
            return self._generate_float(constraints)
        elif data_type == DataType.BOOLEAN:
            return self.fake.boolean()
        elif data_type == DataType.DATE:
            return self._generate_date(constraints)
        elif data_type == DataType.DATETIME:
            return self._generate_datetime(constraints)
        elif data_type == DataType.EMAIL:
            return self.fake.email()
        elif data_type == DataType.URL:
            return self.fake.url()
        elif data_type == DataType.UUID:
            return str(uuid.uuid4())
        elif data_type == DataType.PHONE:
            return self.fake.phone_number()
        elif data_type == DataType.ADDRESS:
            return self.fake.address()
        elif data_type == DataType.NAME:
            return self.fake.name()
        elif data_type == DataType.COMPANY:
            return self.fake.company()
        elif data_type == DataType.TEXT:
            return self._generate_text(constraints, field_def.generator_args)
        elif data_type == DataType.JSON:
            return self._generate_json(field_def.generator_args)
        elif data_type == DataType.ENUM:
            return self._generate_enum(field_def.generator_args)
        else:
            raise ValueError(f"Unsupported data type: {data_type}")

    def _generate_string(self, constraints: FieldConstraint, args: Dict[str, Any]) -> str:
        """Generate string value."""
        min_len = constraints.min_length or 1
        max_len = constraints.max_length or 50

        if args.get('format') == 'name':
            return self.fake.name()
        elif args.get('format') == 'word':
            return self.fake.word()
        elif args.get('format') == 'sentence':
            return self.fake.sentence()
        else:
            return self.fake.text(max_nb_chars=max_len)[:max_len]

    def _generate_integer(self, constraints: FieldConstraint) -> int:
        """Generate integer value."""
        min_val = constraints.min_value or 0
        max_val = constraints.max_value or 1000
        return random.randint(int(min_val), int(max_val))

    def _generate_float(self, constraints: FieldConstraint) -> float:
        """Generate float value."""
        min_val = constraints.min_value or 0.0
        max_val = constraints.max_value or 1000.0
        return random.uniform(float(min_val), float(max_val))

    def _generate_date(self, constraints: FieldConstraint) -> datetime:
        """Generate date value."""
        return self.fake.date_between(start_date='-1y', end_date='today')

    def _generate_datetime(self, constraints: FieldConstraint) -> datetime:
        """Generate datetime value."""
        return self.fake.date_time_between(start_date='-1y', end_date='now', tzinfo=timezone.utc)

    def _generate_text(self, constraints: FieldConstraint, args: Dict[str, Any]) -> str:
        """Generate text value."""
        max_chars = constraints.max_length or 500
        sentences = args.get('sentences', 3)
        return self.fake.text(max_nb_chars=max_chars)

    def _generate_json(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Generate JSON object."""
        schema = args.get('schema', {})
        if schema:
            return self._generate_from_schema(schema)
        else:
            # Generate random JSON structure
            return {
                'id': str(uuid.uuid4()),
                'value': random.randint(1, 100),
                'metadata': {
                    'created_at': datetime.now(timezone.utc).isoformat(),
                    'tags': [self.fake.word() for _ in range(random.randint(1, 3))]
                }
            }

    def _generate_enum(self, args: Dict[str, Any]) -> str:
        """Generate enum value."""
        values = args.get('values', ['option1', 'option2', 'option3'])
        return random.choice(values)

    def _generate_from_schema(self, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Generate data from JSON schema."""
        result = {}
        for key, spec in schema.items():
            if isinstance(spec, dict):
                if spec.get('type') == 'string':
                    result[key] = self.fake.word()
                elif spec.get('type') == 'integer':
                    result[key] = random.randint(1, 100)
                elif spec.get('type') == 'array':
                    result[key] = [self.fake.word() for _ in range(random.randint(1, 3))]
        return result


class RelationshipManager:
    """Manages relationships between generated entities."""

    def __init__(self):
        self.entities: Dict[str, List[Dict[str, Any]]] = {}
        self.relationships: List[Relationship] = []
        self.foreign_key_cache: Dict[str, List[Any]] = {}

    def add_entity(self, entity_name: str, records: List[Dict[str, Any]]):
        """Add generated entity records."""
        self.entities[entity_name] = records

    def add_relationship(self, relationship: Relationship):
        """Add relationship definition."""
        self.relationships.append(relationship)

    def get_foreign_key_value(self, target_entity: str, target_field: str) -> Any:
        """Get a foreign key value from target entity."""
        if target_entity not in self.entities:
            return None

        cache_key = f"{target_entity}.{target_field}"
        if cache_key not in self.foreign_key_cache:
            # Extract values from target entity
            values = []
            for record in self.entities[target_entity]:
                if target_field in record:
                    values.append(record[target_field])
            self.foreign_key_cache[cache_key] = values

        values = self.foreign_key_cache[cache_key]
        return random.choice(values) if values else None

    def apply_relationships(self):
        """Apply all defined relationships to generated data."""
        for relationship in self.relationships:
            self._apply_relationship(relationship)

    def _apply_relationship(self, relationship: Relationship):
        """Apply a single relationship."""
        source_entity = relationship.source_entity
        target_entity = relationship.target_entity

        if source_entity not in self.entities or target_entity not in self.entities:
            return

        source_records = self.entities[source_entity]
        target_records = self.entities[target_entity]

        if relationship.relationship_type == RelationshipType.ONE_TO_ONE:
            self._apply_one_to_one(relationship, source_records, target_records)
        elif relationship.relationship_type == RelationshipType.ONE_TO_MANY:
            self._apply_one_to_many(relationship, source_records, target_records)
        elif relationship.relationship_type == RelationshipType.MANY_TO_ONE:
            self._apply_many_to_one(relationship, source_records, target_records)
        elif relationship.relationship_type == RelationshipType.MANY_TO_MANY:
            self._apply_many_to_many(relationship, source_records, target_records)

    def _apply_one_to_one(self, relationship: Relationship,
                         source_records: List[Dict], target_records: List[Dict]):
        """Apply one-to-one relationship."""
        for i, source_record in enumerate(source_records):
            if i < len(target_records):
                source_record[relationship.source_field] = target_records[i].get(relationship.target_field)

    def _apply_one_to_many(self, relationship: Relationship,
                          source_records: List[Dict], target_records: List[Dict]):
        """Apply one-to-many relationship."""
        # Each source record can have multiple target records
        for source_record in source_records:
            source_id = source_record.get(relationship.source_field)
            # Randomly assign some target records to this source
            num_targets = random.randint(0, min(5, len(target_records)))
            assigned_targets = random.sample(target_records, num_targets)
            for target_record in assigned_targets:
                target_record[relationship.target_field] = source_id

    def _apply_many_to_one(self, relationship: Relationship,
                          source_records: List[Dict], target_records: List[Dict]):
        """Apply many-to-one relationship."""
        # Multiple source records point to one target record
        for source_record in source_records:
            target_record = random.choice(target_records)
            source_record[relationship.source_field] = target_record.get(relationship.target_field)

    def _apply_many_to_many(self, relationship: Relationship,
                           source_records: List[Dict], target_records: List[Dict]):
        """Apply many-to-many relationship."""
        # Create junction table records
        junction_records = []
        for source_record in source_records:
            num_targets = random.randint(1, min(3, len(target_records)))
            assigned_targets = random.sample(target_records, num_targets)
            for target_record in assigned_targets:
                junction_records.append({
                    relationship.source_field: source_record.get('id'),
                    relationship.target_field: target_record.get('id')
                })

        # Store junction table
        junction_name = f"{relationship.source_entity}_{relationship.target_entity}"
        self.entities[junction_name] = junction_records


class SyntheticDataGenerator:
    """Main synthetic data generator with relationship management."""

    def __init__(self, seed: Optional[int] = None):
        self.seed = seed
        self.primitive_generator = PrimitiveGenerator(seed)
        self.relationship_manager = RelationshipManager()
        self.entity_definitions: Dict[str, EntityDefinition] = {}
        self.generated_data: Dict[str, List[Dict[str, Any]]] = {}

    def register_entity(self, entity_def: EntityDefinition):
        """Register an entity definition."""
        self.entity_definitions[entity_def.name] = entity_def

        # Register relationships
        for relationship in entity_def.relationships:
            self.relationship_manager.add_relationship(relationship)

    def generate_entity(self, entity_name: str, count: Optional[int] = None) -> List[Dict[str, Any]]:
        """Generate data for a single entity."""
        if entity_name not in self.entity_definitions:
            raise ValueError(f"Entity '{entity_name}' not registered")

        entity_def = self.entity_definitions[entity_name]
        record_count = count or entity_def.count

        records = []
        unique_values: Dict[str, Set[Any]] = {}

        for i in range(record_count):
            record = {}
            context = {'record_index': i, 'entity_name': entity_name}

            for field_def in entity_def.fields:
                # Handle custom generators
                if field_def.name in entity_def.custom_generators:
                    value = entity_def.custom_generators[field_def.name](context)
                elif field_def.data_type == DataType.FOREIGN_KEY:
                    # Handle foreign key generation
                    target_entity = field_def.generator_args.get('target_entity')
                    target_field = field_def.generator_args.get('target_field', 'id')
                    value = self.relationship_manager.get_foreign_key_value(target_entity, target_field)
                elif field_def.data_type == DataType.COMPUTED:
                    # Handle computed fields
                    compute_func = field_def.generator_args.get('compute_function')
                    if compute_func:
                        value = compute_func(record, context)
                    else:
                        value = None
                else:
                    # Generate using primitive generator
                    value = self.primitive_generator.generate(field_def, context)

                # Handle unique constraints
                if field_def.constraints.unique:
                    if field_def.name not in unique_values:
                        unique_values[field_def.name] = set()

                    # Ensure uniqueness
                    attempts = 0
                    while value in unique_values[field_def.name] and attempts < 100:
                        value = self.primitive_generator.generate(field_def, context)
                        attempts += 1

                    unique_values[field_def.name].add(value)

                record[field_def.name] = value

            records.append(record)

        # Store generated data
        self.generated_data[entity_name] = records
        self.relationship_manager.add_entity(entity_name, records)

        return records

    def generate_all_entities(self) -> Dict[str, List[Dict[str, Any]]]:
        """Generate data for all registered entities."""
        # Sort entities by dependency order (entities with foreign keys last)
        sorted_entities = self._sort_entities_by_dependencies()

        for entity_name in sorted_entities:
            self.generate_entity(entity_name)

        # Apply relationships
        self.relationship_manager.apply_relationships()

        return self.generated_data

    def _sort_entities_by_dependencies(self) -> List[str]:
        """Sort entities by their dependencies (topological sort)."""
        # Simple dependency resolution - entities with foreign keys come after their targets
        entities_with_fk = set()
        target_entities = set()

        for entity_def in self.entity_definitions.values():
            for field_def in entity_def.fields:
                if field_def.data_type == DataType.FOREIGN_KEY:
                    entities_with_fk.add(entity_def.name)
                    target_entity = field_def.generator_args.get('target_entity')
                    if target_entity:
                        target_entities.add(target_entity)

        # Put target entities first, then others
        sorted_names = []
        for name in self.entity_definitions.keys():
            if name in target_entities and name not in entities_with_fk:
                sorted_names.append(name)

        for name in self.entity_definitions.keys():
            if name not in sorted_names:
                sorted_names.append(name)

        return sorted_names

    def export_data(self, output_dir: Path, format: str = "json"):
        """Export generated data to files."""
        output_dir.mkdir(parents=True, exist_ok=True)

        for entity_name, records in self.generated_data.items():
            if format.lower() == "json":
                filename = output_dir / f"{entity_name}.json"
                with open(filename, 'w') as f:
                    json.dump(records, f, indent=2, default=str)
            elif format.lower() == "csv":
                import pandas as pd
                filename = output_dir / f"{entity_name}.csv"
                df = pd.DataFrame(records)
                df.to_csv(filename, index=False)

    def get_statistics(self) -> Dict[str, Any]:
        """Get generation statistics."""
        stats = {
            'entities': len(self.entity_definitions),
            'total_records': sum(len(records) for records in self.generated_data.values()),
            'entity_stats': {},
            'relationships': len(self.relationship_manager.relationships)
        }

        for entity_name, records in self.generated_data.items():
            entity_def = self.entity_definitions[entity_name]
            stats['entity_stats'][entity_name] = {
                'record_count': len(records),
                'field_count': len(entity_def.fields),
                'relationships': len(entity_def.relationships)
            }

        return stats


# Factory functions for common Nova Forge entities
def create_task_entity(count: int = 100) -> EntityDefinition:
    """Create task entity definition."""
    fields = [
        FieldDefinition("id", DataType.UUID),
        FieldDefinition("name", DataType.STRING, FieldConstraint(min_length=5, max_length=50)),
        FieldDefinition("description", DataType.TEXT, FieldConstraint(max_length=500)),
        FieldDefinition("status", DataType.ENUM, generator_args={'values': ['pending', 'running', 'completed', 'failed']}),
        FieldDefinition("priority", DataType.ENUM, generator_args={'values': ['low', 'medium', 'high', 'critical']}),
        FieldDefinition("created_at", DataType.DATETIME),
        FieldDefinition("updated_at", DataType.DATETIME),
        FieldDefinition("estimated_duration", DataType.INTEGER, FieldConstraint(min_value=1, max_value=3600)),
        FieldDefinition("agent_id", DataType.FOREIGN_KEY, generator_args={'target_entity': 'agents', 'target_field': 'id'}),
    ]

    return EntityDefinition("tasks", fields, count=count)


def create_agent_entity(count: int = 50) -> EntityDefinition:
    """Create agent entity definition."""
    fields = [
        FieldDefinition("id", DataType.UUID),
        FieldDefinition("name", DataType.STRING, FieldConstraint(min_length=3, max_length=30)),
        FieldDefinition("type", DataType.ENUM, generator_args={'values': ['trader', 'analyzer', 'optimizer', 'monitor']}),
        FieldDefinition("version", DataType.STRING, FieldConstraint(max_length=10)),
        FieldDefinition("created_at", DataType.DATETIME),
        FieldDefinition("last_active", DataType.DATETIME),
        FieldDefinition("configuration", DataType.JSON),
        FieldDefinition("is_active", DataType.BOOLEAN),
    ]

    return EntityDefinition("agents", fields, count=count)


def create_workflow_entity(count: int = 30) -> EntityDefinition:
    """Create workflow entity definition."""
    fields = [
        FieldDefinition("id", DataType.UUID),
        FieldDefinition("name", DataType.STRING, FieldConstraint(min_length=5, max_length=50)),
        FieldDefinition("description", DataType.TEXT),
        FieldDefinition("state", DataType.ENUM, generator_args={'values': ['created', 'running', 'paused', 'completed', 'failed']}),
        FieldDefinition("created_at", DataType.DATETIME),
        FieldDefinition("started_at", DataType.DATETIME, FieldConstraint(nullable=True)),
        FieldDefinition("completed_at", DataType.DATETIME, FieldConstraint(nullable=True)),
        FieldDefinition("definition", DataType.JSON),
    ]

    # Add relationship to tasks
    relationships = [
        Relationship(
            name="workflow_tasks",
            source_entity="workflows",
            target_entity="tasks",
            relationship_type=RelationshipType.ONE_TO_MANY,
            source_field="id",
            target_field="workflow_id"
        )
    ]

    return EntityDefinition("workflows", fields, relationships, count=count)