"""
Test Generator for Nova Forge

Automated test generation for API contracts including unit tests,
integration tests, and contract validation tests.
"""

import json
import logging
import random
import string
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class TestType(Enum):
    """Types of tests to generate."""
    UNIT = "unit"
    INTEGRATION = "integration"
    CONTRACT = "contract"
    LOAD = "load"
    SECURITY = "security"


class TestFramework(Enum):
    """Supported test frameworks."""
    PYTEST = "pytest"
    UNITTEST = "unittest"
    JEST = "jest"
    POSTMAN = "postman"


@dataclass
class TestConfig:
    """Configuration for test generation."""
    framework: TestFramework = TestFramework.PYTEST
    include_fixtures: bool = True
    include_mocks: bool = True
    include_examples: bool = True
    generate_negative_tests: bool = True
    test_data_size: str = "medium"  # small, medium, large
    coverage_target: float = 0.8
    output_format: str = "python"  # python, javascript, json


@dataclass
class TestCase:
    """Represents a generated test case."""
    name: str
    description: str
    test_type: TestType
    method: str
    endpoint: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    body: Optional[Any] = None
    expected_status: int = 200
    expected_response: Optional[Any] = None
    assertions: List[str] = field(default_factory=list)
    setup: List[str] = field(default_factory=list)
    teardown: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)


