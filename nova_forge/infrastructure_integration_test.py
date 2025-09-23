#!/usr/bin/env python3
"""Test Infrastructure and Deployment Integration"""

import sys
import json
import subprocess
from pathlib import Path

def test_docker_configuration():
    """Test Docker configuration files"""
    docker_files = [
        "docker-compose.yml",
        "docker-compose.dev.yml",
        "docker-compose.test.yml",
        "Dockerfile.backend",
        "Dockerfile.frontend"
    ]

    results = []
    for file_name in docker_files:
        file_path = Path(__file__).parent / file_name
        if file_path.exists():
            print(f"[PASS] {file_name} found")
            results.append(True)

            # Basic content validation
            try:
                with open(file_path, 'r') as f:
                    content = f.read()

                if file_name.startswith("docker-compose"):
                    if "services:" in content and "version:" in content:
                        print(f"[PASS] {file_name} has valid docker-compose structure")
                    else:
                        print(f"[WARN] {file_name} may have incomplete docker-compose structure")

                elif file_name.startswith("Dockerfile"):
                    if "FROM" in content and "COPY" in content:
                        print(f"[PASS] {file_name} has valid Dockerfile structure")
                    else:
                        print(f"[WARN] {file_name} may have incomplete Dockerfile structure")

            except Exception as e:
                print(f"[WARN] Could not validate {file_name}: {e}")
        else:
            print(f"[FAIL] {file_name} not found")
            results.append(False)

    return all(results)

def test_environment_configuration():
    """Test environment configuration files"""
    env_files = [
        ".env.example",
        ".env.docker"
    ]

    found_files = 0
    for file_name in env_files:
        file_path = Path(__file__).parent / file_name
        if file_path.exists():
            print(f"[PASS] {file_name} found")
            found_files += 1

            try:
                with open(file_path, 'r') as f:
                    content = f.read()

                # Check for critical environment variables
                critical_vars = [
                    "DATABASE_URL", "FORGE_DATABASE_URL",
                    "REDIS_URL", "FORGE_REDIS_URL",
                    "SECRET_KEY", "FORGE_SECRET_KEY"
                ]

                found_vars = []
                for var in critical_vars:
                    if var in content:
                        found_vars.append(var)

                if found_vars:
                    print(f"[PASS] {file_name} contains {len(found_vars)} critical variables")
                else:
                    print(f"[WARN] {file_name} may be missing critical variables")

            except Exception as e:
                print(f"[WARN] Could not validate {file_name}: {e}")
        else:
            print(f"[INFO] {file_name} not found (optional)")

    return found_files > 0

def test_kubernetes_configuration():
    """Test Kubernetes configuration if present"""
    k8s_path = Path(__file__).parent / "infrastructure" / "kubernetes"

    if not k8s_path.exists():
        print("[INFO] Kubernetes configuration not found (optional)")
        return True

    k8s_files = list(k8s_path.glob("*.yaml")) + list(k8s_path.glob("*.yml"))

    if not k8s_files:
        print("[INFO] No Kubernetes YAML files found")
        return True

    print(f"[PASS] Found {len(k8s_files)} Kubernetes configuration files")

    # Basic validation
    valid_files = 0
    for k8s_file in k8s_files:
        try:
            with open(k8s_file, 'r') as f:
                content = f.read()

            if "apiVersion:" in content and "kind:" in content:
                valid_files += 1
                print(f"[PASS] {k8s_file.name} has valid Kubernetes structure")
            else:
                print(f"[WARN] {k8s_file.name} may not be a valid Kubernetes file")

        except Exception as e:
            print(f"[WARN] Could not validate {k8s_file.name}: {e}")

    return valid_files > 0

def test_monitoring_configuration():
    """Test monitoring and observability configuration"""
    monitoring_indicators = [
        # Jaeger configuration in docker-compose
        ("docker-compose.yml", "jaeger"),
        # Prometheus configuration
        ("infrastructure/monitoring/prometheus.yml", None),
        # Grafana configuration
        ("infrastructure/monitoring/grafana", None),
        # OpenTelemetry configuration
        ("backend/forge_orchestrator/telemetry", None)
    ]

    found_monitoring = 0
    for config_path, keyword in monitoring_indicators:
        full_path = Path(__file__).parent / config_path

        if keyword:
            # Check for keyword in existing file
            if full_path.exists():
                try:
                    with open(full_path, 'r') as f:
                        content = f.read()
                    if keyword in content.lower():
                        print(f"[PASS] {keyword} configuration found in {config_path}")
                        found_monitoring += 1
                    else:
                        print(f"[INFO] {keyword} not found in {config_path}")
                except Exception:
                    print(f"[INFO] Could not check {config_path}")
            else:
                print(f"[INFO] {config_path} not found")
        else:
            # Check for directory/file existence
            if full_path.exists():
                print(f"[PASS] {config_path} found")
                found_monitoring += 1
            else:
                print(f"[INFO] {config_path} not found")

    if found_monitoring > 0:
        print(f"[PASS] Found {found_monitoring} monitoring configurations")
        return True
    else:
        print("[INFO] No monitoring configurations found")
        return True  # Not critical for basic integration

