"""
OpenAPI Generator for Nova Forge

Automatic OpenAPI specification generation from code annotations,
FastAPI applications, and existing API implementations.
"""

import ast
import inspect
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Type, get_type_hints
from dataclasses import dataclass, field
from enum import Enum

import yaml
from pydantic import BaseModel
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

logger = logging.getLogger(__name__)


class GenerationMode(Enum):
    """OpenAPI generation modes."""
    FASTAPI = "fastapi"
    CODE_ANALYSIS = "code_analysis"
    HYBRID = "hybrid"
    TEMPLATE = "template"


@dataclass
class OpenAPIConfig:
    """Configuration for OpenAPI generation."""
    title: str = "API Documentation"
    version: str = "1.0.0"
    description: str = "Auto-generated API documentation"
    contact: Optional[Dict[str, str]] = None
    license: Optional[Dict[str, str]] = None
    servers: List[Dict[str, str]] = field(default_factory=list)
    security_schemes: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    include_examples: bool = True
    include_schemas: bool = True
    include_error_responses: bool = True
    group_by_tags: bool = True


@dataclass
class EndpointInfo:
    """Information about an API endpoint."""
    path: str
    method: str
    function_name: str
    description: Optional[str] = None
    summary: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    request_body: Optional[Dict[str, Any]] = None
    responses: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    security: Optional[List[Dict[str, Any]]] = None
    deprecated: bool = False