class TestGenerator:
    """
    Automated test generator for API contracts.

    Features:
    - Contract-based test generation
    - Multiple test framework support
    - Positive and negative test cases
    - Data generation and fixtures
    - Mock and stub generation
    """

    def __init__(self, config: Optional[TestConfig] = None):
        self.config = config or TestConfig()
        self.test_cases: List[TestCase] = []
        self.fixtures: Dict[str, Any] = {}
        self.mocks: Dict[str, Any] = {}

        logger.info("Test generator initialized")

    async def generate_from_openapi(
        self,
        openapi_spec: Dict[str, Any],
        output_dir: Union[str, Path]
    ) -> List[Path]:
        """
        Generate tests from OpenAPI specification.

        Args:
            openapi_spec: OpenAPI specification
            output_dir: Output directory for test files

        Returns:
            List of generated test file paths
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        generated_files = []

        try:
            # Extract test cases from OpenAPI spec
            await self._extract_test_cases_from_openapi(openapi_spec)

            # Generate fixtures and mocks
            if self.config.include_fixtures:
                await self._generate_fixtures(openapi_spec)

            if self.config.include_mocks:
                await self._generate_mocks(openapi_spec)

            # Generate test files
            if self.config.framework == TestFramework.PYTEST:
                generated_files.extend(await self._generate_pytest_files(output_dir))
            elif self.config.framework == TestFramework.UNITTEST:
                generated_files.extend(await self._generate_unittest_files(output_dir))
            elif self.config.framework == TestFramework.JEST:
                generated_files.extend(await self._generate_jest_files(output_dir))
            elif self.config.framework == TestFramework.POSTMAN:
                generated_files.extend(await self._generate_postman_collection(output_dir))

            # Generate additional files
            generated_files.extend(await self._generate_supporting_files(output_dir))

            logger.info(f"Generated {len(generated_files)} test files")
            return generated_files

        except Exception as e:
            logger.error(f"Test generation failed: {e}")
            raise

    async def _extract_test_cases_from_openapi(self, spec: Dict[str, Any]) -> None:
        """Extract test cases from OpenAPI specification."""
        paths = spec.get("paths", {})

        for path, path_item in paths.items():
            for method, operation in path_item.items():
                if method.lower() not in ['get', 'post', 'put', 'delete', 'patch']:
                    continue

                # Generate positive test case
                positive_test = await self._create_positive_test_case(
                    path, method, operation
                )
                self.test_cases.append(positive_test)

                # Generate negative test cases if requested
                if self.config.generate_negative_tests:
                    negative_tests = await self._create_negative_test_cases(
                        path, method, operation
                    )
                    self.test_cases.extend(negative_tests)

    async def _create_positive_test_case(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any]
    ) -> TestCase:
        """Create a positive test case for an operation."""
        operation_id = operation.get("operationId", f"{method}_{path.replace('/', '_')}")
        summary = operation.get("summary", f"{method.upper()} {path}")

        test_case = TestCase(
            name=f"test_{operation_id}_success",
            description=f"Test successful {summary}",
            test_type=TestType.INTEGRATION,
            method=method.upper(),
            endpoint=path,
            expected_status=200
        )

        # Generate test parameters
        parameters = operation.get("parameters", [])
        for param in parameters:
            if param.get("required", False):
                test_case.parameters[param["name"]] = self._generate_parameter_value(param)

        # Generate request body if needed
        if "requestBody" in operation:
            test_case.body = self._generate_request_body(operation["requestBody"])

        # Generate response expectations
        responses = operation.get("responses", {})
        success_response = responses.get("200") or responses.get("201")
        if success_response:
            test_case.expected_response = self._generate_expected_response(success_response)

        # Add assertions
        test_case.assertions.extend([
            f"assert response.status_code == {test_case.expected_status}",
            "assert response.headers.get('content-type', '').startswith('application/json')"
        ])

        if test_case.expected_response:
            test_case.assertions.append("assert response.json() is not None")

        return test_case

    async def _create_negative_test_cases(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any]
    ) -> List[TestCase]:
        """Create negative test cases for an operation."""
        negative_tests = []

        # Test with missing required parameters
        parameters = operation.get("parameters", [])
        required_params = [p for p in parameters if p.get("required", False)]

        for param in required_params:
            test_case = TestCase(
                name=f"test_{operation.get('operationId', method)}_{param['name']}_missing",
                description=f"Test {method.upper()} {path} with missing {param['name']}",
                test_type=TestType.INTEGRATION,
                method=method.upper(),
                endpoint=path,
                expected_status=400
            )

            # Include all other required parameters
            for other_param in required_params:
                if other_param["name"] != param["name"]:
                    test_case.parameters[other_param["name"]] = self._generate_parameter_value(other_param)

            test_case.assertions.append("assert response.status_code == 400")
            negative_tests.append(test_case)

        # Test with invalid parameter types
        for param in parameters:
            if param.get("schema", {}).get("type") == "integer":
                test_case = TestCase(
                    name=f"test_{operation.get('operationId', method)}_{param['name']}_invalid_type",
                    description=f"Test {method.upper()} {path} with invalid {param['name']} type",
                    test_type=TestType.INTEGRATION,
                    method=method.upper(),
                    endpoint=path,
                    expected_status=400
                )

                # Set invalid value (string instead of integer)
                test_case.parameters[param["name"]] = "invalid_integer"

                # Include other required parameters
                for other_param in required_params:
                    if other_param["name"] != param["name"]:
                        test_case.parameters[other_param["name"]] = self._generate_parameter_value(other_param)

                test_case.assertions.append("assert response.status_code == 400")
                negative_tests.append(test_case)

        # Test unauthorized access (if security is defined)
        if "security" in operation or "security" in operation.get("responses", {}):
            test_case = TestCase(
                name=f"test_{operation.get('operationId', method)}_unauthorized",
                description=f"Test {method.upper()} {path} without authentication",
                test_type=TestType.SECURITY,
                method=method.upper(),
                endpoint=path,
                expected_status=401
            )

            test_case.assertions.append("assert response.status_code == 401")
            negative_tests.append(test_case)

        return negative_tests

    def _generate_parameter_value(self, param: Dict[str, Any]) -> Any:
        """Generate a valid value for a parameter."""
        schema = param.get("schema", {})
        param_type = schema.get("type", "string")

        if param_type == "string":
            if schema.get("format") == "email":
                return "test@example.com"
            elif schema.get("format") == "date":
                return "2023-01-01"
            elif schema.get("format") == "date-time":
                return "2023-01-01T00:00:00Z"
            elif "enum" in schema:
                return random.choice(schema["enum"])
            else:
                return "test_value"

        elif param_type == "integer":
            minimum = schema.get("minimum", 1)
            maximum = schema.get("maximum", 100)
            return random.randint(minimum, maximum)

        elif param_type == "number":
            minimum = schema.get("minimum", 1.0)
            maximum = schema.get("maximum", 100.0)
            return round(random.uniform(minimum, maximum), 2)

        elif param_type == "boolean":
            return random.choice([True, False])

        elif param_type == "array":
            items_schema = schema.get("items", {})
            item_value = self._generate_value_from_schema(items_schema)
            return [item_value]

        return "test_value"

    def _generate_request_body(self, request_body: Dict[str, Any]) -> Any:
        """Generate request body from OpenAPI specification."""
        content = request_body.get("content", {})

        # Look for JSON content
        json_content = content.get("application/json")
        if json_content and "schema" in json_content:
            return self._generate_value_from_schema(json_content["schema"])

        # Look for form data
        form_content = content.get("application/x-www-form-urlencoded")
        if form_content and "schema" in form_content:
            return self._generate_value_from_schema(form_content["schema"])

        return {}

    def _generate_expected_response(self, response: Dict[str, Any]) -> Any:
        """Generate expected response from response specification."""
        content = response.get("content", {})

        json_content = content.get("application/json")
        if json_content and "schema" in json_content:
            return self._generate_value_from_schema(json_content["schema"])

        return None

    def _generate_value_from_schema(self, schema: Dict[str, Any]) -> Any:
        """Generate a value from a JSON schema."""
        schema_type = schema.get("type")

        if schema_type == "object":
            obj = {}
            properties = schema.get("properties", {})
            required = schema.get("required", [])

            for prop_name, prop_schema in properties.items():
                if prop_name in required or random.choice([True, False]):
                    obj[prop_name] = self._generate_value_from_schema(prop_schema)

            return obj

        elif schema_type == "array":
            items_schema = schema.get("items", {})
            array_length = random.randint(1, 3)
            return [self._generate_value_from_schema(items_schema) for _ in range(array_length)]

        elif schema_type == "string":
            if "enum" in schema:
                return random.choice(schema["enum"])
            elif schema.get("format") == "email":
                return f"test{random.randint(1, 999)}@example.com"
            elif schema.get("format") == "date":
                return (datetime.now() - timedelta(days=random.randint(0, 365))).strftime("%Y-%m-%d")
            elif schema.get("format") == "date-time":
                return (datetime.now() - timedelta(hours=random.randint(0, 8760))).isoformat()
            else:
                return f"test_{''.join(random.choices(string.ascii_lowercase, k=5))}"

        elif schema_type == "integer":
            minimum = schema.get("minimum", 1)
            maximum = schema.get("maximum", 1000)
            return random.randint(minimum, maximum)

        elif schema_type == "number":
            minimum = schema.get("minimum", 1.0)
            maximum = schema.get("maximum", 1000.0)
            return round(random.uniform(minimum, maximum), 2)

        elif schema_type == "boolean":
            return random.choice([True, False])

        return None

    async def _generate_fixtures(self, spec: Dict[str, Any]) -> None:
        """Generate test fixtures from OpenAPI specification."""
        components = spec.get("components", {})
        schemas = components.get("schemas", {})

        for schema_name, schema in schemas.items():
            fixture_data = self._generate_value_from_schema(schema)
            self.fixtures[f"{schema_name.lower()}_fixture"] = fixture_data

    async def _generate_mocks(self, spec: Dict[str, Any]) -> None:
        """Generate mock objects and responses."""
        paths = spec.get("paths", {})

        for path, path_item in paths.items():
            for method, operation in path_item.items():
                if method.lower() not in ['get', 'post', 'put', 'delete', 'patch']:
                    continue

                responses = operation.get("responses", {})
                for status_code, response in responses.items():
                    mock_name = f"mock_{method}_{path.replace('/', '_').replace('{', '').replace('}', '')}_{status_code}"
                    mock_response = self._generate_expected_response(response)
                    self.mocks[mock_name] = {
                        "status_code": int(status_code),
                        "response": mock_response
                    }

    async def _generate_pytest_files(self, output_dir: Path) -> List[Path]:
        """Generate pytest test files."""
        generated_files = []

        # Group test cases by endpoint
        endpoint_groups = {}
        for test_case in self.test_cases:
            key = test_case.endpoint.replace('/', '_').replace('{', '').replace('}', '')
            if key not in endpoint_groups:
                endpoint_groups[key] = []
            endpoint_groups[key].append(test_case)

        # Generate test file for each endpoint group
        for endpoint_key, test_cases in endpoint_groups.items():
            file_path = output_dir / f"test_{endpoint_key}.py"
            content = self._generate_pytest_file_content(test_cases)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            generated_files.append(file_path)

        # Generate conftest.py with fixtures
        if self.fixtures:
            conftest_path = output_dir / "conftest.py"
            conftest_content = self._generate_conftest_content()

            with open(conftest_path, 'w', encoding='utf-8') as f:
                f.write(conftest_content)

            generated_files.append(conftest_path)

        return generated_files

    def _generate_pytest_file_content(self, test_cases: List[TestCase]) -> str:
        """Generate content for a pytest test file."""
        imports = [
            "import pytest",
            "import requests",
            "import json"
        ]

        if any(tc.test_type == TestType.SECURITY for tc in test_cases):
            imports.append("from unittest.mock import Mock, patch")

        content = "\n".join(imports) + "\n\n"

        # Add base URL configuration
        content += """
