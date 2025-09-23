"""
Nova Forge API Documenter

Generates comprehensive OpenAPI 3.0 specifications from FastAPI applications.
Analyzes route definitions, schemas, and dependencies to create accurate API documentation.
"""

import ast
import inspect
import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

try:
    from fastapi import FastAPI
    from fastapi.openapi.utils import get_openapi
    from fastapi.routing import APIRoute
    from pydantic import BaseModel
except ImportError:
    FastAPI = None
    APIRoute = None
    BaseModel = None

logger = logging.getLogger(__name__)


class RouteAnalyzer:
    """Analyzes FastAPI routes and extracts documentation metadata."""

    def __init__(self):
        self.routes = []
        self.schemas = {}
        self.tags = set()

    def analyze_python_file(self, file_path: Path) -> Dict[str, Any]:
        """Analyze a Python file for FastAPI route definitions."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            tree = ast.parse(content, filename=str(file_path))

            routes_info = {
                'routes': [],
                'schemas': {},
                'imports': [],
                'dependencies': []
            }

            # Extract imports
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    if node.module and ('fastapi' in node.module or 'pydantic' in node.module):
                        routes_info['imports'].append({
                            'module': node.module,
                            'names': [alias.name for alias in node.names]
                        })

            # Extract route definitions
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    route_info = self._extract_route_from_function(node, content)
                    if route_info:
                        routes_info['routes'].append(route_info)

                elif isinstance(node, ast.ClassDef):
                    schema_info = self._extract_schema_from_class(node)
                    if schema_info:
                        routes_info['schemas'][node.name] = schema_info

            return routes_info

        except Exception as e:
            logger.warning(f"Failed to analyze {file_path}: {e}")
            return {'routes': [], 'schemas': {}, 'imports': [], 'dependencies': []}

    def _extract_route_from_function(self, node: ast.FunctionDef, content: str) -> Optional[Dict[str, Any]]:
        """Extract route information from a function definition."""
        # Look for FastAPI decorators
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call):
                decorator_info = self._analyze_decorator(decorator)
                if decorator_info:
                    route_info = {
                        'name': node.name,
                        'method': decorator_info['method'],
                        'path': decorator_info['path'],
                        'summary': self._extract_function_docstring(node),
                        'parameters': self._extract_function_parameters(node),
                        'return_type': self._extract_return_type(node),
                        'tags': decorator_info.get('tags', []),
                        'status_code': decorator_info.get('status_code'),
                        'response_model': decorator_info.get('response_model'),
                        'line_number': node.lineno
                    }
                    return route_info
        return None

    def _analyze_decorator(self, decorator: ast.Call) -> Optional[Dict[str, Any]]:
        """Analyze a FastAPI decorator to extract route information."""
        decorator_name = None

        if isinstance(decorator.func, ast.Attribute):
            decorator_name = decorator.func.attr
        elif isinstance(decorator.func, ast.Name):
            decorator_name = decorator.func.id

        # Map decorator names to HTTP methods
        method_mapping = {
            'get': 'GET',
            'post': 'POST',
            'put': 'PUT',
            'delete': 'DELETE',
            'patch': 'PATCH',
            'options': 'OPTIONS',
            'head': 'HEAD'
        }

        if decorator_name not in method_mapping:
            return None

        # Extract path (first argument)
        path = None
        if decorator.args:
            if isinstance(decorator.args[0], ast.Str):
                path = decorator.args[0].s
            elif isinstance(decorator.args[0], ast.Constant):
                path = decorator.args[0].value

        # Extract keyword arguments
        kwargs = {}
        for keyword in decorator.keywords:
            if isinstance(keyword.value, ast.Str):
                kwargs[keyword.arg] = keyword.value.s
            elif isinstance(keyword.value, ast.Constant):
                kwargs[keyword.arg] = keyword.value.value
            elif isinstance(keyword.value, ast.List):
                kwargs[keyword.arg] = [
                    item.s if isinstance(item, ast.Str) else item.value
                    for item in keyword.value.elts
                ]

        return {
            'method': method_mapping[decorator_name],
            'path': path,
            'tags': kwargs.get('tags', []),
            'status_code': kwargs.get('status_code'),
            'response_model': kwargs.get('response_model'),
            'summary': kwargs.get('summary'),
            'description': kwargs.get('description')
        }

    def _extract_function_docstring(self, node: ast.FunctionDef) -> Optional[str]:
        """Extract docstring from function."""
        if (node.body and
            isinstance(node.body[0], ast.Expr) and
            isinstance(node.body[0].value, (ast.Str, ast.Constant))):

            if isinstance(node.body[0].value, ast.Str):
                return node.body[0].value.s
            else:
                return str(node.body[0].value.value)
        return None

    def _extract_function_parameters(self, node: ast.FunctionDef) -> List[Dict[str, Any]]:
        """Extract parameter information from function definition."""
        parameters = []

        for arg in node.args.args:
            param_info = {
                'name': arg.arg,
                'annotation': ast.unparse(arg.annotation) if arg.annotation else None,
                'default': None
            }
            parameters.append(param_info)

        # Handle defaults
        if node.args.defaults:
            default_offset = len(node.args.args) - len(node.args.defaults)
            for i, default in enumerate(node.args.defaults):
                param_index = default_offset + i
                if param_index < len(parameters):
                    parameters[param_index]['default'] = ast.unparse(default)

        return parameters

    def _extract_return_type(self, node: ast.FunctionDef) -> Optional[str]:
        """Extract return type annotation from function."""
        if node.returns:
            return ast.unparse(node.returns)
        return None

    def _extract_schema_from_class(self, node: ast.ClassDef) -> Optional[Dict[str, Any]]:
        """Extract Pydantic model schema from class definition."""
        # Check if it's a Pydantic model
        is_pydantic = False
        for base in node.bases:
            if isinstance(base, ast.Name) and base.id == 'BaseModel':
                is_pydantic = True
                break

        if not is_pydantic:
            return None

        schema_info = {
            'name': node.name,
            'docstring': self._extract_class_docstring(node),
            'fields': []
        }

        # Extract field definitions
        for stmt in node.body:
            if isinstance(stmt, ast.AnnAssign) and stmt.target:
                field_info = {
                    'name': stmt.target.id if isinstance(stmt.target, ast.Name) else str(stmt.target),
                    'type': ast.unparse(stmt.annotation) if stmt.annotation else 'Any',
                    'default': ast.unparse(stmt.value) if stmt.value else None
                }
                schema_info['fields'].append(field_info)

        return schema_info

    def _extract_class_docstring(self, node: ast.ClassDef) -> Optional[str]:
        """Extract docstring from class."""
        if (node.body and
            isinstance(node.body[0], ast.Expr) and
            isinstance(node.body[0].value, (ast.Str, ast.Constant))):

            if isinstance(node.body[0].value, ast.Str):
                return node.body[0].value.s
            else:
                return str(node.body[0].value.value)
        return None


class APIDocumenter:
    """Main API documentation generator for Nova Forge."""

    def __init__(self, config):
        self.config = config
        self.route_analyzer = RouteAnalyzer()
        self.openapi_spec = None

    async def generate_openapi_spec(self) -> Optional[Dict[str, Any]]:
        """Generate comprehensive OpenAPI 3.0 specification."""
        logger.info("Generating OpenAPI specification...")

        try:
            # Try to import the actual FastAPI app first
            spec = await self._generate_from_live_app()

            if not spec:
                # Fallback to static analysis
                spec = await self._generate_from_static_analysis()

            if spec:
                # Enhance the specification
                spec = self._enhance_openapi_spec(spec)

                # Save to file
                output_path = self.config.output_dir / "openapi.json"
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(spec, f, indent=2, default=str)

                logger.info(f"OpenAPI specification saved to {output_path}")
                self.openapi_spec = spec
                return spec

        except Exception as e:
            logger.error(f"Failed to generate OpenAPI spec: {e}", exc_info=True)

        return None

    async def _generate_from_live_app(self) -> Optional[Dict[str, Any]]:
        """Generate OpenAPI spec from running FastAPI application."""
        try:
            # Try to import the app
            from backend.forge_orchestrator.forge_orchestrator.app import app

            if not isinstance(app, FastAPI):
                return None

            # Generate OpenAPI spec from live app
            spec = get_openapi(
                title=self.config.title,
                version=self.config.version,
                description=self.config.description,
                routes=app.routes,
                servers=[{"url": server["url"], "description": server["description"]}
                        for server in self.config.servers]
            )

            # Add contact and license info
            spec["info"]["contact"] = {
                "name": self.config.contact_name,
                "email": self.config.contact_email
            }
            spec["info"]["license"] = {
                "name": self.config.license_name,
                "url": self.config.license_url
            }

            return spec

        except Exception as e:
            logger.warning(f"Could not generate from live app: {e}")
            return None

    async def _generate_from_static_analysis(self) -> Dict[str, Any]:
        """Generate OpenAPI spec through static code analysis."""
        logger.info("Falling back to static code analysis...")

        # Base OpenAPI specification
        spec = {
            "openapi": "3.0.0",
            "info": {
                "title": self.config.title,
                "version": self.config.version,
                "description": self.config.description,
                "contact": {
                    "name": self.config.contact_name,
                    "email": self.config.contact_email
                },
                "license": {
                    "name": self.config.license_name,
                    "url": self.config.license_url
                }
            },
            "servers": self.config.servers,
            "paths": {},
            "components": {
                "schemas": {}
            }
        }

        # Analyze source files
        all_routes = []
        all_schemas = {}

        for source_path in self.config.source_paths:
            path_obj = Path(source_path)
            if path_obj.exists():
                await self._analyze_directory(path_obj, all_routes, all_schemas)

        # Convert routes to OpenAPI paths
        for route in all_routes:
            self._add_route_to_spec(spec, route)

        # Add schemas
        spec["components"]["schemas"].update(all_schemas)

        return spec

    async def _analyze_directory(self, directory: Path, routes: List, schemas: Dict) -> None:
        """Recursively analyze directory for API definitions."""
        for file_path in directory.rglob("*.py"):
            if file_path.name.startswith("__"):
                continue

            analysis = self.route_analyzer.analyze_python_file(file_path)
            routes.extend(analysis['routes'])
            schemas.update(analysis['schemas'])

    def _add_route_to_spec(self, spec: Dict[str, Any], route: Dict[str, Any]) -> None:
        """Add a route to the OpenAPI specification."""
        path = route['path']
        method = route['method'].lower()

        if path not in spec['paths']:
            spec['paths'][path] = {}

        operation = {
            "summary": route.get('summary', route['name']),
            "operationId": route['name'],
            "responses": {
                "200": {
                    "description": "Successful response",
                    "content": {
                        "application/json": {
                            "schema": {"type": "object"}
                        }
                    }
                }
            }
        }

        # Add parameters
        if route['parameters']:
            operation['parameters'] = []
            for param in route['parameters']:
                if param['name'] not in ['request', 'response', 'self']:
                    param_spec = {
                        "name": param['name'],
                        "in": "query",  # Default to query, could be enhanced
                        "required": param['default'] is None,
                        "schema": {"type": "string"}  # Default type
                    }

                    # Try to determine type from annotation
                    if param['annotation']:
                        param_spec['schema'] = self._annotation_to_schema(param['annotation'])

                    operation['parameters'].append(param_spec)

        # Add request body for POST/PUT/PATCH
        if method in ['post', 'put', 'patch'] and route.get('parameters'):
            # Look for body parameter (usually first non-dependency parameter)
            body_params = [p for p in route['parameters']
                          if p['name'] not in ['request', 'response', 'self']
                          and 'Depends' not in str(p.get('annotation', ''))]

            if body_params:
                operation['requestBody'] = {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": self._annotation_to_schema(body_params[0]['annotation'])
                        }
                    }
                }

        # Add response model
        if route.get('response_model'):
            operation['responses']['200']['content']['application/json']['schema'] = \
                self._annotation_to_schema(route['response_model'])

        # Add status code
        if route.get('status_code'):
            status_code = str(route['status_code'])
            if status_code != '200':
                operation['responses'][status_code] = operation['responses'].pop('200')

        # Add tags
        if route.get('tags'):
            operation['tags'] = route['tags']

        spec['paths'][path][method] = operation

    def _annotation_to_schema(self, annotation: str) -> Dict[str, Any]:
        """Convert type annotation to OpenAPI schema."""
        if not annotation:
            return {"type": "string"}

        # Clean up annotation
        annotation = annotation.strip()

        # Handle basic types
        type_mapping = {
            'str': {"type": "string"},
            'int': {"type": "integer"},
            'float': {"type": "number"},
            'bool': {"type": "boolean"},
            'dict': {"type": "object"},
            'list': {"type": "array", "items": {"type": "string"}},
            'Optional[str]': {"type": "string", "nullable": True},
            'Optional[int]': {"type": "integer", "nullable": True},
        }

        if annotation in type_mapping:
            return type_mapping[annotation]

        # Handle List types
        if annotation.startswith('List[') or annotation.startswith('list['):
            return {"type": "array", "items": {"type": "string"}}

        # Handle Union/Optional types
        if 'Optional[' in annotation or 'Union[' in annotation:
            return {"type": "string", "nullable": True}

        # Handle custom models (assume they're objects)
        if annotation and annotation[0].isupper():
            return {"$ref": f"#/components/schemas/{annotation}"}

        # Default fallback
        return {"type": "string"}

    def _enhance_openapi_spec(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Enhance OpenAPI specification with additional metadata."""
        # Add security schemes if authentication is detected
        if self._has_authentication():
            spec["components"]["securitySchemes"] = {
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT"
                }
            }

        # Add common error responses
        for path_info in spec.get("paths", {}).values():
            for operation in path_info.values():
                if isinstance(operation, dict) and "responses" in operation:
                    operation["responses"].update({
                        "400": {
                            "description": "Bad Request",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "detail": {"type": "string"}
                                        }
                                    }
                                }
                            }
                        },
                        "500": {
                            "description": "Internal Server Error",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "detail": {"type": "string"}
                                        }
                                    }
                                }
                            }
                        }
                    })

        # Add metadata
        spec["info"]["x-generated-by"] = "Nova Forge Documentation Generator"
        spec["info"]["x-generated-at"] = datetime.now().isoformat()

        return spec

    def _has_authentication(self) -> bool:
        """Check if the application uses authentication."""
        # Simple heuristic - look for auth-related files/imports
        for source_path in self.config.source_paths:
            path_obj = Path(source_path)
            if path_obj.exists():
                for file_path in path_obj.rglob("*.py"):
                    if "auth" in file_path.name.lower():
                        return True

                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            if any(keyword in content.lower() for keyword in
                                  ['jwt', 'bearer', 'authentication', 'authorize']):
                                return True
                    except Exception:
                        continue
        return False

    async def update_openapi_spec(self, changed_files: Set[str]) -> Optional[Dict[str, Any]]:
        """Update OpenAPI specification for specific changed files."""
        logger.info(f"Updating OpenAPI spec for {len(changed_files)} changed files")

        # For simplicity, regenerate the full spec
        # In a more sophisticated implementation, you could do incremental updates
        return await self.generate_openapi_spec()

    def get_endpoint_info(self, path: str, method: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a specific endpoint."""
        if not self.openapi_spec:
            return None

        paths = self.openapi_spec.get("paths", {})
        if path in paths and method.lower() in paths[path]:
            return paths[path][method.lower()]

        return None

    def list_all_endpoints(self) -> List[Dict[str, str]]:
        """List all endpoints in the API."""
        endpoints = []

        if self.openapi_spec:
            for path, methods in self.openapi_spec.get("paths", {}).items():
                for method in methods:
                    if method in ['get', 'post', 'put', 'delete', 'patch', 'options', 'head']:
                        endpoints.append({
                            "path": path,
                            "method": method.upper(),
                            "summary": methods[method].get("summary", ""),
                            "operationId": methods[method].get("operationId", "")
                        })

        return endpoints