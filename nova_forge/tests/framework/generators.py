"""
AI-driven test generation and test data factory components.

Provides intelligent test case generation based on code analysis,
API specifications, and existing test patterns.
"""

import ast
import inspect
import json
import random
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Type, Union
from dataclasses import dataclass
from enum import Enum

from faker import Faker

from .core import TestMetadata, TestType, TestPriority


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
    JSON = "json"
    LIST = "list"
    DICT = "dict"


@dataclass
class FieldSpec:
    """Specification for generating test data fields."""
    name: str
    data_type: DataType
    required: bool = True
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    min_value: Optional[Union[int, float]] = None
    max_value: Optional[Union[int, float]] = None
    pattern: Optional[str] = None
    choices: Optional[List[Any]] = None
    nullable: bool = False


@dataclass
class TestDataSchema:
    """Schema for test data generation."""
    name: str
    fields: List[FieldSpec]
    relationships: Dict[str, str] = None
    constraints: List[str] = None

    def __post_init__(self):
        if self.relationships is None:
            self.relationships = {}
        if self.constraints is None:
            self.constraints = []


class TestDataFactory:
    """Factory for generating structured test data."""

    def __init__(self, locale: str = 'en_US', seed: Optional[int] = None):
        self.faker = Faker(locale)
        if seed:
            self.faker.seed_instance(seed)
            random.seed(seed)

    def generate_value(self, field_spec: FieldSpec) -> Any:
        """Generate a single value based on field specification."""
        if field_spec.nullable and random.random() < 0.1:  # 10% chance of null
            return None

        if field_spec.choices:
            return random.choice(field_spec.choices)

        data_type = field_spec.data_type

        if data_type == DataType.STRING:
            if field_spec.pattern:
                return self._generate_pattern_string(field_spec.pattern)
            min_len = field_spec.min_length or 1
            max_len = field_spec.max_length or 50
            return self.faker.text(max_nb_chars=random.randint(min_len, max_len))

        elif data_type == DataType.INTEGER:
            min_val = field_spec.min_value or 0
            max_val = field_spec.max_value or 1000
            return random.randint(int(min_val), int(max_val))

        elif data_type == DataType.FLOAT:
            min_val = field_spec.min_value or 0.0
            max_val = field_spec.max_value or 1000.0
            return random.uniform(float(min_val), float(max_val))

        elif data_type == DataType.BOOLEAN:
            return random.choice([True, False])

        elif data_type == DataType.DATE:
            return self.faker.date_between(start_date='-1y', end_date='today')

        elif data_type == DataType.DATETIME:
            return self.faker.date_time_between(start_date='-1y', end_date='now')

        elif data_type == DataType.EMAIL:
            return self.faker.email()

        elif data_type == DataType.URL:
            return self.faker.url()

        elif data_type == DataType.UUID:
            return self.faker.uuid4()

        elif data_type == DataType.JSON:
            return {
                "key1": self.faker.word(),
                "key2": self.faker.random_int(),
                "key3": self.faker.boolean()
            }

        elif data_type == DataType.LIST:
            size = random.randint(1, 5)
            return [self.faker.word() for _ in range(size)]

        elif data_type == DataType.DICT:
            size = random.randint(1, 3)
            return {f"key_{i}": self.faker.word() for i in range(size)}

        else:
            return str(self.faker.word())

    def _generate_pattern_string(self, pattern: str) -> str:
        """Generate string matching a regex pattern (simplified)."""
        # This is a simplified implementation
        # A full implementation would use a regex reverse generator
        if pattern == r'\d+':
            return str(random.randint(1000, 9999))
        elif pattern == r'[A-Z]+':
            return ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=5))
        elif pattern == r'[a-z]+':
            return self.faker.word().lower()
        else:
            return self.faker.word()

    def generate_record(self, schema: TestDataSchema) -> Dict[str, Any]:
        """Generate a single record based on schema."""
        record = {}

        for field in schema.fields:
            if field.required or random.random() > 0.2:  # 80% chance for optional fields
                record[field.name] = self.generate_value(field)

        return record

    def generate_batch(self, schema: TestDataSchema, count: int) -> List[Dict[str, Any]]:
        """Generate multiple records."""
        return [self.generate_record(schema) for _ in range(count)]

    def generate_task_data(self, count: int = 1) -> List[Dict[str, Any]]:
        """Generate test data for task entities."""
        schema = TestDataSchema(
            name="task",
            fields=[
                FieldSpec("task_id", DataType.UUID, required=True),
                FieldSpec("title", DataType.STRING, required=True, min_length=5, max_length=100),
                FieldSpec("description", DataType.STRING, required=True, min_length=10, max_length=500),
                FieldSpec("status", DataType.STRING, choices=["pending", "running", "completed", "failed"]),
                FieldSpec("priority", DataType.INTEGER, min_value=1, max_value=5),
                FieldSpec("created_at", DataType.DATETIME, required=True),
                FieldSpec("updated_at", DataType.DATETIME, required=True),
                FieldSpec("metadata", DataType.JSON, nullable=True),
                FieldSpec("capabilities", DataType.LIST, required=True),
                FieldSpec("requirements", DataType.LIST, nullable=True)
            ]
        )
        return self.generate_batch(schema, count)

    def generate_agent_data(self, count: int = 1) -> List[Dict[str, Any]]:
        """Generate test data for agent entities."""
        schema = TestDataSchema(
            name="agent",
            fields=[
                FieldSpec("agent_id", DataType.UUID, required=True),
                FieldSpec("name", DataType.STRING, required=True, min_length=3, max_length=50),
                FieldSpec("type", DataType.STRING, choices=["specialist", "orchestrator", "worker"]),
                FieldSpec("capabilities", DataType.LIST, required=True),
                FieldSpec("status", DataType.STRING, choices=["idle", "busy", "offline"]),
                FieldSpec("endpoint", DataType.URL, required=True),
                FieldSpec("max_concurrent_tasks", DataType.INTEGER, min_value=1, max_value=10),
                FieldSpec("created_at", DataType.DATETIME, required=True),
                FieldSpec("config", DataType.JSON, nullable=True)
            ]
        )
        return self.generate_batch(schema, count)

    def generate_workflow_data(self, count: int = 1) -> List[Dict[str, Any]]:
        """Generate test data for workflow entities."""
        schema = TestDataSchema(
            name="workflow",
            fields=[
                FieldSpec("workflow_id", DataType.UUID, required=True),
                FieldSpec("name", DataType.STRING, required=True, min_length=5, max_length=100),
                FieldSpec("description", DataType.STRING, min_length=10, max_length=300),
                FieldSpec("steps", DataType.LIST, required=True),
                FieldSpec("status", DataType.STRING, choices=["draft", "active", "paused", "completed"]),
                FieldSpec("created_by", DataType.STRING, required=True),
                FieldSpec("created_at", DataType.DATETIME, required=True),
                FieldSpec("config", DataType.JSON, nullable=True)
            ]
        )
        return self.generate_batch(schema, count)


