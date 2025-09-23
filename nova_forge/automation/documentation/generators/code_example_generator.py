"""
Code example generator for Nova Forge API documentation.
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import aiohttp
from jinja2 import Environment, FileSystemLoader

from ..config.documentation_config import DocumentationConfig


class CodeExampleGenerator:
    """
    Generates comprehensive code examples for Nova Forge APIs.

    Features:
    - Multi-language code generation (Python, JavaScript, cURL)
    - Live testing of generated examples
    - Authentication handling
    - Error case demonstrations
    - Interactive example testing
    """

    def __init__(self, config: DocumentationConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self._session: Optional[aiohttp.ClientSession] = None
        self._template_env: Optional[Environment] = None
        self._generated_examples: Dict[str, List[Dict[str, Any]]] = {}
        self._test_results: Dict[str, Dict[str, Any]] = {}

    async def __aenter__(self):
        """Async context manager entry."""
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30.0)
        )
        self._setup_template_environment()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._session:
            await self._session.close()

    def _setup_template_environment(self):
        """Setup Jinja2 template environment for code generation."""
        template_dir = self.config.template_dir / "code_examples"
        template_dir.mkdir(parents=True, exist_ok=True)

        # Create default templates if they don't exist
        self._create_default_templates(template_dir)

        self._template_env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            trim_blocks=True,
            lstrip_blocks=True
        )

    def _create_default_templates(self, template_dir: Path):
        """Create default code example templates."""
        templates = {
            "python_request.j2": '''import requests
import json

# {{ operation_description }}
url = "{{ base_url }}{{ path }}"

{% if headers %}
headers = {
    {% for key, value in headers.items() %}
    "{{ key }}": "{{ value }}",
    {% endfor %}
}
{% endif %}

{% if request_body %}
data = {{ request_body | tojson }}
{% endif %}

{% if method == "GET" %}
response = requests.get(url{% if headers %}, headers=headers{% endif %}{% if query_params %}, params={{ query_params | tojson }}{% endif %})
{% elif method == "POST" %}
response = requests.post(url{% if headers %}, headers=headers{% endif %}{% if request_body %}, json=data{% endif %})
{% elif method == "PUT" %}
response = requests.put(url{% if headers %}, headers=headers{% endif %}{% if request_body %}, json=data{% endif %})
{% elif method == "DELETE" %}
response = requests.delete(url{% if headers %}, headers=headers{% endif %})
{% endif %}

print(f"Status Code: {response.status_code}")
print(f"Response: {response.json()}")''',

            "javascript_fetch.j2": '''// {{ operation_description }}
const url = "{{ base_url }}{{ path }}";

{% if headers or request_body %}
const options = {
    method: "{{ method }}",
    {% if headers %}
    headers: {
        {% for key, value in headers.items() %}
        "{{ key }}": "{{ value }}",
        {% endfor %}
    },
    {% endif %}
    {% if request_body %}
    body: JSON.stringify({{ request_body | tojson }})
    {% endif %}
};
{% endif %}

fetch(url{% if headers or request_body %}, options{% endif %})
    .then(response => {
        console.log(`Status: ${response.status}`);
        return response.json();
    })
    .then(data => {
        console.log("Response:", data);
    })
    .catch(error => {
        console.error("Error:", error);
    });''',

            "curl_command.j2": '''# {{ operation_description }}
curl -X {{ method }} "{{ base_url }}{{ path }}{% if query_params %}?{% for key, value in query_params.items() %}{{ key }}={{ value }}{% if not loop.last %}&{% endif %}{% endfor %}{% endif %}" \\
{% if headers %}
{% for key, value in headers.items() %}
  -H "{{ key }}: {{ value }}" \\
{% endfor %}
{% endif %}
{% if request_body %}
  -d '{{ request_body | tojson }}' \\
{% endif %}
  -w "\\nStatus Code: %{http_code}\\n"'''
        }

        for filename, template_content in templates.items():
            template_path = template_dir / filename
            if not template_path.exists():
                template_path.write_text(template_content)

    async def generate_examples_for_operation(
        self,
        service_name: str,
        path: str,
        method: str,
        operation: Dict[str, Any],
        base_url: str
    ) -> List[Dict[str, Any]]:
        """Generate code examples for a single API operation."""
        examples = []

        operation_id = operation.get('operationId', f"{method}_{path.replace('/', '_')}")
        operation_description = operation.get('summary', operation.get('description', f"{method} {path}"))

        # Extract parameters
        path_params = {}
        query_params = {}
        headers = {"Content-Type": "application/json"}

        if 'parameters' in operation:
            for param in operation['parameters']:
                param_name = param.get('name')
                param_in = param.get('in')
                example_value = self._get_parameter_example(param)

                if param_in == 'path':
                    path_params[param_name] = example_value
                elif param_in == 'query':
                    query_params[param_name] = example_value
                elif param_in == 'header':
                    headers[param_name] = example_value

        # Replace path parameters in the path
        formatted_path = path
        for param_name, param_value in path_params.items():
            formatted_path = formatted_path.replace(f"{{{param_name}}}", str(param_value))

        # Generate request body example
        request_body = None
        if 'requestBody' in operation:
            request_body = self._generate_request_body_example(operation['requestBody'])

        # Add authentication if required
        service_config = self.config.get_service_by_name(service_name)
        if service_config and service_config.auth_required:
            headers["Authorization"] = "Bearer YOUR_API_TOKEN"

        # Generate examples for each configured language
        for language in self.config.example_languages:
            try:
                if language == "python":
                    template = self._template_env.get_template("python_request.j2")
                elif language == "javascript":
                    template = self._template_env.get_template("javascript_fetch.j2")
                elif language == "curl":
                    template = self._template_env.get_template("curl_command.j2")
                else:
                    continue

                code = template.render(
                    operation_description=operation_description,
                    base_url=base_url,
                    path=formatted_path,
                    method=method.upper(),
                    headers=headers,
                    query_params=query_params if query_params else None,
                    request_body=request_body
                )

                example = {
                    'service_name': service_name,
                    'operation_id': operation_id,
                    'path': path,
                    'method': method.upper(),
                    'language': language,
                    'description': operation_description,
                    'code': code,
                    'parameters': {
                        'path': path_params,
                        'query': query_params,
                        'headers': headers,
                        'body': request_body
                    }
                }

                examples.append(example)

            except Exception as e:
                self.logger.error(f"Failed to generate {language} example for {operation_id}: {e}")

        return examples

    def _get_parameter_example(self, param: Dict[str, Any]) -> Any:
        """Generate example value for a parameter."""
        param_type = param.get('schema', {}).get('type', 'string')
        param_name = param.get('name', 'param')

        # Check for explicit example
        if 'example' in param:
            return param['example']
        if 'schema' in param and 'example' in param['schema']:
            return param['schema']['example']

        # Generate based on type and name
        if param_type == 'integer':
            if 'id' in param_name.lower():
                return 123
            elif 'count' in param_name.lower() or 'limit' in param_name.lower():
                return 10
            else:
                return 1
        elif param_type == 'number':
            return 1.0
        elif param_type == 'boolean':
            return True
        elif param_type == 'array':
            item_type = param.get('schema', {}).get('items', {}).get('type', 'string')
            if item_type == 'string':
                return ['example1', 'example2']
            elif item_type == 'integer':
                return [1, 2, 3]
            else:
                return ['item1', 'item2']
        else:  # string
            if 'email' in param_name.lower():
                return 'user@example.com'
            elif 'name' in param_name.lower():
                return 'example-name'
            elif 'id' in param_name.lower():
                return 'example-id-123'
            elif 'token' in param_name.lower():
                return 'your-token-here'
            else:
                return f'example-{param_name}'

    def _generate_request_body_example(self, request_body: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate example request body."""
        content = request_body.get('content', {})

        # Look for JSON content type
        for content_type in ['application/json', 'application/vnd.api+json']:
            if content_type in content:
                schema = content[content_type].get('schema', {})
                return self._generate_schema_example(schema)

        return None

    def _generate_schema_example(self, schema: Dict[str, Any]) -> Any:
        """Generate example data from JSON schema."""
        if 'example' in schema:
            return schema['example']

        schema_type = schema.get('type')

        if schema_type == 'object':
            example = {}
            properties = schema.get('properties', {})

            for prop_name, prop_schema in properties.items():
                example[prop_name] = self._generate_schema_example(prop_schema)

            return example

        elif schema_type == 'array':
            items_schema = schema.get('items', {})
            return [self._generate_schema_example(items_schema)]

        elif schema_type == 'string':
            if 'enum' in schema:
                return schema['enum'][0]
            elif schema.get('format') == 'email':
                return 'user@example.com'
            elif schema.get('format') == 'date-time':
                return '2023-12-01T10:00:00Z'
            else:
                return 'example-string'

        elif schema_type == 'integer':
            return 42

        elif schema_type == 'number':
            return 3.14

        elif schema_type == 'boolean':
            return True

        else:
            return 'example-value'

    async def test_example(self, example: Dict[str, Any]) -> Dict[str, Any]:
        """Test a generated code example against the live API."""
        if not self.config.test_code_examples or not self._session:
            return {'tested': False, 'reason': 'Testing disabled or no session'}

        service_name = example['service_name']
        method = example['method']
        parameters = example['parameters']

        # Construct request URL
        base_url = parameters['headers'].get('base_url', 'http://localhost:8100')
        path = example['path']

        # Replace path parameters
        formatted_path = path
        for param_name, param_value in parameters.get('path', {}).items():
            formatted_path = formatted_path.replace(f"{{{param_name}}}", str(param_value))

        url = f"{base_url.rstrip('/')}{formatted_path}"

        try:
            # Prepare request
            headers = parameters.get('headers', {})
            query_params = parameters.get('query')
            request_body = parameters.get('body')

            # Execute request
            async with self._session.request(
                method,
                url,
                headers=headers,
                params=query_params,
                json=request_body if request_body else None
            ) as response:
                result = {
                    'tested': True,
                    'status_code': response.status,
                    'success': 200 <= response.status < 300,
                    'response_time_ms': 0,  # Would need timing measurement
                    'error': None
                }

                # Try to get response content
                try:
                    if response.content_type and 'json' in response.content_type:
                        result['response_body'] = await response.json()
                    else:
                        result['response_body'] = await response.text()
                except Exception:
                    result['response_body'] = None

                return result

        except Exception as e:
            return {
                'tested': True,
                'success': False,
                'error': str(e),
                'status_code': None
            }

    async def generate_examples(self, openapi_docs: Dict[str, Any]) -> Dict[str, Any]:
        """Generate code examples for all documented APIs."""
        self.logger.info("Starting code example generation...")

        examples_data = {
            'services': {},
            'generation_metadata': {
                'total_operations': 0,
                'examples_generated': 0,
                'examples_tested': 0,
                'test_success_rate': 0.0
            }
        }

        async with self:
            # Process each service
            for service_name, service_docs in openapi_docs.get('services', {}).items():
                if not service_docs or 'openapi_spec' not in service_docs:
                    continue

                spec = service_docs['openapi_spec']
                base_url = service_docs['base_url']
                service_examples = []

                # Process each path and operation
                for path, path_item in spec.get('paths', {}).items():
                    for method, operation in path_item.items():
                        if method.upper() in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']:
                            operation_examples = await self.generate_examples_for_operation(
                                service_name, path, method, operation, base_url
                            )
                            service_examples.extend(operation_examples)
                            examples_data['generation_metadata']['total_operations'] += 1

                # Test examples if enabled
                if self.config.test_code_examples:
                    tested_examples = []
                    for example in service_examples:
                        test_result = await self.test_example(example)
                        example['test_result'] = test_result

                        if test_result.get('tested'):
                            examples_data['generation_metadata']['examples_tested'] += 1

                        tested_examples.append(example)

                    service_examples = tested_examples

                examples_data['services'][service_name] = {
                    'service_name': service_name,
                    'base_url': base_url,
                    'examples': service_examples,
                    'example_count': len(service_examples),
                    'languages': list(set(ex['language'] for ex in service_examples))
                }

                examples_data['generation_metadata']['examples_generated'] += len(service_examples)

        # Calculate test success rate
        total_tested = examples_data['generation_metadata']['examples_tested']
        if total_tested > 0:
            successful_tests = sum(
                1 for service in examples_data['services'].values()
                for example in service['examples']
                if example.get('test_result', {}).get('success', False)
            )
            examples_data['generation_metadata']['test_success_rate'] = successful_tests / total_tested

        self.logger.info(f"Code example generation completed. "
                        f"Generated {examples_data['generation_metadata']['examples_generated']} examples "
                        f"for {examples_data['generation_metadata']['total_operations']} operations")

        return examples_data

    def get_status(self) -> Dict[str, Any]:
        """Get current status of code example generator."""
        return {
            'examples_generated': sum(len(examples) for examples in self._generated_examples.values()),
            'services_processed': len(self._generated_examples),
            'languages_supported': self.config.example_languages,
            'testing_enabled': self.config.test_code_examples
        }