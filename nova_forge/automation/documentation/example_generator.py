"""
Nova Forge Example Generator

Generates comprehensive code examples for all API endpoints with support for
multiple programming languages and interactive testing capabilities.
"""

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from datetime import datetime

try:
    import aiohttp
    from jinja2 import Environment, FileSystemLoader
except ImportError:
    aiohttp = None
    Environment = None
    FileSystemLoader = None

logger = logging.getLogger(__name__)


class ExampleGenerator:
    """Generates comprehensive code examples for Nova Forge APIs."""

    def __init__(self, config):
        self.config = config
        self.examples_dir = self.config.output_dir / "examples"
        self.templates_dir = self.config.output_dir / "templates" / "examples"
        self.session = None
        self.template_env = None

        # Ensure directories exist
        self.examples_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)

        self._setup_templates()

    def _setup_templates(self) -> None:
        """Setup Jinja2 templates for code generation."""
        if not Environment or not FileSystemLoader:
            logger.warning("Jinja2 not available, code generation will be limited")
            return

        self.template_env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            trim_blocks=True,
            lstrip_blocks=True
        )

        # Create default templates
        self._create_default_templates()

    def _create_default_templates(self) -> None:
        """Create default code example templates."""
        templates = {
            "python_requests.j2": '''#!/usr/bin/env python3
"""
{{ title }}
{{ description }}
"""

import requests
import json
from typing import Dict, Any, Optional

# Configuration
BASE_URL = "{{ base_url }}"
{% if auth_required %}
# Authentication token - replace with your actual token
API_TOKEN = "your-api-token-here"
{% endif %}

def {{ function_name }}({% for param in path_params %}{{ param.name }}: {{ param.python_type }}{% if not loop.last %}, {% endif %}{% endfor %}{% if query_params %}{% if path_params %}, {% endif %}{% for param in query_params %}{{ param.name }}: Optional[{{ param.python_type }}] = None{% if not loop.last %}, {% endif %}{% endfor %}{% endif %}{% if request_body %}, data: Optional[Dict[str, Any]] = None{% endif %}) -> Dict[str, Any]:
    """
    {{ description }}

    Args:
        {% for param in path_params %}
        {{ param.name }}: {{ param.description or param.name }}
        {% endfor %}
        {% for param in query_params %}
        {{ param.name }}: {{ param.description or param.name }} (optional)
        {% endfor %}
        {% if request_body %}
        data: Request payload data (optional)
        {% endif %}

    Returns:
        API response as dictionary

    Raises:
        requests.RequestException: If the API request fails
    """
    # Construct URL
    path = "{{ path }}"
    {% for param in path_params %}
    path = path.replace("{{{ param.name }}}", str({{ param.name }}))
    {% endfor %}
    url = f"{BASE_URL.rstrip('/')}{path}"

    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        {% if auth_required %}
        "Authorization": f"Bearer {API_TOKEN}",
        {% endif %}
    }

    # Prepare query parameters
    params = {}
    {% for param in query_params %}
    if {{ param.name }} is not None:
        params["{{ param.name }}"] = {{ param.name }}
    {% endfor %}

    try:
        # Make the request
        {% if method == "GET" %}
        response = requests.get(url, headers=headers, params=params)
        {% elif method == "POST" %}
        response = requests.post(url, headers=headers, params=params{% if request_body %}, json=data{% endif %})
        {% elif method == "PUT" %}
        response = requests.put(url, headers=headers, params=params{% if request_body %}, json=data{% endif %})
        {% elif method == "DELETE" %}
        response = requests.delete(url, headers=headers, params=params)
        {% elif method == "PATCH" %}
        response = requests.patch(url, headers=headers, params=params{% if request_body %}, json=data{% endif %})
        {% endif %}

        # Raise an exception for bad status codes
        response.raise_for_status()

        # Return JSON response
        return response.json()

    except requests.RequestException as e:
        print(f"Error making request: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Status Code: {e.response.status_code}")
            print(f"Response Text: {e.response.text}")
        raise


if __name__ == "__main__":
    # Example usage
    try:
        {% if example_data %}
        result = {{ function_name }}({% for key, value in example_data.items() %}{{ key }}={{ value | tojson }}{% if not loop.last %}, {% endif %}{% endfor %})
        print("Success!")
        print(json.dumps(result, indent=2))
        {% else %}
        # Replace with actual parameter values
        result = {{ function_name }}({% for param in path_params %}{{ param.example_value | tojson }}{% if not loop.last %}, {% endif %}{% endfor %})
        print("Success!")
        print(json.dumps(result, indent=2))
        {% endif %}
    except Exception as e:
        print(f"Error: {e}")
''',

            "javascript_fetch.j2": '''/**
 * {{ title }}
 * {{ description }}
 */

const BASE_URL = "{{ base_url }}";
{% if auth_required %}
// Authentication token - replace with your actual token
const API_TOKEN = "your-api-token-here";
{% endif %}

/**
 * {{ description }}
 * @param {Object} params - Request parameters
 * {% for param in path_params %}
 * @param {{ "{" }}{{ param.python_type | replace("str", "string") | replace("int", "number") | replace("bool", "boolean") }}{{ "}" }} params.{{ param.name }} - {{ param.description or param.name }}
 * {% endfor %}
 * {% for param in query_params %}
 * @param {{ "{" }}{{ param.python_type | replace("str", "string") | replace("int", "number") | replace("bool", "boolean") }}{{ "}" }} [params.{{ param.name }}] - {{ param.description or param.name }}
 * {% endfor %}
 * {% if request_body %}
 * @param {Object} [params.data] - Request payload data
 * {% endif %}
 * @returns {Promise<Object>} API response
 */
async function {{ function_name }}(params) {
    // Construct URL
    let path = "{{ path }}";
    {% for param in path_params %}
    path = path.replace("{{{ param.name }}}", params.{{ param.name }});
    {% endfor %}

    const url = new URL(path, BASE_URL);

    // Add query parameters
    {% for param in query_params %}
    if (params.{{ param.name }} !== undefined) {
        url.searchParams.append("{{ param.name }}", params.{{ param.name }});
    }
    {% endfor %}

    // Prepare headers
    const headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        {% if auth_required %}
        "Authorization": `Bearer ${API_TOKEN}`,
        {% endif %}
    };

    // Prepare request options
    const options = {
        method: "{{ method }}",
        headers: headers,
        {% if request_body and method in ["POST", "PUT", "PATCH"] %}
        body: params.data ? JSON.stringify(params.data) : undefined,
        {% endif %}
    };

    try {
        const response = await fetch(url.toString(), options);

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const result = await response.json();
        return result;

    } catch (error) {
        console.error("API request failed:", error);
        throw error;
    }
}

// Example usage
if (typeof module === 'undefined') {
    // Browser environment
    {% if example_data %}
    {{ function_name }}({{ example_data | tojson }})
        .then(result => {
            console.log("Success!", result);
        })
        .catch(error => {
            console.error("Error:", error);
        });
    {% else %}
    {{ function_name }}({
        {% for param in path_params %}
        {{ param.name }}: {{ param.example_value | tojson }}{% if not loop.last %},{% endif %}
        {% endfor %}
    })
        .then(result => {
            console.log("Success!", result);
        })
        .catch(error => {
            console.error("Error:", error);
        });
    {% endif %}
} else {
    // Node.js environment
    module.exports = {{ function_name }};
}
''',

            "curl_command.j2": '''#!/bin/bash
# {{ title }}
# {{ description }}

BASE_URL="{{ base_url }}"
{% if auth_required %}
# Authentication token - replace with your actual token
API_TOKEN="your-api-token-here"
{% endif %}

# {{ description }}
{% if path_params %}
# Path parameters (replace with actual values):
{% for param in path_params %}
{{ param.name | upper }}="{{ param.example_value }}"
{% endfor %}

{% endif %}
{% if query_params %}
# Query parameters (optional):
{% for param in query_params %}
{{ param.name | upper }}="{{ param.example_value or "" }}"
{% endfor %}

{% endif %}
# Construct the request
curl -X {{ method }} \\
  "${BASE_URL}{{ path }}{% if path_params %}{% for param in path_params %}/{{ param.example_value }}{% endfor %}{% endif %}{% if query_params %}?{% for param in query_params %}{{ param.name }}=${{"${" + param.name | upper + "}"}}{% if not loop.last %}&{% endif %}{% endfor %}{% endif %}" \\
  -H "Content-Type: application/json" \\
  -H "Accept: application/json" \\
  {% if auth_required %}
  -H "Authorization: Bearer ${API_TOKEN}" \\
  {% endif %}
  {% if request_body and method in ["POST", "PUT", "PATCH"] %}
  -d '{{ example_request_body | tojson }}' \\
  {% endif %}
  -w "\\n\\nStatus Code: %{http_code}\\nResponse Time: %{time_total}s\\n" \\
  -s

echo "\\nRequest completed."
''',

            "postman_collection.j2": '''{
  "info": {
    "name": "{{ title }}",
    "description": "{{ description }}",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
  },
  "auth": {% if auth_required %}{
    "type": "bearer",
    "bearer": [
      {
        "key": "token",
        "value": "{{'{{'}}api_token{{'}}'}}",
        "type": "string"
      }
    ]
  }{% else %}null{% endif %},
  "variable": [
    {
      "key": "base_url",
      "value": "{{ base_url }}",
      "type": "string"
    }{% if auth_required %},
    {
      "key": "api_token",
      "value": "your-api-token-here",
      "type": "string"
    }{% endif %}
  ],
  "item": [
    {% for endpoint in endpoints %}
    {
      "name": "{{ endpoint.title }}",
      "request": {
        "method": "{{ endpoint.method }}",
        "header": [
          {
            "key": "Content-Type",
            "value": "application/json",
            "type": "text"
          },
          {
            "key": "Accept",
            "value": "application/json",
            "type": "text"
          }
        ],
        "url": {
          "raw": "{{'{{'}}base_url{{'}}'}}{{ endpoint.path }}",
          "host": ["{{'{{'}}base_url{{'}}'}}"],
          "path": {{ endpoint.path.split('/')[1:] | tojson }},
          {% if endpoint.query_params %}
          "query": [
            {% for param in endpoint.query_params %}
            {
              "key": "{{ param.name }}",
              "value": "{{ param.example_value }}",
              "disabled": {{ not param.required }}
            }{% if not loop.last %},{% endif %}
            {% endfor %}
          ],
          {% endif %}
          "variable": [
            {% for param in endpoint.path_params %}
            {
              "key": "{{ param.name }}",
              "value": "{{ param.example_value }}"
            }{% if not loop.last %},{% endif %}
            {% endfor %}
          ]
        }{% if endpoint.request_body and endpoint.method in ["POST", "PUT", "PATCH"] %},
        "body": {
          "mode": "raw",
          "raw": {{ endpoint.example_request_body | tojson }},
          "options": {
            "raw": {
              "language": "json"
            }
          }
        }{% endif %}
      },
      "response": []
    }{% if not loop.last %},{% endif %}
    {% endfor %}
  ]
}'''
        }

        for filename, content in templates.items():
            template_path = self.templates_dir / filename
            if not template_path.exists():
                with open(template_path, 'w', encoding='utf-8') as f:
                    f.write(content)

    def _extract_parameters(self, operation: Dict[str, Any]) -> tuple:
        """Extract and categorize parameters from operation."""
        path_params = []
        query_params = []
        header_params = []

        for param in operation.get('parameters', []):
            param_info = {
                'name': param.get('name'),
                'description': param.get('description'),
                'required': param.get('required', False),
                'type': param.get('schema', {}).get('type', 'string'),
                'python_type': self._get_python_type(param.get('schema', {})),
                'example_value': self._generate_example_value(param)
            }

            if param.get('in') == 'path':
                path_params.append(param_info)
            elif param.get('in') == 'query':
                query_params.append(param_info)
            elif param.get('in') == 'header':
                header_params.append(param_info)

        return path_params, query_params, header_params

    def _get_python_type(self, schema: Dict[str, Any]) -> str:
        """Convert OpenAPI schema to Python type annotation."""
        schema_type = schema.get('type', 'string')

        type_mapping = {
            'string': 'str',
            'integer': 'int',
            'number': 'float',
            'boolean': 'bool',
            'array': 'List[str]',
            'object': 'Dict[str, Any]'
        }

        return type_mapping.get(schema_type, 'str')

    def _generate_example_value(self, param: Dict[str, Any]) -> Any:
        """Generate example value for parameter."""
        # Check for explicit example
        if 'example' in param:
            return param['example']
        if 'schema' in param and 'example' in param['schema']:
            return param['schema']['example']

        # Generate based on name and type
        param_name = param.get('name', '').lower()
        param_type = param.get('schema', {}).get('type', 'string')

        if param_type == 'integer':
            if 'id' in param_name:
                return 123
            elif 'limit' in param_name or 'count' in param_name:
                return 10
            else:
                return 1
        elif param_type == 'boolean':
            return True
        elif param_type == 'array':
            return ['example1', 'example2']
        else:  # string
            if 'email' in param_name:
                return 'user@example.com'
            elif 'name' in param_name:
                return 'example-name'
            elif 'id' in param_name:
                return 'example-id-123'
            elif 'token' in param_name:
                return 'your-token-here'
            else:
                return f'example-{param_name}'

    def _generate_request_body_example(self, request_body: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate example request body."""
        content = request_body.get('content', {})

        # Look for JSON content
        for content_type in ['application/json', 'application/vnd.api+json']:
            if content_type in content:
                schema = content[content_type].get('schema', {})
                return self._generate_schema_example(schema)

        return None

    def _generate_schema_example(self, schema: Dict[str, Any]) -> Any:
        """Generate example data from OpenAPI schema."""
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

    def _sanitize_function_name(self, operation_id: str, method: str, path: str) -> str:
        """Generate a valid function name from operation details."""
        if operation_id:
            # Clean operation ID
            name = re.sub(r'[^a-zA-Z0-9_]', '_', operation_id)
        else:
            # Generate from method and path
            path_parts = [part for part in path.split('/') if part and not part.startswith('{')]
            name = f"{method.lower()}_{('_'.join(path_parts) if path_parts else 'root')}"
            name = re.sub(r'[^a-zA-Z0-9_]', '_', name)

        # Ensure it starts with a letter
        if name and not name[0].isalpha():
            name = f"api_{name}"

        return name or "api_function"

    async def generate_all_examples(self, openapi_spec: Dict[str, Any]) -> Dict[str, Any]:
        """Generate code examples for all API endpoints."""
        logger.info("Generating code examples for all API endpoints...")

        if not openapi_spec:
            logger.warning("No OpenAPI specification provided")
            return {}

        examples_data = {
            'languages': ['python', 'javascript', 'curl'],
            'endpoints': [],
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'total_endpoints': 0,
                'total_examples': 0
            }
        }

        # Extract base URL
        servers = openapi_spec.get('servers', [])
        base_url = servers[0]['url'] if servers else 'http://localhost:8000'

        # Check if authentication is required
        auth_required = 'securitySchemes' in openapi_spec.get('components', {})

        # Process each endpoint
        for path, path_item in openapi_spec.get('paths', {}).items():
            for method, operation in path_item.items():
                if method.upper() not in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']:
                    continue

                examples_data['metadata']['total_endpoints'] += 1

                # Extract operation details
                operation_id = operation.get('operationId', '')
                summary = operation.get('summary', '')
                description = operation.get('description', summary)

                # Extract parameters
                path_params, query_params, header_params = self._extract_parameters(operation)

                # Generate request body example
                request_body = operation.get('requestBody')
                example_request_body = None
                if request_body:
                    example_request_body = self._generate_request_body_example(request_body)

                # Generate function name
                function_name = self._sanitize_function_name(operation_id, method, path)

                # Template context
                context = {
                    'title': summary or f"{method.upper()} {path}",
                    'description': description,
                    'function_name': function_name,
                    'method': method.upper(),
                    'path': path,
                    'base_url': base_url,
                    'auth_required': auth_required,
                    'path_params': path_params,
                    'query_params': query_params,
                    'header_params': header_params,
                    'request_body': request_body is not None,
                    'example_request_body': example_request_body,
                    'example_data': self._generate_example_call_data(
                        path_params, query_params, example_request_body
                    )
                }

                endpoint_examples = []

                # Generate examples for each language
                for language in ['python', 'javascript', 'curl']:
                    try:
                        template_name = f"{language}_{'requests' if language == 'python' else 'fetch' if language == 'javascript' else 'command'}.j2"

                        if self.template_env:
                            template = self.template_env.get_template(template_name)
                            code = template.render(**context)
                        else:
                            code = f"# {language.title()} example for {method.upper()} {path}\n# Template rendering not available"

                        example = {
                            'language': language,
                            'title': f"{language.title()} Example",
                            'code': code,
                            'filename': f"{function_name}.{'py' if language == 'python' else 'js' if language == 'javascript' else 'sh'}"
                        }

                        endpoint_examples.append(example)
                        examples_data['metadata']['total_examples'] += 1

                        # Save individual example file
                        example_dir = self.examples_dir / language
                        example_dir.mkdir(exist_ok=True)

                        example_file = example_dir / example['filename']
                        with open(example_file, 'w', encoding='utf-8') as f:
                            f.write(code)

                    except Exception as e:
                        logger.error(f"Failed to generate {language} example for {operation_id}: {e}")

                examples_data['endpoints'].append({
                    'operation_id': operation_id,
                    'method': method.upper(),
                    'path': path,
                    'summary': summary,
                    'description': description,
                    'examples': endpoint_examples
                })

        # Generate Postman collection
        await self._generate_postman_collection(openapi_spec, examples_data)

        # Save examples index
        examples_index_path = self.examples_dir / "index.json"
        with open(examples_index_path, 'w', encoding='utf-8') as f:
            json.dump(examples_data, f, indent=2)

        logger.info(f"Generated {examples_data['metadata']['total_examples']} examples for {examples_data['metadata']['total_endpoints']} endpoints")

        return examples_data

    def _generate_example_call_data(self, path_params: List[Dict], query_params: List[Dict], request_body: Optional[Dict]) -> Dict[str, Any]:
        """Generate example data for function calls."""
        data = {}

        for param in path_params:
            data[param['name']] = param['example_value']

        for param in query_params:
            if param['required']:
                data[param['name']] = param['example_value']

        if request_body:
            data['data'] = request_body

        return data

    async def _generate_postman_collection(self, openapi_spec: Dict[str, Any], examples_data: Dict[str, Any]) -> None:
        """Generate Postman collection from examples."""
        try:
            if not self.template_env:
                logger.warning("Template environment not available, skipping Postman collection")
                return

            # Extract base URL and auth info
            servers = openapi_spec.get('servers', [])
            base_url = servers[0]['url'] if servers else 'http://localhost:8000'
            auth_required = 'securitySchemes' in openapi_spec.get('components', {})

            # Prepare endpoints for Postman
            postman_endpoints = []
            for endpoint in examples_data['endpoints']:
                # Extract parameters for this endpoint
                operation = openapi_spec.get('paths', {}).get(endpoint['path'], {}).get(endpoint['method'].lower(), {})
                path_params, query_params, header_params = self._extract_parameters(operation)

                # Generate request body example
                request_body = operation.get('requestBody')
                example_request_body = None
                if request_body:
                    example_request_body = self._generate_request_body_example(request_body)

                postman_endpoints.append({
                    'title': endpoint['summary'],
                    'method': endpoint['method'],
                    'path': endpoint['path'],
                    'path_params': path_params,
                    'query_params': query_params,
                    'request_body': request_body is not None,
                    'example_request_body': json.dumps(example_request_body) if example_request_body else None
                })

            # Render Postman collection
            template = self.template_env.get_template("postman_collection.j2")
            collection_json = template.render(
                title=openapi_spec.get('info', {}).get('title', 'Nova Forge API'),
                description=openapi_spec.get('info', {}).get('description', ''),
                base_url=base_url,
                auth_required=auth_required,
                endpoints=postman_endpoints
            )

            # Save Postman collection
            postman_path = self.examples_dir / "Nova_Forge_API.postman_collection.json"
            with open(postman_path, 'w', encoding='utf-8') as f:
                f.write(collection_json)

            logger.info(f"Generated Postman collection: {postman_path}")

        except Exception as e:
            logger.error(f"Failed to generate Postman collection: {e}")

    async def update_examples(self, changed_files: Set[str], openapi_spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update examples for changed files."""
        logger.info(f"Updating examples for {len(changed_files)} changed files")

        # For simplicity, regenerate all examples
        # In a more sophisticated implementation, you could do incremental updates
        return await self.generate_all_examples(openapi_spec)

    def get_examples_summary(self) -> Dict[str, Any]:
        """Get summary of generated examples."""
        try:
            index_path = self.examples_dir / "index.json"
            if index_path.exists():
                with open(index_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            pass

        return {
            'languages': [],
            'endpoints': [],
            'metadata': {
                'total_endpoints': 0,
                'total_examples': 0
            }
        }