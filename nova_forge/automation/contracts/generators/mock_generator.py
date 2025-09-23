"""
Mock Generator for Nova Forge

Intelligent mock server and data generation for API contract testing
with realistic data patterns and dynamic response generation.
"""

import json
import logging
import random
import string
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
import re

import yaml

logger = logging.getLogger(__name__)


class MockType(Enum):
    """Types of mocks to generate."""
    STATIC = "static"
    DYNAMIC = "dynamic"
    TEMPLATED = "templated"
    REALISTIC = "realistic"


class MockFormat(Enum):
    """Output formats for mocks."""
    JSON = "json"
    YAML = "yaml"
    OPENAPI = "openapi"
    POSTMAN = "postman"
    WIREMOCK = "wiremock"
    MSW = "msw"  # Mock Service Worker


@dataclass
class MockConfig:
    """Configuration for mock generation."""
    mock_type: MockType = MockType.REALISTIC
    output_format: MockFormat = MockFormat.JSON
    include_examples: bool = True
    generate_errors: bool = True
    response_delay_ms: int = 100
    error_rate: float = 0.1  # 10% error responses
    use_realistic_data: bool = True
    locale: str = "en_US"
    seed: Optional[int] = None


@dataclass
class MockResponse:
    """Represents a mock response."""
    status_code: int
    headers: Dict[str, str] = field(default_factory=dict)
    body: Optional[Any] = None
    delay_ms: int = 0
    probability: float = 1.0  # Probability of this response being selected


@dataclass
class MockEndpoint:
    """Represents a mock endpoint."""
    path: str
    method: str
    responses: List[MockResponse] = field(default_factory=list)
    description: Optional[str] = None
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    request_body_schema: Optional[Dict[str, Any]] = None


