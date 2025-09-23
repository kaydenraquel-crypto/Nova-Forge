# Nova Forge Documentation Generation System

**DOC-001: API Documentation Generation**

An automated, comprehensive documentation generation system for the Nova Forge API platform. This system automatically generates OpenAPI 3.0 specifications, interactive documentation, code examples, and multi-format outputs from FastAPI applications.

## Overview

The Nova Forge Documentation Generation System provides:

- **Automated OpenAPI 3.0 spec generation** from FastAPI routes
- **Multi-language code examples** (Python, JavaScript, cURL)
- **Interactive documentation** with Swagger/ReDoc integration
- **Multi-format output** (HTML, PDF, Markdown, JSON)
- **Version control integration** with automatic updates
- **Documentation testing and validation**
- **CI/CD pipeline integration**

## Architecture

```
automation/documentation/
├── doc_generator.py           # Main orchestration system
├── api_documenter.py          # OpenAPI spec generation
├── example_generator.py       # Code example generation
├── doc_publisher.py           # Multi-format publishing
├── templates/                 # Documentation templates
│   ├── api_template.md        # API documentation template
│   ├── guide_template.md      # Developer guide template
│   └── reference_template.md  # API reference template
├── test_documentation_system.py  # Comprehensive testing
├── simple_test.py             # Structure validation
├── requirements.txt           # Dependencies
└── README.md                  # This file
```

## Key Components

### 1. DocumentationGenerator (`doc_generator.py`)
Main orchestration class that coordinates all documentation generation activities.

**Key Features:**
- Full documentation generation workflow
- Incremental updates for changed files
- Documentation validation and cleanup
- Configuration management
- Logging and error handling

**Main Methods:**
- `generate_full_documentation()` - Complete documentation suite
- `generate_incremental_update()` - Update for specific changes
- `validate_documentation()` - Validate generated docs
- `cleanup_old_documentation()` - Version management

### 2. APIDocumenter (`api_documenter.py`)
Analyzes FastAPI applications and generates OpenAPI 3.0 specifications.

**Key Features:**
- Live FastAPI app analysis
- Static code analysis fallback
- Route and schema extraction
- Security scheme detection
- OpenAPI 3.0 compliance

**Main Methods:**
- `generate_openapi_spec()` - Generate OpenAPI specification
- `list_all_endpoints()` - Extract all API endpoints
- `get_endpoint_info()` - Get specific endpoint details

### 3. ExampleGenerator (`example_generator.py`)
Generates comprehensive code examples for all API endpoints.

**Key Features:**
- Multi-language support (Python, JavaScript, cURL)
- Postman collection generation
- Parameter example generation
- Request/response examples
- Template-based code generation

**Main Methods:**
- `generate_all_examples()` - Generate examples for all endpoints
- `get_examples_summary()` - Get generation summary

### 4. DocumentationPublisher (`doc_publisher.py`)
Multi-format documentation publisher with deployment capabilities.

**Key Features:**
- HTML documentation with interactive features
- PDF generation with proper styling
- Markdown output for GitHub/GitLab
- Documentation bundling
- Deployment automation

**Main Methods:**
- `publish_all_formats()` - Generate all documentation formats
- `generate_postman_collection()` - Create Postman collection
- `deploy_documentation()` - Deploy to various targets

## Quick Start

### Basic Usage

```python
from doc_generator import create_documentation_generator
import asyncio

async def generate_docs():
    # Create generator with default Nova Forge configuration
    generator = create_documentation_generator(
        source_paths=[
            "backend/orchestrator",
            "backend/ml-predictor",
            "backend/realtime_streaming"
        ],
        output_dir="docs/api",
        title="Nova Forge API",
        version="1.0.0"
    )

    # Generate complete documentation
    results = await generator.generate_full_documentation()

    # Validate generated documentation
    validation = await generator.validate_documentation()

    print(f"Generated documentation: {results}")
    print(f"Validation results: {validation}")

# Run the generation
asyncio.run(generate_docs())
```

### Command Line Usage

```bash
# Generate full documentation
python doc_generator.py --output docs/api --source backend/orchestrator

# Generate incremental update
python doc_generator.py --incremental --output docs/api

# Validate existing documentation
python doc_generator.py --validate --output docs/api

# Cleanup old versions
python doc_generator.py --cleanup --output docs/api
```

### Configuration

```python
from doc_generator import DocumentationConfig

config = DocumentationConfig(
    source_paths=["path/to/api/code"],
    output_dir="docs/api",
    title="My API",
    version="2.0.0",
    description="Comprehensive API documentation",
    include_examples=True,
    generate_postman=True,
    formats=["html", "markdown", "pdf"],
    servers=[
        {"url": "https://api.example.com", "description": "Production"},
        {"url": "http://localhost:8000", "description": "Development"}
    ]
)
```

## Generated Documentation

The system generates several documentation artifacts:

### Core Files
- `openapi.json` - OpenAPI 3.0 specification
- `index.html` - Interactive HTML documentation
- `README.md` - Markdown documentation
- `api_reference.md` - Detailed API reference
- `api_documentation.pdf` - PDF version

### Code Examples
- `examples/python/` - Python code examples
- `examples/javascript/` - JavaScript code examples
- `examples/curl/` - cURL command examples
- `Nova_Forge_API.postman_collection.json` - Postman collection