class CodeAnalyzer:
    """Analyzes code to extract test generation insights."""

    def __init__(self):
        self.function_signatures: Dict[str, Dict] = {}
        self.class_methods: Dict[str, List[str]] = {}
        self.api_endpoints: List[Dict] = []

    def analyze_file(self, filepath: Path) -> Dict[str, Any]:
        """Analyze a Python file for test generation opportunities."""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        tree = ast.parse(content)
        analysis = {
            'functions': [],
            'classes': [],
            'api_endpoints': [],
            'imports': []
        }

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                func_info = self._analyze_function(node)
                analysis['functions'].append(func_info)

            elif isinstance(node, ast.ClassDef):
                class_info = self._analyze_class(node)
                analysis['classes'].append(class_info)

            elif isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
                import_info = self._analyze_import(node)
                analysis['imports'].append(import_info)

        return analysis

    def _analyze_function(self, node: ast.FunctionDef) -> Dict[str, Any]:
        """Analyze a function definition."""
        return {
            'name': node.name,
            'args': [arg.arg for arg in node.args.args],
            'returns': self._get_return_annotation(node),
            'decorators': [self._get_decorator_name(d) for d in node.decorator_list],
            'docstring': ast.get_docstring(node),
            'line_number': node.lineno,
            'complexity': self._calculate_complexity(node)
        }

    def _analyze_class(self, node: ast.ClassDef) -> Dict[str, Any]:
        """Analyze a class definition."""
        methods = []
        for item in node.body:
            if isinstance(item, ast.FunctionDef):
                methods.append(self._analyze_function(item))

        return {
            'name': node.name,
            'methods': methods,
            'bases': [self._get_base_name(base) for base in node.bases],
            'decorators': [self._get_decorator_name(d) for d in node.decorator_list],
            'docstring': ast.get_docstring(node),
            'line_number': node.lineno
        }

    def _analyze_import(self, node: Union[ast.Import, ast.ImportFrom]) -> Dict[str, Any]:
        """Analyze import statements."""
        if isinstance(node, ast.Import):
            return {
                'type': 'import',
                'names': [alias.name for alias in node.names]
            }
        else:
            return {
                'type': 'from_import',
                'module': node.module,
                'names': [alias.name for alias in node.names]
            }

    def _get_return_annotation(self, node: ast.FunctionDef) -> Optional[str]:
        """Get return type annotation."""
        if node.returns:
            return ast.unparse(node.returns)
        return None

    def _get_decorator_name(self, decorator) -> str:
        """Get decorator name."""
        if isinstance(decorator, ast.Name):
            return decorator.id
        elif isinstance(decorator, ast.Attribute):
            return ast.unparse(decorator)
        else:
            return str(decorator)

    def _get_base_name(self, base) -> str:
        """Get base class name."""
        if isinstance(base, ast.Name):
            return base.id
        else:
            return ast.unparse(base)

    def _calculate_complexity(self, node: ast.FunctionDef) -> int:
        """Calculate cyclomatic complexity (simplified)."""
        complexity = 1  # Base complexity
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        return complexity


