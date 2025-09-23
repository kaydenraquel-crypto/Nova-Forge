# {{ title }}

{{ description }}

**Version:** {{ version }}
**Generated:** {{ generated_at }}

## Base URLs

{% for server in servers %}
- **{{ server.description }}:** `{{ server.url }}`
{% endfor %}

## Authentication

{% if security_schemes %}
{% for scheme_name, scheme in security_schemes.items() %}
### {{ scheme_name }}

- **Type:** {{ scheme.type }}
{% if scheme.type == "http" %}
- **Scheme:** {{ scheme.scheme }}
{% if scheme.bearerFormat %}
- **Bearer Format:** {{ scheme.bearerFormat }}
{% endif %}
{% endif %}

**Example:**
```
Authorization: Bearer YOUR_API_TOKEN
```
{% endfor %}
{% else %}
No authentication required.
{% endif %}

## Content Types

- **Request Content-Type:** `application/json`
- **Response Content-Type:** `application/json`

## Error Responses

All endpoints may return the following error responses:

| Status Code | Description | Schema |
|-------------|-------------|--------|
| 400 | Bad Request | `{"detail": "error message"}` |
| 401 | Unauthorized | `{"detail": "Invalid authentication"}` |
| 403 | Forbidden | `{"detail": "Insufficient permissions"}` |
| 404 | Not Found | `{"detail": "Resource not found"}` |
| 422 | Validation Error | `{"detail": [{"loc": ["field"], "msg": "error", "type": "type"}]}` |
| 500 | Internal Server Error | `{"detail": "Internal server error"}` |

## API Endpoints

{% for path, methods in paths.items() %}
{% for method, operation in methods.items() %}
---

### {{ method.upper() }} {{ path }}

{{ operation.summary or operation.operationId }}

{% if operation.description %}
**Description:** {{ operation.description }}
{% endif %}

**Operation ID:** `{{ operation.operationId }}`

{% if operation.tags %}
**Tags:** {{ operation.tags | join(", ") }}
{% endif %}

{% if operation.parameters %}
#### Parameters

| Name | Type | In | Required | Description |
|------|------|-------|----------|-------------|
{% for param in operation.parameters %}
| `{{ param.name }}` | {{ param.schema.type or "string" }} | {{ param.in }} | {{ "✓" if param.required else "✗" }} | {{ param.description or "-" }} |
{% endfor %}
{% endif %}

{% if operation.requestBody %}
#### Request Body

{{ operation.requestBody.description or "Request body data" }}

**Content Type:** `application/json`

{% if operation.requestBody.content and operation.requestBody.content['application/json'] and operation.requestBody.content['application/json'].schema %}
**Schema:**
```json
{{ operation.requestBody.content['application/json'].schema | tojson(indent=2) }}
```
{% endif %}

{% if operation.requestBody.content and operation.requestBody.content['application/json'] and operation.requestBody.content['application/json'].example %}
**Example:**
```json
{{ operation.requestBody.content['application/json'].example | tojson(indent=2) }}
```
{% endif %}
{% endif %}

#### Responses

{% for status, response in operation.responses.items() %}
**{{ status }}** - {{ response.description }}

{% if response.content %}
{% for content_type, content in response.content.items() %}
*Content Type:* `{{ content_type }}`

{% if content.schema %}
*Schema:*
```json
{{ content.schema | tojson(indent=2) }}
```
{% endif %}

{% if content.example %}
*Example:*
```json
{{ content.example | tojson(indent=2) }}
```
{% endif %}
{% endfor %}
{% endif %}

{% endfor %}

#### Code Examples

{% if examples and examples.endpoints %}
{% for endpoint in examples.endpoints %}
{% if endpoint.path == path and endpoint.method == method.upper() %}
{% for example in endpoint.examples %}
**{{ example.language | title }}:**
```{{ example.language }}
{{ example.code }}
```

{% endfor %}
{% endif %}
{% endfor %}
{% endif %}

{% endfor %}
{% endfor %}

## Data Models

{% if schemas %}
{% for schema_name, schema in schemas.items() %}
### {{ schema_name }}

{% if schema.description %}
{{ schema.description }}
{% endif %}

**Type:** {{ schema.type or "object" }}

{% if schema.properties %}
#### Properties

| Property | Type | Required | Description |
|----------|------|----------|-------------|
{% for prop_name, prop_schema in schema.properties.items() %}
| `{{ prop_name }}` | {{ prop_schema.type or "unknown" }} | {{ "✓" if prop_name in (schema.required or []) else "✗" }} | {{ prop_schema.description or "-" }} |
{% endfor %}
{% endif %}

**Schema:**
```json
{{ schema | tojson(indent=2) }}
```

{% if schema.example %}
**Example:**
```json
{{ schema.example | tojson(indent=2) }}
```
{% endif %}

---

{% endfor %}
{% endif %}

## Rate Limiting

{% if rate_limits %}
{% for limit in rate_limits %}
- **{{ limit.name }}:** {{ limit.limit }} requests per {{ limit.window }}
{% endfor %}
{% else %}
Rate limiting information not available.
{% endif %}

## SDKs and Libraries

### Official SDKs
- Python: `pip install nova-forge-sdk`
- JavaScript/Node.js: `npm install @nova-forge/sdk`

### Community SDKs
- Go: `go get github.com/nova-forge/go-sdk`
- Java: Available on Maven Central

## Support

- **Documentation:** [https://docs.novaforge.ai](https://docs.novaforge.ai)
- **API Status:** [https://status.novaforge.ai](https://status.novaforge.ai)
- **Support Email:** {{ contact.email or "support@novaforge.ai" }}
- **Community Forum:** [https://community.novaforge.ai](https://community.novaforge.ai)

## Changelog

### {{ version }}
- {{ changelog_entry or "Current API version" }}

---

*This documentation was automatically generated by Nova Forge Documentation Generator on {{ generated_at }}*