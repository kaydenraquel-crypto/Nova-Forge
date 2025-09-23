"""
Test Data Manager for Nova Forge Integration Tests

Comprehensive test data generation, management, and cleanup for integration testing.
Provides fixtures, mock data, and data lifecycle management across test scenarios.
"""

import json
import logging
import os
import random
import shutil
import string
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import uuid4

import yaml
from faker import Faker


class DataType(str, Enum):
    """Types of test data."""
    USER_DATA = "user_data"
    WORKFLOW_DATA = "workflow_data"
    APPROVAL_DATA = "approval_data"
    ARTIFACT_DATA = "artifact_data"
    SECURITY_DATA = "security_data"
    MONITORING_DATA = "monitoring_data"
    CONFIGURATION_DATA = "configuration_data"
    PERFORMANCE_DATA = "performance_data"


class DataFormat(str, Enum):
    """Test data formats."""
    JSON = "json"
    YAML = "yaml"
    CSV = "csv"
    XML = "xml"
    BINARY = "binary"
    TEXT = "text"


class DataCategory(str, Enum):
    """Test data categories."""
    FIXTURE = "fixture"
    MOCK = "mock"
    SYNTHETIC = "synthetic"
    REAL_ANONYMIZED = "real_anonymized"
    REFERENCE = "reference"


@dataclass
class TestDataSpec:
    """Specification for test data generation."""
    data_id: str
    name: str
    description: str
    data_type: DataType
    data_format: DataFormat
    category: DataCategory
    size: str = "small"  # small, medium, large, xlarge
    count: int = 1
    schema: Dict[str, Any] = field(default_factory=dict)
    relationships: List[str] = field(default_factory=list)
    constraints: Dict[str, Any] = field(default_factory=dict)
    lifecycle: str = "test_only"  # test_only, persistent, cleanup_after
    tags: List[str] = field(default_factory=list)


@dataclass
class TestDataSet:
    """Collection of related test data."""
    dataset_id: str
    name: str
    description: str
    specs: List[TestDataSpec]
    dependencies: List[str] = field(default_factory=list)
    setup_order: List[str] = field(default_factory=list)
    cleanup_order: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    version: str = "1.0.0"


@dataclass
class GeneratedTestData:
    """Generated test data instance."""
    data_id: str
    spec: TestDataSpec
    file_path: Optional[Path] = None
    content: Any = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    checksum: Optional[str] = None
    size_bytes: int = 0