class AITestGenerator:
    """AI-driven test case generator."""

    def __init__(self, data_factory: TestDataFactory = None):
        self.data_factory = data_factory or TestDataFactory()
        self.analyzer = CodeAnalyzer()
        self.test_patterns = self._load_test_patterns()

    def _load_test_patterns(self) -> Dict[str, Any]:
        """Load common test patterns and templates."""
        return {
            'unit_test_template': '''
def test_{function_name}_{scenario}({fixtures}):
    """Test {function_name} with {scenario}."""
    # Arrange
    {arrange_code}

    # Act
    result = {function_call}

    # Assert
    {assert_code}
''',
            'api_test_template': '''
@pytest.mark.asyncio
async def test_{endpoint_name}_{method}_{scenario}(client):
    """Test {endpoint} {method} endpoint with {scenario}."""
    # Arrange
    {arrange_code}

    # Act
    response = await client.{method_lower}("{endpoint}", {request_data})

    # Assert
    assert response.status_code == {expected_status}
    {assert_code}
''',
            'integration_test_template': '''
@pytest.mark.integration
@pytest.mark.asyncio
async def test_{feature_name}_integration({fixtures}):
    """Integration test for {feature_name}."""
    # Arrange
    {arrange_code}

    # Act
    {action_code}

    # Assert
    {assert_code}
'''
        }

    def generate_unit_tests(self,
                           function_info: Dict[str, Any],
                           test_scenarios: List[str] = None) -> List[str]:
        """Generate unit tests for a function."""
        if test_scenarios is None:
            test_scenarios = ["happy_path", "edge_cases", "error_conditions"]

        tests = []
        function_name = function_info['name']

        for scenario in test_scenarios:
            test_code = self._generate_unit_test(function_info, scenario)
            tests.append(test_code)

        return tests

    def _generate_unit_test(self, function_info: Dict[str, Any], scenario: str) -> str:
        """Generate a single unit test."""
        function_name = function_info['name']
        args = function_info['args']

        # Generate test data based on scenario
        if scenario == "happy_path":
            arrange_code = self._generate_happy_path_arrange(args)
            assert_code = "assert result is not None"
        elif scenario == "edge_cases":
            arrange_code = self._generate_edge_case_arrange(args)
            assert_code = "assert result is not None  # Verify edge case handling"
        elif scenario == "error_conditions":
            arrange_code = self._generate_error_arrange(args)
            assert_code = "# Verify error is handled appropriately"
        else:
            arrange_code = self._generate_default_arrange(args)
            assert_code = "assert result is not None"

        function_call = f"{function_name}({', '.join(args)})"

        template = self.test_patterns['unit_test_template']
        return template.format(
            function_name=function_name,
            scenario=scenario,
            fixtures=", ".join(args) if args else "",
            arrange_code=arrange_code,
            function_call=function_call,
            assert_code=assert_code
        )

    def _generate_happy_path_arrange(self, args: List[str]) -> str:
        """Generate happy path test data arrangement."""
        arrange_lines = []
        for arg in args:
            if 'id' in arg.lower():
                arrange_lines.append(f'    {arg} = "{self.data_factory.faker.uuid4()}"')
            elif 'name' in arg.lower():
                arrange_lines.append(f'    {arg} = "{self.data_factory.faker.name()}"')
            elif 'email' in arg.lower():
                arrange_lines.append(f'    {arg} = "{self.data_factory.faker.email()}"')
            else:
                arrange_lines.append(f'    {arg} = "test_value"')

        return '\n'.join(arrange_lines)

    def _generate_edge_case_arrange(self, args: List[str]) -> str:
        """Generate edge case test data."""
        arrange_lines = []
        for arg in args:
            arrange_lines.append(f'    {arg} = ""  # Edge case: empty value')

        return '\n'.join(arrange_lines)

    def _generate_error_arrange(self, args: List[str]) -> str:
        """Generate error condition test data."""
        arrange_lines = []
        for arg in args:
            arrange_lines.append(f'    {arg} = None  # Error case: None value')

        return '\n'.join(arrange_lines)

    def _generate_default_arrange(self, args: List[str]) -> str:
        """Generate default test data."""
        arrange_lines = []
        for i, arg in enumerate(args):
            arrange_lines.append(f'    {arg} = "default_value_{i}"')

        return '\n'.join(arrange_lines)

    def generate_api_tests(self, endpoint_info: Dict[str, Any]) -> List[str]:
        """Generate API tests for an endpoint."""
        tests = []
        endpoint = endpoint_info.get('path', '/test')
        methods = endpoint_info.get('methods', ['GET'])

        for method in methods:
            scenarios = self._get_api_scenarios(method)
            for scenario in scenarios:
                test_code = self._generate_api_test(endpoint, method, scenario)
                tests.append(test_code)

        return tests

    def _get_api_scenarios(self, method: str) -> List[str]:
        """Get test scenarios for API method."""
        base_scenarios = ["success", "validation_error", "not_found"]

        if method.upper() in ['POST', 'PUT']:
            base_scenarios.extend(["invalid_payload", "duplicate_resource"])

        if method.upper() == 'DELETE':
            base_scenarios.append("already_deleted")

        return base_scenarios

    def _generate_api_test(self, endpoint: str, method: str, scenario: str) -> str:
        """Generate a single API test."""
        endpoint_name = endpoint.replace('/', '_').replace('{', '').replace('}', '')
        method_lower = method.lower()

        if scenario == "success":
            arrange_code = "test_data = {'name': 'test'}"
            request_data = "json=test_data" if method.upper() in ['POST', 'PUT'] else ""
            expected_status = "200"
            assert_code = "assert 'id' in response.json()"
        elif scenario == "validation_error":
            arrange_code = "invalid_data = {}"
            request_data = "json=invalid_data" if method.upper() in ['POST', 'PUT'] else ""
            expected_status = "422"
            assert_code = "assert 'detail' in response.json()"
        else:
            arrange_code = "# Default test setup"
            request_data = ""
            expected_status = "404"
            assert_code = "# Verify response structure"

        template = self.test_patterns['api_test_template']
        return template.format(
            endpoint_name=endpoint_name,
            method=method.upper(),
            scenario=scenario,
            endpoint=endpoint,
            method_lower=method_lower,
            arrange_code=arrange_code,
            request_data=request_data,
            expected_status=expected_status,
            assert_code=assert_code
        )

    def generate_property_based_tests(self, function_info: Dict[str, Any]) -> List[str]:
        """Generate property-based tests using hypothesis-style patterns."""
        # This would integrate with hypothesis library
        # For now, return placeholder
        return [
            f"# Property-based test for {function_info['name']} would go here",
            "# @given(st.text(), st.integers())",
            f"# def test_{function_info['name']}_property(text_input, int_input):",
            "#     # Property: function should handle any valid input",
            "#     pass"
        ]

    def analyze_and_generate(self, filepath: Path) -> Dict[str, List[str]]:
        """Analyze a file and generate comprehensive tests."""
        analysis = self.analyzer.analyze_file(filepath)
        generated_tests = {
            'unit_tests': [],
            'api_tests': [],
            'property_tests': []
        }

        # Generate unit tests for functions
        for func_info in analysis['functions']:
            unit_tests = self.generate_unit_tests(func_info)
            generated_tests['unit_tests'].extend(unit_tests)

            # Generate property-based tests
            property_tests = self.generate_property_based_tests(func_info)
            generated_tests['property_tests'].extend(property_tests)

        # Generate API tests if FastAPI decorators detected
        for func_info in analysis['functions']:
            if any('app.' in dec for dec in func_info['decorators']):
                # This is likely an API endpoint
                endpoint_info = {
                    'path': f"/{func_info['name']}",
                    'methods': ['GET', 'POST']  # Simplified detection
                }
                api_tests = self.generate_api_tests(endpoint_info)
                generated_tests['api_tests'].extend(api_tests)

        return generated_tests

    def suggest_missing_tests(self,
                             existing_tests: List[str],
                             code_analysis: Dict[str, Any]) -> List[str]:
        """Suggest missing test cases based on code coverage analysis."""
        suggestions = []

        # Analyze existing test patterns
        covered_functions = set()
        for test in existing_tests:
            # Extract function names being tested (simplified)
            matches = re.findall(r'test_(\w+)', test)
            covered_functions.update(matches)

        # Find uncovered functions
        all_functions = {func['name'] for func in code_analysis.get('functions', [])}
        uncovered_functions = all_functions - covered_functions

        for func_name in uncovered_functions:
            suggestions.append(f"Missing tests for function: {func_name}")

        # Suggest additional test scenarios
        suggestions.extend([
            "Consider adding performance tests for critical paths",
            "Add integration tests for external dependencies",
            "Include error boundary tests for exception handling",
            "Add security tests for input validation"
        ])

        return suggestions