class OpenAPIGenerator:
    """
    Automatic OpenAPI specification generator.

    Features:
    - FastAPI application analysis
    - Code annotation parsing
    - Pydantic model integration
    - Custom schema generation
    - Multiple output formats
    """

    def __init__(self, config: Optional[OpenAPIConfig] = None):
        self.config = config or OpenAPIConfig()
        self.endpoints: List[EndpointInfo] = []
        self.schemas: Dict[str, Dict[str, Any]] = {}
        self.components: Dict[str, Any] = {}

        logger.info("OpenAPI generator initialized")

    async def generate_from_fastapi(
        self,
        app: FastAPI,
        output_path: Optional[Union[str, Path]] = None
    ) -> Dict[str, Any]:
        """
        Generate OpenAPI specification from FastAPI application.

        Args:
            app: FastAPI application instance
            output_path: Optional output file path

        Returns:
            OpenAPI specification dictionary
        """
        try:
            # Use FastAPI's built-in OpenAPI generation
            openapi_spec = get_openapi(
                title=self.config.title,
                version=self.config.version,
                description=self.config.description,
                routes=app.routes,
                servers=self.config.servers
            )

            # Enhance with additional configuration
            self._enhance_openapi_spec(openapi_spec)

            if output_path:
                await self._save_specification(openapi_spec, Path(output_path))

            logger.info("Generated OpenAPI specification from FastAPI app")
            return openapi_spec

        except Exception as e:
            logger.error(f"Failed to generate OpenAPI from FastAPI: {e}")
            raise

    async def generate_from_code(
        self,
        source_paths: List[Union[str, Path]],
        output_path: Optional[Union[str, Path]] = None
    ) -> Dict[str, Any]:
        """
        Generate OpenAPI specification from code analysis.

        Args:
            source_paths: List of source code paths to analyze
            output_path: Optional output file path

        Returns:
            OpenAPI specification dictionary
        """
        try:
            # Analyze source code files
            for source_path in source_paths:
                await self._analyze_source_file(Path(source_path))

            # Generate OpenAPI specification
            openapi_spec = self._build_openapi_specification()

            if output_path:
                await self._save_specification(openapi_spec, Path(output_path))

            logger.info(f"Generated OpenAPI specification from {len(source_paths)} source files")
            return openapi_spec

        except Exception as e:
            logger.error(f"Failed to generate OpenAPI from code: {e}")
            raise

    async def generate_from_template(
        self,
        template_path: Union[str, Path],
        data: Dict[str, Any],
        output_path: Optional[Union[str, Path]] = None
    ) -> Dict[str, Any]:
        """
        Generate OpenAPI specification from template.

        Args:
            template_path: Path to OpenAPI template file
            data: Data to populate template
            output_path: Optional output file path

        Returns:
            OpenAPI specification dictionary
        """
        try:
            template_path = Path(template_path)

            # Load template
            if template_path.suffix.lower() in ['.yaml', '.yml']:
                with open(template_path, 'r', encoding='utf-8') as f:
                    template = yaml.safe_load(f)
            else:
                with open(template_path, 'r', encoding='utf-8') as f:
                    template = json.load(f)

            # Populate template with data
            openapi_spec = self._populate_template(template, data)

            if output_path:
                await self._save_specification(openapi_spec, Path(output_path))

            logger.info("Generated OpenAPI specification from template")
            return openapi_spec

        except Exception as e:
            logger.error(f"Failed to generate OpenAPI from template: {e}")
            raise

    async def _analyze_source_file(self, file_path: Path) -> None:
        """Analyze a source code file for API endpoints."""
        if not file_path.exists() or file_path.suffix != '.py':
            return

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                source_code = f.read()

            # Parse AST
            tree = ast.parse(source_code)

            # Analyze functions and classes
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    await self._analyze_function(node, source_code)
                elif isinstance(node, ast.ClassDef):
                    await self._analyze_class(node, source_code)

        except Exception as e:
            logger.warning(f"Failed to analyze {file_path}: {e}")

    async def _analyze_function(self, func_node: ast.FunctionDef, source_code: str) -> None:
        """Analyze a function for API endpoint information."""
        # Look for FastAPI decorators
        for decorator in func_node.decorator_list:
            endpoint_info = self._extract_endpoint_from_decorator(decorator, func_node)
            if endpoint_info:
                # Enhance with function analysis
                self._enhance_endpoint_from_function(endpoint_info, func_node, source_code)
                self.endpoints.append(endpoint_info)
                break

    async def _analyze_class(self, class_node: ast.ClassDef, source_code: str) -> None:
        """Analyze a class for schema information."""
        # Check if it's a Pydantic model
        is_pydantic_model = any(
            isinstance(base, ast.Name) and base.id == 'BaseModel'
            for base in class_node.bases
        )

        if is_pydantic_model:
            schema_info = self._extract_schema_from_class(class_node, source_code)
            if schema_info:
                self.schemas[class_node.name] = schema_info

    def _extract_endpoint_from_decorator(
        self,
        decorator: ast.expr,
        func_node: ast.FunctionDef
    ) -> Optional[EndpointInfo]:
        """Extract endpoint information from FastAPI decorator."""
        if isinstance(decorator, ast.Call):
            if isinstance(decorator.func, ast.Attribute):
                method = decorator.func.attr.lower()
                if method in ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']:
                    # Extract path from first argument
                    if decorator.args and isinstance(decorator.args[0], ast.Constant):
                        path = decorator.args[0].value
                        return EndpointInfo(
                            path=path,
                            method=method,
                            function_name=func_node.name
                        )

        return None

    def _enhance_endpoint_from_function(
        self,
        endpoint_info: EndpointInfo,
        func_node: ast.FunctionDef,
        source_code: str
    ) -> None:
        """Enhance endpoint information from function analysis."""
        # Extract docstring
        if (func_node.body and
            isinstance(func_node.body[0], ast.Expr) and
            isinstance(func_node.body[0].value, ast.Constant)):
            docstring = func_node.body[0].value.value
            if isinstance(docstring, str):
                endpoint_info.description = docstring.strip()

        # Analyze function parameters
        for arg in func_node.args.args:
            param_info = self._analyze_function_parameter(arg, func_node)
            if param_info:
                endpoint_info.parameters.append(param_info)

        # Try to determine response type from return annotation
        if func_node.returns:
            response_info = self._analyze_return_annotation(func_node.returns)
            if response_info:
                endpoint_info.responses["200"] = response_info

    def _analyze_function_parameter(
        self,
        arg: ast.arg,
        func_node: ast.FunctionDef
    ) -> Optional[Dict[str, Any]]:
        """Analyze a function parameter for OpenAPI parameter info."""
        param_name = arg.arg

        # Skip 'self' and common internal parameters
        if param_name in ['self', 'cls', 'request', 'response']:
            return None

        param_info = {
            "name": param_name,
            "in": "query",  # Default, could be enhanced with more analysis
            "required": True,  # Default, could be enhanced
            "schema": {"type": "string"}  # Default type
        }

        # Analyze type annotation
        if arg.annotation:
            type_info = self._analyze_type_annotation(arg.annotation)
            if type_info:
                param_info["schema"] = type_info

        return param_info

    def _analyze_return_annotation(self, returns: ast.expr) -> Optional[Dict[str, Any]]:
        """Analyze return type annotation for response schema."""
        if isinstance(returns, ast.Name):
            return {
                "description": "Successful response",
                "content": {
                    "application/json": {
                        "schema": {"$ref": f"#/components/schemas/{returns.id}"}
                    }
                }
            }

        return None

    def _analyze_type_annotation(self, annotation: ast.expr) -> Optional[Dict[str, Any]]:
        """Analyze type annotation for schema information."""
        if isinstance(annotation, ast.Name):
            type_name = annotation.id
            return self._map_python_type_to_openapi(type_name)
        elif isinstance(annotation, ast.Constant):
            if isinstance(annotation.value, str):
                return {"type": "string"}
            elif isinstance(annotation.value, int):
                return {"type": "integer"}
            elif isinstance(annotation.value, float):
                return {"type": "number"}
            elif isinstance(annotation.value, bool):
                return {"type": "boolean"}

        return None

    def _map_python_type_to_openapi(self, type_name: str) -> Dict[str, Any]:
        """Map Python type names to OpenAPI schema types."""
        type_mapping = {
            "str": {"type": "string"},
            "int": {"type": "integer"},
            "float": {"type": "number"},
            "bool": {"type": "boolean"},
            "list": {"type": "array"},
            "dict": {"type": "object"},
            "datetime": {"type": "string", "format": "date-time"},
            "date": {"type": "string", "format": "date"},
            "time": {"type": "string", "format": "time"},
            "uuid": {"type": "string", "format": "uuid"}
        }

        return type_mapping.get(type_name, {"type": "string"})

    def _extract_schema_from_class(
        self,
        class_node: ast.ClassDef,
        source_code: str
    ) -> Optional[Dict[str, Any]]:
        """Extract schema information from a Pydantic model class."""
        schema = {
            "type": "object",
            "properties": {},
            "required": []
        }

        # Extract docstring
        if (class_node.body and
            isinstance(class_node.body[0], ast.Expr) and
            isinstance(class_node.body[0].value, ast.Constant)):
            docstring = class_node.body[0].value.value
            if isinstance(docstring, str):
                schema["description"] = docstring.strip()

        # Analyze class attributes
        for node in class_node.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                field_name = node.target.id
                field_schema = self._analyze_type_annotation(node.annotation)

                if field_schema:
                    schema["properties"][field_name] = field_schema

                    # Check if field has default value
                    if node.value is None:
                        schema["required"].append(field_name)

        return schema if schema["properties"] else None

    def _build_openapi_specification(self) -> Dict[str, Any]:
        """Build complete OpenAPI specification from collected data."""
        spec = {
            "openapi": "3.0.3",
            "info": {
                "title": self.config.title,
                "version": self.config.version,
                "description": self.config.description
            },
            "paths": {},
            "components": {
                "schemas": self.schemas
            }
        }

        # Add optional info fields
        if self.config.contact:
            spec["info"]["contact"] = self.config.contact

        if self.config.license:
            spec["info"]["license"] = self.config.license

        if self.config.servers:
            spec["servers"] = self.config.servers

        # Add security schemes
        if self.config.security_schemes:
            spec["components"]["securitySchemes"] = self.config.security_schemes

        # Build paths from endpoints
        for endpoint in self.endpoints:
            path = endpoint.path
            if path not in spec["paths"]:
                spec["paths"][path] = {}

            operation = {
                "operationId": endpoint.function_name,
                "responses": endpoint.responses or {"200": {"description": "Successful response"}}
            }

            if endpoint.description:
                operation["description"] = endpoint.description

            if endpoint.summary:
                operation["summary"] = endpoint.summary

            if endpoint.tags:
                operation["tags"] = endpoint.tags

            if endpoint.parameters:
                operation["parameters"] = endpoint.parameters

            if endpoint.request_body:
                operation["requestBody"] = endpoint.request_body

            if endpoint.security:
                operation["security"] = endpoint.security

            if endpoint.deprecated:
                operation["deprecated"] = True

            spec["paths"][path][endpoint.method] = operation

        return spec

    def _enhance_openapi_spec(self, spec: Dict[str, Any]) -> None:
        """Enhance OpenAPI specification with additional configuration."""
        # Add contact information
        if self.config.contact:
            spec["info"]["contact"] = self.config.contact

        # Add license information
        if self.config.license:
            spec["info"]["license"] = self.config.license

        # Add security schemes
        if self.config.security_schemes:
            if "components" not in spec:
                spec["components"] = {}
            spec["components"]["securitySchemes"] = self.config.security_schemes

        # Add examples if requested
        if self.config.include_examples:
            self._add_examples_to_spec(spec)

        # Add error responses if requested
        if self.config.include_error_responses:
            self._add_error_responses_to_spec(spec)

    def _add_examples_to_spec(self, spec: Dict[str, Any]) -> None:
        """Add examples to OpenAPI specification."""
        # Add examples to schemas
        if "components" in spec and "schemas" in spec["components"]:
            for schema_name, schema in spec["components"]["schemas"].items():
                if "example" not in schema:
                    example = self._generate_example_from_schema(schema)
                    if example:
                        schema["example"] = example

    def _add_error_responses_to_spec(self, spec: Dict[str, Any]) -> None:
        """Add common error responses to all operations."""
        error_responses = {
            "400": {
                "description": "Bad Request",
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "error": {"type": "string"},
                                "detail": {"type": "string"}
                            }
                        }
                    }
                }
            },
            "401": {
                "description": "Unauthorized",
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "error": {"type": "string"},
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
                                "error": {"type": "string"},
                                "detail": {"type": "string"}
                            }
                        }
                    }
                }
            }
        }

        # Add to all operations
        for path_item in spec.get("paths", {}).values():
            for operation in path_item.values():
                if isinstance(operation, dict) and "responses" in operation:
                    for status_code, response in error_responses.items():
                        if status_code not in operation["responses"]:
                            operation["responses"][status_code] = response

    def _generate_example_from_schema(self, schema: Dict[str, Any]) -> Any:
        """Generate example data from schema definition."""
        if schema.get("type") == "object":
            example = {}
            properties = schema.get("properties", {})
            for prop_name, prop_schema in properties.items():
                example[prop_name] = self._generate_example_from_schema(prop_schema)
            return example

        elif schema.get("type") == "array":
            items_schema = schema.get("items", {})
            return [self._generate_example_from_schema(items_schema)]

        elif schema.get("type") == "string":
            if schema.get("format") == "email":
                return "example@example.com"
            elif schema.get("format") == "date":
                return "2023-01-01"
            elif schema.get("format") == "date-time":
                return "2023-01-01T00:00:00Z"
            else:
                return "string"

        elif schema.get("type") == "integer":
            return 42

        elif schema.get("type") == "number":
            return 3.14

        elif schema.get("type") == "boolean":
            return True

        return None

    def _populate_template(self, template: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """Populate OpenAPI template with provided data."""
        # Simple template population - in practice would be more sophisticated
        spec = template.copy()

        # Update info section
        if "info" in data:
            spec["info"].update(data["info"])

        # Update paths
        if "paths" in data:
            spec["paths"].update(data["paths"])

        # Update components
        if "components" in data:
            if "components" not in spec:
                spec["components"] = {}
            spec["components"].update(data["components"])

        return spec

    async def _save_specification(self, spec: Dict[str, Any], output_path: Path) -> None:
        """Save OpenAPI specification to file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if output_path.suffix.lower() in ['.yaml', '.yml']:
            with open(output_path, 'w', encoding='utf-8') as f:
                yaml.dump(spec, f, default_flow_style=False, sort_keys=False)
        else:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(spec, f, indent=2, ensure_ascii=False)

        logger.info(f"Saved OpenAPI specification to {output_path}")

    def add_endpoint(self, endpoint: EndpointInfo) -> None:
        """Add endpoint information manually."""
        self.endpoints.append(endpoint)

    def add_schema(self, name: str, schema: Dict[str, Any]) -> None:
        """Add schema definition manually."""
        self.schemas[name] = schema

    def validate_specification(self, spec: Dict[str, Any]) -> List[str]:
        """Validate OpenAPI specification and return list of issues."""
        issues = []

        # Basic validation
        if "openapi" not in spec:
            issues.append("Missing 'openapi' field")

        if "info" not in spec:
            issues.append("Missing 'info' section")
        elif "title" not in spec["info"] or "version" not in spec["info"]:
            issues.append("Info section missing required 'title' or 'version'")

        if "paths" not in spec or not spec["paths"]:
            issues.append("No paths defined")

        # Validate paths
        for path, path_item in spec.get("paths", {}).items():
            if not isinstance(path_item, dict):
                continue

            for method, operation in path_item.items():
                if method.lower() not in ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']:
                    continue

                if not isinstance(operation, dict):
                    issues.append(f"Invalid operation definition for {method.upper()} {path}")
                    continue

                if "responses" not in operation:
                    issues.append(f"Missing responses for {method.upper()} {path}")

        return issues

    def get_specification_statistics(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Get statistics about the OpenAPI specification."""
        stats = {
            "total_paths": 0,
            "total_operations": 0,
            "total_schemas": 0,
            "methods_count": {},
            "response_codes": set(),
            "has_security": False,
            "has_examples": False
        }

        # Count paths and operations
        for path, path_item in spec.get("paths", {}).items():
            stats["total_paths"] += 1

            for method, operation in path_item.items():
                if method.lower() in ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']:
                    stats["total_operations"] += 1
                    method_upper = method.upper()
                    stats["methods_count"][method_upper] = stats["methods_count"].get(method_upper, 0) + 1

                    # Check responses
                    if isinstance(operation, dict) and "responses" in operation:
                        stats["response_codes"].update(operation["responses"].keys())

                    # Check security
                    if isinstance(operation, dict) and "security" in operation:
                        stats["has_security"] = True

        # Count schemas
        schemas = spec.get("components", {}).get("schemas", {})
        stats["total_schemas"] = len(schemas)

        # Check for examples
        for schema in schemas.values():
            if "example" in schema or "examples" in schema:
                stats["has_examples"] = True
                break

        stats["response_codes"] = list(stats["response_codes"])
        return stats