def test_database_migrations():
    """Test database migration setup"""
    migrations_path = Path(__file__).parent / "backend" / "forge_orchestrator" / "alembic"

    if not migrations_path.exists():
        print("[FAIL] Database migrations directory not found")
        return False

    # Check for alembic.ini
    alembic_ini = Path(__file__).parent / "backend" / "forge_orchestrator" / "alembic.ini"
    if alembic_ini.exists():
        print("[PASS] alembic.ini found")
    else:
        print("[WARN] alembic.ini not found")

    # Check for migration files
    versions_path = migrations_path / "versions"
    if versions_path.exists():
        migration_files = list(versions_path.glob("*.py"))
        if migration_files:
            print(f"[PASS] Found {len(migration_files)} migration files")
            return True
        else:
            print("[WARN] No migration files found")
            return False
    else:
        print("[FAIL] Migrations versions directory not found")
        return False

def test_build_scripts():
    """Test build and deployment scripts"""
    script_files = [
        "scripts/build.sh",
        "scripts/deploy.sh",
        "scripts/init-db.sql",
        "scripts/start-services.sh"
    ]

    found_scripts = 0
    for script_file in script_files:
        script_path = Path(__file__).parent / script_file
        if script_path.exists():
            print(f"[PASS] {script_file} found")
            found_scripts += 1
        else:
            print(f"[INFO] {script_file} not found (optional)")

    if found_scripts > 0:
        print(f"[PASS] Found {found_scripts} build/deployment scripts")
        return True
    else:
        print("[INFO] No build scripts found")
        return True

def test_security_configuration():
    """Test security configuration"""
    security_files = [
        ".secrets.baseline",
        "security/policies.yaml",
        "security/rbac.yaml"
    ]

    found_security = 0
    for security_file in security_files:
        security_path = Path(__file__).parent / security_file
        if security_path.exists():
            print(f"[PASS] {security_file} found")
            found_security += 1
        else:
            print(f"[INFO] {security_file} not found")

    if found_security > 0:
        print(f"[PASS] Found {found_security} security configuration files")
        return True
    else:
        print("[INFO] No explicit security configuration found")
        return True

def test_testing_infrastructure():
    """Test testing infrastructure"""
    testing_components = [
        "tests/",
        "tests/integration/",
        "tests/e2e/",
        "pytest.ini",
        "tests/pytest.ini"
    ]

    found_testing = 0
    for component in testing_components:
        component_path = Path(__file__).parent / component
        if component_path.exists():
            print(f"[PASS] {component} found")
            found_testing += 1
        else:
            print(f"[INFO] {component} not found")

    if found_testing >= 2:  # At least tests directory and one config
        print(f"[PASS] Testing infrastructure present ({found_testing} components)")
        return True
    else:
        print("[WARN] Limited testing infrastructure")
        return False

def test_docker_health():
    """Test if Docker is available and working"""
    try:
        result = subprocess.run(
            ["docker", "--version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            print(f"[PASS] Docker available: {result.stdout.strip()}")

            # Test docker info
            info_result = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if info_result.returncode == 0:
                print("[PASS] Docker daemon running")
                return True
            else:
                print("[WARN] Docker installed but daemon not running")
                return False
        else:
            print("[FAIL] Docker command failed")
            return False
    except subprocess.TimeoutExpired:
        print("[FAIL] Docker command timed out")
        return False
    except FileNotFoundError:
        print("[FAIL] Docker not installed")
        return False
    except Exception as e:
        print(f"[FAIL] Docker test error: {e}")
        return False

def main():
    print("Infrastructure & Deployment Integration Testing")
    print("=" * 55)

    tests = [
        ("Docker Configuration", test_docker_configuration),
        ("Environment Configuration", test_environment_configuration),
        ("Kubernetes Configuration", test_kubernetes_configuration),
        ("Monitoring Configuration", test_monitoring_configuration),
        ("Database Migrations", test_database_migrations),
        ("Build Scripts", test_build_scripts),
        ("Security Configuration", test_security_configuration),
        ("Testing Infrastructure", test_testing_infrastructure),
        ("Docker Health", test_docker_health)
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

    print("\n" + "=" * 55)
    print("Test Summary:")
    passed = 0
    total = len(results)

    for test_name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"  {status}: {test_name}")
        if result:
            passed += 1

    print(f"\nOverall: {passed}/{total} tests passed")
    return passed >= total * 0.7  # 70% pass rate for infrastructure

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)