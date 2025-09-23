"""
Nova Forge Documentation Publisher

Multi-format documentation publisher with support for HTML, PDF, Markdown, and interactive formats.
Handles documentation deployment, versioning, and integration with CI/CD pipelines.
"""

import asyncio
import json
import logging
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, Set
import zipfile

try:
    from jinja2 import Environment, FileSystemLoader
    import markdown
    from weasyprint import HTML, CSS
    import yaml
except ImportError:
    Environment = None
    FileSystemLoader = None
    markdown = None
    HTML = None
    CSS = None
    yaml = None

logger = logging.getLogger(__name__)


class DocumentationPublisher:
    """Multi-format documentation publisher for Nova Forge APIs."""

    def __init__(self, config):
        self.config = config
        self.output_dir = self.config.output_dir
        self.templates_dir = self.config.output_dir / "templates" / "publisher"
        self.template_env = None

        # Ensure directories exist
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)

        self._setup_templates()

    def _setup_templates(self) -> None:
        """Setup Jinja2 templates for documentation publishing."""
        if not Environment or not FileSystemLoader:
            logger.warning("Jinja2 not available, template rendering will be limited")
            return

        self.template_env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            trim_blocks=True,
            lstrip_blocks=True
        )

        # Create default templates
        self._create_default_templates()

    def _create_default_templates(self) -> None:
        """Create default documentation templates."""
        templates = {
            "html_documentation.j2": '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f8f9fa;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 2rem;
            border-radius: 10px;
            margin-bottom: 2rem;
            text-align: center;
        }
        .header h1 {
            margin: 0;
            font-size: 2.5rem;
        }
        .header p {
            margin: 0.5rem 0 0 0;
            opacity: 0.9;
        }
        .nav {
            background: white;
            padding: 1rem;
            border-radius: 10px;
            margin-bottom: 2rem;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .nav ul {
            list-style: none;
            padding: 0;
            margin: 0;
            display: flex;
            flex-wrap: wrap;
            gap: 1rem;
        }
        .nav a {
            color: #667eea;
            text-decoration: none;
            padding: 0.5rem 1rem;
            border-radius: 5px;
            transition: background-color 0.2s;
        }
        .nav a:hover {
            background-color: #f8f9fa;
        }
        .section {
            background: white;
            padding: 2rem;
            border-radius: 10px;
            margin-bottom: 2rem;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .endpoint {
            border: 1px solid #e9ecef;
            border-radius: 8px;
            margin-bottom: 1rem;
            overflow: hidden;
        }
        .endpoint-header {
            padding: 1rem;
            background-color: #f8f9fa;
            display: flex;
            align-items: center;
            gap: 1rem;
        }
        .method {
            padding: 0.25rem 0.75rem;
            border-radius: 4px;
            font-weight: bold;
            font-size: 0.875rem;
            color: white;
        }
        .method.GET { background-color: #28a745; }
        .method.POST { background-color: #007bff; }
        .method.PUT { background-color: #fd7e14; }
        .method.DELETE { background-color: #dc3545; }
        .method.PATCH { background-color: #6f42c1; }
        .endpoint-path {
            font-family: 'Courier New', monospace;
            font-weight: bold;
            color: #495057;
        }
        .endpoint-body {
            padding: 1rem;
        }
        .code-block {
            background-color: #f8f9fa;
            border: 1px solid #e9ecef;
            border-radius: 4px;
            padding: 1rem;
            overflow-x: auto;
            font-family: 'Courier New', monospace;
            font-size: 0.875rem;
        }
        .tabs {
            border-bottom: 1px solid #e9ecef;
            margin-bottom: 1rem;
        }
        .tab-button {
            background: none;
            border: none;
            padding: 0.5rem 1rem;
            cursor: pointer;
            border-bottom: 2px solid transparent;
            transition: border-color 0.2s;
        }
        .tab-button.active {
            border-bottom-color: #667eea;
            color: #667eea;
        }
        .tab-content {
            display: none;
        }
        .tab-content.active {
            display: block;
        }
        .footer {
            text-align: center;
            padding: 2rem;
            color: #6c757d;
            border-top: 1px solid #e9ecef;
            margin-top: 2rem;
        }
        @media (max-width: 768px) {
            body { padding: 10px; }
            .header h1 { font-size: 2rem; }
            .nav ul { flex-direction: column; }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>{{ title }}</h1>
        <p>{{ description }}</p>
        <p>Version {{ version }} • Generated {{ generated_at }}</p>
    </div>

    <nav class="nav">
        <ul>
            <li><a href="#overview">Overview</a></li>
            <li><a href="#authentication">Authentication</a></li>
            <li><a href="#endpoints">Endpoints</a></li>
            <li><a href="#examples">Examples</a></li>
            <li><a href="#schemas">Schemas</a></li>
        </ul>
    </nav>

    <section id="overview" class="section">
        <h2>Overview</h2>
        <p>{{ description }}</p>

        <h3>Base URLs</h3>
        <ul>
        {% for server in servers %}
            <li><strong>{{ server.description }}:</strong> <code>{{ server.url }}</code></li>
        {% endfor %}
        </ul>

        <h3>Content Types</h3>
        <ul>
            <li>Request: <code>application/json</code></li>
            <li>Response: <code>application/json</code></li>
        </ul>
    </section>

    {% if security_schemes %}
    <section id="authentication" class="section">
        <h2>Authentication</h2>
        {% for scheme_name, scheme in security_schemes.items() %}
        <h3>{{ scheme_name }}</h3>
        <p><strong>Type:</strong> {{ scheme.type }}</p>
        {% if scheme.type == "http" %}
        <p><strong>Scheme:</strong> {{ scheme.scheme }}</p>
        {% if scheme.bearerFormat %}
        <p><strong>Bearer Format:</strong> {{ scheme.bearerFormat }}</p>
        {% endif %}
        {% endif %}
        {% endfor %}

        <div class="code-block">
Authorization: Bearer YOUR_API_TOKEN
        </div>
    </section>
    {% endif %}

    <section id="endpoints" class="section">
        <h2>API Endpoints</h2>
        {% for path, methods in paths.items() %}
            {% for method, operation in methods.items() %}
            <div class="endpoint">
                <div class="endpoint-header">
                    <span class="method {{ method.upper() }}">{{ method.upper() }}</span>
                    <span class="endpoint-path">{{ path }}</span>
                    <span>{{ operation.summary or operation.operationId }}</span>
                </div>
                <div class="endpoint-body">
                    {% if operation.description %}
                    <p>{{ operation.description }}</p>
                    {% endif %}

                    {% if operation.parameters %}
                    <h4>Parameters</h4>
                    <table style="width: 100%; border-collapse: collapse;">
                        <thead>
                            <tr style="background-color: #f8f9fa;">
                                <th style="padding: 0.5rem; border: 1px solid #dee2e6;">Name</th>
                                <th style="padding: 0.5rem; border: 1px solid #dee2e6;">Location</th>
                                <th style="padding: 0.5rem; border: 1px solid #dee2e6;">Type</th>
                                <th style="padding: 0.5rem; border: 1px solid #dee2e6;">Required</th>
                                <th style="padding: 0.5rem; border: 1px solid #dee2e6;">Description</th>
                            </tr>
                        </thead>
                        <tbody>
                        {% for param in operation.parameters %}
                            <tr>
                                <td style="padding: 0.5rem; border: 1px solid #dee2e6;"><code>{{ param.name }}</code></td>
                                <td style="padding: 0.5rem; border: 1px solid #dee2e6;">{{ param.in }}</td>
                                <td style="padding: 0.5rem; border: 1px solid #dee2e6;">{{ param.schema.type or "string" }}</td>
                                <td style="padding: 0.5rem; border: 1px solid #dee2e6;">{{ "Yes" if param.required else "No" }}</td>
                                <td style="padding: 0.5rem; border: 1px solid #dee2e6;">{{ param.description or "-" }}</td>
                            </tr>
                        {% endfor %}
                        </tbody>
                    </table>
                    {% endif %}

                    {% if operation.requestBody %}
                    <h4>Request Body</h4>
                    <div class="code-block">
{{ operation.requestBody | tojson(indent=2) }}
                    </div>
                    {% endif %}

                    <h4>Responses</h4>
                    {% for status, response in operation.responses.items() %}
                    <p><strong>{{ status }}:</strong> {{ response.description }}</p>
                    {% endfor %}
                </div>
            </div>
            {% endfor %}
        {% endfor %}
    </section>

    {% if examples %}
    <section id="examples" class="section">
        <h2>Code Examples</h2>
        {% for endpoint in examples.endpoints %}
        <div class="endpoint">
            <div class="endpoint-header">
                <span class="method {{ endpoint.method }}">{{ endpoint.method }}</span>
                <span class="endpoint-path">{{ endpoint.path }}</span>
                <span>{{ endpoint.summary }}</span>
            </div>
            <div class="endpoint-body">
                <div class="tabs">
                    {% for example in endpoint.examples %}
                    <button class="tab-button{% if loop.first %} active{% endif %}" onclick="showTab(event, '{{ endpoint.operation_id }}_{{ example.language }}')">
                        {{ example.language | title }}
                    </button>
                    {% endfor %}
                </div>
                {% for example in endpoint.examples %}
                <div id="{{ endpoint.operation_id }}_{{ example.language }}" class="tab-content{% if loop.first %} active{% endif %}">
                    <div class="code-block">{{ example.code }}</div>
                </div>
                {% endfor %}
            </div>
        </div>
        {% endfor %}
    </section>
    {% endif %}

    {% if schemas %}
    <section id="schemas" class="section">
        <h2>Data Schemas</h2>
        {% for schema_name, schema in schemas.items() %}
        <h3>{{ schema_name }}</h3>
        {% if schema.description %}
        <p>{{ schema.description }}</p>
        {% endif %}
        <div class="code-block">
{{ schema | tojson(indent=2) }}
        </div>
        {% endfor %}
    </section>
    {% endif %}

    <footer class="footer">
        <p>Generated by Nova Forge Documentation Generator • {{ generated_at }}</p>
        <p>
            <a href="openapi.json" style="color: #667eea;">Download OpenAPI Spec</a> |
            <a href="examples/" style="color: #667eea;">Browse Examples</a>
        </p>
    </footer>

    <script>
        function showTab(event, tabId) {
            // Hide all tab contents
            const contents = document.querySelectorAll('.tab-content');
            contents.forEach(content => content.classList.remove('active'));

            // Remove active class from all buttons
            const buttons = document.querySelectorAll('.tab-button');
            buttons.forEach(button => button.classList.remove('active'));

            // Show the selected tab and mark button as active
            document.getElementById(tabId).classList.add('active');
            event.target.classList.add('active');
        }
    </script>
</body>
</html>''',

            "markdown_documentation.j2": '''# {{ title }}

{{ description }}

**Version:** {{ version }}
**Generated:** {{ generated_at }}

## Table of Contents

- [Overview](#overview)
{% if security_schemes %}- [Authentication](#authentication){% endif %}
- [Endpoints](#endpoints)
- [Examples](#examples)
- [Schemas](#schemas)

## Overview

{{ description }}

### Base URLs

{% for server in servers %}
- **{{ server.description }}:** `{{ server.url }}`
{% endfor %}

### Content Types

- **Request:** `application/json`
- **Response:** `application/json`

{% if security_schemes %}
## Authentication

{% for scheme_name, scheme in security_schemes.items() %}
### {{ scheme_name }}

- **Type:** {{ scheme.type }}
{% if scheme.type == "http" %}
- **Scheme:** {{ scheme.scheme }}
{% if scheme.bearerFormat %}
- **Bearer Format:** {{ scheme.bearerFormat }}
{% endif %}
{% endif %}

```
Authorization: Bearer YOUR_API_TOKEN
```
{% endfor %}
{% endif %}

## Endpoints

{% for path, methods in paths.items() %}
{% for method, operation in methods.items() %}
### {{ method.upper() }} {{ path }}

{{ operation.summary or operation.operationId }}

{% if operation.description %}
{{ operation.description }}
{% endif %}

{% if operation.parameters %}
**Parameters:**

| Name | Location | Type | Required | Description |
|------|----------|------|----------|-------------|
{% for param in operation.parameters %}
| `{{ param.name }}` | {{ param.in }} | {{ param.schema.type or "string" }} | {{ "Yes" if param.required else "No" }} | {{ param.description or "-" }} |
{% endfor %}
{% endif %}

{% if operation.requestBody %}
**Request Body:**

```json
{{ operation.requestBody | tojson(indent=2) }}
```
{% endif %}

**Responses:**

{% for status, response in operation.responses.items() %}
- **{{ status }}:** {{ response.description }}
{% endfor %}

{% endfor %}
{% endfor %}

## Examples

{% for endpoint in examples.endpoints %}
### {{ endpoint.method }} {{ endpoint.path }}

{{ endpoint.summary }}

{% for example in endpoint.examples %}
#### {{ example.language | title }}

```{{ example.language }}
{{ example.code }}
```

{% endfor %}
{% endfor %}

## Schemas

{% for schema_name, schema in schemas.items() %}
### {{ schema_name }}

{% if schema.description %}
{{ schema.description }}
{% endif %}

```json
{{ schema | tojson(indent=2) }}
```

{% endfor %}

---

*Generated by Nova Forge Documentation Generator on {{ generated_at }}*
''',

            "api_reference.j2": '''# API Reference

## Quick Links

{% for path, methods in paths.items() %}
{% for method, operation in methods.items() %}
- [{{ method.upper() }} {{ path }}](#{{ method.lower() }}-{{ path | replace("/", "") | replace("{", "") | replace("}", "") }}) - {{ operation.summary or operation.operationId }}
{% endfor %}
{% endfor %}

{% for path, methods in paths.items() %}
{% for method, operation in methods.items() %}
## {{ method.upper() }} {{ path }}

{{ operation.summary or operation.operationId }}

{% if operation.description %}
{{ operation.description }}
{% endif %}

**Operation ID:** `{{ operation.operationId }}`
**Tags:** {{ operation.tags | join(", ") if operation.tags else "None" }}

{% if operation.parameters %}
### Parameters

{% for param in operation.parameters %}
#### {{ param.name }}

- **Location:** {{ param.in }}
- **Type:** {{ param.schema.type or "string" }}
- **Required:** {{ "Yes" if param.required else "No" }}
{% if param.description %}
- **Description:** {{ param.description }}
{% endif %}
{% if param.schema.enum %}
- **Allowed Values:** {{ param.schema.enum | join(", ") }}
{% endif %}
{% if param.example %}
- **Example:** `{{ param.example }}`
{% endif %}

{% endfor %}
{% endif %}

{% if operation.requestBody %}
### Request Body

{{ operation.requestBody.description or "Request body data" }}

**Content Type:** `application/json`

**Schema:**
```json
{{ operation.requestBody | tojson(indent=2) }}
```
{% endif %}

### Responses

{% for status, response in operation.responses.items() %}
#### {{ status }} - {{ response.description }}

{% if response.content %}
{% for content_type, content in response.content.items() %}
**Content Type:** `{{ content_type }}`

{% if content.schema %}
**Schema:**
```json
{{ content.schema | tojson(indent=2) }}
```
{% endif %}
{% endfor %}
{% endif %}

{% endfor %}

---

{% endfor %}
{% endfor %}'''
        }

        for filename, content in templates.items():
            template_path = self.templates_dir / filename
            if not template_path.exists():
                with open(template_path, 'w', encoding='utf-8') as f:
                    f.write(content)

    async def publish_all_formats(self, openapi_spec: Dict[str, Any], examples: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """Publish documentation in all configured formats."""
        logger.info("Publishing documentation in all formats...")

        published_files = {}

        try:
            # Prepare template context
            context = self._prepare_template_context(openapi_spec, examples)

            # Generate HTML documentation
            if 'html' in self.config.formats:
                html_file = await self._generate_html_documentation(context)
                if html_file:
                    published_files['html'] = str(html_file)

            # Generate Markdown documentation
            if 'markdown' in self.config.formats:
                md_file = await self._generate_markdown_documentation(context)
                if md_file:
                    published_files['markdown'] = str(md_file)

            # Generate PDF documentation
            if 'pdf' in self.config.formats:
                pdf_file = await self._generate_pdf_documentation(context)
                if pdf_file:
                    published_files['pdf'] = str(pdf_file)

            # Generate API reference
            ref_file = await self._generate_api_reference(context)
            if ref_file:
                published_files['api_reference'] = str(ref_file)

            # Create documentation bundle
            bundle_file = await self._create_documentation_bundle(published_files)
            if bundle_file:
                published_files['bundle'] = str(bundle_file)

            logger.info(f"Published documentation in {len(published_files)} formats")

        except Exception as e:
            logger.error(f"Failed to publish documentation: {e}", exc_info=True)

        return published_files

    def _prepare_template_context(self, openapi_spec: Dict[str, Any], examples: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Prepare template context from OpenAPI spec and examples."""
        info = openapi_spec.get('info', {})

        context = {
            'title': info.get('title', 'API Documentation'),
            'description': info.get('description', ''),
            'version': info.get('version', '1.0.0'),
            'contact': info.get('contact', {}),
            'license': info.get('license', {}),
            'servers': openapi_spec.get('servers', []),
            'paths': openapi_spec.get('paths', {}),
            'components': openapi_spec.get('components', {}),
            'security_schemes': openapi_spec.get('components', {}).get('securitySchemes', {}),
            'schemas': openapi_spec.get('components', {}).get('schemas', {}),
            'examples': examples or {},
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'openapi_version': openapi_spec.get('openapi', '3.0.0')
        }

        return context

    async def _generate_html_documentation(self, context: Dict[str, Any]) -> Optional[Path]:
        """Generate HTML documentation."""
        try:
            if not self.template_env:
                logger.warning("Template environment not available, skipping HTML generation")
                return None

            template = self.template_env.get_template('html_documentation.j2')
            html_content = template.render(**context)

            html_file = self.output_dir / 'index.html'
            with open(html_file, 'w', encoding='utf-8') as f:
                f.write(html_content)

            logger.info(f"Generated HTML documentation: {html_file}")
            return html_file

        except Exception as e:
            logger.error(f"Failed to generate HTML documentation: {e}")
            return None

    async def _generate_markdown_documentation(self, context: Dict[str, Any]) -> Optional[Path]:
        """Generate Markdown documentation."""
        try:
            if not self.template_env:
                logger.warning("Template environment not available, skipping Markdown generation")
                return None

            template = self.template_env.get_template('markdown_documentation.j2')
            md_content = template.render(**context)

            md_file = self.output_dir / 'README.md'
            with open(md_file, 'w', encoding='utf-8') as f:
                f.write(md_content)

            logger.info(f"Generated Markdown documentation: {md_file}")
            return md_file

        except Exception as e:
            logger.error(f"Failed to generate Markdown documentation: {e}")
            return None

    async def _generate_pdf_documentation(self, context: Dict[str, Any]) -> Optional[Path]:
        """Generate PDF documentation."""
        try:
            if not HTML or not CSS:
                logger.warning("WeasyPrint not available, skipping PDF generation")
                return None

            # First generate HTML content
            html_file = await self._generate_html_documentation(context)
            if not html_file:
                return None

            # Convert HTML to PDF
            pdf_file = self.output_dir / 'api_documentation.pdf'

            # Create PDF-specific CSS
            pdf_css = CSS(string='''
                @page {
                    size: A4;
                    margin: 2cm;
                }
                body {
                    font-family: 'DejaVu Sans', sans-serif;
                    font-size: 10pt;
                    line-height: 1.4;
                }
                .header {
                    background: #667eea !important;
                    -webkit-print-color-adjust: exact;
                }
                .method {
                    -webkit-print-color-adjust: exact;
                }
                .code-block {
                    background-color: #f8f9fa !important;
                    -webkit-print-color-adjust: exact;
                    font-size: 8pt;
                }
                @media print {
                    .nav { display: none; }
                    .section { break-inside: avoid; }
                }
            ''')

            HTML(filename=str(html_file)).write_pdf(str(pdf_file), stylesheets=[pdf_css])

            logger.info(f"Generated PDF documentation: {pdf_file}")
            return pdf_file

        except Exception as e:
            logger.error(f"Failed to generate PDF documentation: {e}")
            return None

    async def _generate_api_reference(self, context: Dict[str, Any]) -> Optional[Path]:
        """Generate API reference documentation."""
        try:
            if not self.template_env:
                logger.warning("Template environment not available, skipping API reference generation")
                return None

            template = self.template_env.get_template('api_reference.j2')
            ref_content = template.render(**context)

            ref_file = self.output_dir / 'api_reference.md'
            with open(ref_file, 'w', encoding='utf-8') as f:
                f.write(ref_content)

            logger.info(f"Generated API reference: {ref_file}")
            return ref_file

        except Exception as e:
            logger.error(f"Failed to generate API reference: {e}")
            return None

    async def _create_documentation_bundle(self, published_files: Dict[str, str]) -> Optional[Path]:
        """Create a ZIP bundle of all documentation files."""
        try:
            bundle_file = self.output_dir / 'documentation_bundle.zip'

            with zipfile.ZipFile(bundle_file, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Add published files
                for file_type, file_path in published_files.items():
                    if file_type != 'bundle':  # Don't include the bundle itself
                        path_obj = Path(file_path)
                        if path_obj.exists():
                            zipf.write(path_obj, path_obj.name)

                # Add OpenAPI spec
                openapi_file = self.output_dir / 'openapi.json'
                if openapi_file.exists():
                    zipf.write(openapi_file, 'openapi.json')

                # Add examples directory
                examples_dir = self.output_dir / 'examples'
                if examples_dir.exists():
                    for example_file in examples_dir.rglob('*'):
                        if example_file.is_file():
                            rel_path = example_file.relative_to(self.output_dir)
                            zipf.write(example_file, str(rel_path))

                # Add templates directory
                templates_dir = self.output_dir / 'templates'
                if templates_dir.exists():
                    for template_file in templates_dir.rglob('*'):
                        if template_file.is_file():
                            rel_path = template_file.relative_to(self.output_dir)
                            zipf.write(template_file, str(rel_path))

            logger.info(f"Created documentation bundle: {bundle_file}")
            return bundle_file

        except Exception as e:
            logger.error(f"Failed to create documentation bundle: {e}")
            return None

    async def generate_postman_collection(self, openapi_spec: Dict[str, Any]) -> Optional[str]:
        """Generate Postman collection from OpenAPI spec."""
        try:
            collection = {
                "info": {
                    "name": openapi_spec.get('info', {}).get('title', 'API Collection'),
                    "description": openapi_spec.get('info', {}).get('description', ''),
                    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
                },
                "variable": [
                    {
                        "key": "baseUrl",
                        "value": openapi_spec.get('servers', [{}])[0].get('url', 'http://localhost:8000'),
                        "type": "string"
                    }
                ],
                "item": []
            }

            # Add authentication if present
            security_schemes = openapi_spec.get('components', {}).get('securitySchemes', {})
            if security_schemes:
                collection["auth"] = {
                    "type": "bearer",
                    "bearer": [
                        {
                            "key": "token",
                            "value": "{{api_token}}",
                            "type": "string"
                        }
                    ]
                }
                collection["variable"].append({
                    "key": "api_token",
                    "value": "your-api-token-here",
                    "type": "string"
                })

            # Process each endpoint
            for path, path_item in openapi_spec.get('paths', {}).items():
                for method, operation in path_item.items():
                    if method.upper() not in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']:
                        continue

                    request_item = {
                        "name": operation.get('summary', f"{method.upper()} {path}"),
                        "request": {
                            "method": method.upper(),
                            "header": [
                                {
                                    "key": "Content-Type",
                                    "value": "application/json",
                                    "type": "text"
                                }
                            ],
                            "url": {
                                "raw": f"{{{{baseUrl}}}}{path}",
                                "host": ["{{baseUrl}}"],
                                "path": [p for p in path.split('/') if p]
                            }
                        },
                        "response": []
                    }

                    # Add parameters
                    if 'parameters' in operation:
                        query_params = []
                        path_variables = []

                        for param in operation['parameters']:
                            if param.get('in') == 'query':
                                query_params.append({
                                    "key": param.get('name'),
                                    "value": str(param.get('example', 'example-value')),
                                    "disabled": not param.get('required', False)
                                })
                            elif param.get('in') == 'path':
                                path_variables.append({
                                    "key": param.get('name'),
                                    "value": str(param.get('example', 'example-value'))
                                })

                        if query_params:
                            request_item["request"]["url"]["query"] = query_params
                        if path_variables:
                            request_item["request"]["url"]["variable"] = path_variables

                    # Add request body
                    if 'requestBody' in operation and method.upper() in ['POST', 'PUT', 'PATCH']:
                        content = operation['requestBody'].get('content', {})
                        json_content = content.get('application/json', {})
                        if json_content:
                            request_item["request"]["body"] = {
                                "mode": "raw",
                                "raw": json.dumps(json_content.get('example', {}), indent=2),
                                "options": {
                                    "raw": {
                                        "language": "json"
                                    }
                                }
                            }

                    collection["item"].append(request_item)

            # Save collection
            collection_file = self.output_dir / 'postman_collection.json'
            with open(collection_file, 'w', encoding='utf-8') as f:
                json.dump(collection, f, indent=2)

            logger.info(f"Generated Postman collection: {collection_file}")
            return str(collection_file)

        except Exception as e:
            logger.error(f"Failed to generate Postman collection: {e}")
            return None

    async def republish_changed_docs(self, changed_files: Set[str], openapi_spec: Dict[str, Any]) -> Dict[str, str]:
        """Republish documentation for changed files."""
        logger.info(f"Republishing documentation for {len(changed_files)} changed files")

        # For simplicity, republish all formats
        # In a more sophisticated implementation, you could do incremental updates
        return await self.publish_all_formats(openapi_spec)

    async def deploy_documentation(self, target: str = 'local') -> bool:
        """Deploy documentation to specified target."""
        logger.info(f"Deploying documentation to {target}")

        try:
            if target == 'local':
                # For local deployment, just ensure files are in the output directory
                return True

            elif target == 'github-pages':
                return await self._deploy_to_github_pages()

            elif target == 's3':
                return await self._deploy_to_s3()

            else:
                logger.warning(f"Unsupported deployment target: {target}")
                return False

        except Exception as e:
            logger.error(f"Failed to deploy documentation: {e}")
            return False

    async def _deploy_to_github_pages(self) -> bool:
        """Deploy to GitHub Pages."""
        try:
            # This would typically involve committing to a gh-pages branch
            # For now, just create a basic deployment structure

            gh_pages_dir = self.output_dir.parent / 'gh-pages'
            gh_pages_dir.mkdir(exist_ok=True)

            # Copy documentation files
            for item in self.output_dir.iterdir():
                if item.is_file():
                    shutil.copy2(item, gh_pages_dir)
                elif item.is_dir() and item.name in ['examples', 'templates']:
                    shutil.copytree(item, gh_pages_dir / item.name, dirs_exist_ok=True)

            # Create CNAME file if needed
            cname_file = gh_pages_dir / 'CNAME'
            if not cname_file.exists() and hasattr(self.config, 'custom_domain'):
                with open(cname_file, 'w') as f:
                    f.write(self.config.custom_domain)

            logger.info(f"Prepared GitHub Pages deployment in {gh_pages_dir}")
            return True

        except Exception as e:
            logger.error(f"Failed to deploy to GitHub Pages: {e}")
            return False

    async def _deploy_to_s3(self) -> bool:
        """Deploy to AWS S3."""
        try:
            # This would require boto3 and AWS credentials
            # For now, just log the intent
            logger.info("S3 deployment would require AWS credentials and boto3")
            return True

        except Exception as e:
            logger.error(f"Failed to deploy to S3: {e}")
            return False

    def get_published_files(self) -> List[Dict[str, Any]]:
        """Get list of published documentation files."""
        files = []

        for file_path in self.output_dir.rglob('*'):
            if file_path.is_file() and not file_path.name.startswith('.'):
                files.append({
                    'name': file_path.name,
                    'path': str(file_path),
                    'size': file_path.stat().st_size,
                    'modified': datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
                    'type': file_path.suffix[1:] if file_path.suffix else 'unknown'
                })

        return files