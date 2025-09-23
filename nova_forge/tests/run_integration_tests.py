#!/usr/bin/env python3
"""
Integration test runner for Nova Forge.

Provides convenient commands to run different test suites with proper configuration.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def run_command(cmd, cwd=None):
    """Run a command and return the result."""
    print(f"Running: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Command failed with exit code {e.returncode}")
        if e.stdout:
            print("STDOUT:", e.stdout)
        if e.stderr:
            print("STDERR:", e.stderr)
        return False


def setup_environment():
    """Set up the test environment."""
    env_vars = {
        "PYTHONPATH": str(Path(__file__).parent.parent / "backend" / "forge_orchestrator"),
        "USE_SIMULATED_CONNECTORS": "true",
        "REDIS_URL": "",  # Disable Redis for tests
        "OTEL_CONSOLE_EXPORTER": "false",  # Disable telemetry exports
    }

    for key, value in env_vars.items():
        os.environ[key] = value
        print(f"Set {key}={value}")


def run_database_tests(skip_postgres=False):
    """Run database integration tests."""
    cmd = ["pytest", "integration/test_database_operations.py", "-v"]

    if skip_postgres:
        os.environ["SKIP_POSTGRES_TESTS"] = "true"
        cmd.extend(["-m", "not postgres"])

    return run_command(cmd)


def run_api_tests():
    """Run API endpoint tests."""
    cmd = ["pytest", "integration/test_api_endpoints.py", "-v"]
    return run_command(cmd)


def run_orchestration_tests():
    """Run orchestration flow tests."""
    cmd = ["pytest", "integration/test_orchestration_flows.py", "-v"]
    return run_command(cmd)


def run_websocket_tests():
    """Run WebSocket integration tests."""
    cmd = ["pytest", "integration/test_websocket_integration.py", "-v"]
    return run_command(cmd)


def run_performance_tests():
    """Run performance benchmark tests."""
    cmd = ["pytest", "integration/test_performance_benchmarks.py", "-v", "-m", "performance"]
    return run_command(cmd)


def run_all_tests(skip_slow=False, skip_postgres=False):
    """Run all integration tests."""
    cmd = ["pytest", "integration/", "-v"]

    markers = []
    if skip_slow:
        markers.append("not slow")
    if skip_postgres:
        os.environ["SKIP_POSTGRES_TESTS"] = "true"
        markers.append("not postgres")

    if markers:
        cmd.extend(["-m", " and ".join(markers)])

    return run_command(cmd)


def run_quick_tests():
    """Run a quick subset of tests for development."""
    cmd = [
        "pytest",
        "integration/test_api_endpoints.py::TestHealthEndpoint",
        "integration/test_database_operations.py::TestDatabaseConnection::test_database_connection_sqlite",
        "-v"
    ]
    return run_command(cmd)


def run_with_coverage():
    """Run tests with coverage reporting."""
    cmd = [
        "pytest",
        "integration/",
        "--cov=forge_orchestrator",
        "--cov-report=html",
        "--cov-report=term-missing",
        "-v"
    ]
    return run_command(cmd)


def check_dependencies():
    """Check if required dependencies are installed."""
    required_packages = [
        "pytest",
        "pytest-asyncio",
        "testcontainers",
        "httpx",
        "websockets"
    ]

    print("Checking dependencies...")
    for package in required_packages:
        try:
            __import__(package.replace("-", "_"))
            print(f"[OK] {package}")
        except ImportError:
            print(f"[MISSING] {package} - not installed")
            return False

    return True


def check_docker():
    """Check if Docker is available."""
    try:
        result = subprocess.run(["docker", "info"], capture_output=True, text=True)
        if result.returncode == 0:
            print("[OK] Docker is available")
            return True
        else:
            print("[MISSING] Docker is not running")
            return False
    except FileNotFoundError:
        print("[MISSING] Docker is not installed")
        return False


def main():
    """Main test runner."""
    parser = argparse.ArgumentParser(description="Nova Forge Integration Test Runner")
    parser.add_argument("--setup-only", action="store_true", help="Only set up environment")
    parser.add_argument("--check-deps", action="store_true", help="Check dependencies and exit")
    parser.add_argument("--skip-postgres", action="store_true", help="Skip PostgreSQL tests")
    parser.add_argument("--skip-slow", action="store_true", help="Skip slow tests")
    parser.add_argument("--coverage", action="store_true", help="Run with coverage reporting")

    # Test suite selection
    test_group = parser.add_mutually_exclusive_group()
    test_group.add_argument("--database", action="store_true", help="Run database tests only")
    test_group.add_argument("--api", action="store_true", help="Run API tests only")
    test_group.add_argument("--orchestration", action="store_true", help="Run orchestration tests only")
    test_group.add_argument("--websocket", action="store_true", help="Run WebSocket tests only")
    test_group.add_argument("--performance", action="store_true", help="Run performance tests only")
    test_group.add_argument("--quick", action="store_true", help="Run quick development tests")
    test_group.add_argument("--all", action="store_true", help="Run all tests (default)")

    args = parser.parse_args()

    # Change to test directory
    test_dir = Path(__file__).parent
    os.chdir(test_dir)

    print(f"Nova Forge Integration Test Runner")
    print(f"Working directory: {test_dir}")
    print("-" * 50)

    # Check dependencies
    if args.check_deps:
        deps_ok = check_dependencies()
        docker_ok = check_docker()
        sys.exit(0 if deps_ok and docker_ok else 1)

    # Set up environment
    setup_environment()

    if args.setup_only:
        print("Environment setup complete.")
        return

    # Check basic dependencies
    if not check_dependencies():
        print("Missing required dependencies. Install with:")
        print("pip install -r ../backend/forge_orchestrator/requirements.txt")
        sys.exit(1)

    # Check Docker for PostgreSQL tests
    if not args.skip_postgres and not check_docker():
        print("Docker not available. PostgreSQL tests will be skipped.")
        args.skip_postgres = True

    # Run selected test suite
    success = True

    if args.database:
        success = run_database_tests(args.skip_postgres)
    elif args.api:
        success = run_api_tests()
    elif args.orchestration:
        success = run_orchestration_tests()
    elif args.websocket:
        success = run_websocket_tests()
    elif args.performance:
        success = run_performance_tests()
    elif args.quick:
        success = run_quick_tests()
    elif args.coverage:
        success = run_with_coverage()
    else:
        # Default: run all tests
        success = run_all_tests(args.skip_slow, args.skip_postgres)

    print("-" * 50)
    if success:
        print("[OK] All tests completed successfully!")
        sys.exit(0)
    else:
        print("[MISSING] Some tests failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()