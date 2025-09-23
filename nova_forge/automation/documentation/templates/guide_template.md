# {{ title }} - Developer Guide

{{ description }}

## Table of Contents

1. [Getting Started](#getting-started)
2. [Authentication](#authentication)
3. [Making Your First Request](#making-your-first-request)
4. [Common Use Cases](#common-use-cases)
5. [Error Handling](#error-handling)
6. [Best Practices](#best-practices)
7. [SDKs and Tools](#sdks-and-tools)
8. [Examples](#examples)

## Getting Started

Welcome to the {{ title }} developer guide! This guide will help you get up and running with our API quickly and efficiently.

### Prerequisites

- Basic understanding of REST APIs
- HTTP client (curl, Postman, or programming language HTTP library)
- API access token (if authentication is required)

### Base URLs

Choose the appropriate base URL for your environment:

{% for server in servers %}
- **{{ server.description }}:** `{{ server.url }}`
{% endfor %}

### Content Types

The API accepts and returns JSON data:
- **Request Content-Type:** `application/json`
- **Response Content-Type:** `application/json`

## Authentication

{% if security_schemes %}
{% for scheme_name, scheme in security_schemes.items() %}
### {{ scheme_name }}

This API uses {{ scheme.type }} authentication{% if scheme.scheme %} with {{ scheme.scheme }} scheme{% endif %}.

{% if scheme.type == "http" and scheme.scheme == "bearer" %}
#### Getting Your API Token

1. Log in to your Nova Forge dashboard
2. Navigate to Settings > API Keys
3. Generate a new API key
4. Copy the token (it will only be shown once)

#### Using Your Token

Include your API token in the Authorization header of every request:

```http
Authorization: Bearer YOUR_API_TOKEN
```

#### Example Request

```bash
curl -X GET "{{ servers[0].url if servers else 'https://api.novaforge.ai' }}/api/v1/health" \
  -H "Authorization: Bearer YOUR_API_TOKEN" \
  -H "Content-Type: application/json"
```
{% endif %}

{% if scheme.type == "apiKey" %}
#### Using API Key

Include your API key in the {{ scheme.in }} {% if scheme.in == "header" %}header{% elif scheme.in == "query" %}parameter{% else %}{{ scheme.in }}{% endif %}:

{% if scheme.in == "header" %}
```http
{{ scheme.name }}: YOUR_API_KEY
```
{% elif scheme.in == "query" %}
```
?{{ scheme.name }}=YOUR_API_KEY
```
{% endif %}
{% endif %}

{% endfor %}
{% else %}
This API does not require authentication. You can make requests directly without any credentials.
{% endif %}

## Making Your First Request

Let's start with a simple request to verify your connection and authentication:

### Health Check

```bash
curl -X GET "{{ servers[0].url if servers else 'https://api.novaforge.ai' }}/health" \
{% if security_schemes %}  -H "Authorization: Bearer YOUR_API_TOKEN" \{% endif %}
  -H "Content-Type: application/json"
```

**Expected Response:**
```json
{
  "status": "healthy",
  "timestamp": "2023-12-01T10:00:00Z",
  "version": "{{ version }}"
}
```

### Your First API Call

{% if examples and examples.endpoints %}
Let's try a more substantial API call. Here's an example using one of our main endpoints:

{% set first_endpoint = examples.endpoints[0] %}
#### {{ first_endpoint.method }} {{ first_endpoint.path }}

{{ first_endpoint.summary }}

{% for example in first_endpoint.examples %}
{% if example.language == "curl" %}
```bash
{{ example.code }}
```
{% endif %}
{% endfor %}

{% for example in first_endpoint.examples %}
{% if example.language == "python" %}
**Python Example:**
```python
{{ example.code }}
```
{% endif %}
{% endfor %}

{% for example in first_endpoint.examples %}
{% if example.language == "javascript" %}
**JavaScript Example:**
```javascript
{{ example.code }}
```
{% endif %}
{% endfor %}
{% endif %}

## Common Use Cases

### Use Case 1: Data Retrieval

Most applications need to retrieve data. Here's how to fetch data efficiently:

```python
import requests

def get_data(endpoint, params=None):
    url = f"{{ servers[0].url if servers else 'https://api.novaforge.ai' }}{endpoint}"
    headers = {
        "Authorization": "Bearer YOUR_API_TOKEN",
        "Content-Type": "application/json"
    }

    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()
    return response.json()

# Example usage
data = get_data("/api/v1/tasks", {"limit": 10, "status": "active"})
print(f"Retrieved {len(data.get('items', []))} items")
```

### Use Case 2: Creating Resources

When creating new resources, always validate your data first:

```python
def create_resource(data):
    url = f"{{ servers[0].url if servers else 'https://api.novaforge.ai' }}/api/v1/tasks"
    headers = {
        "Authorization": "Bearer YOUR_API_TOKEN",
        "Content-Type": "application/json"
    }

    # Validate required fields
    required_fields = ["title", "description", "priority"]
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")

    response = requests.post(url, headers=headers, json=data)
    response.raise_for_status()
    return response.json()

# Example usage
new_task = create_resource({
    "title": "Example Task",
    "description": "This is an example task",
    "priority": "HIGH"
})
print(f"Created task with ID: {new_task.get('id')}")
```

### Use Case 3: Batch Operations

For efficiency, use batch operations when possible:

```python
def batch_update(updates):
    url = f"{{ servers[0].url if servers else 'https://api.novaforge.ai' }}/api/v1/tasks/batch"
    headers = {
        "Authorization": "Bearer YOUR_API_TOKEN",
        "Content-Type": "application/json"
    }

    response = requests.patch(url, headers=headers, json={"updates": updates})
    response.raise_for_status()
    return response.json()

# Example usage
updates = [
    {"id": "task-1", "status": "completed"},
    {"id": "task-2", "status": "in_progress"},
    {"id": "task-3", "priority": "HIGH"}
]
result = batch_update(updates)
print(f"Updated {result.get('updated_count')} tasks")
```

## Error Handling

### HTTP Status Codes

The API uses standard HTTP status codes:

| Code | Meaning | Action |
|------|---------|--------|
| 200 | OK | Request successful |
| 201 | Created | Resource created successfully |
| 400 | Bad Request | Check your request data |
| 401 | Unauthorized | Check your authentication |
| 403 | Forbidden | Insufficient permissions |
| 404 | Not Found | Resource doesn't exist |
| 422 | Validation Error | Fix validation errors |
| 429 | Too Many Requests | Implement rate limiting |
| 500 | Server Error | Retry or contact support |

### Error Response Format

All errors return a consistent format:

```json
{
  "detail": "Error description",
  "type": "error_type",
  "code": "ERROR_CODE"
}
```

### Validation Errors

Validation errors provide detailed field-level information:

```json
{
  "detail": [
    {
      "loc": ["body", "email"],
      "msg": "field required",
      "type": "value_error.missing"
    },
    {
      "loc": ["body", "priority"],
      "msg": "value is not a valid enumeration member",
      "type": "type_error.enum",
      "ctx": {"enum_values": ["LOW", "MEDIUM", "HIGH"]}
    }
  ]
}
```

### Error Handling Example

```python
import requests
from requests.exceptions import HTTPError, RequestException

def safe_api_call(method, endpoint, **kwargs):
    url = f"{{ servers[0].url if servers else 'https://api.novaforge.ai' }}{endpoint}"
    headers = {
        "Authorization": "Bearer YOUR_API_TOKEN",
        "Content-Type": "application/json"
    }

    try:
        response = requests.request(method, url, headers=headers, **kwargs)
        response.raise_for_status()
        return response.json()

    except HTTPError as e:
        if e.response.status_code == 401:
            print("Authentication failed. Check your API token.")
        elif e.response.status_code == 422:
            errors = e.response.json().get('detail', [])
            print("Validation errors:")
            for error in errors:
                field = " -> ".join(str(x) for x in error.get('loc', []))
                print(f"  {field}: {error.get('msg')}")
        elif e.response.status_code == 429:
            print("Rate limit exceeded. Please wait before making more requests.")
        else:
            print(f"HTTP error {e.response.status_code}: {e.response.text}")
        raise

    except RequestException as e:
        print(f"Request failed: {e}")
        raise

# Example usage
try:
    data = safe_api_call("GET", "/api/v1/tasks")
    print(f"Retrieved {len(data.get('items', []))} tasks")
except Exception as e:
    print(f"Failed to retrieve tasks: {e}")
```

## Best Practices

### 1. Rate Limiting

Respect rate limits to ensure fair usage:

```python
import time
from functools import wraps

def rate_limit(calls_per_second=10):
    min_interval = 1.0 / calls_per_second
    last_called = [0.0]

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            elapsed = time.time() - last_called[0]
            left_to_wait = min_interval - elapsed
            if left_to_wait > 0:
                time.sleep(left_to_wait)
            ret = func(*args, **kwargs)
            last_called[0] = time.time()
            return ret
        return wrapper
    return decorator

@rate_limit(calls_per_second=5)
def api_call(endpoint):
    # Your API call here
    pass
```

### 2. Connection Pooling

Use connection pooling for better performance:

```python
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

session = requests.Session()

# Configure retries
retry_strategy = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
)

adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=10, pool_maxsize=10)
session.mount("http://", adapter)
session.mount("https://", adapter)

# Use session for all requests
response = session.get("{{ servers[0].url if servers else 'https://api.novaforge.ai' }}/api/v1/health")
```

### 3. Request Timeouts

Always set appropriate timeouts:

```python
import requests

# Set connect and read timeouts
response = requests.get(
    "{{ servers[0].url if servers else 'https://api.novaforge.ai' }}/api/v1/tasks",
    timeout=(5, 30)  # (connect_timeout, read_timeout)
)
```

### 4. Data Validation

Validate data before sending requests:

```python
from typing import Dict, Any

def validate_task_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate task data before API submission."""
    required_fields = {"title", "description", "priority"}
    provided_fields = set(data.keys())

    # Check required fields
    missing_fields = required_fields - provided_fields
    if missing_fields:
        raise ValueError(f"Missing required fields: {missing_fields}")

    # Validate priority
    valid_priorities = {"LOW", "MEDIUM", "HIGH"}
    if data["priority"] not in valid_priorities:
        raise ValueError(f"Priority must be one of: {valid_priorities}")

    # Validate title length
    if len(data["title"]) > 200:
        raise ValueError("Title must be 200 characters or less")

    return data
```

## SDKs and Tools

### Official SDKs

{% if sdks %}
{% for sdk in sdks %}
#### {{ sdk.language }}

**Installation:**
```{{ sdk.install_command_type }}
{{ sdk.install_command }}
```

**Quick Start:**
```{{ sdk.language.lower() }}
{{ sdk.quick_start_example }}
```
{% endfor %}
{% else %}
#### Python SDK

**Installation:**
```bash
pip install nova-forge-sdk
```

**Quick Start:**
```python
from nova_forge import NovaForgeClient

client = NovaForgeClient(
    api_token="YOUR_API_TOKEN",
    base_url="{{ servers[0].url if servers else 'https://api.novaforge.ai' }}"
)

# List tasks
tasks = client.tasks.list(limit=10)
print(f"Found {len(tasks)} tasks")

# Create a task
new_task = client.tasks.create({
    "title": "Example Task",
    "description": "Created via SDK",
    "priority": "MEDIUM"
})
print(f"Created task: {new_task.id}")
```

#### JavaScript SDK

**Installation:**
```bash
npm install @nova-forge/sdk
```

**Quick Start:**
```javascript
import { NovaForgeClient } from '@nova-forge/sdk';

const client = new NovaForgeClient({
    apiToken: 'YOUR_API_TOKEN',
    baseUrl: '{{ servers[0].url if servers else 'https://api.novaforge.ai' }}'
});

// List tasks
const tasks = await client.tasks.list({ limit: 10 });
console.log(`Found ${tasks.length} tasks`);

// Create a task
const newTask = await client.tasks.create({
    title: 'Example Task',
    description: 'Created via SDK',
    priority: 'MEDIUM'
});
console.log(`Created task: ${newTask.id}`);
```
{% endif %}

### Development Tools

#### Postman Collection

Import our Postman collection for easy API testing:

1. Download: [{{ title }} Postman Collection](./Nova_Forge_API.postman_collection.json)
2. Import into Postman
3. Set your API token in the collection variables
4. Start testing!

#### OpenAPI Specification

- **Download:** [OpenAPI 3.0 Specification](./openapi.json)
- **View:** Use with Swagger UI, Redoc, or other OpenAPI tools

## Examples

### Complete Examples

{% if examples and examples.endpoints %}
{% for endpoint in examples.endpoints[:3] %}
#### {{ endpoint.summary }}

{% for example in endpoint.examples %}
{% if example.language == "python" %}
**Python:**
```python
{{ example.code }}
```
{% endif %}
{% endfor %}

{% for example in endpoint.examples %}
{% if example.language == "javascript" %}
**JavaScript:**
```javascript
{{ example.code }}
```
{% endif %}
{% endfor %}

{% for example in endpoint.examples %}
{% if example.language == "curl" %}
**cURL:**
```bash
{{ example.code }}
```
{% endif %}
{% endfor %}

---
{% endfor %}
{% endif %}

### Integration Examples

#### Webhook Integration

```python
from flask import Flask, request, jsonify
import hmac
import hashlib

app = Flask(__name__)
WEBHOOK_SECRET = "your-webhook-secret"

@app.route('/webhook', methods=['POST'])
def handle_webhook():
    # Verify signature
    signature = request.headers.get('X-Nova-Signature')
    body = request.get_data()

    expected_signature = hmac.new(
        WEBHOOK_SECRET.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(signature, f"sha256={expected_signature}"):
        return jsonify({"error": "Invalid signature"}), 401

    # Process webhook
    data = request.json
    event_type = data.get('type')

    if event_type == 'task.completed':
        print(f"Task {data['task_id']} completed!")
    elif event_type == 'task.failed':
        print(f"Task {data['task_id']} failed: {data['error']}")

    return jsonify({"status": "received"})

if __name__ == '__main__':
    app.run(port=5000)
```

## Next Steps

1. **Set up your development environment** with our SDKs
2. **Try the examples** in this guide
3. **Read the full API reference** for detailed endpoint documentation
4. **Join our community** for support and discussions
5. **Monitor our status page** for API updates and maintenance

## Support and Resources

- **API Documentation:** [Full API Reference](./api_reference.md)
- **Status Page:** [https://status.novaforge.ai](https://status.novaforge.ai)
- **Community Forum:** [https://community.novaforge.ai](https://community.novaforge.ai)
- **Support Email:** {{ contact.email or "support@novaforge.ai" }}
- **GitHub:** [https://github.com/nova-forge](https://github.com/nova-forge)

---

*This guide was automatically generated on {{ generated_at }}. For the most up-to-date information, please refer to our online documentation.*