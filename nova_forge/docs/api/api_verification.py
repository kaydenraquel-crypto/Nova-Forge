#!/usr/bin/env python3
"""
Quick API Verification Script for Nova Forge

This script performs basic validation to ensure the API documentation is complete
and that the key components are properly structured.
"""

import json
import yaml
import os
from pathlib import Path

def verify_openapi_spec():
    """Verify the OpenAPI specification is valid and complete."""
    print("[CHECK] Verifying OpenAPI specification...")

    openapi_path = Path("docs/api/openapi.yaml")
    if not openapi_path.exists():
        print("[ERROR] OpenAPI specification not found")
        return False

    try:
        with open(openapi_path, 'r') as f:
            spec = yaml.safe_load(f)

        # Check required sections
        required_sections = ['openapi', 'info', 'paths', 'components']
        for section in required_sections:
            if section not in spec:
                print(f"[ERROR] Missing required section: {section}")
                return False

        # Check that we have the expected endpoints
        expected_paths = [
            '/health',
            '/tasks',
            '/connectors',
            '/forge/runs',
            '/forge/tasks/{task_id}/runs/latest',
            '/connectors/{name}/execute',
            '/connectors/{name}/runs',
            '/telemetry/stream',
            '/telemetry/ws',
            '/metrics'
        ]

        missing_paths = []
        for path in expected_paths:
            if path not in spec['paths']:
                missing_paths.append(path)

        if missing_paths:
            print(f"[ERROR] Missing paths: {missing_paths}")
            return False

        # Check that we have proper tags
        if 'tags' not in spec:
            print("[ERROR] Missing tags section")
            return False

        tag_names = [tag['name'] for tag in spec['tags']]
        expected_tags = ['System', 'Tasks', 'Forge Runs', 'Connectors', 'Telemetry']
        missing_tags = [tag for tag in expected_tags if tag not in tag_names]

        if missing_tags:
            print(f"[ERROR] Missing tags: {missing_tags}")
            return False

        print("[OK] OpenAPI specification is valid and complete")
        return True

    except Exception as e:
        print(f"[ERROR] Error parsing OpenAPI specification: {e}")
        return False

def verify_postman_collection():
    """Verify the Postman collection is valid and complete."""
    print("[CHECK] Verifying Postman collection...")

    postman_path = Path("docs/api/postman_collection.json")
    if not postman_path.exists():
        print("[ERROR] Postman collection not found")
        return False

    try:
        with open(postman_path, 'r') as f:
            collection = json.load(f)

        # Check required sections
        if 'info' not in collection:
            print("[ERROR] Missing info section")
            return False

        if 'item' not in collection:
            print("[ERROR] Missing item section")
            return False

        # Check that we have the expected requests
        request_names = [item['name'] for item in collection['item']]
        expected_requests = [
            'Healthcheck',
            'List Tasks',
            'Create Task',
            'Trigger Run',
            'Get Latest Run',
            'List Connectors',
            'Execute Connector',
            'List Connector Runs',
            'Telemetry Stream',
            'Get Metrics',
            'Telemetry WebSocket'
        ]

        missing_requests = [req for req in expected_requests if req not in request_names]

        if missing_requests:
            print(f"[ERROR] Missing requests: {missing_requests}")
            return False

        # Check that base_url is set to port 8000
        variables = collection.get('variable', [])
        base_url_var = next((var for var in variables if var['key'] == 'base_url'), None)

        if not base_url_var:
            print("[ERROR] Missing base_url variable")
            return False

        if base_url_var['value'] != 'http://localhost:8000':
            print(f"[ERROR] Incorrect base_url: {base_url_var['value']} (expected: http://localhost:8000)")
            return False

        print("[OK] Postman collection is valid and complete")
        return True

    except Exception as e:
        print(f"[ERROR] Error parsing Postman collection: {e}")
        return False

def verify_test_suite():
    """Verify the test suite file exists and has proper structure."""
    print("[CHECK] Verifying API test suite...")

    test_path = Path("docs/api/api_test_suite.py")
    if not test_path.exists():
        print("[ERROR] API test suite not found")
        return False

    try:
        with open(test_path, 'r') as f:
            content = f.read()

        # Check for key test classes
        expected_classes = [
            'TestNovaForgeAPI',
            'TestAPIValidation',
            'TestAPIPerformance',
            'TestAPIDocumentation'
        ]

        missing_classes = []
        for cls in expected_classes:
            if f"class {cls}" not in content:
                missing_classes.append(cls)

        if missing_classes:
            print(f"[ERROR] Missing test classes: {missing_classes}")
            return False

        # Check for key test methods
        expected_methods = [
            'test_health_check',
            'test_metrics_endpoint',
            'test_list_tasks',
            'test_create_task',
            'test_list_connectors',
            'test_connector_execute'
        ]

        missing_methods = []
        for method in expected_methods:
            if f"def {method}" not in content:
                missing_methods.append(method)

        if missing_methods:
            print(f"[ERROR] Missing test methods: {missing_methods}")
            return False

        print("[OK] API test suite is properly structured")
        return True

    except Exception as e:
        print(f"[ERROR] Error verifying test suite: {e}")
        return False

def verify_documentation():
    """Verify the README documentation exists and is comprehensive."""
    print("[CHECK] Verifying API documentation...")

    readme_path = Path("docs/api/README.md")
    if not readme_path.exists():
        print("[ERROR] API README documentation not found")
        return False

    try:
        with open(readme_path, 'r') as f:
            content = f.read()

        # Check for key sections
        expected_sections = [
            "# Nova Forge API Documentation",
            "## Getting Started",
            "## Authentication",
            "## API Endpoints",
            "### System Endpoints",
            "### Task Management",
            "### Forge Runs",
            "### Connectors",
            "### Telemetry",
            "## Error Handling",
            "## Testing"
        ]

        missing_sections = []
        for section in expected_sections:
            if section not in content:
                missing_sections.append(section)

        if missing_sections:
            print(f"[ERROR] Missing documentation sections: {missing_sections}")
            return False

        # Check for code examples
        if "```bash" not in content or "```json" not in content:
            print("[ERROR] Missing code examples in documentation")
            return False

        print("[OK] API documentation is comprehensive")
        return True

    except Exception as e:
        print(f"[ERROR] Error verifying documentation: {e}")
        return False

def main():
    """Run all verification checks."""
    print("[VERIFICATION] Running Nova Forge API Documentation Verification")
    print("=" * 60)

    # Change to project root
    project_root = Path(__file__).parent.parent.parent
    os.chdir(project_root)

    results = []

    # Run all verifications
    results.append(verify_openapi_spec())
    results.append(verify_postman_collection())
    results.append(verify_test_suite())
    results.append(verify_documentation())

    print("\n" + "=" * 60)

    if all(results):
        print("[SUCCESS] All API documentation verification checks PASSED!")
        print("\n[SUMMARY]")
        print("   [OK] OpenAPI specification complete and valid")
        print("   [OK] Postman collection complete with correct base URL")
        print("   [OK] API test suite properly structured")
        print("   [OK] Comprehensive API documentation available")
        print("\n[COMPLETION] TASK GEMINI-003 COMPLETED SUCCESSFULLY!")
        print("\n[RESOURCES] Available Resources:")
        print("   - OpenAPI Spec: docs/api/openapi.yaml")
        print("   - Postman Collection: docs/api/postman_collection.json")
        print("   - Test Suite: docs/api/api_test_suite.py")
        print("   - Documentation: docs/api/README.md")
        return True
    else:
        print("[ERROR] Some verification checks FAILED!")
        print("Please review the errors above and fix the issues.")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)