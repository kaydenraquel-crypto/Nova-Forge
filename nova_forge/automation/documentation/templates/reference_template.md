# {{ title }} - API Reference

{{ description }}

**Version:** {{ version }}
**OpenAPI Version:** {{ openapi_version }}
**Generated:** {{ generated_at }}

## Quick Reference

### Base URLs
{% for server in servers %}
- **{{ server.description }}:** `{{ server.url }}`
{% endfor %}

### Authentication
{% if security_schemes %}
{% for scheme_name, scheme in security_schemes.items() %}
- **{{ scheme_name }}:** {{ scheme.type }}{% if scheme.scheme %} ({{ scheme.scheme }}){% endif %}
{% endfor %}
{% else %}
- No authentication required
{% endif %}

### Content Type
- **Request/Response:** `application/json`

## Endpoints Overview

{% for path, methods in paths.items() %}
{% for method, operation in methods.items() %}
- [`{{ method.upper() }} {{ path }}`](#{{ method.lower() }}-{{ path | replace("/", "") | replace("{", "") | replace("}", "") | replace("_", "-") }}) - {{ operation.summary or operation.operationId }}
{% endfor %}
{% endfor %}

---

{% for path, methods in paths.items() %}
{% for method, operation in methods.items() %}
## {{ method.upper() }} {{ path }}

> {{ operation.summary or operation.operationId }}

{% if operation.description %}
{{ operation.description }}
{% endif %}

### Request Details

**Operation ID:** `{{ operation.operationId }}`
**Method:** `{{ method.upper() }}`
**Path:** `{{ path }}`
{% if operation.tags %}**Tags:** {{ operation.tags | join(", ") }}{% endif %}

{% if operation.parameters %}
### Parameters

{% set path_params = [] %}
{% set query_params = [] %}
{% set header_params = [] %}
{% for param in operation.parameters %}
{% if param.in == "path" %}{% set _ = path_params.append(param) %}{% endif %}
{% if param.in == "query" %}{% set _ = query_params.append(param) %}{% endif %}
{% if param.in == "header" %}{% set _ = header_params.append(param) %}{% endif %}
{% endfor %}

{% if path_params %}
#### Path Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
{% for param in path_params %}
| `{{ param.name }}` | `{{ param.schema.type or "string" }}` | ✓ | {{ param.description or "-" }} |
{% endfor %}
{% endif %}

{% if query_params %}
#### Query Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
{% for param in query_params %}
| `{{ param.name }}` | `{{ param.schema.type or "string" }}` | {{ "✓" if param.required else "✗" }} | {{ param.schema.default or "-" }} | {{ param.description or "-" }} |
{% endfor %}
{% endif %}

{% if header_params %}
#### Header Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
{% for param in header_params %}
| `{{ param.name }}` | `{{ param.schema.type or "string" }}` | {{ "✓" if param.required else "✗" }} | {{ param.description or "-" }} |
{% endfor %}
{% endif %}
{% endif %}

{% if operation.requestBody %}
### Request Body

{{ operation.requestBody.description or "Request body data" }}

**Required:** {{ "Yes" if operation.requestBody.required else "No" }}

{% for content_type, content in operation.requestBody.content.items() %}
#### {{ content_type }}

{% if content.schema %}
**Schema:**
```json
{{ content.schema | tojson(indent=2) }}
```
{% endif %}

{% if content.examples %}
**Examples:**
{% for example_name, example in content.examples.items() %}
##### {{ example_name }}
{% if example.summary %}*{{ example.summary }}*{% endif %}
```json
{{ example.value | tojson(indent=2) }}
```
{% endfor %}
{% elif content.example %}
**Example:**
```json
{{ content.example | tojson(indent=2) }}
```
{% endif %}
{% endfor %}
{% endif %}

### Responses

{% for status, response in operation.responses.items() %}
#### {{ status }} - {{ response.description }}

{% if response.headers %}
**Headers:**
{% for header_name, header in response.headers.items() %}
- `{{ header_name }}`: {{ header.description or "No description" }}
{% endfor %}
{% endif %}

{% if response.content %}
{% for content_type, content in response.content.items() %}
**Content Type:** `{{ content_type }}`

{% if content.schema %}
**Schema:**
```json
{{ content.schema | tojson(indent=2) }}
```
{% endif %}

{% if content.examples %}
**Examples:**
{% for example_name, example in content.examples.items() %}
##### {{ example_name }}
{% if example.summary %}*{{ example.summary }}*{% endif %}
```json
{{ example.value | tojson(indent=2) }}
```
{% endfor %}
{% elif content.example %}
**Example:**
```json
{{ content.example | tojson(indent=2) }}
```
{% endif %}
{% endfor %}
{% endif %}

{% endfor %}

### Code Examples

{% if examples and examples.endpoints %}
{% for endpoint in examples.endpoints %}
{% if endpoint.path == path and endpoint.method == method.upper() %}
{% for example in endpoint.examples %}
#### {{ example.language | title }}

```{{ example.language }}
{{ example.code }}
```
{% endfor %}
{% endif %}
{% endfor %}
{% endif %}

---

{% endfor %}
{% endfor %}

## Data Models

{% if schemas %}
{% for schema_name, schema in schemas.items() %}
### {{ schema_name }}

{% if schema.description %}
{{ schema.description }}
{% endif %}

**Type:** `{{ schema.type or "object" }}`

{% if schema.properties %}
#### Properties

| Property | Type | Required | Description | Constraints |
|----------|------|----------|-------------|-------------|
{% for prop_name, prop_schema in schema.properties.items() %}
| `{{ prop_name }}` | `{{ prop_schema.type or "unknown" }}` | {{ "✓" if prop_name in (schema.required or []) else "✗" }} | {{ prop_schema.description or "-" }} | {% if prop_schema.minimum %}min: {{ prop_schema.minimum }}{% endif %}{% if prop_schema.maximum %}, max: {{ prop_schema.maximum }}{% endif %}{% if prop_schema.minLength %}, minLength: {{ prop_schema.minLength }}{% endif %}{% if prop_schema.maxLength %}, maxLength: {{ prop_schema.maxLength }}{% endif %}{% if prop_schema.pattern %}, pattern: `{{ prop_schema.pattern }}`{% endif %}{% if prop_schema.enum %}, enum: {{ prop_schema.enum | join(", ") }}{% endif %} |
{% endfor %}
{% endif %}

{% if schema.enum %}
#### Enumeration Values
{% for value in schema.enum %}
- `{{ value }}`
{% endfor %}
{% endif %}

#### Full Schema

```json
{{ schema | tojson(indent=2) }}
```

{% if schema.example %}
#### Example

```json
{{ schema.example | tojson(indent=2) }}
```
{% endif %}

---

{% endfor %}
{% endif %}

## Error Handling

### Standard Error Response

All error responses follow this format:

```json
{
  "detail": "Error description",
  "type": "error_type",
  "code": "ERROR_CODE"
}
```

### HTTP Status Codes

| Code | Description | Meaning |
|------|-------------|---------|
| 200 | OK | Request successful |
| 201 | Created | Resource created successfully |
| 202 | Accepted | Request accepted for processing |
| 204 | No Content | Request successful, no content returned |
| 400 | Bad Request | Invalid request syntax or parameters |
| 401 | Unauthorized | Authentication required or failed |
| 403 | Forbidden | Insufficient permissions |
| 404 | Not Found | Resource not found |
| 405 | Method Not Allowed | HTTP method not supported |
| 406 | Not Acceptable | Requested format not available |
| 409 | Conflict | Resource conflict |
| 410 | Gone | Resource no longer available |
| 422 | Unprocessable Entity | Validation error |
| 429 | Too Many Requests | Rate limit exceeded |
| 500 | Internal Server Error | Server error |
| 502 | Bad Gateway | Invalid response from upstream |
| 503 | Service Unavailable | Service temporarily unavailable |
| 504 | Gateway Timeout | Request timeout |

### Validation Errors

Validation errors (status 422) provide detailed field information:

```json
{
  "detail": [
    {
      "loc": ["body", "field_name"],
      "msg": "Error message",
      "type": "error_type",
      "ctx": {
        "additional": "context"
      }
    }
  ]
}
```

#### Common Validation Error Types

| Type | Description | Example |
|------|-------------|---------|
| `value_error.missing` | Required field missing | Field is required |
| `value_error.any_str.min_length` | String too short | String must have at least N characters |
| `value_error.any_str.max_length` | String too long | String must have at most N characters |
| `type_error.integer` | Invalid integer | Value is not a valid integer |
| `type_error.enum` | Invalid enum value | Value is not a valid enumeration member |
| `value_error.email` | Invalid email format | Value is not a valid email address |
| `value_error.url` | Invalid URL format | Value is not a valid URL |

## Rate Limiting

### Rate Limit Headers

All responses include rate limiting information:

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1640995200
X-RateLimit-Window: 3600
```

### Rate Limit Response

When rate limit is exceeded (status 429):

```json
{
  "detail": "Rate limit exceeded",
  "retry_after": 3600
}
```

## Authentication Reference

{% if security_schemes %}
{% for scheme_name, scheme in security_schemes.items() %}
### {{ scheme_name }}

**Type:** {{ scheme.type }}

{% if scheme.type == "http" %}
**Scheme:** {{ scheme.scheme }}
{% if scheme.bearerFormat %}**Bearer Format:** {{ scheme.bearerFormat }}{% endif %}

#### Usage

Include in the `Authorization` header:

```http
Authorization: {{ scheme.scheme.title() }} YOUR_TOKEN_HERE
```

#### Example

```bash
curl -X GET "{{ servers[0].url if servers else 'https://api.example.com' }}/api/v1/resource" \
  -H "Authorization: {{ scheme.scheme.title() }} YOUR_TOKEN_HERE"
```

{% elif scheme.type == "apiKey" %}
**Location:** {{ scheme.in }}
**Parameter Name:** {{ scheme.name }}

#### Usage

{% if scheme.in == "header" %}
Include in request headers:

```http
{{ scheme.name }}: YOUR_API_KEY
```

#### Example

```bash
curl -X GET "{{ servers[0].url if servers else 'https://api.example.com' }}/api/v1/resource" \
  -H "{{ scheme.name }}: YOUR_API_KEY"
```

{% elif scheme.in == "query" %}
Include as query parameter:

```
?{{ scheme.name }}=YOUR_API_KEY
```

#### Example

```bash
curl -X GET "{{ servers[0].url if servers else 'https://api.example.com' }}/api/v1/resource?{{ scheme.name }}=YOUR_API_KEY"
```

{% elif scheme.in == "cookie" %}
Include as cookie:

```http
Cookie: {{ scheme.name }}=YOUR_API_KEY
```
{% endif %}

{% elif scheme.type == "oauth2" %}
**OAuth 2.0 Flow:** {{ scheme.flows.keys() | list | first if scheme.flows else "Not specified" }}

{% for flow_name, flow in (scheme.flows or {}).items() %}
#### {{ flow_name.title() }} Flow

{% if flow.authorizationUrl %}**Authorization URL:** `{{ flow.authorizationUrl }}`{% endif %}
{% if flow.tokenUrl %}**Token URL:** `{{ flow.tokenUrl }}`{% endif %}
{% if flow.refreshUrl %}**Refresh URL:** `{{ flow.refreshUrl }}`{% endif %}

{% if flow.scopes %}
**Scopes:**
{% for scope, description in flow.scopes.items() %}
- `{{ scope }}`: {{ description }}
{% endfor %}
{% endif %}
{% endfor %}

{% elif scheme.type == "openIdConnect" %}
**OpenID Connect URL:** `{{ scheme.openIdConnectUrl }}`
{% endif %}

{% endfor %}
{% endif %}

## Pagination

### Standard Pagination

List endpoints support pagination with these parameters:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 20 | Number of items per page (max 100) |
| `offset` | integer | 0 | Number of items to skip |
| `page` | integer | 1 | Page number (alternative to offset) |

### Pagination Response

Paginated responses include metadata:

```json
{
  "items": [...],
  "pagination": {
    "total": 1000,
    "limit": 20,
    "offset": 0,
    "page": 1,
    "pages": 50,
    "has_next": true,
    "has_prev": false,
    "next_url": "/api/v1/resource?limit=20&offset=20",
    "prev_url": null
  }
}
```

## Filtering and Sorting

### Filtering

Many list endpoints support filtering:

```
GET /api/v1/tasks?status=active&priority=high&created_after=2023-01-01
```

### Sorting

Sort results using the `sort` parameter:

```
GET /api/v1/tasks?sort=created_at:desc,priority:asc
```

**Sort Format:** `field:direction` where direction is `asc` or `desc`

## Webhooks

### Webhook Events

{% if webhooks %}
{% for event_name, event in webhooks.items() %}
#### {{ event_name }}

{{ event.description }}

**Payload Schema:**
```json
{{ event.schema | tojson(indent=2) }}
```
{% endfor %}
{% else %}
Webhook events are not yet documented. Check back for updates.
{% endif %}

### Webhook Verification

Verify webhook signatures using the `X-Nova-Signature` header:

```python
import hmac
import hashlib

def verify_webhook(payload, signature, secret):
    expected_signature = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(signature, f"sha256={expected_signature}")
```

## SDKs and Libraries

### Official SDKs

- **Python:** `pip install nova-forge-sdk`
- **JavaScript/Node.js:** `npm install @nova-forge/sdk`
- **Go:** `go get github.com/nova-forge/go-sdk`

### Community Libraries

- **PHP:** `composer require nova-forge/php-sdk`
- **Ruby:** `gem install nova_forge`
- **Java:** Available on Maven Central
- **C#:** Available on NuGet

## Changelog

### Version {{ version }}

Current version features and updates will be listed here.

### Previous Versions

For historical changes, see our [changelog documentation](https://docs.novaforge.ai/changelog).

## Support

### Getting Help

- **Documentation:** [https://docs.novaforge.ai](https://docs.novaforge.ai)
- **Community:** [https://community.novaforge.ai](https://community.novaforge.ai)
- **Support Email:** {{ contact.email or "support@novaforge.ai" }}
- **Status Page:** [https://status.novaforge.ai](https://status.novaforge.ai)

### Reporting Issues

For API issues or bugs:

1. Check the [status page](https://status.novaforge.ai)
2. Search existing issues in our [community forum](https://community.novaforge.ai)
3. Contact support with detailed information:
   - Request/response details
   - Error messages
   - Timestamps
   - Your user ID or API key (last 4 characters only)

---

*This reference was automatically generated on {{ generated_at }}*
*OpenAPI Specification: [Download JSON](./openapi.json)*