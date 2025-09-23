"""
Multi-format publisher for Nova Forge documentation.
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
import weasyprint
from markdown import markdown
import subprocess

from ..config.documentation_config import DocumentationConfig


class MultiFormatPublisher:
    """
    Publishes Nova Forge documentation in multiple formats.

    Supported formats:
    - HTML (interactive documentation)
    - PDF (printable documentation)
    - Markdown (GitHub-compatible)
    - JSON (raw data export)
    - YAML (configuration export)
    """

    def __init__(self, config: DocumentationConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self._template_env: Optional[Environment] = None
        self._output_paths: Dict[str, Path] = {}

    def _setup_template_environment(self):
        """Setup Jinja2 template environment."""
        template_dir = self.config.template_dir
        if not template_dir.exists():
            template_dir.mkdir(parents=True, exist_ok=True)

        self._template_env = Environment(
            loader=FileSystemLoader([str(template_dir), str(template_dir / "layouts"), str(template_dir / "pages")]),
            autoescape=select_autoescape(['html', 'xml']),
            trim_blocks=True,
            lstrip_blocks=True
        )

        # Add custom filters
        self._template_env.filters.update({
            'tojson': json.dumps,
            'toyaml': yaml.dump,
            'markdown': lambda text: markdown(text) if text else ''
        })

    async def publish_html(self, docs_data: Dict[str, Any]) -> str:
        """Publish documentation as interactive HTML."""
        self.logger.info("Publishing HTML documentation...")

        if not self._template_env:
            self._setup_template_environment()

        output_dir = self.config.output_dir / "html"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Prepare template context
        context = self._prepare_template_context(docs_data)

        try:
            # Generate main index page
            index_template = self._template_env.get_template("layouts/base.html")
            index_html = index_template.render(**context)

            index_path = output_dir / "index.html"
            index_path.write_text(index_html, encoding='utf-8')

            # Generate API reference page
            if 'services' in docs_data and docs_data['services']:
                api_template = self._template_env.get_template("pages/api_reference.html")

                api_context = context.copy()
                api_context.update({
                    'services': docs_data['services'],
                    'openapi_specs': docs_data.get('openapi', {}),
                    'total_endpoints': self._count_total_endpoints(docs_data)
                })

                api_html = api_template.render(**api_context)
                api_path = output_dir / "api_reference.html"
                api_path.write_text(api_html, encoding='utf-8')

            # Generate code examples page
            if 'examples' in docs_data and docs_data['examples']:
                examples_template = self._template_env.get_template("pages/code_examples.html")

                examples_context = context.copy()
                examples_context.update({
                    'examples': docs_data['examples'],
                    'total_examples': self._count_total_examples(docs_data),
                    'languages': self._get_supported_languages(docs_data)
                })

                examples_html = examples_template.render(**examples_context)
                examples_path = output_dir / "code_examples.html"
                examples_path.write_text(examples_html, encoding='utf-8')

            # Copy static assets
            await self._copy_static_assets(output_dir)

            self._output_paths['html'] = str(index_path)
            self.logger.info(f"HTML documentation published to {output_dir}")
            return str(output_dir)

        except Exception as e:
            self.logger.error(f"HTML publishing failed: {e}")
            raise

    async def publish_pdf(self, docs_data: Dict[str, Any]) -> str:
        """Publish documentation as PDF."""
        self.logger.info("Publishing PDF documentation...")

        # First generate HTML version for PDF conversion
        html_dir = await self.publish_html(docs_data)
        html_path = Path(html_dir) / "index.html"

        output_dir = self.config.output_dir / "pdf"
        output_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = output_dir / f"{self.config.project_name.lower().replace(' ', '_')}_api_docs.pdf"

        try:
            # Convert HTML to PDF using weasyprint
            html_content = html_path.read_text(encoding='utf-8')

            # Modify HTML for better PDF rendering
            pdf_html = self._prepare_html_for_pdf(html_content)

            # Generate PDF
            weasyprint.HTML(string=pdf_html, base_url=str(html_path.parent)).write_pdf(
                str(pdf_path),
                **self.config.publishing.pdf_options
            )

            self._output_paths['pdf'] = str(pdf_path)
            self.logger.info(f"PDF documentation published to {pdf_path}")
            return str(pdf_path)

        except Exception as e:
            self.logger.error(f"PDF publishing failed: {e}")
            # Fallback: try using wkhtmltopdf if available
            try:
                return await self._publish_pdf_wkhtmltopdf(html_path, pdf_path)
            except Exception as fallback_error:
                self.logger.error(f"PDF fallback also failed: {fallback_error}")
                raise e

    async def _publish_pdf_wkhtmltopdf(self, html_path: Path, pdf_path: Path) -> str:
        """Fallback PDF generation using wkhtmltopdf."""
        self.logger.info("Attempting PDF generation with wkhtmltopdf...")

        cmd = [
            "wkhtmltopdf",
            "--page-size", "A4",
            "--margin-top", "1in",
            "--margin-right", "1in",
            "--margin-bottom", "1in",
            "--margin-left", "1in",
            "--enable-local-file-access",
            str(html_path),
            str(pdf_path)
        ]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                self._output_paths['pdf'] = str(pdf_path)
                self.logger.info(f"PDF generated successfully with wkhtmltopdf: {pdf_path}")
                return str(pdf_path)
            else:
                raise Exception(f"wkhtmltopdf failed: {stderr.decode()}")

        except FileNotFoundError:
            raise Exception("wkhtmltopdf not found. Please install wkhtmltopdf or weasyprint dependencies.")

    def _prepare_html_for_pdf(self, html_content: str) -> str:
        """Prepare HTML content for PDF conversion."""
        # Remove interactive elements and optimize for print
        modifications = [
            # Remove JavaScript
            ('<script[^>]*>.*?</script>', ''),
            # Remove navigation elements
            ('<nav class="sidebar[^>]*>.*?</nav>', ''),
            # Adjust margins and layout for PDF
            ('margin-left: 280px;', 'margin-left: 0;'),
            # Remove copy buttons
            ('<button[^>]*fas fa-copy[^>]*>.*?</button>', ''),
            # Simplify responsive classes
            ('d-md-block', 'd-block'),
            ('d-md-none', 'd-none'),
        ]

        import re
        modified_html = html_content
        for pattern, replacement in modifications:
            modified_html = re.sub(pattern, replacement, modified_html, flags=re.DOTALL | re.IGNORECASE)

        # Add PDF-specific styles
        pdf_styles = """
        <style>
            @media print {
                .sidebar { display: none !important; }
                .main-content { margin-left: 0 !important; }
                .endpoint-card { break-inside: avoid; }
                .code-block { break-inside: avoid; }
                h1, h2, h3 { break-after: avoid; }
            }
            body { font-size: 12px; line-height: 1.4; }
            .code-block { font-size: 10px; }
        </style>
        </head>
        """

        modified_html = modified_html.replace('</head>', pdf_styles)
        return modified_html

    async def publish_markdown(self, docs_data: Dict[str, Any]) -> str:
        """Publish documentation as Markdown files."""
        self.logger.info("Publishing Markdown documentation...")

        output_dir = self.config.output_dir / "markdown"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Generate main README
        readme_content = self._generate_markdown_readme(docs_data)
        readme_path = output_dir / "README.md"
        readme_path.write_text(readme_content, encoding='utf-8')

        # Generate service-specific markdown files
        if 'services' in docs_data:
            for service_name, service_data in docs_data['services'].items():
                service_md = self._generate_service_markdown(service_name, service_data, docs_data)
                service_path = output_dir / f"{service_name}.md"
                service_path.write_text(service_md, encoding='utf-8')

        # Generate API reference
        if 'openapi' in docs_data:
            api_md = self._generate_api_reference_markdown(docs_data)
            api_path = output_dir / "api_reference.md"
            api_path.write_text(api_md, encoding='utf-8')

        # Generate code examples
        if 'examples' in docs_data:
            examples_md = self._generate_examples_markdown(docs_data)
            examples_path = output_dir / "code_examples.md"
            examples_path.write_text(examples_md, encoding='utf-8')

        self._output_paths['markdown'] = str(readme_path)
        self.logger.info(f"Markdown documentation published to {output_dir}")
        return str(output_dir)

    async def publish_json(self, docs_data: Dict[str, Any]) -> str:
        """Publish documentation as JSON."""
        self.logger.info("Publishing JSON documentation...")

        output_dir = self.config.output_dir / "json"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Export complete documentation data
        json_path = output_dir / f"{self.config.project_name.lower().replace(' ', '_')}_docs.json"

        # Prepare JSON data (remove non-serializable objects)
        json_data = self._prepare_json_data(docs_data)

        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)

        # Export individual service specs
        if 'openapi' in docs_data and 'services' in docs_data['openapi']:
            for service_name, service_spec in docs_data['openapi']['services'].items():
                if 'openapi_spec' in service_spec:
                    spec_path = output_dir / f"{service_name}_openapi.json"
                    with open(spec_path, 'w', encoding='utf-8') as f:
                        json.dump(service_spec['openapi_spec'], f, indent=2)

        self._output_paths['json'] = str(json_path)
        self.logger.info(f"JSON documentation published to {output_dir}")
        return str(json_path)

    async def publish_yaml(self, docs_data: Dict[str, Any]) -> str:
        """Publish documentation as YAML."""
        self.logger.info("Publishing YAML documentation...")

        output_dir = self.config.output_dir / "yaml"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Export complete documentation data
        yaml_path = output_dir / f"{self.config.project_name.lower().replace(' ', '_')}_docs.yaml"

        # Prepare YAML data
        yaml_data = self._prepare_json_data(docs_data)

        with open(yaml_path, 'w', encoding='utf-8') as f:
            yaml.dump(yaml_data, f, default_flow_style=False, allow_unicode=True, indent=2)

        self._output_paths['yaml'] = str(yaml_path)
        self.logger.info(f"YAML documentation published to {output_dir}")
        return str(yaml_path)

    async def publish_all_formats(self, docs_data: Dict[str, Any]) -> Dict[str, str]:
        """Publish documentation in all configured formats."""
        self.logger.info("Publishing documentation in all formats...")

        published_files = {}
        errors = []

        # Publish each format
        for format_type in self.config.publishing.formats:
            try:
                if format_type == "html":
                    path = await self.publish_html(docs_data)
                elif format_type == "pdf":
                    path = await self.publish_pdf(docs_data)
                elif format_type == "markdown":
                    path = await self.publish_markdown(docs_data)
                elif format_type == "json":
                    path = await self.publish_json(docs_data)
                elif format_type == "yaml":
                    path = await self.publish_yaml(docs_data)
                else:
                    self.logger.warning(f"Unsupported format: {format_type}")
                    continue

                published_files[format_type] = path

            except Exception as e:
                error_msg = f"Failed to publish {format_type}: {e}"
                self.logger.error(error_msg)
                errors.append(error_msg)

        if errors:
            self.logger.warning(f"Publishing completed with {len(errors)} errors")

        self.logger.info(f"Documentation published in {len(published_files)} formats")
        return published_files

    def _prepare_template_context(self, docs_data: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare context data for template rendering."""
        return {
            'project_name': self.config.project_name,
            'project_version': self.config.project_version,
            'project_description': self.config.project_description,
            'logo_path': self.config.templates.logo_path,
            'generation_timestamp': docs_data.get('metadata', {}).get('start_time', 0),
            'services': docs_data.get('services', {}),
            'openapi_specs': docs_data.get('openapi', {}),
            'examples': docs_data.get('examples', {}),
            'total_services': len(docs_data.get('services', {})),
            'total_endpoints': self._count_total_endpoints(docs_data),
            'total_examples': self._count_total_examples(docs_data),
            'languages': self._get_supported_languages(docs_data)
        }

    def _count_total_endpoints(self, docs_data: Dict[str, Any]) -> int:
        """Count total number of API endpoints."""
        total = 0
        if 'openapi' in docs_data and 'services' in docs_data['openapi']:
            for service_spec in docs_data['openapi']['services'].values():
                if 'openapi_spec' in service_spec:
                    paths = service_spec['openapi_spec'].get('paths', {})
                    for path_methods in paths.values():
                        total += len([m for m in path_methods.keys() if m.upper() in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']])
        return total

    def _count_total_examples(self, docs_data: Dict[str, Any]) -> int:
        """Count total number of code examples."""
        total = 0
        if 'examples' in docs_data:
            for service_examples in docs_data['examples'].values():
                if isinstance(service_examples, dict) and 'examples' in service_examples:
                    total += len(service_examples['examples'])
        return total

    def _get_supported_languages(self, docs_data: Dict[str, Any]) -> List[str]:
        """Get list of supported programming languages."""
        languages = set()
        if 'examples' in docs_data:
            for service_examples in docs_data['examples'].values():
                if isinstance(service_examples, dict) and 'examples' in service_examples:
                    for example in service_examples['examples']:
                        if 'language' in example:
                            languages.add(example['language'])
        return sorted(list(languages))

    def _generate_markdown_readme(self, docs_data: Dict[str, Any]) -> str:
        """Generate main README.md content."""
        content = f"""# {self.config.project_name} API Documentation

{self.config.project_description}

## Overview

This documentation provides comprehensive information about the {self.config.project_name} APIs, including:

- Service architecture and endpoints
- Code examples in multiple languages
- Integration guides and best practices

## Services

"""

        if 'services' in docs_data:
            for service_name, service_data in docs_data['services'].items():
                status = "✅ Healthy" if service_data.get('health_status', {}).get('is_healthy') else "❌ Unhealthy"
                content += f"- **{service_name}**: {service_data.get('base_url', 'N/A')} - {status}\n"

        content += f"""
## Documentation Formats

- [API Reference](api_reference.md) - Complete API endpoint documentation
- [Code Examples](code_examples.md) - Ready-to-use code samples
- Individual service documentation:
"""

        if 'services' in docs_data:
            for service_name in docs_data['services'].keys():
                content += f"  - [{service_name}]({service_name}.md)\n"

        content += f"""
## Quick Start

1. Choose your preferred programming language
2. Install required dependencies
3. Obtain API credentials
4. Start making requests using the provided examples

Generated on: {docs_data.get('metadata', {}).get('start_time', 'Unknown')}
"""

        return content

    def _generate_service_markdown(self, service_name: str, service_data: Dict[str, Any], docs_data: Dict[str, Any]) -> str:
        """Generate markdown documentation for a specific service."""
        content = f"""# {service_name.title()} Service API

## Service Information

- **Base URL**: `{service_data.get('base_url', 'N/A')}`
- **Health Status**: {'✅ Healthy' if service_data.get('health_status', {}).get('is_healthy') else '❌ Unhealthy'}
- **Authentication Required**: {'Yes' if service_data.get('metadata', {}).get('auth_required') else 'No'}

## Performance Metrics

"""

        if 'performance' in service_data:
            perf = service_data['performance']
            content += f"""- **Availability**: {perf.get('availability_percentage', 0):.1f}%
- **Average Response Time**: {perf.get('average_response_time_ms', 0):.0f}ms
- **Min Response Time**: {perf.get('min_response_time_ms', 0):.0f}ms
- **Max Response Time**: {perf.get('max_response_time_ms', 0):.0f}ms

"""

        content += "## Available Endpoints\n\n"

        # Add endpoints from OpenAPI spec if available
        if 'openapi' in docs_data and 'services' in docs_data['openapi'] and service_name in docs_data['openapi']['services']:
            spec = docs_data['openapi']['services'][service_name].get('openapi_spec', {})
            if 'paths' in spec:
                for path, path_item in spec['paths'].items():
                    for method, operation in path_item.items():
                        if method.upper() in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']:
                            content += f"### {method.upper()} {path}\n\n"
                            content += f"{operation.get('summary', 'No summary available')}\n\n"
                            if operation.get('description'):
                                content += f"{operation['description']}\n\n"

        return content

    def _generate_api_reference_markdown(self, docs_data: Dict[str, Any]) -> str:
        """Generate API reference markdown."""
        content = f"# {self.config.project_name} API Reference\n\n"

        if 'openapi' in docs_data and 'services' in docs_data['openapi']:
            for service_name, service_spec in docs_data['openapi']['services'].items():
                content += f"## {service_name.title()} API\n\n"

                spec = service_spec.get('openapi_spec', {})
                if 'info' in spec:
                    info = spec['info']
                    content += f"**Version**: {info.get('version', 'Unknown')}\n"
                    if 'description' in info:
                        content += f"**Description**: {info['description']}\n"
                    content += "\n"

                if 'paths' in spec:
                    for path, path_item in spec['paths'].items():
                        for method, operation in path_item.items():
                            if method.upper() in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']:
                                content += f"### {method.upper()} {path}\n\n"
                                content += f"{operation.get('summary', 'No summary available')}\n\n"

        return content

    def _generate_examples_markdown(self, docs_data: Dict[str, Any]) -> str:
        """Generate code examples markdown."""
        content = f"# {self.config.project_name} Code Examples\n\n"

        if 'examples' in docs_data:
            for service_name, service_examples in docs_data['examples'].items():
                content += f"## {service_name.title()} Examples\n\n"

                if isinstance(service_examples, dict) and 'examples' in service_examples:
                    # Group by operation
                    operations = {}
                    for example in service_examples['examples']:
                        op_id = example.get('operation_id', 'unknown')
                        if op_id not in operations:
                            operations[op_id] = []
                        operations[op_id].append(example)

                    for op_id, examples in operations.items():
                        if examples:
                            first_example = examples[0]
                            content += f"### {first_example.get('description', op_id)}\n\n"
                            content += f"**Endpoint**: `{first_example.get('method', 'GET')} {first_example.get('path', '')}`\n\n"

                            for example in examples:
                                lang = example.get('language', 'unknown')
                                content += f"#### {lang.title()}\n\n"
                                content += f"```{lang if lang != 'curl' else 'bash'}\n"
                                content += f"{example.get('code', '')}\n"
                                content += "```\n\n"

        return content

    def _prepare_json_data(self, docs_data: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare data for JSON serialization."""
        # Deep copy and clean data
        import copy
        clean_data = copy.deepcopy(docs_data)

        # Remove non-serializable objects
        def clean_dict(obj):
            if isinstance(obj, dict):
                return {k: clean_dict(v) for k, v in obj.items() if not k.startswith('_')}
            elif isinstance(obj, list):
                return [clean_dict(item) for item in obj]
            elif isinstance(obj, set):
                return list(obj)
            elif isinstance(obj, Path):
                return str(obj)
            else:
                return obj

        return clean_dict(clean_data)

    async def _copy_static_assets(self, output_dir: Path):
        """Copy static assets to output directory."""
        assets_dir = self.config.assets_dir
        if assets_dir.exists():
            import shutil
            target_assets_dir = output_dir / "assets"
            if target_assets_dir.exists():
                shutil.rmtree(target_assets_dir)
            shutil.copytree(assets_dir, target_assets_dir)

    def get_status(self) -> Dict[str, Any]:
        """Get current status of multi-format publisher."""
        return {
            'supported_formats': self.config.publishing.formats,
            'output_directory': str(self.config.output_dir),
            'published_files': self._output_paths.copy(),
            'template_environment_ready': self._template_env is not None
        }