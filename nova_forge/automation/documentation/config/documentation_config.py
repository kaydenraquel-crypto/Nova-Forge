"""
Documentation generation configuration for Nova Forge.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml
from pydantic import BaseModel, Field


class ServiceConfig(BaseModel):
    """Configuration for a single service."""
    name: str
    base_url: str
    openapi_path: str = "/docs/openapi.json"
    health_endpoint: str = "/health"
    auth_required: bool = True
    timeout: float = 30.0
    include_examples: bool = True


class TemplateConfig(BaseModel):
    """Template configuration for documentation generation."""
    theme: str = "material"
    custom_css_path: Optional[str] = None
    logo_path: Optional[str] = None
    favicon_path: Optional[str] = None
    nav_structure: Dict[str, Any] = Field(default_factory=dict)


class PublishingConfig(BaseModel):
    """Publishing configuration for different output formats."""
    formats: List[str] = Field(default_factory=lambda: ["html", "pdf", "markdown"])
    html_theme: str = "material"
    pdf_options: Dict[str, Any] = Field(default_factory=dict)
    markdown_extensions: List[str] = Field(default_factory=list)


class DocumentationConfig(BaseModel):
    """Main configuration for Nova Forge documentation generation."""

    # Basic settings
    project_name: str = "Nova Forge"
    project_version: str = "1.0.0"
    project_description: str = "Multi-Agent Orchestration Platform"

    # Paths
    output_dir: Path = Field(default_factory=lambda: Path("docs/generated"))
    template_dir: Path = Field(default_factory=lambda: Path("automation/documentation/templates"))
    assets_dir: Path = Field(default_factory=lambda: Path("automation/documentation/assets"))

    # Logging
    log_level: str = "INFO"

    # Services to document
    services: List[ServiceConfig] = Field(default_factory=list)

    # Template configuration
    templates: TemplateConfig = Field(default_factory=TemplateConfig)

    # Publishing configuration
    publishing: PublishingConfig = Field(default_factory=PublishingConfig)

    # Code example settings
    generate_code_examples: bool = True
    test_code_examples: bool = True
    example_languages: List[str] = Field(default_factory=lambda: ["python", "javascript", "curl"])

    # API analysis settings
    include_internal_apis: bool = False
    include_deprecated_apis: bool = False
    validate_openapi_specs: bool = True

    # Generation options
    parallel_generation: bool = True
    max_workers: int = 5
    cache_api_responses: bool = True
    cache_ttl_seconds: int = 3600

    def __init__(self, config_path: Optional[Path] = None):
        super().__init__()

        if config_path and config_path.exists():
            self._load_from_file(config_path)
        else:
            self._set_defaults()

    def _load_from_file(self, config_path: Path):
        """Load configuration from YAML file."""
        try:
            with open(config_path, 'r') as f:
                config_data = yaml.safe_load(f)

            # Update configuration with loaded data
            for key, value in config_data.items():
                if hasattr(self, key):
                    setattr(self, key, value)

        except Exception as e:
            print(f"Failed to load configuration from {config_path}: {e}")
            self._set_defaults()

    def _set_defaults(self):
        """Set default configuration for Nova Forge services."""
        # Default Nova Forge services
        self.services = [
            ServiceConfig(
                name="forge_orchestrator",
                base_url="http://localhost:8100",
                openapi_path="/docs/openapi.json",
                health_endpoint="/health",
                auth_required=True
            ),
            ServiceConfig(
                name="ui_frontend",
                base_url="http://localhost:3000",
                openapi_path="/api/docs/openapi.json",
                health_endpoint="/api/health",
                auth_required=False
            ),
            ServiceConfig(
                name="connector_registry",
                base_url="http://localhost:8200",
                openapi_path="/docs/openapi.json",
                health_endpoint="/health",
                auth_required=True
            )
        ]

        # Default publishing formats
        self.publishing.formats = ["html", "pdf", "markdown"]
        self.publishing.pdf_options = {
            "page_size": "A4",
            "margin": "1in",
            "print_media_type": True
        }
        self.publishing.markdown_extensions = [
            "toc", "tables", "fenced_code", "codehilite"
        ]

        # Default template settings
        self.templates.nav_structure = {
            "Overview": "index.md",
            "API Reference": {
                "Orchestrator": "api/orchestrator.md",
                "Frontend": "api/frontend.md",
                "Connectors": "api/connectors.md"
            },
            "Code Examples": {
                "Python": "examples/python.md",
                "JavaScript": "examples/javascript.md",
                "cURL": "examples/curl.md"
            },
            "Integration Guide": "integration.md"
        }

    def save_to_file(self, config_path: Path):
        """Save current configuration to YAML file."""
        try:
            config_dict = self.model_dump()

            # Convert Path objects to strings for YAML serialization
            def convert_paths(obj):
                if isinstance(obj, dict):
                    return {k: convert_paths(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [convert_paths(item) for item in obj]
                elif isinstance(obj, Path):
                    return str(obj)
                return obj

            config_dict = convert_paths(config_dict)

            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, 'w') as f:
                yaml.dump(config_dict, f, default_flow_style=False, indent=2)

        except Exception as e:
            print(f"Failed to save configuration to {config_path}: {e}")

    def get_service_by_name(self, name: str) -> Optional[ServiceConfig]:
        """Get service configuration by name."""
        for service in self.services:
            if service.name == name:
                return service
        return None

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return self.model_dump()

    @property
    def enabled_services(self) -> List[ServiceConfig]:
        """Get list of enabled services."""
        return [svc for svc in self.services if svc.base_url]

    def validate_configuration(self) -> List[str]:
        """Validate configuration and return list of issues."""
        issues = []

        # Check required directories
        if not self.template_dir.exists():
            issues.append(f"Template directory not found: {self.template_dir}")

        # Check services
        if not self.services:
            issues.append("No services configured for documentation")

        for service in self.services:
            if not service.base_url:
                issues.append(f"Service {service.name} missing base_url")

        # Check publishing formats
        valid_formats = {"html", "pdf", "markdown", "json"}
        invalid_formats = set(self.publishing.formats) - valid_formats
        if invalid_formats:
            issues.append(f"Invalid publishing formats: {invalid_formats}")

        return issues


def create_default_config() -> DocumentationConfig:
    """Create a default configuration for Nova Forge documentation."""
    return DocumentationConfig()


def load_config(config_path: Optional[Path] = None) -> DocumentationConfig:
    """Load configuration from file or create default."""
    if config_path is None:
        config_path = Path("automation/documentation/config/documentation.yaml")

    return DocumentationConfig(config_path)