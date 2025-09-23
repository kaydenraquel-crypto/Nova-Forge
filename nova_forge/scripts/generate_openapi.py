#!/usr/bin/env python3
"""
Helper script to generate OpenAPI spec for Nova Forge API.

This script can be used by Gemini CLI to generate the OpenAPI specification
without needing to start the server.
"""

import json
import yaml
from pathlib import Path
import sys
import os
from fastapi.testclient import TestClient

# Add the project root to the Python path
script_dir = Path(__file__).parent.parent
sys.path.insert(0, str(script_dir))

# Enable simulated connectors for documentation generation
os.environ["FORGE_USE_SIMULATED_CONNECTORS"] = "true"

# Import the FastAPI app after setting the environment variable
from backend.forge_orchestrator.forge_orchestrator.app import app

def generate_openapi_json(output_path: str):
    """
    Generates the OpenAPI specification from the FastAPI application and saves it as a JSON file.
    """
    openapi_json = app.openapi()
    with open(output_path, 'w') as f:
        json.dump(openapi_json, f, indent=2)

def generate_openapi_yaml(output_path: str):
    """
    Generates the OpenAPI specification from the FastAPI application and saves it as a YAML file.
    """
    openapi_json = app.openapi()
    with open(output_path, 'w') as f:
        yaml.dump(openapi_json, f, indent=2)

def main():
    # Generate JSON
    json_output_path = "docs/api/openapi.json"
    generate_openapi_json(json_output_path)
    print(f"Successfully generated OpenAPI JSON specification to {json_output_path}")

    # Generate YAML
    yaml_output_path = "docs/api/openapi.yaml"
    generate_openapi_yaml(yaml_output_path)
    print(f"Successfully generated OpenAPI YAML specification to {yaml_output_path}")

if __name__ == "__main__":
    main()