class TestDataManager:
    """
    Comprehensive test data manager for Nova Forge integration tests.

    Handles test data generation, storage, retrieval, and cleanup for all
    integration test scenarios including multi-agent workflows, approvals,
    artifacts, and performance testing.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._default_config()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.faker = Faker()

        # Data storage
        self.test_data_dir = Path(self.config.get("test_data_dir", tempfile.mkdtemp(prefix="nova_forge_test_data_")))
        self.test_data_dir.mkdir(parents=True, exist_ok=True)

        # Data tracking
        self.datasets: Dict[str, TestDataSet] = {}
        self.generated_data: Dict[str, GeneratedTestData] = {}
        self.data_relationships: Dict[str, List[str]] = {}

        # Cleanup tracking
        self.cleanup_required: Set[str] = set()
        self.persistent_data: Set[str] = set()

        self._initialize_data_specs()

    def _default_config(self) -> Dict[str, Any]:
        """Default configuration for test data management."""
        return {
            "test_data_dir": None,  # Will use temp directory
            "max_file_size_mb": 100,
            "cleanup_on_exit": True,
            "data_retention_days": 7,
            "compression_enabled": False,
            "encryption_enabled": False,
            "backup_enabled": False,
            "validation_enabled": True,
            "faker_locale": "en_US",
            "size_definitions": {
                "small": {"records": 10, "file_size_kb": 1},
                "medium": {"records": 100, "file_size_kb": 10},
                "large": {"records": 1000, "file_size_kb": 100},
                "xlarge": {"records": 10000, "file_size_kb": 1000}
            }
        }

    def _initialize_data_specs(self):
        """Initialize predefined test data specifications."""

        # User and Authentication Data
        user_dataset = TestDataSet(
            dataset_id="user_auth_data",
            name="User and Authentication Test Data",
            description="User accounts, roles, and authentication data for testing",
            specs=[
                TestDataSpec(
                    data_id="test_users",
                    name="Test Users",
                    description="User accounts for integration testing",
                    data_type=DataType.USER_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.FIXTURE,
                    count=50,
                    schema={
                        "user_id": "uuid",
                        "username": "string",
                        "email": "email",
                        "first_name": "string",
                        "last_name": "string",
                        "role": "enum",
                        "department": "string",
                        "active": "boolean",
                        "created_at": "datetime",
                        "last_login": "datetime"
                    },
                    constraints={
                        "role": ["admin", "manager", "developer", "tester", "user"],
                        "department": ["IT", "Engineering", "Marketing", "Sales", "HR"]
                    }
                ),
                TestDataSpec(
                    data_id="user_roles",
                    name="User Roles and Permissions",
                    description="Role definitions and permissions",
                    data_type=DataType.USER_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.REFERENCE,
                    count=10,
                    schema={
                        "role_id": "uuid",
                        "role_name": "string",
                        "permissions": "array",
                        "description": "string",
                        "approval_authority": "array"
                    }
                )
            ]
        )
        self.datasets[user_dataset.dataset_id] = user_dataset

        # Workflow Test Data
        workflow_dataset = TestDataSet(
            dataset_id="workflow_test_data",
            name="Workflow Engine Test Data",
            description="Workflow definitions, tasks, and execution data",
            specs=[
                TestDataSpec(
                    data_id="workflow_definitions",
                    name="Workflow Definitions",
                    description="Sample workflow definitions for testing",
                    data_type=DataType.WORKFLOW_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.FIXTURE,
                    count=25,
                    schema={
                        "workflow_id": "uuid",
                        "name": "string",
                        "description": "string",
                        "version": "string",
                        "steps": "array",
                        "triggers": "array",
                        "outputs": "array",
                        "timeout": "integer",
                        "retry_policy": "object"
                    }
                ),
                TestDataSpec(
                    data_id="workflow_tasks",
                    name="Workflow Tasks",
                    description="Individual workflow tasks for testing",
                    data_type=DataType.WORKFLOW_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.SYNTHETIC,
                    count=100,
                    schema={
                        "task_id": "uuid",
                        "workflow_id": "uuid",
                        "name": "string",
                        "description": "string",
                        "agent_type": "string",
                        "capabilities_required": "array",
                        "input_schema": "object",
                        "output_schema": "object",
                        "estimated_duration": "integer"
                    },
                    relationships=["workflow_definitions"]
                )
            ]
        )
        self.datasets[workflow_dataset.dataset_id] = workflow_dataset

        # Approval System Data
        approval_dataset = TestDataSet(
            dataset_id="approval_system_data",
            name="Approval System Test Data",
            description="Approval requests, rules, and workflow data",
            specs=[
                TestDataSpec(
                    data_id="approval_requests",
                    name="Approval Requests",
                    description="Sample approval requests for testing",
                    data_type=DataType.APPROVAL_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.SYNTHETIC,
                    count=75,
                    schema={
                        "request_id": "uuid",
                        "title": "string",
                        "description": "text",
                        "requestor": "uuid",
                        "type": "string",
                        "priority": "enum",
                        "data": "object",
                        "required_approvers": "array",
                        "created_at": "datetime",
                        "due_date": "datetime"
                    },
                    constraints={
                        "priority": ["low", "medium", "high", "critical"],
                        "type": ["budget", "access", "deployment", "policy", "security"]
                    },
                    relationships=["test_users"]
                ),
                TestDataSpec(
                    data_id="approval_rules",
                    name="Approval Rules",
                    description="Approval workflow rules and conditions",
                    data_type=DataType.APPROVAL_DATA,
                    data_format=DataFormat.YAML,
                    category=DataCategory.CONFIGURATION_DATA,
                    count=20,
                    schema={
                        "rule_id": "uuid",
                        "name": "string",
                        "conditions": "object",
                        "approvers": "array",
                        "escalation": "object",
                        "timeout": "integer"
                    }
                )
            ]
        )
        self.datasets[approval_dataset.dataset_id] = approval_dataset

        # Artifact Test Data
        artifact_dataset = TestDataSet(
            dataset_id="artifact_test_data",
            name="Artifact Management Test Data",
            description="Artifacts, metadata, and storage test data",
            specs=[
                TestDataSpec(
                    data_id="test_artifacts",
                    name="Test Artifacts",
                    description="Sample artifacts for storage and retrieval testing",
                    data_type=DataType.ARTIFACT_DATA,
                    data_format=DataFormat.BINARY,
                    category=DataCategory.SYNTHETIC,
                    size="medium",
                    count=30,
                    schema={
                        "artifact_id": "uuid",
                        "name": "string",
                        "description": "string",
                        "type": "enum",
                        "size_bytes": "integer",
                        "checksum": "string",
                        "metadata": "object",
                        "tags": "array"
                    },
                    constraints={
                        "type": ["source_code", "binary", "documentation", "configuration", "logs"]
                    }
                ),
                TestDataSpec(
                    data_id="artifact_metadata",
                    name="Artifact Metadata",
                    description="Rich metadata for artifact testing",
                    data_type=DataType.ARTIFACT_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.FIXTURE,
                    count=50,
                    schema={
                        "metadata_id": "uuid",
                        "artifact_id": "uuid",
                        "version": "string",
                        "created_by": "uuid",
                        "created_at": "datetime",
                        "labels": "object",
                        "annotations": "object",
                        "lifecycle_stage": "enum"
                    },
                    relationships=["test_artifacts", "test_users"]
                )
            ]
        )
        self.datasets[artifact_dataset.dataset_id] = artifact_dataset

        # Security Test Data
        security_dataset = TestDataSet(
            dataset_id="security_test_data",
            name="Security Testing Data",
            description="Security policies, scan results, and vulnerability data",
            specs=[
                TestDataSpec(
                    data_id="security_policies",
                    name="Security Policies",
                    description="Security policies and rules for testing",
                    data_type=DataType.SECURITY_DATA,
                    data_format=DataFormat.YAML,
                    category=DataCategory.CONFIGURATION_DATA,
                    count=15,
                    schema={
                        "policy_id": "uuid",
                        "name": "string",
                        "description": "string",
                        "rules": "array",
                        "severity": "enum",
                        "enabled": "boolean"
                    },
                    constraints={
                        "severity": ["info", "low", "medium", "high", "critical"]
                    }
                ),
                TestDataSpec(
                    data_id="vulnerability_data",
                    name="Vulnerability Test Data",
                    description="Sample vulnerability data for security testing",
                    data_type=DataType.SECURITY_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.SYNTHETIC,
                    count=40,
                    schema={
                        "vulnerability_id": "uuid",
                        "cve_id": "string",
                        "title": "string",
                        "description": "text",
                        "severity": "enum",
                        "affected_components": "array",
                        "remediation": "string"
                    }
                )
            ]
        )
        self.datasets[security_dataset.dataset_id] = security_dataset

        # Performance Test Data
        performance_dataset = TestDataSet(
            dataset_id="performance_test_data",
            name="Performance Testing Data",
            description="Load test data, metrics, and performance scenarios",
            specs=[
                TestDataSpec(
                    data_id="load_test_data",
                    name="Load Test Data",
                    description="Data for load and performance testing",
                    data_type=DataType.PERFORMANCE_DATA,
                    data_format=DataFormat.JSON,
                    category=DataCategory.SYNTHETIC,
                    size="large",
                    count=1000,
                    schema={
                        "request_id": "uuid",
                        "endpoint": "string",
                        "method": "enum",
                        "payload": "object",
                        "headers": "object",
                        "expected_response": "object"
                    },
                    constraints={
                        "method": ["GET", "POST", "PUT", "DELETE", "PATCH"]
                    }
                ),
                TestDataSpec(
                    data_id="performance_metrics",
                    name="Performance Metrics",
                    description="Performance metrics and benchmarks",
                    data_type=DataType.PERFORMANCE_DATA,
                    data_format=DataFormat.CSV,
                    category=DataCategory.REFERENCE,
                    count=500,
                    schema={
                        "metric_name": "string",
                        "timestamp": "datetime",
                        "value": "float",
                        "unit": "string",
                        "tags": "object"
                    }
                )
            ]
        )
        self.datasets[performance_dataset.dataset_id] = performance_dataset

    async def create_dataset(self, dataset_id: str) -> TestDataSet:
        """Create and generate all data for a dataset."""
        dataset = self.datasets.get(dataset_id)
        if not dataset:
            raise ValueError(f"Dataset {dataset_id} not found")

        self.logger.info(f"Creating dataset: {dataset.name}")

        # Create dataset directory
        dataset_dir = self.test_data_dir / dataset_id
        dataset_dir.mkdir(exist_ok=True)

        # Generate data for each spec in dependency order
        generation_order = self._resolve_generation_order(dataset)

        for spec_id in generation_order:
            spec = next(s for s in dataset.specs if s.data_id == spec_id)
            generated_data = await self._generate_test_data(spec, dataset_dir)
            self.generated_data[spec.data_id] = generated_data

            # Track cleanup requirements
            if spec.lifecycle == "cleanup_after":
                self.cleanup_required.add(spec.data_id)
            elif spec.lifecycle == "persistent":
                self.persistent_data.add(spec.data_id)

        self.logger.info(f"Dataset {dataset_id} created successfully with {len(dataset.specs)} data specs")
        return dataset

    def _resolve_generation_order(self, dataset: TestDataSet) -> List[str]:
        """Resolve the order for generating data based on relationships."""
        # Simple topological sort for dependency resolution
        specs_by_id = {spec.data_id: spec for spec in dataset.specs}
        visited = set()
        order = []

        def visit(spec_id: str):
            if spec_id in visited:
                return
            visited.add(spec_id)

            spec = specs_by_id.get(spec_id)
            if spec:
                # Visit dependencies first
                for dep in spec.relationships:
                    if dep in specs_by_id:
                        visit(dep)

                order.append(spec_id)

        for spec in dataset.specs:
            visit(spec.data_id)

        return order

    async def _generate_test_data(self, spec: TestDataSpec, dataset_dir: Path) -> GeneratedTestData:
        """Generate test data according to specification."""
        self.logger.debug(f"Generating test data: {spec.name}")

        if spec.data_format == DataFormat.JSON:
            content = await self._generate_json_data(spec)
        elif spec.data_format == DataFormat.YAML:
            content = await self._generate_yaml_data(spec)
        elif spec.data_format == DataFormat.CSV:
            content = await self._generate_csv_data(spec)
        elif spec.data_format == DataFormat.BINARY:
            content = await self._generate_binary_data(spec)
        elif spec.data_format == DataFormat.TEXT:
            content = await self._generate_text_data(spec)
        else:
            content = await self._generate_json_data(spec)  # Default to JSON

        # Save to file
        file_path = dataset_dir / f"{spec.data_id}.{spec.data_format.value}"
        await self._save_data_to_file(content, file_path, spec.data_format)

        # Calculate metadata
        import hashlib
        if isinstance(content, (str, bytes)):
            content_bytes = content.encode('utf-8') if isinstance(content, str) else content
        else:
            content_bytes = json.dumps(content, default=str).encode('utf-8')

        checksum = hashlib.sha256(content_bytes).hexdigest()
        size_bytes = len(content_bytes)

        generated_data = GeneratedTestData(
            data_id=spec.data_id,
            spec=spec,
            file_path=file_path,
            content=content,
            metadata={
                "generation_time": datetime.now().isoformat(),
                "spec_version": "1.0.0",
                "faker_seed": self.faker.random.seed_instance.getstate()[1][0] if hasattr(self.faker.random, 'seed_instance') else None
            },
            checksum=checksum,
            size_bytes=size_bytes
        )

        return generated_data

    async def _generate_json_data(self, spec: TestDataSpec) -> List[Dict[str, Any]]:
        """Generate JSON test data."""
        data = []

        for _ in range(spec.count):
            record = {}
            for field_name, field_type in spec.schema.items():
                record[field_name] = await self._generate_field_value(field_name, field_type, spec.constraints)
            data.append(record)

        return data

    async def _generate_yaml_data(self, spec: TestDataSpec) -> Dict[str, Any]:
        """Generate YAML test data."""
        # For YAML, generate a structured configuration
        if spec.data_type == DataType.CONFIGURATION_DATA:
            data = {
                "metadata": {
                    "name": spec.name,
                    "version": "1.0.0",
                    "generated_at": datetime.now().isoformat()
                },
                "spec": {}
            }

            for _ in range(spec.count):
                item_data = {}
                for field_name, field_type in spec.schema.items():
                    item_data[field_name] = await self._generate_field_value(field_name, field_type, spec.constraints)

                item_id = item_data.get("rule_id") or item_data.get("policy_id") or str(uuid4())
                data["spec"][item_id] = item_data

            return data
        else:
            # Generate list format for other types
            return await self._generate_json_data(spec)

    async def _generate_csv_data(self, spec: TestDataSpec) -> str:
        """Generate CSV test data."""
        import csv
        import io

        output = io.StringIO()

        # Write header
        fieldnames = list(spec.schema.keys())
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()

        # Write data rows
        for _ in range(spec.count):
            row = {}
            for field_name, field_type in spec.schema.items():
                row[field_name] = await self._generate_field_value(field_name, field_type, spec.constraints)
            writer.writerow(row)

        return output.getvalue()

    async def _generate_binary_data(self, spec: TestDataSpec) -> bytes:
        """Generate binary test data."""
        size_config = self.config["size_definitions"].get(spec.size, {"file_size_kb": 1})
        target_size = size_config["file_size_kb"] * 1024

        if spec.data_type == DataType.ARTIFACT_DATA:
            # Generate realistic binary content
            if "source_code" in spec.tags:
                # Generate source code content
                content = self._generate_source_code_content()
                return content.encode('utf-8')
            elif "image" in spec.tags:
                # Generate simple binary pattern
                return os.urandom(target_size)
            else:
                # Generate structured binary data
                header = b"NOVA_FORGE_TEST_ARTIFACT\x00"
                data_size = target_size - len(header)
                data = os.urandom(max(data_size, 0))
                return header + data
        else:
            # Generic binary data
            return os.urandom(target_size)

    async def _generate_text_data(self, spec: TestDataSpec) -> str:
        """Generate text test data."""
        if spec.data_type == DataType.ARTIFACT_DATA and "documentation" in spec.tags:
            return self._generate_documentation_content(spec.name)
        elif spec.data_type == DataType.WORKFLOW_DATA:
            return self._generate_workflow_description()
        else:
            # Generate lorem ipsum text
            return self.faker.text(max_nb_chars=2000)

    async def _generate_field_value(self, field_name: str, field_type: str, constraints: Dict[str, Any]) -> Any:
        """Generate a value for a specific field."""
        if field_type == "uuid":
            return str(uuid4())
        elif field_type == "string":
            if "name" in field_name.lower():
                return self.faker.name()
            elif "title" in field_name.lower():
                return self.faker.sentence(nb_words=4).rstrip('.')
            elif "description" in field_name.lower():
                return self.faker.sentence(nb_words=10)
            else:
                return self.faker.word()
        elif field_type == "email":
            return self.faker.email()
        elif field_type == "text":
            return self.faker.text(max_nb_chars=500)
        elif field_type == "datetime":
            return self.faker.date_time_between(start_date="-1y", end_date="now").isoformat()
        elif field_type == "integer":
            return self.faker.random_int(min=1, max=1000)
        elif field_type == "float":
            return round(self.faker.random.uniform(0, 100), 2)
        elif field_type == "boolean":
            return self.faker.boolean()
        elif field_type == "enum":
            choices = constraints.get(field_name, ["option1", "option2", "option3"])
            return self.faker.random_element(choices)
        elif field_type == "array":
            return [self.faker.word() for _ in range(self.faker.random_int(min=1, max=5))]
        elif field_type == "object":
            return {
                "key1": self.faker.word(),
                "key2": self.faker.random_int(min=1, max=100),
                "key3": self.faker.boolean()
            }
        else:
            return self.faker.word()

    def _generate_source_code_content(self) -> str:
        """Generate realistic source code content."""
        return f'''#!/usr/bin/env python3
"""
Generated test module for Nova Forge integration testing.
"""

import logging
import asyncio
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class TestClass:
    """Test class for integration testing."""

    def __init__(self, name: str):
        self.name = name
        self.data: Dict[str, any] = {{}}

    async def process_data(self, input_data: List[Dict]) -> Dict:
        """Process input data and return results."""
        logger.info(f"Processing {{len(input_data)}} items")

        results = []
        for item in input_data:
            processed = await self._process_item(item)
            results.append(processed)

        return {{"processed": results, "count": len(results)}}

    async def _process_item(self, item: Dict) -> Dict:
        """Process individual item."""
        await asyncio.sleep(0.01)  # Simulate processing
        return {{"id": item.get("id"), "processed": True}}


def main():
    """Main function."""
    test_instance = TestClass("test_{self.faker.word()}")
    print(f"Created test instance: {{test_instance.name}}")


if __name__ == "__main__":
    main()
'''

    def _generate_documentation_content(self, title: str) -> str:
        """Generate realistic documentation content."""
        return f'''# {title}

## Overview

This document provides comprehensive information about {title.lower().replace('_', ' ')}.

## Table of Contents

1. [Introduction](#introduction)
2. [Features](#features)
3. [Installation](#installation)
4. [Usage](#usage)
5. [Configuration](#configuration)
6. [API Reference](#api-reference)
7. [Examples](#examples)
8. [Troubleshooting](#troubleshooting)

## Introduction

{self.faker.paragraph()}

## Features

- **Feature 1**: {self.faker.sentence()}
- **Feature 2**: {self.faker.sentence()}
- **Feature 3**: {self.faker.sentence()}
- **Feature 4**: {self.faker.sentence()}

## Installation

```bash
# Install using pip
pip install nova-forge-component

# Or using conda
conda install -c nova-forge nova-forge-component
```

## Usage

### Basic Usage

```python
from nova_forge import Component

# Initialize component
component = Component(config={{"debug": True}})

# Use component
result = await component.process(data)
```

### Advanced Usage

{self.faker.paragraph()}

## Configuration

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| debug | boolean | false | {self.faker.sentence()} |
| timeout | integer | 30 | {self.faker.sentence()} |
| retries | integer | 3 | {self.faker.sentence()} |

## API Reference

### Class: Component

{self.faker.paragraph()}

#### Methods

##### process(data)

{self.faker.paragraph()}

**Parameters:**
- `data` (dict): {self.faker.sentence()}

**Returns:**
- `dict`: {self.faker.sentence()}

## Examples

### Example 1: Basic Processing

```python
data = {{"items": [1, 2, 3, 4, 5]}}
result = await component.process(data)
print(result)
```

### Example 2: Configuration

```python
config = {{
    "debug": True,
    "timeout": 60,
    "retries": 5
}}
component = Component(config=config)
```

## Troubleshooting

### Common Issues

1. **Issue 1**: {self.faker.sentence()}
   - **Solution**: {self.faker.sentence()}

2. **Issue 2**: {self.faker.sentence()}
   - **Solution**: {self.faker.sentence()}

### Error Codes

| Code | Description | Resolution |
|------|-------------|------------|
| E001 | {self.faker.sentence()} | {self.faker.sentence()} |
| E002 | {self.faker.sentence()} | {self.faker.sentence()} |

## Support

For additional support, please contact:
- Email: support@novaforge.com
- Documentation: https://docs.novaforge.com
- Issues: https://github.com/novaforge/issues

---

Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
'''

    def _generate_workflow_description(self) -> str:
        """Generate workflow description content."""
        return f'''
Workflow: {self.faker.sentence(nb_words=3).rstrip('.')}

Description:
{self.faker.paragraph()}

Steps:
1. {self.faker.sentence()}
2. {self.faker.sentence()}
3. {self.faker.sentence()}

Expected Duration: {self.faker.random_int(min=5, max=120)} minutes

Prerequisites:
- {self.faker.sentence()}
- {self.faker.sentence()}

Outputs:
- {self.faker.sentence()}
- {self.faker.sentence()}

Generated: {datetime.now().isoformat()}
'''

    async def _save_data_to_file(self, content: Any, file_path: Path, data_format: DataFormat):
        """Save generated content to file."""
        if data_format == DataFormat.JSON:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(content, f, indent=2, default=str)
        elif data_format == DataFormat.YAML:
            with open(file_path, 'w', encoding='utf-8') as f:
                yaml.dump(content, f, default_flow_style=False)
        elif data_format in [DataFormat.CSV, DataFormat.TEXT]:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        elif data_format == DataFormat.BINARY:
            with open(file_path, 'wb') as f:
                f.write(content)
        else:
            # Default to JSON string representation
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(content, f, indent=2, default=str)

    async def get_test_data(self, data_id: str) -> Optional[GeneratedTestData]:
        """Retrieve generated test data by ID."""
        return self.generated_data.get(data_id)

    async def get_test_data_content(self, data_id: str) -> Any:
        """Get the content of generated test data."""
        data = await self.get_test_data(data_id)
        if data:
            return data.content
        return None

    async def get_test_data_file_path(self, data_id: str) -> Optional[Path]:
        """Get the file path of generated test data."""
        data = await self.get_test_data(data_id)
        if data:
            return data.file_path
        return None

    async def create_custom_data(
        self,
        data_id: str,
        content: Any,
        data_format: DataFormat = DataFormat.JSON,
        metadata: Optional[Dict[str, Any]] = None
    ) -> GeneratedTestData:
        """Create custom test data with provided content."""
        # Create custom directory
        custom_dir = self.test_data_dir / "custom"
        custom_dir.mkdir(exist_ok=True)

        # Save content
        file_path = custom_dir / f"{data_id}.{data_format.value}"
        await self._save_data_to_file(content, file_path, data_format)

        # Calculate metadata
        import hashlib
        if isinstance(content, (str, bytes)):
            content_bytes = content.encode('utf-8') if isinstance(content, str) else content
        else:
            content_bytes = json.dumps(content, default=str).encode('utf-8')

        checksum = hashlib.sha256(content_bytes).hexdigest()
        size_bytes = len(content_bytes)

        generated_data = GeneratedTestData(
            data_id=data_id,
            spec=TestDataSpec(
                data_id=data_id,
                name=f"Custom Data: {data_id}",
                description="Custom test data",
                data_type=DataType.USER_DATA,
                data_format=data_format,
                category=DataCategory.MOCK
            ),
            file_path=file_path,
            content=content,
            metadata=metadata or {},
            checksum=checksum,
            size_bytes=size_bytes
        )

        self.generated_data[data_id] = generated_data
        self.cleanup_required.add(data_id)

        return generated_data

    async def load_test_data_from_file(self, file_path: Path, data_format: DataFormat) -> Any:
        """Load test data from file."""
        if not file_path.exists():
            raise FileNotFoundError(f"Test data file not found: {file_path}")

        if data_format == DataFormat.JSON:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        elif data_format == DataFormat.YAML:
            with open(file_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        elif data_format in [DataFormat.CSV, DataFormat.TEXT]:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        elif data_format == DataFormat.BINARY:
            with open(file_path, 'rb') as f:
                return f.read()
        else:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()

    async def validate_test_data(self, data_id: str) -> Dict[str, Any]:
        """Validate generated test data."""
        data = await self.get_test_data(data_id)
        if not data:
            return {"valid": False, "errors": ["Data not found"]}

        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "stats": {}
        }

        try:
            # Check file exists
            if data.file_path and not data.file_path.exists():
                validation_result["errors"].append("Data file does not exist")
                validation_result["valid"] = False

            # Validate checksum
            if data.file_path and data.file_path.exists():
                content = await self.load_test_data_from_file(data.file_path, data.spec.data_format)
                import hashlib
                if isinstance(content, (str, bytes)):
                    content_bytes = content.encode('utf-8') if isinstance(content, str) else content
                else:
                    content_bytes = json.dumps(content, default=str).encode('utf-8')

                calculated_checksum = hashlib.sha256(content_bytes).hexdigest()
                if calculated_checksum != data.checksum:
                    validation_result["errors"].append("Checksum mismatch")
                    validation_result["valid"] = False

            # Validate content structure
            if data.spec.data_format == DataFormat.JSON and isinstance(data.content, list):
                validation_result["stats"]["record_count"] = len(data.content)

                # Check schema compliance
                if data.content and data.spec.schema:
                    sample_record = data.content[0]
                    missing_fields = set(data.spec.schema.keys()) - set(sample_record.keys())
                    if missing_fields:
                        validation_result["warnings"].append(f"Missing fields in data: {missing_fields}")

        except Exception as e:
            validation_result["errors"].append(f"Validation error: {str(e)}")
            validation_result["valid"] = False

        return validation_result

    async def cleanup_test_data(self, data_ids: Optional[List[str]] = None):
        """Cleanup test data files and directories."""
        if data_ids is None:
            data_ids = list(self.cleanup_required)

        cleaned_count = 0
        for data_id in data_ids:
            data = self.generated_data.get(data_id)
            if data and data.file_path and data.file_path.exists():
                try:
                    data.file_path.unlink()
                    cleaned_count += 1
                    self.logger.debug(f"Cleaned up test data file: {data.file_path}")
                except Exception as e:
                    self.logger.warning(f"Failed to cleanup {data.file_path}: {e}")

            # Remove from tracking
            if data_id in self.generated_data:
                del self.generated_data[data_id]
            self.cleanup_required.discard(data_id)

        self.logger.info(f"Cleaned up {cleaned_count} test data files")

    async def cleanup_all_test_data(self):
        """Cleanup all test data including directories."""
        try:
            if self.test_data_dir.exists():
                shutil.rmtree(self.test_data_dir)
                self.logger.info(f"Cleaned up test data directory: {self.test_data_dir}")

            # Clear tracking
            self.generated_data.clear()
            self.cleanup_required.clear()
            self.persistent_data.clear()

        except Exception as e:
            self.logger.error(f"Failed to cleanup test data directory: {e}")

    def get_available_datasets(self) -> List[Dict[str, Any]]:
        """Get list of available test datasets."""
        return [
            {
                "dataset_id": dataset.dataset_id,
                "name": dataset.name,
                "description": dataset.description,
                "specs_count": len(dataset.specs),
                "version": dataset.version,
                "created_at": dataset.created_at.isoformat()
            }
            for dataset in self.datasets.values()
        ]

    def get_generated_data_summary(self) -> Dict[str, Any]:
        """Get summary of generated test data."""
        total_size = sum(data.size_bytes for data in self.generated_data.values())
        total_files = len(self.generated_data)

        data_by_type = {}
        for data in self.generated_data.values():
            data_type = data.spec.data_type.value
            if data_type not in data_by_type:
                data_by_type[data_type] = {"count": 0, "size_bytes": 0}
            data_by_type[data_type]["count"] += 1
            data_by_type[data_type]["size_bytes"] += data.size_bytes

        return {
            "total_files": total_files,
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "data_by_type": data_by_type,
            "cleanup_required": len(self.cleanup_required),
            "persistent_data": len(self.persistent_data)
        }


# CLI interface for data management
async def main():
    """Main entry point for test data management."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Test Data Manager")
    parser.add_argument("--action", choices=["create", "list", "validate", "cleanup"], required=True)
    parser.add_argument("--dataset", help="Dataset ID to operate on")
    parser.add_argument("--data-id", help="Specific data ID to operate on")
    parser.add_argument("--all", action="store_true", help="Apply action to all datasets/data")

    args = parser.parse_args()

    manager = TestDataManager()

    try:
        if args.action == "list":
            if args.all or not args.dataset:
                datasets = manager.get_available_datasets()
                print("Available Test Datasets:")
                for dataset in datasets:
                    print(f"  {dataset['dataset_id']}: {dataset['name']}")
                    print(f"    Specs: {dataset['specs_count']}, Version: {dataset['version']}")

                summary = manager.get_generated_data_summary()
                print(f"\nGenerated Data Summary:")
                print(f"  Total Files: {summary['total_files']}")
                print(f"  Total Size: {summary['total_size_mb']} MB")

        elif args.action == "create":
            if args.dataset:
                dataset = await manager.create_dataset(args.dataset)
                print(f"Created dataset: {dataset.name}")
            else:
                print("Dataset ID required for create action")

        elif args.action == "validate":
            if args.data_id:
                result = await manager.validate_test_data(args.data_id)
                print(f"Validation result for {args.data_id}:")
                print(f"  Valid: {result['valid']}")
                if result['errors']:
                    print(f"  Errors: {result['errors']}")
                if result['warnings']:
                    print(f"  Warnings: {result['warnings']}")
            else:
                print("Data ID required for validate action")

        elif args.action == "cleanup":
            if args.all:
                await manager.cleanup_all_test_data()
                print("Cleaned up all test data")
            elif args.data_id:
                await manager.cleanup_test_data([args.data_id])
                print(f"Cleaned up data: {args.data_id}")
            else:
                await manager.cleanup_test_data()
                print("Cleaned up temporary test data")

    except Exception as e:
        print(f"Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    import asyncio
    import sys
    sys.exit(asyncio.run(main()))