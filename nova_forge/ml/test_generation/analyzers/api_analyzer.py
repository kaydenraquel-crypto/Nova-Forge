"""
API Analyzer for Test Generation

Analyzes API endpoints and specifications to generate comprehensive API tests.
Part of ML-002-A: API specification analysis for test generation.
"""

import ast
import re
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

import yaml


class HTTPMethod(Enum):
    """HTTP methods for API endpoints."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


class APIFramework(Enum):
    """Detected API frameworks."""
    FASTAPI = "fastapi"
    FLASK = "flask"
    DJANGO = "django"
    STARLETTE = "starlette"
    UNKNOWN = "unknown"


@dataclass
class APIParameter:
    """API parameter information."""
    name: str
    param_type: str  # query, path, body, header
    data_type: str
    required: bool
    default_value: Optional[Any] = None
    validation_rules: List[str] = field(default_factory=list)
    test_values: List[Any] = field(default_factory=list)
    edge_cases: List[Any] = field(default_factory=list)


@dataclass
class APIResponse:
    """API response information."""
    status_code: int
    content_type: str
    schema: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    examples: List[Any] = field(default_factory=list)


@dataclass
class APIEndpoint:
    """API endpoint information for test generation."""
    path: str
    method: HTTPMethod
    function_name: str
    file_path: str
    line_number: int
    parameters: List[APIParameter]
    responses: List[APIResponse]
    authentication_required: bool
    rate_limited: bool
    deprecated: bool
    tags: List[str] = field(default_factory=list)
    description: Optional[str] = None
    test_scenarios: List[str] = field(default_factory=list)
    complexity_score: float = 0.0
    security_considerations: List[str] = field(default_factory=list)


@dataclass
class APISpecification:
    """Complete API specification."""
    framework: APIFramework
    base_url: Optional[str]
    version: Optional[str]
    endpoints: List[APIEndpoint]
    authentication_schemes: List[str]
    global_parameters: List[APIParameter]
    error_responses: List[APIResponse]
    test_generation_metadata: Dict[str, Any] = field(default_factory=dict)


class APIAnalyzer:
    """
    Analyzes API code and specifications for intelligent test generation.

    Supports multiple frameworks including FastAPI, Flask, Django REST Framework,
    and can parse OpenAPI/Swagger specifications.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize API analyzer."""
        self.logger = logging.getLogger(__name__)
        self.config = config or {}

        # Framework detection patterns
        self.framework_patterns = {
            APIFramework.FASTAPI: [
                r'from\s+fastapi\s+import',
                r'@app\.(get|post|put|patch|delete)',
                r'FastAPI\('
            ],
            APIFramework.FLASK: [
                r'from\s+flask\s+import',
                r'@app\.route',
                r'Flask\(__name__\)'
            ],
            APIFramework.DJANGO: [
                r'from\s+django',
                r'class.*\(.*View\)',
                r'django\.urls'
            ]
        }

        # HTTP method patterns
        self.method_patterns = {
            HTTPMethod.GET: [r'@app\.get', r'methods=\[.*["\']GET["\']', r'def\s+get\('],
            HTTPMethod.POST: [r'@app\.post', r'methods=\[.*["\']POST["\']', r'def\s+post\('],
            HTTPMethod.PUT: [r'@app\.put', r'methods=\[.*["\']PUT["\']', r'def\s+put\('],
            HTTPMethod.PATCH: [r'@app\.patch', r'methods=\[.*["\']PATCH["\']', r'def\s+patch\('],
            HTTPMethod.DELETE: [r'@app\.delete', r'methods=\[.*["\']DELETE["\']', r'def\s+delete\(']
        }

    async def discover_apis(self, target_path: str) -> APISpecification:
        """
        Discover and analyze APIs in the target path.

        Args:
            target_path: Path to analyze for API definitions

        Returns:
            APISpecification: Complete API specification with test metadata
        """
        self.logger.info(f"Discovering APIs in: {target_path}")

        try:
            if Path(target_path).is_file():
                return await self._analyze_api_file(target_path)
            elif Path(target_path).is_dir():
                return await self._analyze_api_module(target_path)
            else:
                raise ValueError(f"Invalid target path: {target_path}")

        except Exception as e:
            self.logger.error(f"API discovery failed for {target_path}: {e}")
            raise

    async def _analyze_api_file(self, file_path: str) -> APISpecification:
        """Analyze a single file for API definitions."""
        self.logger.debug(f"Analyzing API file: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            source_code = f.read()

        # Detect framework
        framework = self._detect_framework(source_code)

        # Parse AST
        try:
            tree = ast.parse(source_code, filename=file_path)
        except SyntaxError as e:
            self.logger.error(f"Syntax error in {file_path}: {e}")
            raise

        # Extract API endpoints
        endpoints = await self._extract_endpoints(tree, file_path, source_code, framework)

        # Extract global API metadata
        auth_schemes = self._extract_auth_schemes(source_code, framework)
        global_params = self._extract_global_parameters(tree, framework)
        error_responses = self._extract_error_responses(tree, framework)

        return APISpecification(
            framework=framework,
            base_url=self._extract_base_url(source_code, framework),
            version=self._extract_api_version(source_code, framework),
            endpoints=endpoints,
            authentication_schemes=auth_schemes,
            global_parameters=global_params,
            error_responses=error_responses,
            test_generation_metadata=await self._generate_test_metadata(endpoints)
        )

    async def _analyze_api_module(self, module_path: str) -> APISpecification:
        """Analyze a module directory for API definitions."""
        self.logger.debug(f"Analyzing API module: {module_path}")

        all_endpoints = []
        detected_framework = APIFramework.UNKNOWN
        all_auth_schemes = set()
        all_global_params = []
        all_error_responses = []

        # Find Python files that might contain API definitions
        api_files = []
        for pattern in ['**/app.py', '**/main.py', '**/api.py', '**/views.py', '**/routes.py']:
            api_files.extend(Path(module_path).glob(pattern))

        # Also check for OpenAPI/Swagger specs
        spec_files = []
        for pattern in ['**/*.yaml', '**/*.yml', '**/*.json']:
            potential_specs = Path(module_path).glob(pattern)
            for file in potential_specs:
                if any(keyword in file.name.lower() for keyword in ['openapi', 'swagger', 'api']):
                    spec_files.append(file)

        # Analyze Python files
        for file_path in api_files:
            try:
                file_spec = await self._analyze_api_file(str(file_path))
                all_endpoints.extend(file_spec.endpoints)
                if file_spec.framework != APIFramework.UNKNOWN:
                    detected_framework = file_spec.framework
                all_auth_schemes.update(file_spec.authentication_schemes)
                all_global_params.extend(file_spec.global_parameters)
                all_error_responses.extend(file_spec.error_responses)

            except Exception as e:
                self.logger.warning(f"Failed to analyze {file_path}: {e}")
                continue

        # Analyze OpenAPI specifications
        for spec_file in spec_files:
            try:
                spec_endpoints = await self._parse_openapi_spec(str(spec_file))
                all_endpoints.extend(spec_endpoints)
            except Exception as e:
                self.logger.warning(f"Failed to parse OpenAPI spec {spec_file}: {e}")
                continue

        return APISpecification(
            framework=detected_framework,
            base_url=None,
            version=None,
            endpoints=all_endpoints,
            authentication_schemes=list(all_auth_schemes),
            global_parameters=all_global_params,
            error_responses=all_error_responses,
            test_generation_metadata=await self._generate_test_metadata(all_endpoints)
        )

    def _detect_framework(self, source_code: str) -> APIFramework:
        """Detect the API framework used."""
        for framework, patterns in self.framework_patterns.items():
            for pattern in patterns:
                if re.search(pattern, source_code):
                    return framework

        return APIFramework.UNKNOWN

    async def _extract_endpoints(
        self,
        tree: ast.AST,
        file_path: str,
        source_code: str,
        framework: APIFramework
    ) -> List[APIEndpoint]:
        """Extract API endpoints from AST."""
        endpoints = []

        if framework == APIFramework.FASTAPI:
            endpoints.extend(await self._extract_fastapi_endpoints(tree, file_path, source_code))
        elif framework == APIFramework.FLASK:
            endpoints.extend(await self._extract_flask_endpoints(tree, file_path, source_code))
        elif framework == APIFramework.DJANGO:
            endpoints.extend(await self._extract_django_endpoints(tree, file_path, source_code))

        return endpoints

    async def _extract_fastapi_endpoints(
        self,
        tree: ast.AST,
        file_path: str,
        source_code: str
    ) -> List[APIEndpoint]:
        """Extract FastAPI endpoints."""
        endpoints = []
        source_lines = source_code.split('\n')

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                endpoint = await self._analyze_fastapi_function(node, file_path, source_lines)
                if endpoint:
                    endpoints.append(endpoint)

        return endpoints

    async def _analyze_fastapi_function(
        self,
        func_node: ast.FunctionDef,
        file_path: str,
        source_lines: List[str]
    ) -> Optional[APIEndpoint]:
        """Analyze a FastAPI function for endpoint information."""

        # Check for FastAPI decorators
        api_decorator = None
        for decorator in func_node.decorator_list:
            if isinstance(decorator, ast.Call):
                if isinstance(decorator.func, ast.Attribute):
                    method_name = decorator.func.attr.upper()
                    if method_name in [m.value for m in HTTPMethod]:
                        api_decorator = decorator
                        break

        if not api_decorator:
            return None

        # Extract path from decorator
        path = self._extract_path_from_decorator(api_decorator)
        if not path:
            return None

        # Extract HTTP method
        method = HTTPMethod(api_decorator.func.attr.upper())

        # Extract parameters
        parameters = await self._extract_fastapi_parameters(func_node)

        # Extract responses
        responses = await self._extract_fastapi_responses(func_node, api_decorator)

        # Extract metadata
        auth_required = self._check_authentication_required(func_node)
        rate_limited = self._check_rate_limiting(func_node)
        deprecated = self._check_deprecated(func_node)
        tags = self._extract_tags(api_decorator)

        # Generate test scenarios
        test_scenarios = await self._generate_endpoint_test_scenarios(
            method, parameters, responses
        )

        # Calculate complexity
        complexity = self._calculate_endpoint_complexity(parameters, responses)

        # Extract security considerations
        security_considerations = self._extract_security_considerations(func_node, parameters)

        return APIEndpoint(
            path=path,
            method=method,
            function_name=func_node.name,
            file_path=file_path,
            line_number=func_node.lineno,
            parameters=parameters,
            responses=responses,
            authentication_required=auth_required,
            rate_limited=rate_limited,
            deprecated=deprecated,
            tags=tags,
            description=ast.get_docstring(func_node),
            test_scenarios=test_scenarios,
            complexity_score=complexity,
            security_considerations=security_considerations
        )

    def _extract_path_from_decorator(self, decorator: ast.Call) -> Optional[str]:
        """Extract path from FastAPI decorator."""
        if decorator.args:
            first_arg = decorator.args[0]
            if isinstance(first_arg, ast.Constant):
                return first_arg.value
            elif isinstance(first_arg, ast.Str):  # Python < 3.8
                return first_arg.s
        return None

    async def _extract_fastapi_parameters(self, func_node: ast.FunctionDef) -> List[APIParameter]:
        """Extract parameters from FastAPI function."""
        parameters = []

        for arg in func_node.args.args:
            if arg.arg == 'self':  # Skip self parameter
                continue

            param = await self._analyze_function_parameter(arg, func_node)
            if param:
                parameters.append(param)

        return parameters

    async def _analyze_function_parameter(
        self,
        arg: ast.arg,
        func_node: ast.FunctionDef
    ) -> Optional[APIParameter]:
        """Analyze a function parameter for API information."""

        param_name = arg.arg
        param_type = "query"  # Default type

        # Extract type annotation
        data_type = "str"  # Default type
        if arg.annotation:
            data_type = ast.unparse(arg.annotation)

        # Determine parameter type based on annotation or name
        if "Path" in data_type:
            param_type = "path"
        elif "Body" in data_type:
            param_type = "body"
        elif "Header" in data_type:
            param_type = "header"
        elif "Query" in data_type:
            param_type = "query"

        # Check if required (look for default values)
        required = True
        default_value = None

        # Find default values
        num_args = len(func_node.args.args)
        num_defaults = len(func_node.args.defaults)
        if num_defaults > 0:
            arg_index = next((i for i, a in enumerate(func_node.args.args) if a.arg == param_name), -1)
            if arg_index >= num_args - num_defaults:
                default_index = arg_index - (num_args - num_defaults)
                default_value = ast.unparse(func_node.args.defaults[default_index])
                required = False

        # Generate test values
        test_values = self._generate_parameter_test_values(data_type, param_type)
        edge_cases = self._generate_parameter_edge_cases(data_type, param_type)

        # Extract validation rules
        validation_rules = self._extract_validation_rules(data_type)

        return APIParameter(
            name=param_name,
            param_type=param_type,
            data_type=data_type,
            required=required,
            default_value=default_value,
            validation_rules=validation_rules,
            test_values=test_values,
            edge_cases=edge_cases
        )

    def _generate_parameter_test_values(self, data_type: str, param_type: str) -> List[Any]:
        """Generate test values for a parameter."""
        test_values = []

        if "int" in data_type.lower():
            test_values = [1, 42, 100, -1, 0]
        elif "str" in data_type.lower():
            test_values = ["test", "hello_world", "test-123", ""]
        elif "bool" in data_type.lower():
            test_values = [True, False]
        elif "float" in data_type.lower():
            test_values = [1.0, 3.14, -2.5, 0.0]
        elif "list" in data_type.lower():
            test_values = [[], ["item1"], ["item1", "item2"]]
        elif "dict" in data_type.lower():
            test_values = [{}, {"key": "value"}, {"key1": "value1", "key2": "value2"}]

        return test_values

    def _generate_parameter_edge_cases(self, data_type: str, param_type: str) -> List[Any]:
        """Generate edge case values for a parameter."""
        edge_cases = []

        if "int" in data_type.lower():
            edge_cases = [0, -1, 2147483647, -2147483648]  # Max/min int values
        elif "str" in data_type.lower():
            edge_cases = ["", " ", "very_long_string_" * 100, "unicode_ñáéíóú", "<script>alert('xss')</script>"]
        elif "float" in data_type.lower():
            edge_cases = [0.0, float('inf'), float('-inf')]
        elif "list" in data_type.lower():
            edge_cases = [[], [None], [""] * 1000]  # Empty, null items, very long

        return edge_cases

    def _extract_validation_rules(self, data_type: str) -> List[str]:
        """Extract validation rules from type annotation."""
        rules = []

        # Look for common validation patterns
        if "min_length" in data_type.lower():
            rules.append("min_length_validation")
        if "max_length" in data_type.lower():
            rules.append("max_length_validation")
        if "regex" in data_type.lower():
            rules.append("regex_validation")
        if "email" in data_type.lower():
            rules.append("email_validation")

        return rules

    async def _extract_fastapi_responses(
        self,
        func_node: ast.FunctionDef,
        decorator: ast.Call
    ) -> List[APIResponse]:
        """Extract response information from FastAPI function."""
        responses = []

        # Default success response
        success_response = APIResponse(
            status_code=200,
            content_type="application/json",
            description="Successful response"
        )

        # Try to determine response type from return annotation
        if func_node.returns:
            return_type = ast.unparse(func_node.returns)
            success_response.schema = {"type": return_type}

        responses.append(success_response)

        # Look for explicit response models in decorator
        response_model = self._extract_response_model(decorator)
        if response_model:
            success_response.schema = {"model": response_model}

        # Add common error responses
        responses.extend([
            APIResponse(status_code=400, content_type="application/json", description="Bad Request"),
            APIResponse(status_code=404, content_type="application/json", description="Not Found"),
            APIResponse(status_code=500, content_type="application/json", description="Internal Server Error")
        ])

        return responses

    def _extract_response_model(self, decorator: ast.Call) -> Optional[str]:
        """Extract response model from decorator keywords."""
        for keyword in decorator.keywords:
            if keyword.arg == "response_model":
                return ast.unparse(keyword.value)
        return None

    async def _extract_flask_endpoints(
        self,
        tree: ast.AST,
        file_path: str,
        source_code: str
    ) -> List[APIEndpoint]:
        """Extract Flask endpoints."""
        endpoints = []
        # Flask endpoint extraction logic would go here
        # This is a simplified version
        return endpoints

    async def _extract_django_endpoints(
        self,
        tree: ast.AST,
        file_path: str,
        source_code: str
    ) -> List[APIEndpoint]:
        """Extract Django REST Framework endpoints."""
        endpoints = []
        # Django endpoint extraction logic would go here
        # This is a simplified version
        return endpoints

    def _extract_auth_schemes(self, source_code: str, framework: APIFramework) -> List[str]:
        """Extract authentication schemes."""
        schemes = []

        # Common authentication patterns
        auth_patterns = {
            "bearer": r"Bearer|jwt|JWT",
            "basic": r"HTTPBasic|basic_auth",
            "api_key": r"api.?key|APIKey",
            "oauth2": r"OAuth2|oauth"
        }

        for scheme, pattern in auth_patterns.items():
            if re.search(pattern, source_code, re.IGNORECASE):
                schemes.append(scheme)

        return schemes

    def _extract_global_parameters(self, tree: ast.AST, framework: APIFramework) -> List[APIParameter]:
        """Extract global parameters that apply to all endpoints."""
        # This would extract common headers, query parameters, etc.
        return []

    def _extract_error_responses(self, tree: ast.AST, framework: APIFramework) -> List[APIResponse]:
        """Extract common error responses."""
        # Standard HTTP error responses
        return [
            APIResponse(status_code=400, content_type="application/json", description="Bad Request"),
            APIResponse(status_code=401, content_type="application/json", description="Unauthorized"),
            APIResponse(status_code=403, content_type="application/json", description="Forbidden"),
            APIResponse(status_code=404, content_type="application/json", description="Not Found"),
            APIResponse(status_code=500, content_type="application/json", description="Internal Server Error")
        ]

    def _extract_base_url(self, source_code: str, framework: APIFramework) -> Optional[str]:
        """Extract base URL from source code."""
        # Look for common base URL patterns
        url_patterns = [
            r'base_url\s*=\s*["\']([^"\']+)["\']',
            r'host\s*=\s*["\']([^"\']+)["\']',
            r'server\s*=\s*["\']([^"\']+)["\']'
        ]

        for pattern in url_patterns:
            match = re.search(pattern, source_code)
            if match:
                return match.group(1)

        return None

    def _extract_api_version(self, source_code: str, framework: APIFramework) -> Optional[str]:
        """Extract API version from source code."""
        version_patterns = [
            r'version\s*=\s*["\']([^"\']+)["\']',
            r'__version__\s*=\s*["\']([^"\']+)["\']',
            r'API_VERSION\s*=\s*["\']([^"\']+)["\']'
        ]

        for pattern in version_patterns:
            match = re.search(pattern, source_code)
            if match:
                return match.group(1)

        return None

    def _check_authentication_required(self, func_node: ast.FunctionDef) -> bool:
        """Check if endpoint requires authentication."""
        # Look for authentication decorators
        auth_decorators = ['requires_auth', 'login_required', 'auth_required', 'Depends']

        for decorator in func_node.decorator_list:
            if isinstance(decorator, ast.Name):
                if decorator.id in auth_decorators:
                    return True
            elif isinstance(decorator, ast.Call):
                if isinstance(decorator.func, ast.Name):
                    if decorator.func.id in auth_decorators:
                        return True

        return False

    def _check_rate_limiting(self, func_node: ast.FunctionDef) -> bool:
        """Check if endpoint has rate limiting."""
        rate_limit_decorators = ['rate_limit', 'throttle', 'limiter']

        for decorator in func_node.decorator_list:
            if isinstance(decorator, ast.Name):
                if any(rl in decorator.id.lower() for rl in rate_limit_decorators):
                    return True

        return False

    def _check_deprecated(self, func_node: ast.FunctionDef) -> bool:
        """Check if endpoint is deprecated."""
        # Check decorators
        for decorator in func_node.decorator_list:
            if isinstance(decorator, ast.Name):
                if 'deprecated' in decorator.id.lower():
                    return True

        # Check docstring
        docstring = ast.get_docstring(func_node)
        if docstring and 'deprecated' in docstring.lower():
            return True

        return False

    def _extract_tags(self, decorator: ast.Call) -> List[str]:
        """Extract tags from endpoint decorator."""
        tags = []

        for keyword in decorator.keywords:
            if keyword.arg == "tags":
                if isinstance(keyword.value, ast.List):
                    for elt in keyword.value.elts:
                        if isinstance(elt, ast.Constant):
                            tags.append(elt.value)

        return tags

    async def _generate_endpoint_test_scenarios(
        self,
        method: HTTPMethod,
        parameters: List[APIParameter],
        responses: List[APIResponse]
    ) -> List[str]:
        """Generate test scenarios for an endpoint."""
        scenarios = []

        # Basic functionality test
        scenarios.append(f"test_{method.value.lower()}_success")

        # Parameter validation tests
        for param in parameters:
            if param.required:
                scenarios.append(f"test_{method.value.lower()}_missing_{param.name}")

            if param.edge_cases:
                scenarios.append(f"test_{method.value.lower()}_{param.name}_edge_cases")

        # Response tests
        for response in responses:
            if response.status_code >= 400:
                scenarios.append(f"test_{method.value.lower()}_error_{response.status_code}")

        # Security tests
        scenarios.append(f"test_{method.value.lower()}_security")

        # Performance test
        scenarios.append(f"test_{method.value.lower()}_performance")

        return scenarios

    def _calculate_endpoint_complexity(
        self,
        parameters: List[APIParameter],
        responses: List[APIResponse]
    ) -> float:
        """Calculate complexity score for an endpoint."""
        complexity = 0.0

        # Parameter complexity
        complexity += len(parameters) * 0.1
        complexity += len([p for p in parameters if p.required]) * 0.1
        complexity += len([p for p in parameters if p.validation_rules]) * 0.1

        # Response complexity
        complexity += len(responses) * 0.05

        return min(1.0, complexity)

    def _extract_security_considerations(
        self,
        func_node: ast.FunctionDef,
        parameters: List[APIParameter]
    ) -> List[str]:
        """Extract security considerations for an endpoint."""
        considerations = []

        # Check for SQL injection risks
        for param in parameters:
            if "str" in param.data_type and param.param_type in ["query", "body"]:
                considerations.append("sql_injection_risk")

        # Check for XSS risks
        if any(p.param_type == "body" for p in parameters):
            considerations.append("xss_risk")

        # Check for authentication bypass
        docstring = ast.get_docstring(func_node)
        if docstring and any(word in docstring.lower() for word in ["admin", "sensitive", "private"]):
            considerations.append("privilege_escalation_risk")

        return considerations

    async def _parse_openapi_spec(self, spec_file: str) -> List[APIEndpoint]:
        """Parse OpenAPI/Swagger specification file."""
        endpoints = []

        try:
            with open(spec_file, 'r', encoding='utf-8') as f:
                if spec_file.endswith('.json'):
                    spec_data = json.load(f)
                else:
                    spec_data = yaml.safe_load(f)

            # Extract endpoints from OpenAPI spec
            paths = spec_data.get('paths', {})
            for path, path_data in paths.items():
                for method, method_data in path_data.items():
                    if method.upper() in [m.value for m in HTTPMethod]:
                        endpoint = await self._parse_openapi_endpoint(
                            path, method.upper(), method_data, spec_file
                        )
                        if endpoint:
                            endpoints.append(endpoint)

        except Exception as e:
            self.logger.error(f"Failed to parse OpenAPI spec {spec_file}: {e}")
            raise

        return endpoints

    async def _parse_openapi_endpoint(
        self,
        path: str,
        method: str,
        method_data: Dict[str, Any],
        spec_file: str
    ) -> Optional[APIEndpoint]:
        """Parse a single endpoint from OpenAPI specification."""
        # Extract parameters
        parameters = []
        for param_data in method_data.get('parameters', []):
            parameter = self._parse_openapi_parameter(param_data)
            if parameter:
                parameters.append(parameter)

        # Extract responses
        responses = []
        for status_code, response_data in method_data.get('responses', {}).items():
            response = self._parse_openapi_response(status_code, response_data)
            if response:
                responses.append(response)

        # Extract metadata
        tags = method_data.get('tags', [])
        description = method_data.get('description')
        deprecated = method_data.get('deprecated', False)

        # Generate test scenarios
        test_scenarios = await self._generate_endpoint_test_scenarios(
            HTTPMethod(method), parameters, responses
        )

        return APIEndpoint(
            path=path,
            method=HTTPMethod(method),
            function_name=method_data.get('operationId', f"{method.lower()}_{path.replace('/', '_')}"),
            file_path=spec_file,
            line_number=0,
            parameters=parameters,
            responses=responses,
            authentication_required=self._check_openapi_auth_required(method_data),
            rate_limited=False,
            deprecated=deprecated,
            tags=tags,
            description=description,
            test_scenarios=test_scenarios,
            complexity_score=self._calculate_endpoint_complexity(parameters, responses),
            security_considerations=[]
        )

    def _parse_openapi_parameter(self, param_data: Dict[str, Any]) -> Optional[APIParameter]:
        """Parse OpenAPI parameter specification."""
        return APIParameter(
            name=param_data.get('name', ''),
            param_type=param_data.get('in', 'query'),
            data_type=param_data.get('schema', {}).get('type', 'string'),
            required=param_data.get('required', False),
            default_value=param_data.get('schema', {}).get('default'),
            validation_rules=[],
            test_values=self._generate_parameter_test_values(
                param_data.get('schema', {}).get('type', 'string'),
                param_data.get('in', 'query')
            ),
            edge_cases=self._generate_parameter_edge_cases(
                param_data.get('schema', {}).get('type', 'string'),
                param_data.get('in', 'query')
            )
        )

    def _parse_openapi_response(self, status_code: str, response_data: Dict[str, Any]) -> Optional[APIResponse]:
        """Parse OpenAPI response specification."""
        try:
            status_int = int(status_code)
        except ValueError:
            return None

        content_type = "application/json"
        schema = None

        content = response_data.get('content', {})
        if content:
            content_type = list(content.keys())[0]
            schema = content[content_type].get('schema')

        return APIResponse(
            status_code=status_int,
            content_type=content_type,
            schema=schema,
            description=response_data.get('description', '')
        )

    def _check_openapi_auth_required(self, method_data: Dict[str, Any]) -> bool:
        """Check if OpenAPI endpoint requires authentication."""
        return 'security' in method_data and len(method_data['security']) > 0

    async def _generate_test_metadata(self, endpoints: List[APIEndpoint]) -> Dict[str, Any]:
        """Generate metadata for test generation."""
        return {
            "total_endpoints": len(endpoints),
            "methods_distribution": self._calculate_method_distribution(endpoints),
            "complexity_distribution": self._calculate_complexity_distribution(endpoints),
            "authentication_required_count": len([e for e in endpoints if e.authentication_required]),
            "deprecated_count": len([e for e in endpoints if e.deprecated]),
            "test_scenarios_count": sum(len(e.test_scenarios) for e in endpoints)
        }

    def _calculate_method_distribution(self, endpoints: List[APIEndpoint]) -> Dict[str, int]:
        """Calculate distribution of HTTP methods."""
        distribution = {}
        for endpoint in endpoints:
            method = endpoint.method.value
            distribution[method] = distribution.get(method, 0) + 1
        return distribution

    def _calculate_complexity_distribution(self, endpoints: List[APIEndpoint]) -> Dict[str, int]:
        """Calculate distribution of endpoint complexities."""
        distribution = {"low": 0, "medium": 0, "high": 0}
        for endpoint in endpoints:
            if endpoint.complexity_score < 0.3:
                distribution["low"] += 1
            elif endpoint.complexity_score < 0.7:
                distribution["medium"] += 1
            else:
                distribution["high"] += 1
        return distribution