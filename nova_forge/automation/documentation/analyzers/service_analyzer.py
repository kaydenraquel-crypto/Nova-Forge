"""
Service analyzer for Nova Forge documentation generation.
"""

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import aiohttp
import json

from ..config.documentation_config import DocumentationConfig


class ServiceAnalyzer:
    """
    Analyzes Nova Forge services to collect metadata for documentation.

    Features:
    - Service discovery and health checking
    - Endpoint enumeration and categorization
    - API versioning detection
    - Service dependency mapping
    - Performance characteristics analysis
    """

    def __init__(self, config: DocumentationConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self._session: Optional[aiohttp.ClientSession] = None
        self._discovered_services: Dict[str, Dict[str, Any]] = {}
        self._service_dependencies: Dict[str, Set[str]] = {}

    async def __aenter__(self):
        """Async context manager entry."""
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30.0)
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._session:
            await self._session.close()

    async def check_service_health(self, service_name: str, base_url: str, health_endpoint: str = "/health") -> Dict[str, Any]:
        """Check health status of a service."""
        if not self._session:
            raise RuntimeError("ServiceAnalyzer must be used as async context manager")

        health_url = f"{base_url.rstrip('/')}{health_endpoint}"
        self.logger.info(f"Checking health for {service_name} at {health_url}")

        health_info = {
            'service_name': service_name,
            'base_url': base_url,
            'health_url': health_url,
            'is_healthy': False,
            'response_time_ms': 0,
            'status_code': None,
            'error': None,
            'health_data': None
        }

        try:
            start_time = asyncio.get_event_loop().time()

            async with self._session.get(health_url) as response:
                end_time = asyncio.get_event_loop().time()
                health_info['response_time_ms'] = (end_time - start_time) * 1000
                health_info['status_code'] = response.status

                if response.status == 200:
                    health_info['is_healthy'] = True

                    # Try to parse health response
                    try:
                        if 'json' in response.content_type:
                            health_info['health_data'] = await response.json()
                        else:
                            health_info['health_data'] = {'status': await response.text()}
                    except Exception:
                        health_info['health_data'] = {'status': 'healthy'}

                else:
                    health_info['error'] = f"HTTP {response.status}"
                    try:
                        error_text = await response.text()
                        health_info['error'] += f": {error_text}"
                    except Exception:
                        pass

        except Exception as e:
            health_info['error'] = str(e)
            self.logger.warning(f"Health check failed for {service_name}: {e}")

        return health_info

    async def discover_service_endpoints(self, service_name: str, base_url: str) -> List[Dict[str, Any]]:
        """Discover available endpoints for a service."""
        discovered_endpoints = []

        # Common endpoint patterns to check
        common_endpoints = [
            ("/health", "GET", "Health check endpoint"),
            ("/docs", "GET", "API documentation"),
            ("/openapi.json", "GET", "OpenAPI specification"),
            ("/metrics", "GET", "Service metrics"),
            ("/version", "GET", "Version information"),
            ("/status", "GET", "Service status"),
            ("/api/v1", "GET", "API v1 base"),
            ("/api/health", "GET", "API health check"),
        ]

        if not self._session:
            return discovered_endpoints

        for endpoint_path, method, description in common_endpoints:
            try:
                endpoint_url = f"{base_url.rstrip('/')}{endpoint_path}"

                async with self._session.request(method, endpoint_url) as response:
                    endpoint_info = {
                        'path': endpoint_path,
                        'method': method,
                        'description': description,
                        'status_code': response.status,
                        'is_available': 200 <= response.status < 400,
                        'content_type': response.headers.get('content-type', ''),
                        'response_size': len(await response.read()) if response.status == 200 else 0
                    }

                    # For successful responses, try to get some metadata
                    if response.status == 200:
                        try:
                            if 'json' in response.content_type:
                                content = await response.json()
                                endpoint_info['sample_response'] = content
                            elif response.content_length and response.content_length < 1000:
                                endpoint_info['sample_response'] = await response.text()
                        except Exception:
                            pass

                    discovered_endpoints.append(endpoint_info)

            except Exception as e:
                # Endpoint not available or error occurred
                endpoint_info = {
                    'path': endpoint_path,
                    'method': method,
                    'description': description,
                    'status_code': None,
                    'is_available': False,
                    'error': str(e)
                }
                discovered_endpoints.append(endpoint_info)

        return discovered_endpoints

    async def analyze_service_capabilities(self, service_name: str, base_url: str) -> Dict[str, Any]:
        """Analyze service capabilities and characteristics."""
        capabilities = {
            'api_versions': [],
            'authentication_methods': [],
            'supported_formats': [],
            'rate_limiting': None,
            'websocket_support': False,
            'streaming_support': False,
            'batch_operations': False
        }

        if not self._session:
            return capabilities

        # Check for common API version patterns
        version_endpoints = ["/api/v1", "/api/v2", "/v1", "/v2"]
        for version_endpoint in version_endpoints:
            try:
                version_url = f"{base_url.rstrip('/')}{version_endpoint}"
                async with self._session.get(version_url) as response:
                    if 200 <= response.status < 400:
                        capabilities['api_versions'].append(version_endpoint)
            except Exception:
                pass

        # Check for authentication methods by examining headers
        try:
            async with self._session.get(f"{base_url.rstrip('/')}/") as response:
                www_auth = response.headers.get('www-authenticate', '')
                if 'Bearer' in www_auth:
                    capabilities['authentication_methods'].append('Bearer Token')
                elif 'Basic' in www_auth:
                    capabilities['authentication_methods'].append('Basic Auth')

                # Check for API key support
                if 'x-api-key' in str(response.headers).lower():
                    capabilities['authentication_methods'].append('API Key')

        except Exception:
            pass

        # Check supported content types
        try:
            async with self._session.options(f"{base_url.rstrip('/')}/") as response:
                accept = response.headers.get('accept', '')
                if 'application/json' in accept:
                    capabilities['supported_formats'].append('JSON')
                if 'application/xml' in accept:
                    capabilities['supported_formats'].append('XML')
                if 'text/csv' in accept:
                    capabilities['supported_formats'].append('CSV')

        except Exception:
            # Default assumption for REST APIs
            capabilities['supported_formats'] = ['JSON']

        return capabilities

    async def map_service_dependencies(self, service_name: str, openapi_spec: Optional[Dict[str, Any]] = None) -> Set[str]:
        """Map dependencies between services based on API calls."""
        dependencies = set()

        if not openapi_spec:
            return dependencies

        # Look for references to other services in the OpenAPI spec
        spec_str = json.dumps(openapi_spec).lower()

        # Check for references to other known services
        for other_service in self.config.services:
            if other_service.name != service_name:
                service_indicators = [
                    other_service.name.lower(),
                    other_service.base_url.lower(),
                    f"/{other_service.name.lower()}/",
                ]

                for indicator in service_indicators:
                    if indicator in spec_str:
                        dependencies.add(other_service.name)
                        break

        # Look for external service references
        external_patterns = [
            'redis', 'postgresql', 'mysql', 'mongodb',
            'rabbitmq', 'kafka', 'elasticsearch',
            'auth', 'gateway', 'proxy'
        ]

        for pattern in external_patterns:
            if pattern in spec_str:
                dependencies.add(f"external:{pattern}")

        return dependencies

    async def analyze_service_performance(self, service_name: str, base_url: str) -> Dict[str, Any]:
        """Analyze basic performance characteristics of a service."""
        performance_data = {
            'average_response_time_ms': 0,
            'min_response_time_ms': float('inf'),
            'max_response_time_ms': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'availability_percentage': 0.0
        }

        if not self._session:
            return performance_data

        # Perform multiple health checks to get performance baseline
        test_count = 5
        response_times = []

        health_url = f"{base_url.rstrip('/')}/health"

        for i in range(test_count):
            try:
                start_time = asyncio.get_event_loop().time()

                async with self._session.get(health_url) as response:
                    end_time = asyncio.get_event_loop().time()
                    response_time = (end_time - start_time) * 1000

                    response_times.append(response_time)

                    if 200 <= response.status < 300:
                        performance_data['successful_requests'] += 1
                    else:
                        performance_data['failed_requests'] += 1

                # Small delay between requests
                await asyncio.sleep(0.1)

            except Exception:
                performance_data['failed_requests'] += 1

        # Calculate performance metrics
        if response_times:
            performance_data['average_response_time_ms'] = sum(response_times) / len(response_times)
            performance_data['min_response_time_ms'] = min(response_times)
            performance_data['max_response_time_ms'] = max(response_times)

        total_requests = performance_data['successful_requests'] + performance_data['failed_requests']
        if total_requests > 0:
            performance_data['availability_percentage'] = (
                performance_data['successful_requests'] / total_requests
            ) * 100

        return performance_data

    async def analyze_single_service(self, service_name: str, service_config) -> Dict[str, Any]:
        """Perform comprehensive analysis of a single service."""
        self.logger.info(f"Analyzing service: {service_name}")

        service_analysis = {
            'service_name': service_name,
            'base_url': service_config.base_url,
            'analysis_timestamp': asyncio.get_event_loop().time(),
            'health_status': {},
            'discovered_endpoints': [],
            'capabilities': {},
            'dependencies': set(),
            'performance': {},
            'metadata': {
                'auth_required': service_config.auth_required,
                'timeout': service_config.timeout,
                'openapi_path': service_config.openapi_path
            }
        }

        try:
            # Health check
            health_status = await self.check_service_health(
                service_name,
                service_config.base_url,
                service_config.health_endpoint
            )
            service_analysis['health_status'] = health_status

            # Only proceed with detailed analysis if service is healthy
            if health_status['is_healthy']:
                # Discover endpoints
                endpoints = await self.discover_service_endpoints(
                    service_name,
                    service_config.base_url
                )
                service_analysis['discovered_endpoints'] = endpoints

                # Analyze capabilities
                capabilities = await self.analyze_service_capabilities(
                    service_name,
                    service_config.base_url
                )
                service_analysis['capabilities'] = capabilities

                # Performance analysis
                performance = await self.analyze_service_performance(
                    service_name,
                    service_config.base_url
                )
                service_analysis['performance'] = performance

            else:
                self.logger.warning(f"Service {service_name} is not healthy, skipping detailed analysis")

        except Exception as e:
            self.logger.error(f"Service analysis failed for {service_name}: {e}")
            service_analysis['error'] = str(e)

        return service_analysis

    async def analyze_all_services(self) -> Dict[str, Any]:
        """Analyze all configured Nova Forge services."""
        self.logger.info("Starting comprehensive service analysis...")

        analysis_results = {}

        async with self:
            # Analyze services in parallel if enabled
            if self.config.parallel_generation:
                tasks = []
                for service_config in self.config.enabled_services:
                    task = self.analyze_single_service(service_config.name, service_config)
                    tasks.append(task)

                results = await asyncio.gather(*tasks, return_exceptions=True)

                for i, result in enumerate(results):
                    service_config = self.config.enabled_services[i]
                    if isinstance(result, Exception):
                        self.logger.error(f"Service analysis failed for {service_config.name}: {result}")
                        analysis_results[service_config.name] = {
                            'service_name': service_config.name,
                            'error': str(result)
                        }
                    else:
                        analysis_results[service_config.name] = result

            else:
                # Sequential analysis
                for service_config in self.config.enabled_services:
                    try:
                        result = await self.analyze_single_service(service_config.name, service_config)
                        analysis_results[service_config.name] = result
                    except Exception as e:
                        self.logger.error(f"Service analysis failed for {service_config.name}: {e}")
                        analysis_results[service_config.name] = {
                            'service_name': service_config.name,
                            'error': str(e)
                        }

        # Generate analysis summary
        healthy_services = sum(
            1 for analysis in analysis_results.values()
            if analysis.get('health_status', {}).get('is_healthy', False)
        )

        total_endpoints = sum(
            len(analysis.get('discovered_endpoints', []))
            for analysis in analysis_results.values()
        )

        self.logger.info(f"Service analysis completed. "
                        f"{healthy_services}/{len(analysis_results)} services healthy, "
                        f"{total_endpoints} total endpoints discovered")

        return analysis_results

    def get_status(self) -> Dict[str, Any]:
        """Get current status of service analyzer."""
        return {
            'services_analyzed': len(self._discovered_services),
            'healthy_services': sum(
                1 for svc in self._discovered_services.values()
                if svc.get('health_status', {}).get('is_healthy', False)
            ),
            'total_dependencies': sum(len(deps) for deps in self._service_dependencies.values()),
            'analysis_enabled': True
        }