### Additional Assets
- `documentation_bundle.zip` - Complete documentation package
- `index.json` - Examples metadata
- `generation.log` - Generation log file

## Testing

### Structure Validation
```bash
python simple_test.py
```

This validates:
- File structure completeness
- Module import capability
- Template content verification
- Class and function definitions

### Comprehensive Testing
```bash
python test_documentation_system.py
```

This tests:
- API documentation generation
- Code example generation
- Multi-format publishing
- Integration workflows
- Error handling

## Integration

### CI/CD Integration

#### GitHub Actions Example
```yaml
name: Documentation Generation

on:
  push:
    branches: [main]
    paths: ['backend/**/*.py']

jobs:
  generate-docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install -r automation/documentation/requirements.txt

      - name: Generate documentation
        run: |
          cd automation/documentation
          python doc_generator.py --output ../../docs/api

      - name: Deploy to GitHub Pages
        uses: peaceiris/actions-gh-pages@v3
        with:
          github_token: ${{ secrets.GITHUB_TOKEN }}
          publish_dir: ./docs/api
```

#### Pre-commit Hook
```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: update-api-docs
        name: Update API Documentation
        entry: python automation/documentation/doc_generator.py --incremental
        language: system
        files: 'backend/.*\.py$'
```

### Webhook Integration

```python
# webhook_handler.py
from flask import Flask, request
import asyncio
import subprocess

app = Flask(__name__)

@app.route('/update-docs', methods=['POST'])
def update_docs():
    # Verify webhook signature
    # Get changed files from git diff
    # Generate incremental documentation update

    subprocess.run([
        'python', 'automation/documentation/doc_generator.py',
        '--incremental', '--output', 'docs/api'
    ])

    return {'status': 'documentation updated'}
```

## Advanced Features

### Custom Templates

Create custom templates in `templates/` directory:

```jinja2
<!-- templates/custom_template.j2 -->
# {{ title }} - Custom Documentation

{{ description }}

{% for endpoint in endpoints %}
## {{ endpoint.method }} {{ endpoint.path }}
{{ endpoint.description }}
{% endfor %}
```

### Template Customization

```python
config = DocumentationConfig(
    template_dir="path/to/custom/templates",
    # ... other config
)
```

### Multiple Service Documentation

```python
# Document multiple services
services = [
    ("Orchestrator API", "backend/orchestrator"),
    ("ML Predictor API", "backend/ml-predictor"),
    ("Streaming API", "backend/realtime_streaming")
]

for service_name, service_path in services:
    generator = create_documentation_generator(
        source_paths=[service_path],
        output_dir=f"docs/{service_name.lower().replace(' ', '_')}",
        title=service_name
    )
    await generator.generate_full_documentation()
```

### Custom Example Generation

```python
class CustomExampleGenerator(ExampleGenerator):
    def _generate_custom_examples(self, operation):
        # Custom example generation logic
        return custom_examples

# Use custom generator
config.example_generator_class = CustomExampleGenerator
```

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure all dependencies are installed
   ```bash
   pip install -r requirements.txt
   ```

2. **Missing Dependencies**: Some features require optional dependencies
   ```bash
   pip install weasyprint  # For PDF generation
   pip install aiohttp     # For example testing
   ```

3. **Template Errors**: Check template syntax with Jinja2
   ```python
   from jinja2 import Template
   template = Template(template_content)
   # Test template rendering
   ```

4. **File Permissions**: Ensure write permissions for output directory
   ```bash
   chmod 755 docs/api
   ```

### Debug Mode

Enable detailed logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

generator = create_documentation_generator(...)
# Detailed logs will be output to generation.log
```

## Performance Optimization

### Incremental Updates
- Use `generate_incremental_update()` for faster updates
- Filter relevant files to reduce processing time
- Cache OpenAPI specs between runs

### Parallel Processing
```python
import asyncio

async def generate_multiple_services():
    tasks = []
    for service in services:
        task = asyncio.create_task(
            generate_service_docs(service)
        )
        tasks.append(task)

    results = await asyncio.gather(*tasks)
    return results
```

### Caching
```python
# Enable caching for faster regeneration
config.enable_caching = True
config.cache_dir = "docs/.cache"
```

## Security Considerations

- **API Token Handling**: Never include real API tokens in examples
- **Sensitive Data**: Filter sensitive information from generated docs
- **Access Control**: Implement access controls for generated documentation
- **HTTPS**: Always use HTTPS for deployed documentation

## Contributing

### Development Setup
```bash
git clone <repository>
cd nova_forge/automation/documentation
pip install -r requirements.txt
python simple_test.py  # Validate installation
```

### Adding Features
1. Implement new functionality
2. Add comprehensive tests
3. Update documentation templates
4. Run validation tests
5. Submit pull request

### Code Style
- Follow PEP 8 guidelines
- Use type hints
- Add comprehensive docstrings
- Include error handling

## Support

- **Issues**: Report bugs in the project issue tracker
- **Documentation**: Full API reference available in generated docs
- **Community**: Join the Nova Forge developer community
- **Support**: Contact the development team

---

*This documentation system was built to meet the DOC-001 requirements for automated API documentation generation in the Nova Forge platform.*