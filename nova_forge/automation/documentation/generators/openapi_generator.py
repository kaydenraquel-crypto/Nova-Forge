"""
OpenAPI documentation generator for Nova Forge services.
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import aiohttp
from openapi_spec_validator import validate_spec
from openapi_core import create_spec
import yaml

from ..config.documentation_config import DocumentationConfig


class OpenAPIGenerator:
    """
    Generates comprehensive OpenAPI documentation for Nova Forge services.

    Features:
    - Automatic OpenAPI spec collection from services
    - Spec validation and enhancement
    - Cross-service API relationship mapping
    - Interactive documentation generation
    """

    def __init__(self, config: DocumentationConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self._session: Optional[aiohttp.ClientSession] = None
        self._collected_specs: Dict[str, Any] = {}
        self._validation_results: Dict[str, List[str]] = {}

    async def __aenter__(self):
        """Async context manager entry."""
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.config.max_workers)
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._session:
            await self._session.close()

    async def collect_openapi_spec(self, service_name: str, base_url: str, openapi_path: str) -> Optional[Dict[str, Any]]:
        """Collect OpenAPI specification from a service."""
        if not self._session:
            raise RuntimeError("OpenAPIGenerator must be used as async context manager")

        spec_url = f"{base_url.rstrip('/')}{openapi_path}"
        self.logger.info(f"Collecting OpenAPI spec from {spec_url}")

        try:
            async with self._session.get(spec_url) as response:
                if response.status == 200:
                    content_type = response.headers.get('content-type', '')

                    if 'application/json' in content_type:
                        spec_data = await response.json()
                    elif 'application/yaml' in content_type or 'text/yaml' in content_type:
                        spec_text = await response.text()
                        spec_data = yaml.safe_load(spec_text)
                    else:
                        # Try to parse as JSON first, then YAML
                        spec_text = await response.text()
                        try:
                            spec_data = json.loads(spec_text)
                        except json.JSONDecodeError:
                            spec_data = yaml.safe_load(spec_text)

                    # Enhance spec with service metadata
                    enhanced_spec = self._enhance_spec(spec_data, service_name, base_url)
                    self._collected_specs[service_name] = enhanced_spec

                    self.logger.info(f"Successfully collected OpenAPI spec for {service_name}")
                    return enhanced_spec

                else:
                    self.logger.warning(f"Failed to collect OpenAPI spec for {service_name}: HTTP {response.status}")
                    return None

        except Exception as e:
            self.logger.error(f"Error collecting OpenAPI spec for {service_name}: {e}")
            return None

    def _enhance_spec(self, spec: Dict[str, Any], service_name: str, base_url: str) -> Dict[str, Any]:
        """Enhance OpenAPI spec with Nova Forge specific metadata."""
        enhanced_spec = spec.copy()

        # Add Nova Forge metadata
        enhanced_spec.setdefault('info', {})
        enhanced_spec['info']['x-nova-forge'] = {
            'service_name': service_name,
            'base_url': base_url,
            'collected_at': asyncio.get_event_loop().time(),
            'collection_method': 'automatic'
        }

        # Ensure servers section includes the base URL
        if 'servers' not in enhanced_spec:
            enhanced_spec['servers'] = []

        # Add base URL as primary server if not already present
        existing_urls = [server.get('url', '') for server in enhanced_spec['servers']]
        if base_url not in existing_urls:
            enhanced_spec['servers'].insert(0, {
                'url': base_url,
                'description': f'{service_name} service'
            })

        # Add tags for organization
        if 'tags' not in enhanced_spec:
            enhanced_spec['tags'] = []

        service_tag = {
            'name': service_name,
            'description': f'APIs for {service_name} service'
        }

        # Check if tag already exists
        tag_names = [tag.get('name') for tag in enhanced_spec['tags']]
        if service_name not in tag_names:
            enhanced_spec['tags'].append(service_tag)

        # Tag all operations with service name
        if 'paths' in enhanced_spec:
            for path, path_item in enhanced_spec['paths'].items():
                for method, operation in path_item.items():
                    if isinstance(operation, dict) and 'tags' in operation:
                        if service_name not in operation['tags']:
                            operation['tags'].append(service_name)
                    elif isinstance(operation, dict):
                        operation['tags'] = [service_name]

        return enhanced_spec

    async def validate_spec(self, service_name: str, spec: Dict[str, Any]) -> List[str]:
        """Validate OpenAPI specification and return list of issues."""
        issues = []

        try:
            # Basic OpenAPI spec validation
            validate_spec(spec)
            self.logger.info(f"OpenAPI spec validation passed for {service_name}")

        except Exception as e:
            issue = f"OpenAPI validation failed: {str(e)}"
            issues.append(issue)
            self.logger.warning(f"OpenAPI spec validation failed for {service_name}: {e}")

        # Custom Nova Forge validations
        issues.extend(self._validate_nova_forge_conventions(spec, service_name))

        self._validation_results[service_name] = issues
        return issues

    def _validate_nova_forge_conventions(self, spec: Dict[str, Any], service_name: str) -> List[str]:
        """Validate Nova Forge specific conventions."""
        issues = []

        # Check for required endpoints
        required_endpoints = ['/health']
        if 'paths' in spec:
            existing_paths = list(spec['paths'].keys())

            for required_path in required_endpoints:
                if not any(path.endswith(required_path) for path in existing_paths):
                    issues.append(f"Missing required endpoint: {required_path}")

        # Check for proper error responses
        if 'paths' in spec:
            for path, path_item in spec['paths'].items():
                for method, operation in path_item.items():
                    if isinstance(operation, dict) and 'responses' in operation:
                        responses = operation['responses']

                        # Check for standard error responses
                        if '400' not in responses:
                            issues.append(f"Missing 400 Bad Request response in {method.upper()} {path}")
                        if '500' not in responses:
                            issues.append(f"Missing 500 Internal Server Error response in {method.upper()} {path}")

        # Check for security schemes
        if service_name != 'ui_frontend':  # UI frontend typically doesn't require auth
            if 'components' not in spec or 'securitySchemes' not in spec.get('components', {}):
                issues.append("Missing security schemes definition")

        return issues

    async def generate_combined_spec(self) -> Dict[str, Any]:
        """Generate a combined OpenAPI specification for all services."""
        if not self._collected_specs:
            self.logger.warning("No collected specs available for combination")
            return {}

        combined_spec = {
            'openapi': '3.0.3',
            'info': {
                'title': f'{self.config.project_name} API',
                'version': self.config.project_version,
                'description': f'Combined API specification for {self.config.project_description}',
                'x-nova-forge': {
                    'combined_spec': True,
                    'services_included': list(self._collected_specs.keys()),
                    'generated_at': asyncio.get_event_loop().time()
                }
            },
            'servers': [],
            'paths': {},
            'components': {
                'schemas': {},
                'securitySchemes': {},
                'responses': {},
                'parameters': {}
            },
            'tags': []
        }

        # Combine all service specs
        for service_name, spec in self._collected_specs.items():
            # Add servers
            if 'servers' in spec:
                for server in spec['servers']:
                    if server not in combined_spec['servers']:
                        combined_spec['servers'].append(server)

            # Add paths with service prefix
            if 'paths' in spec:
                for path, path_item in spec['paths'].items():
                    prefixed_path = f"/{service_name}{path}" if not path.startswith(f"/{service_name}") else path
                    combined_spec['paths'][prefixed_path] = path_item

            # Add components
            if 'components' in spec:
                for component_type in ['schemas', 'securitySchemes', 'responses', 'parameters']:
                    if component_type in spec['components']:
                        for name, component in spec['components'][component_type].items():
                            # Prefix with service name to avoid conflicts
                            prefixed_name = f"{service_name}_{name}"
                            combined_spec['components'][component_type][prefixed_name] = component

            # Add tags
            if 'tags' in spec:
                for tag in spec['tags']:
                    if tag not in combined_spec['tags']:
                        combined_spec['tags'].append(tag)

        return combined_spec

    async def generate_documentation(self, service_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Generate OpenAPI documentation for all services."""
        self.logger.info("Starting OpenAPI documentation generation...")

        docs_data = {
            'services': {},
            'combined_spec': {},
            'validation_results': {},
            'generation_metadata': {
                'services_processed': 0,
                'specs_collected': 0,
                'validation_errors': 0
            }
        }

        async with self:
            # Process each service
            tasks = []
            for service_name, metadata in service_metadata.items():
                service_config = self.config.get_service_by_name(service_name)
                if service_config:
                    task = self._process_service(service_name, service_config)
                    tasks.append(task)

            # Execute in parallel
            if self.config.parallel_generation:
                results = await asyncio.gather(*tasks, return_exceptions=True)
            else:
                results = []
                for task in tasks:
                    try:
                        result = await task
                        results.append(result)
                    except Exception as e:
                        results.append(e)

            # Process results
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    self.logger.error(f"Service processing failed: {result}")
                    docs_data['generation_metadata']['validation_errors'] += 1
                elif result:
                    service_name, spec_data = result
                    docs_data['services'][service_name] = spec_data
                    docs_data['generation_metadata']['specs_collected'] += 1

                docs_data['generation_metadata']['services_processed'] += 1

            # Generate combined specification
            if self._collected_specs:
                combined_spec = await self.generate_combined_spec()
                docs_data['combined_spec'] = combined_spec

            # Add validation results
            docs_data['validation_results'] = self._validation_results

        self.logger.info(f"OpenAPI documentation generation completed. "
                        f"Processed {docs_data['generation_metadata']['services_processed']} services, "
                        f"collected {docs_data['generation_metadata']['specs_collected']} specs")

        return docs_data

    async def _process_service(self, service_name: str, service_config) -> Optional[Tuple[str, Dict[str, Any]]]:
        """Process a single service for OpenAPI documentation."""
        try:
            # Collect OpenAPI spec
            spec = await self.collect_openapi_spec(
                service_name,
                service_config.base_url,
                service_config.openapi_path
            )

            if not spec:
                return None

            # Validate spec if enabled
            validation_issues = []
            if self.config.validate_openapi_specs:
                validation_issues = await self.validate_spec(service_name, spec)

            service_docs = {
                'service_name': service_name,
                'base_url': service_config.base_url,
                'openapi_spec': spec,
                'validation_issues': validation_issues,
                'endpoint_count': len(spec.get('paths', {})),
                'schema_count': len(spec.get('components', {}).get('schemas', {}))
            }

            return service_name, service_docs

        except Exception as e:
            self.logger.error(f"Failed to process service {service_name}: {e}")
            return None

    def get_status(self) -> Dict[str, Any]:
        """Get current status of OpenAPI generator."""
        return {
            'specs_collected': len(self._collected_specs),
            'services_validated': len(self._validation_results),
            'total_validation_issues': sum(len(issues) for issues in self._validation_results.values()),
            'collected_services': list(self._collected_specs.keys())
        }