BASE_URL = "http://localhost:8000"  # Configure as needed

"""

        # Generate test functions
        for test_case in test_cases:
            content += self._generate_pytest_function(test_case) + "\n\n"

        return content

    def _generate_pytest_function(self, test_case: TestCase) -> str:
        """Generate a pytest test function."""
        function_lines = [
            f"def {test_case.name}():",
            f'    """',
            f'    {test_case.description}',
            f'    """'
        ]

        # Add setup code
        for setup_line in test_case.setup:
            function_lines.append(f"    {setup_line}")

        # Build request
        url = f"BASE_URL + \"{test_case.endpoint}\""

        # Replace path parameters
        for param_name, param_value in test_case.parameters.items():
            if f"{{{param_name}}}" in test_case.endpoint:
                url = url.replace(f"{{{param_name}}}", f"{param_value}")

        # Build request call
        request_args = [f"url={url}"]

        if test_case.parameters and not any(f"{{{p}}}" in test_case.endpoint for p in test_case.parameters.keys()):
            request_args.append(f"params={test_case.parameters}")

        if test_case.headers:
            request_args.append(f"headers={test_case.headers}")

        if test_case.body is not None:
            request_args.append(f"json={json.dumps(test_case.body)}")

        function_lines.append("")
        function_lines.append(f"    response = requests.{test_case.method.lower()}(")
        function_lines.append(f"        {', '.join(request_args)}")
        function_lines.append("    )")
        function_lines.append("")

        # Add assertions
        for assertion in test_case.assertions:
            function_lines.append(f"    {assertion}")

        # Add teardown code
        for teardown_line in test_case.teardown:
            function_lines.append(f"    {teardown_line}")

        return "\n".join(function_lines)

    def _generate_conftest_content(self) -> str:
        """Generate conftest.py content with fixtures."""
        content = "import pytest\nimport json\n\n"

        for fixture_name, fixture_data in self.fixtures.items():
            content += f"@pytest.fixture\n"
            content += f"def {fixture_name}():\n"
            content += f"    return {json.dumps(fixture_data, indent=4)}\n\n"

        return content

    async def _generate_unittest_files(self, output_dir: Path) -> List[Path]:
        """Generate unittest test files."""
        # Similar to pytest but with unittest syntax
        # Implementation would follow unittest patterns
        generated_files = []
        # ... implementation
        return generated_files

    async def _generate_jest_files(self, output_dir: Path) -> List[Path]:
        """Generate Jest test files for JavaScript/TypeScript."""
        # Implementation for Jest test generation
        generated_files = []
        # ... implementation
        return generated_files

    async def _generate_postman_collection(self, output_dir: Path) -> List[Path]:
        """Generate Postman collection from test cases."""
        collection = {
            "info": {
                "name": "Generated API Tests",
                "description": "Auto-generated test collection",
                "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
            },
            "item": []
        }

        for test_case in self.test_cases:
            request_item = {
                "name": test_case.name,
                "request": {
                    "method": test_case.method,
                    "header": [
                        {"key": k, "value": v} for k, v in test_case.headers.items()
                    ],
                    "url": {
                        "raw": f"{{{{base_url}}}}{test_case.endpoint}",
                        "host": ["{{base_url}}"],
                        "path": test_case.endpoint.strip("/").split("/")
                    }
                },
                "event": [
                    {
                        "listen": "test",
                        "script": {
                            "exec": [
                                f"pm.test('Status code is {test_case.expected_status}', function () {{",
                                f"    pm.response.to.have.status({test_case.expected_status});",
                                "});"
                            ]
                        }
                    }
                ]
            }

            if test_case.parameters:
                request_item["request"]["url"]["query"] = [
                    {"key": k, "value": str(v)} for k, v in test_case.parameters.items()
                ]

            if test_case.body is not None:
                request_item["request"]["body"] = {
                    "mode": "raw",
                    "raw": json.dumps(test_case.body),
                    "options": {
                        "raw": {
                            "language": "json"
                        }
                    }
                }

            collection["item"].append(request_item)

        # Save collection
        collection_path = output_dir / "api_tests.postman_collection.json"
        with open(collection_path, 'w', encoding='utf-8') as f:
            json.dump(collection, f, indent=2)

        return [collection_path]

    async def _generate_supporting_files(self, output_dir: Path) -> List[Path]:
        """Generate supporting files like README, requirements, etc."""
        generated_files = []

        # Generate README
        readme_path = output_dir / "README.md"
        readme_content = self._generate_readme_content()

        with open(readme_path, 'w', encoding='utf-8') as f:
            f.write(readme_content)

        generated_files.append(readme_path)

        # Generate requirements.txt for Python tests
        if self.config.framework in [TestFramework.PYTEST, TestFramework.UNITTEST]:
            requirements_path = output_dir / "requirements.txt"
            requirements_content = self._generate_requirements_content()

            with open(requirements_path, 'w', encoding='utf-8') as f:
                f.write(requirements_content)

            generated_files.append(requirements_path)

        return generated_files

    def _generate_readme_content(self) -> str:
        """Generate README content for test suite."""
        return f"""# Generated API Tests

This test suite was automatically generated from an OpenAPI specification.

## Framework

- **Test Framework**: {self.config.framework.value}
- **Total Test Cases**: {len(self.test_cases)}
- **Test Types**: {', '.join(set(tc.test_type.value for tc in self.test_cases))}

## Running Tests

### Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Configure base URL in test files if needed

### Execution

```bash
# Run all tests
{self._get_test_run_command()}

# Run specific test file
{self._get_specific_test_command()}
```

## Test Structure

- **Positive Tests**: Verify expected successful operations
- **Negative Tests**: Verify proper error handling
- **Security Tests**: Verify authentication and authorization

## Configuration

Update the `BASE_URL` variable in test files to match your API endpoint.

## Generated Files

{self._list_generated_file_types()}
"""

    def _get_test_run_command(self) -> str:
        """Get command to run all tests."""
        if self.config.framework == TestFramework.PYTEST:
            return "pytest"
        elif self.config.framework == TestFramework.UNITTEST:
            return "python -m unittest discover"
        return "# See framework documentation"

    def _get_specific_test_command(self) -> str:
        """Get command to run specific test."""
        if self.config.framework == TestFramework.PYTEST:
            return "pytest test_specific_file.py"
        elif self.config.framework == TestFramework.UNITTEST:
            return "python -m unittest test_specific_file.TestClass.test_method"
        return "# See framework documentation"

    def _list_generated_file_types(self) -> str:
        """List types of files that will be generated."""
        file_types = ["- Test files with positive and negative test cases"]

        if self.config.include_fixtures:
            file_types.append("- Fixture files with test data")

        if self.config.include_mocks:
            file_types.append("- Mock configuration files")

        file_types.extend([
            "- Requirements/dependencies file",
            "- Documentation (this README)"
        ])

        return "\n".join(file_types)

    def _generate_requirements_content(self) -> str:
        """Generate requirements.txt content."""
        requirements = []

        if self.config.framework == TestFramework.PYTEST:
            requirements.extend([
                "pytest>=7.0.0",
                "requests>=2.28.0",
                "pytest-html>=3.1.0",
                "pytest-cov>=4.0.0"
            ])
        elif self.config.framework == TestFramework.UNITTEST:
            requirements.extend([
                "requests>=2.28.0"
            ])

        if self.config.include_mocks:
            requirements.append("responses>=0.22.0")

        return "\n".join(requirements)

    def get_test_statistics(self) -> Dict[str, Any]:
        """Get statistics about generated tests."""
        stats = {
            "total_tests": len(self.test_cases),
            "test_types": {},
            "methods": {},
            "endpoints": set(),
            "expected_status_codes": {}
        }

        for test_case in self.test_cases:
            # Count by test type
            test_type = test_case.test_type.value
            stats["test_types"][test_type] = stats["test_types"].get(test_type, 0) + 1

            # Count by HTTP method
            method = test_case.method
            stats["methods"][method] = stats["methods"].get(method, 0) + 1

            # Track endpoints
            stats["endpoints"].add(test_case.endpoint)

            # Count expected status codes
            status = test_case.expected_status
            stats["expected_status_codes"][status] = stats["expected_status_codes"].get(status, 0) + 1

        stats["unique_endpoints"] = len(stats["endpoints"])
        stats["endpoints"] = list(stats["endpoints"])

        return stats