class MockGenerator:
    """
    Intelligent mock generator for API contracts.

    Features:
    - Realistic data generation
    - Multiple mock server formats
    - Dynamic response patterns
    - Error simulation
    - Custom data providers
    """

    def __init__(self, config: Optional[MockConfig] = None):
        self.config = config or MockConfig()
        self.mock_endpoints: List[MockEndpoint] = []
        self.data_providers: Dict[str, Callable] = {}
        self.templates: Dict[str, Any] = {}

        # Set random seed for reproducible data
        if self.config.seed:
            random.seed(self.config.seed)

        # Initialize built-in data providers
        self._init_data_providers()

        logger.info("Mock generator initialized")

    def _init_data_providers(self) -> None:
        """Initialize built-in data providers."""
        self.data_providers.update({
            "email": self._generate_email,
            "first_name": self._generate_first_name,
            "last_name": self._generate_last_name,
            "full_name": self._generate_full_name,
            "phone": self._generate_phone,
            "address": self._generate_address,
            "company": self._generate_company,
            "uuid": self._generate_uuid,
            "timestamp": self._generate_timestamp,
            "date": self._generate_date,
            "url": self._generate_url,
            "ip_address": self._generate_ip_address,
            "credit_card": self._generate_credit_card,
            "ssn": self._generate_ssn,
            "lorem": self._generate_lorem,
            "color": self._generate_color,
            "image_url": self._generate_image_url
        })

    async def generate_from_openapi(
        self,
        openapi_spec: Dict[str, Any],
        output_path: Union[str, Path]
    ) -> Path:
        """
        Generate mocks from OpenAPI specification.

        Args:
            openapi_spec: OpenAPI specification
            output_path: Output file path

        Returns:
            Path to generated mock file
        """
        output_path = Path(output_path)

        try:
            # Extract endpoints from OpenAPI spec
            await self._extract_endpoints_from_openapi(openapi_spec)

            # Generate mock data
            mock_data = await self._generate_mock_data()

            # Save in requested format
            await self._save_mock_data(mock_data, output_path)

            logger.info(f"Generated mock data for {len(self.mock_endpoints)} endpoints")
            return output_path

        except Exception as e:
            logger.error(f"Mock generation failed: {e}")
            raise

    async def _extract_endpoints_from_openapi(self, spec: Dict[str, Any]) -> None:
        """Extract endpoints from OpenAPI specification."""
        paths = spec.get("paths", {})

        for path, path_item in paths.items():
            for method, operation in path_item.items():
                if method.lower() not in ['get', 'post', 'put', 'delete', 'patch']:
                    continue

                endpoint = MockEndpoint(
                    path=path,
                    method=method.upper(),
                    description=operation.get("summary", f"{method.upper()} {path}")
                )

                # Extract parameters
                parameters = operation.get("parameters", [])
                endpoint.parameters = parameters

                # Extract request body schema
                request_body = operation.get("requestBody", {})
                if request_body:
                    content = request_body.get("content", {})
                    json_content = content.get("application/json", {})
                    if "schema" in json_content:
                        endpoint.request_body_schema = json_content["schema"]

                # Generate responses
                responses = operation.get("responses", {})
                await self._generate_responses_for_endpoint(endpoint, responses, spec)

                self.mock_endpoints.append(endpoint)

    async def _generate_responses_for_endpoint(
        self,
        endpoint: MockEndpoint,
        responses: Dict[str, Any],
        spec: Dict[str, Any]
    ) -> None:
        """Generate mock responses for an endpoint."""
        # Generate success responses
        for status_code, response_spec in responses.items():
            if status_code.startswith('2'):  # 2xx success responses
                mock_response = await self._create_mock_response(
                    int(status_code),
                    response_spec,
                    spec,
                    is_error=False
                )
                endpoint.responses.append(mock_response)

        # Generate error responses if requested
        if self.config.generate_errors:
            error_responses = await self._generate_error_responses(endpoint, responses, spec)
            endpoint.responses.extend(error_responses)

    async def _create_mock_response(
        self,
        status_code: int,
        response_spec: Dict[str, Any],
        openapi_spec: Dict[str, Any],
        is_error: bool = False
    ) -> MockResponse:
        """Create a mock response from response specification."""
        mock_response = MockResponse(
            status_code=status_code,
            delay_ms=self.config.response_delay_ms,
            probability=1.0 - self.config.error_rate if not is_error else self.config.error_rate
        )

        # Generate headers
        headers = response_spec.get("headers", {})
        for header_name, header_spec in headers.items():
            mock_response.headers[header_name] = self._generate_header_value(header_spec)

        # Add default headers
        mock_response.headers.update({
            "Content-Type": "application/json",
            "X-Mock-Generator": "Nova Forge Mock Generator"
        })

        # Generate response body
        content = response_spec.get("content", {})
        json_content = content.get("application/json", {})

        if "schema" in json_content:
            schema = json_content["schema"]
            mock_response.body = await self._generate_from_schema(schema, openapi_spec)
        elif "example" in json_content:
            mock_response.body = json_content["example"]
        elif "examples" in json_content:
            examples = json_content["examples"]
            if examples:
                first_example = next(iter(examples.values()))
                mock_response.body = first_example.get("value")

        return mock_response

    async def _generate_error_responses(
        self,
        endpoint: MockEndpoint,
        responses: Dict[str, Any],
        spec: Dict[str, Any]
    ) -> List[MockResponse]:
        """Generate error responses for an endpoint."""
        error_responses = []

        # Common error responses
        common_errors = [
            (400, "Bad Request"),
            (401, "Unauthorized"),
            (403, "Forbidden"),
            (404, "Not Found"),
            (500, "Internal Server Error")
        ]

        for status_code, message in common_errors:
            # Skip if error response already defined
            if str(status_code) in responses:
                continue

            error_body = {
                "error": {
                    "code": status_code,
                    "message": message,
                    "timestamp": datetime.now().isoformat(),
                    "path": endpoint.path
                }
            }

            mock_response = MockResponse(
                status_code=status_code,
                body=error_body,
                delay_ms=self.config.response_delay_ms,
                probability=self.config.error_rate / len(common_errors)
            )

            mock_response.headers["Content-Type"] = "application/json"
            error_responses.append(mock_response)

        return error_responses

    async def _generate_from_schema(
        self,
        schema: Dict[str, Any],
        openapi_spec: Dict[str, Any],
        depth: int = 0
    ) -> Any:
        """Generate mock data from JSON schema."""
        if depth > 10:  # Prevent infinite recursion
            return None

        # Handle references
        if "$ref" in schema:
            resolved_schema = self._resolve_reference(schema["$ref"], openapi_spec)
            if resolved_schema:
                return await self._generate_from_schema(resolved_schema, openapi_spec, depth + 1)

        schema_type = schema.get("type")

        if schema_type == "object":
            return await self._generate_object(schema, openapi_spec, depth)
        elif schema_type == "array":
            return await self._generate_array(schema, openapi_spec, depth)
        elif schema_type == "string":
            return self._generate_string(schema)
        elif schema_type == "integer":
            return self._generate_integer(schema)
        elif schema_type == "number":
            return self._generate_number(schema)
        elif schema_type == "boolean":
            return self._generate_boolean(schema)
        elif "enum" in schema:
            return random.choice(schema["enum"])
        elif "oneOf" in schema:
            chosen_schema = random.choice(schema["oneOf"])
            return await self._generate_from_schema(chosen_schema, openapi_spec, depth + 1)
        elif "anyOf" in schema:
            chosen_schema = random.choice(schema["anyOf"])
            return await self._generate_from_schema(chosen_schema, openapi_spec, depth + 1)

        return None

    async def _generate_object(
        self,
        schema: Dict[str, Any],
        openapi_spec: Dict[str, Any],
        depth: int
    ) -> Dict[str, Any]:
        """Generate object from schema."""
        obj = {}
        properties = schema.get("properties", {})
        required = schema.get("required", [])

        for prop_name, prop_schema in properties.items():
            # Include required properties and some optional ones
            if prop_name in required or (random.random() < 0.7):
                obj[prop_name] = await self._generate_from_schema(
                    prop_schema,
                    openapi_spec,
                    depth + 1
                )

        return obj

    async def _generate_array(
        self,
        schema: Dict[str, Any],
        openapi_spec: Dict[str, Any],
        depth: int
    ) -> List[Any]:
        """Generate array from schema."""
        items_schema = schema.get("items", {})
        min_items = schema.get("minItems", 1)
        max_items = schema.get("maxItems", 5)

        array_length = random.randint(min_items, max_items)
        return [
            await self._generate_from_schema(items_schema, openapi_spec, depth + 1)
            for _ in range(array_length)
        ]

    def _generate_string(self, schema: Dict[str, Any]) -> str:
        """Generate string value from schema."""
        string_format = schema.get("format")
        pattern = schema.get("pattern")
        enum_values = schema.get("enum")

        if enum_values:
            return random.choice(enum_values)

        if string_format in self.data_providers:
            return self.data_providers[string_format]()

        if string_format == "email":
            return self._generate_email()
        elif string_format == "date":
            return self._generate_date()
        elif string_format == "date-time":
            return self._generate_timestamp()
        elif string_format == "uuid":
            return self._generate_uuid()
        elif string_format == "uri":
            return self._generate_url()
        elif string_format == "hostname":
            return f"example{random.randint(1, 999)}.com"
        elif string_format == "ipv4":
            return self._generate_ip_address()

        if pattern:
            return self._generate_from_pattern(pattern)

        # Generate based on property name if available
        title = schema.get("title", "").lower()
        if "name" in title:
            return self._generate_full_name()
        elif "email" in title:
            return self._generate_email()
        elif "phone" in title:
            return self._generate_phone()

        # Default string generation
        min_length = schema.get("minLength", 5)
        max_length = schema.get("maxLength", 20)
        length = random.randint(min_length, max_length)

        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

    def _generate_integer(self, schema: Dict[str, Any]) -> int:
        """Generate integer value from schema."""
        minimum = schema.get("minimum", 1)
        maximum = schema.get("maximum", 1000)
        multiple_of = schema.get("multipleOf")

        value = random.randint(minimum, maximum)

        if multiple_of:
            value = (value // multiple_of) * multiple_of

        return value

    def _generate_number(self, schema: Dict[str, Any]) -> float:
        """Generate number value from schema."""
        minimum = schema.get("minimum", 1.0)
        maximum = schema.get("maximum", 1000.0)
        multiple_of = schema.get("multipleOf")

        value = random.uniform(minimum, maximum)

        if multiple_of:
            value = round(value / multiple_of) * multiple_of

        return round(value, 2)

    def _generate_boolean(self, schema: Dict[str, Any]) -> bool:
        """Generate boolean value."""
        return random.choice([True, False])

    def _generate_from_pattern(self, pattern: str) -> str:
        """Generate string from regex pattern (simplified)."""
        # This is a basic implementation
        # For production use, consider using libraries like rstr
        if pattern == r'\d+':
            return str(random.randint(10000, 99999))
        elif pattern == r'[A-Z]+':
            return ''.join(random.choices(string.ascii_uppercase, k=5))
        elif pattern == r'[a-z]+':
            return ''.join(random.choices(string.ascii_lowercase, k=5))
        else:
            # Default fallback
            return "generated_value"

    def _resolve_reference(self, ref: str, spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Resolve JSON schema reference."""
        if ref.startswith("#/"):
            path_parts = ref[2:].split("/")
            current = spec

            for part in path_parts:
                if isinstance(current, dict) and part in current:
                    current = current[part]
                else:
                    return None

            return current

        return None

    def _generate_header_value(self, header_spec: Dict[str, Any]) -> str:
        """Generate header value from specification."""
        schema = header_spec.get("schema", {})
        return str(self._generate_from_schema(schema, {}) or "generated-value")

    # Built-in data provider methods
    def _generate_email(self) -> str:
        """Generate realistic email address."""
        domains = ["example.com", "test.org", "demo.net", "sample.io"]
        name = ''.join(random.choices(string.ascii_lowercase, k=random.randint(5, 10)))
        domain = random.choice(domains)
        return f"{name}@{domain}"

    def _generate_first_name(self) -> str:
        """Generate first name."""
        names = ["John", "Jane", "Mike", "Sarah", "David", "Emily", "Alex", "Lisa"]
        return random.choice(names)

    def _generate_last_name(self) -> str:
        """Generate last name."""
        names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis"]
        return random.choice(names)

    def _generate_full_name(self) -> str:
        """Generate full name."""
        return f"{self._generate_first_name()} {self._generate_last_name()}"

    def _generate_phone(self) -> str:
        """Generate phone number."""
        return f"+1-555-{random.randint(100, 999)}-{random.randint(1000, 9999)}"

    def _generate_address(self) -> str:
        """Generate address."""
        number = random.randint(1, 9999)
        streets = ["Main St", "Oak Ave", "Park Rd", "Elm St", "First Ave"]
        return f"{number} {random.choice(streets)}"

    def _generate_company(self) -> str:
        """Generate company name."""
        companies = ["Acme Corp", "Global Tech", "Innovation Inc", "Tech Solutions", "Digital Systems"]
        return random.choice(companies)

    def _generate_uuid(self) -> str:
        """Generate UUID."""
        return str(uuid.uuid4())

    def _generate_timestamp(self) -> str:
        """Generate ISO timestamp."""
        base_time = datetime.now()
        random_offset = timedelta(days=random.randint(-365, 30))
        return (base_time + random_offset).isoformat()

    def _generate_date(self) -> str:
        """Generate date string."""
        base_date = datetime.now().date()
        random_offset = timedelta(days=random.randint(-365, 30))
        return (base_date + random_offset).strftime("%Y-%m-%d")

    def _generate_url(self) -> str:
        """Generate URL."""
        domains = ["example.com", "test.org", "demo.net"]
        paths = ["api", "data", "service", "endpoint"]
        return f"https://{random.choice(domains)}/{random.choice(paths)}"

    def _generate_ip_address(self) -> str:
        """Generate IP address."""
        return f"{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"

    def _generate_credit_card(self) -> str:
        """Generate credit card number (fake)."""
        return f"4{random.randint(100, 999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}"

    def _generate_ssn(self) -> str:
        """Generate SSN (fake)."""
        return f"{random.randint(100, 999)}-{random.randint(10, 99)}-{random.randint(1000, 9999)}"

    def _generate_lorem(self) -> str:
        """Generate lorem ipsum text."""
        words = ["lorem", "ipsum", "dolor", "sit", "amet", "consectetur", "adipiscing", "elit"]
        return ' '.join(random.choices(words, k=random.randint(3, 10)))

    def _generate_color(self) -> str:
        """Generate color hex code."""
        return f"#{random.randint(0, 0xFFFFFF):06x}"

    def _generate_image_url(self) -> str:
        """Generate image URL."""
        return f"https://picsum.photos/{random.randint(200, 800)}/{random.randint(200, 600)}"

    async def _generate_mock_data(self) -> Dict[str, Any]:
        """Generate complete mock data structure."""
        if self.config.output_format == MockFormat.WIREMOCK:
            return self._generate_wiremock_format()
        elif self.config.output_format == MockFormat.MSW:
            return self._generate_msw_format()
        elif self.config.output_format == MockFormat.POSTMAN:
            return self._generate_postman_format()
        else:
            return self._generate_generic_format()

    def _generate_wiremock_format(self) -> Dict[str, Any]:
        """Generate WireMock format."""
        mappings = []

        for endpoint in self.mock_endpoints:
            for response in endpoint.responses:
                mapping = {
                    "request": {
                        "method": endpoint.method,
                        "urlPattern": endpoint.path.replace("{", "([^/]+)").replace("}", "")
                    },
                    "response": {
                        "status": response.status_code,
                        "headers": response.headers,
                        "jsonBody": response.body,
                        "fixedDelayMilliseconds": response.delay_ms
                    }
                }

                mappings.append(mapping)

        return {"mappings": mappings}

    def _generate_msw_format(self) -> Dict[str, Any]:
        """Generate Mock Service Worker format."""
        handlers = []

        for endpoint in self.mock_endpoints:
            for response in endpoint.responses:
                handler = {
                    "method": endpoint.method.lower(),
                    "path": endpoint.path,
                    "response": {
                        "status": response.status_code,
                        "headers": response.headers,
                        "body": response.body
                    }
                }

                handlers.append(handler)

        return {"handlers": handlers}

    def _generate_postman_format(self) -> Dict[str, Any]:
        """Generate Postman mock format."""
        collection = {
            "info": {
                "name": "Mock Collection",
                "description": "Generated mock collection"
            },
            "item": []
        }

        for endpoint in self.mock_endpoints:
            item = {
                "name": f"{endpoint.method} {endpoint.path}",
                "request": {
                    "method": endpoint.method,
                    "header": [],
                    "url": {
                        "raw": f"{{{{base_url}}}}{endpoint.path}",
                        "host": ["{{base_url}}"],
                        "path": endpoint.path.strip("/").split("/")
                    }
                },
                "response": []
            }

            for response in endpoint.responses:
                postman_response = {
                    "name": f"Response {response.status_code}",
                    "originalRequest": item["request"],
                    "status": str(response.status_code),
                    "code": response.status_code,
                    "header": [
                        {"key": k, "value": v} for k, v in response.headers.items()
                    ],
                    "body": json.dumps(response.body) if response.body else ""
                }

                item["response"].append(postman_response)

            collection["item"].append(item)

        return collection

    def _generate_generic_format(self) -> Dict[str, Any]:
        """Generate generic JSON format."""
        return {
            "mock_data": {
                "endpoints": [
                    {
                        "path": endpoint.path,
                        "method": endpoint.method,
                        "description": endpoint.description,
                        "responses": [
                            {
                                "status_code": response.status_code,
                                "headers": response.headers,
                                "body": response.body,
                                "delay_ms": response.delay_ms,
                                "probability": response.probability
                            }
                            for response in endpoint.responses
                        ]
                    }
                    for endpoint in self.mock_endpoints
                ]
            },
            "metadata": {
                "generated_at": datetime.now().isoformat(),
                "generator": "Nova Forge Mock Generator",
                "config": {
                    "mock_type": self.config.mock_type.value,
                    "output_format": self.config.output_format.value,
                    "error_rate": self.config.error_rate,
                    "response_delay_ms": self.config.response_delay_ms
                }
            }
        }

    async def _save_mock_data(self, mock_data: Dict[str, Any], output_path: Path) -> None:
        """Save mock data to file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if output_path.suffix.lower() in ['.yaml', '.yml']:
            with open(output_path, 'w', encoding='utf-8') as f:
                yaml.dump(mock_data, f, default_flow_style=False)
        else:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(mock_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Saved mock data to {output_path}")

    def add_data_provider(self, name: str, provider: Callable) -> None:
        """Add custom data provider."""
        self.data_providers[name] = provider
        logger.info(f"Added custom data provider: {name}")

    def get_generation_statistics(self) -> Dict[str, Any]:
        """Get statistics about generated mocks."""
        stats = {
            "total_endpoints": len(self.mock_endpoints),
            "total_responses": sum(len(e.responses) for e in self.mock_endpoints),
            "methods": {},
            "status_codes": {},
            "has_error_responses": False
        }

        for endpoint in self.mock_endpoints:
            method = endpoint.method
            stats["methods"][method] = stats["methods"].get(method, 0) + 1

            for response in endpoint.responses:
                status = response.status_code
                stats["status_codes"][status] = stats["status_codes"].get(status, 0) + 1

                if status >= 400:
                    stats["has_error_responses"] = True

        return stats