#!/usr/bin/env python3
"""Test AI Connector Integration"""

import sys
import importlib.util
from pathlib import Path

def test_connector_imports():
    """Test that connector modules can be imported"""
    connectors_path = Path(__file__).parent / "connectors" / "agents"

    if not connectors_path.exists():
        print("[FAIL] Connectors directory not found")
        return False

    connector_files = list(connectors_path.glob("*_connector.py"))
    if not connector_files:
        print("[FAIL] No connector files found")
        return False

    imported_connectors = []
    failed_imports = []

    for connector_file in connector_files:
        connector_name = connector_file.stem
        try:
            spec = importlib.util.spec_from_file_location(connector_name, connector_file)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                imported_connectors.append(connector_name)
                print(f"[PASS] {connector_name} imported successfully")
            else:
                failed_imports.append(connector_name)
                print(f"[FAIL] {connector_name} - spec creation failed")
        except Exception as e:
            failed_imports.append(connector_name)
            print(f"[FAIL] {connector_name} - {str(e)}")

    print(f"\nConnector Import Summary:")
    print(f"Successful: {len(imported_connectors)}")
    print(f"Failed: {len(failed_imports)}")

    return len(failed_imports) == 0

def test_mcp_modules():
    """Test MCP protocol modules"""
    mcp_path = Path(__file__).parent / "connectors" / "mcp"

    if not mcp_path.exists():
        print("[FAIL] MCP directory not found")
        return False

    mcp_files = list(mcp_path.glob("*.py"))
    if not mcp_files:
        print("[FAIL] No MCP modules found")
        return False

    print(f"[PASS] Found {len(mcp_files)} MCP modules")

    # Check for key MCP files
    key_mcp_files = ["protocol.py", "client.py", "server.py"]
    found_key_files = []

    for key_file in key_mcp_files:
        if (mcp_path / key_file).exists():
            found_key_files.append(key_file)
            print(f"[PASS] {key_file} found")
        else:
            print(f"[INFO] {key_file} not found (optional)")

    return len(found_key_files) > 0

def test_base_connector():
    """Test base connector module"""
    base_path = Path(__file__).parent / "connectors" / "base"

    if not base_path.exists():
        print("[FAIL] Base connector directory not found")
        return False

    base_files = list(base_path.glob("*.py"))
    if base_files:
        print(f"[PASS] Found {len(base_files)} base connector modules")
        return True
    else:
        print("[FAIL] No base connector modules found")
        return False

def test_connector_registry():
    """Test connector registry"""
    registry_file = Path(__file__).parent / "connectors" / "registry.py"

    if registry_file.exists():
        print("[PASS] Connector registry found")
        try:
            with open(registry_file, 'r') as f:
                content = f.read()
            if "register" in content.lower() and "connector" in content.lower():
                print("[PASS] Registry contains connector registration logic")
                return True
            else:
                print("[INFO] Registry exists but may lack registration logic")
                return True
        except Exception as e:
            print(f"[FAIL] Error reading registry: {e}")
            return False
    else:
        print("[INFO] No connector registry found")
        return True  # Not critical

def main():
    print("AI Connector Integration Testing")
    print("=" * 40)

    tests = [
        ("Connector Imports", test_connector_imports),
        ("MCP Modules", test_mcp_modules),
        ("Base Connector", test_base_connector),
        ("Connector Registry", test_connector_registry)
    ]

    results = []
    for test_name, test_func in tests:
        print(f"\n--- {test_name} ---")
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"[ERROR] {test_name} failed with exception: {e}")
            results.append((test_name, False))

    print("\n" + "=" * 40)
    print("Test Summary:")
    passed = 0
    total = len(results)

    for test_name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"  {status}: {test_name}")
        if result:
            passed += 1

    print(f"\nOverall: {passed}/{total} tests passed")
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)