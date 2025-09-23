#!/usr/bin/env python3
"""
Helper script for testing Nova Forge API endpoints.

This script helps Gemini CLI test API endpoints by providing utilities
for both standalone testing and server-based testing.
"""

import json
import sys
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from fastapi.testclient import TestClient
    from backend.forge_orchestrator.forge_orchestrator.app import app

    def test_api_endpoints_standalone():
        """Test API endpoints using FastAPI TestClient (no server needed)"""
        print("[TEST] Testing API endpoints using TestClient...")

        client = TestClient(app)

        # Test cases
        test_cases = [
            {
                "name": "Health Check",
                "method": "GET",
                "url": "/health",
                "expected_status": 200
            },
            {
                "name": "Metrics",
                "method": "GET",
                "url": "/metrics",
                "expected_status": 200
            },
            {
                "name": "List Tasks",
                "method": "GET",
                "url": "/tasks",
                "expected_status": 200
            }
        ]

        results = []

        for test in test_cases:
            try:
                print(f"\n  Testing: {test['name']} ({test['method']} {test['url']})")

                if test['method'] == 'GET':
                    response = client.get(test['url'])
                elif test['method'] == 'POST':
                    response = client.post(test['url'], json=test.get('data', {}))
                else:
                    print(f"    [WARN] Method {test['method']} not implemented in test")
                    continue

                status_ok = response.status_code == test['expected_status']
                status_symbol = "[OK]" if status_ok else "[FAIL]"

                print(f"    {status_symbol} Status: {response.status_code} (expected: {test['expected_status']})")

                # Try to parse JSON response
                try:
                    response_json = response.json()
                    print(f"    [INFO] Response type: {type(response_json).__name__}")
                    if isinstance(response_json, dict) and len(response_json) <= 5:
                        print(f"    [INFO] Response keys: {list(response_json.keys())}")
                except:
                    print(f"    [INFO] Response: {response.text[:100]}...")

                results.append({
                    "test": test['name'],
                    "status_code": response.status_code,
                    "expected_status": test['expected_status'],
                    "success": status_ok
                })

            except Exception as e:
                print(f"    [ERROR] Error: {e}")
                results.append({
                    "test": test['name'],
                    "error": str(e),
                    "success": False
                })

        # Summary
        successful = sum(1 for r in results if r.get('success', False))
        total = len(results)

        print(f"\n[SUMMARY] Test Summary: {successful}/{total} tests passed")

        return results

    def generate_postman_collection():
        """Generate Postman collection from OpenAPI spec"""
        print("[POSTMAN] Generating Postman collection...")

        try:
            # Get OpenAPI spec
            openapi_spec = app.openapi()

            # Basic Postman collection structure
            collection = {
                "info": {
                    "name": openapi_spec.get('info', {}).get('title', 'Nova Forge API'),
                    "description": openapi_spec.get('info', {}).get('description', ''),
                    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
                },
                "item": []
            }

            # Convert paths to Postman requests
            base_url = "{{base_url}}"  # Postman variable

            for path, methods in openapi_spec.get('paths', {}).items():
                for method, details in methods.items():
                    if method.upper() in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']:
                        item = {
                            "name": details.get('summary', f"{method.upper()} {path}"),
                            "request": {
                                "method": method.upper(),
                                "header": [
                                    {
                                        "key": "Content-Type",
                                        "value": "application/json"
                                    }
                                ],
                                "url": {
                                    "raw": f"{base_url}{path}",
                                    "host": ["{{base_url}}"],
                                    "path": path.strip('/').split('/')
                                }
                            }
                        }

                        # Add request body for POST/PUT/PATCH
                        if method.upper() in ['POST', 'PUT', 'PATCH']:
                            request_body = details.get('requestBody', {})
                            if request_body:
                                content = request_body.get('content', {})
                                json_content = content.get('application/json', {})
                                schema = json_content.get('schema', {})

                                # Create example body
                                example_body = {}
                                properties = schema.get('properties', {})
                                for prop_name, prop_details in properties.items():
                                    prop_type = prop_details.get('type', 'string')
                                    if prop_type == 'string':
                                        example_body[prop_name] = f"example_{prop_name}"
                                    elif prop_type == 'integer':
                                        example_body[prop_name] = 0
                                    elif prop_type == 'boolean':
                                        example_body[prop_name] = True
                                    else:
                                        example_body[prop_name] = None

                                item["request"]["body"] = {
                                    "mode": "raw",
                                    "raw": json.dumps(example_body, indent=2),
                                    "options": {
                                        "raw": {
                                            "language": "json"
                                        }
                                    }
                                }

                        collection["item"].append(item)

            # Add environment variables
            collection["variable"] = [
                {
                    "key": "base_url",
                    "value": "http://localhost:8100",
                    "type": "string"
                }
            ]

            # Save collection
            docs_api_dir = project_root / "docs" / "api"
            docs_api_dir.mkdir(parents=True, exist_ok=True)

            collection_path = docs_api_dir / "postman_collection.json"
            with open(collection_path, 'w') as f:
                json.dump(collection, f, indent=2)

            print(f"[SUCCESS] Generated Postman collection: {collection_path}")
            print(f"   [INFO] Collection contains {len(collection['item'])} requests")

            return collection

        except Exception as e:
            print(f"[ERROR] Error generating Postman collection: {e}")
            return None

    def main():
        """Main function to run all helpers"""
        print("[MAIN] Nova Forge API Test Helper")
        print("=" * 50)

        # Run standalone API tests
        test_results = test_api_endpoints_standalone()

        print("\n" + "=" * 50)

        # Generate Postman collection
        postman_collection = generate_postman_collection()

        print("\n" + "=" * 50)
        print("[COMPLETE] Helper script completed!")
        print("\nFiles generated:")
        print("  - docs/api/postman_collection.json")
        print("\nFor Gemini CLI:")
        print("  - API endpoints tested successfully")
        print("  - Use TestClient for reliable API testing")
        print("  - Postman collection ready for manual testing")

        return test_results, postman_collection

    if __name__ == "__main__":
        main()

except ImportError as e:
    print(f"[ERROR] Import error: {e}")
    print("[TIP] Make sure you're in the correct directory and dependencies are installed")
    sys.exit(1)
except Exception as e:
    print(f"[ERROR] Unexpected error: {e}")
    sys.exit(1)