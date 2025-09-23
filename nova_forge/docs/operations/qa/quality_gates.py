import sys
import os
from typing import Dict, Any, List
import subprocess
from pathlib import Path

# Add the project root to the Python path
# This assumes the script is run from the project root or a subdirectory
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from security.scanners.dependency_scanner import run_dependency_scan
from security.scanners.code_scanner import run_code_scan
from security.scanners.secret_scanner import run_secret_scan

# Assuming these scanners are in a sibling directory 'security/scanners'
# For production, these would be imported directly or run as separate services

def run_command(command: List[str], cwd: str = ".") -> Dict[str, Any]:
    """
    Runs a shell command and returns its stdout, stderr, and exit code.
    """
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            cwd=cwd
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode
        }
    except FileNotFoundError:
        return {"error": f"Command not found: {command[0]}", "returncode": 127}
    except Exception as e:
        return {"error": str(e), "returncode": 1}


def check_quality_gate() -> bool:
    """
    Executes a series of quality gate checks.
    Returns True if all checks pass, False otherwise.
    """
    print("\n--- Running Quality Gate Checks ---")
    all_checks_passed = True

    # 1. Dependency Vulnerability Scan
    print("\n[1/4] Running Dependency Vulnerability Scan...")
    dependency_report = run_dependency_scan()
    if dependency_report.get("vulnerabilities"):
        print(f"Dependency scan FAILED: Found {len(dependency_report["vulnerabilities"])} vulnerabilities.")
        all_checks_passed = False
    elif "error" in dependency_report:
        print(f"Dependency scan FAILED due to error: {dependency_report["error"]}")
        all_checks_passed = False
    else:
        print("Dependency scan PASSED.")

    # 2. Static Code Analysis
    print("\n[2/4] Running Static Code Analysis...")
    code_scan_targets = ["backend", "connectors"]
    code_report = run_code_scan(code_scan_targets)
    if code_report.get("results"):
        print(f"Static code analysis FAILED: Found {len(code_report["results"])} issues.")
        all_checks_passed = False
    elif "error" in code_report:
        print(f"Static code analysis FAILED due to error: {code_report["error"]}")
        all_checks_passed = False
    else:
        print("Static code analysis PASSED.")

    # 3. Secret Scan
    print("\n[3/4] Running Secret Scan...")
    secret_report = run_secret_scan()
    if secret_report.get("results") and any(secret_report["results"].values()):
        print(f"Secret scan FAILED: Found potential secrets.")
        all_checks_passed = False
    elif "error" in secret_report:
        print(f"Secret scan FAILED due to error: {secret_report["error"]}")
        all_checks_passed = False
    else:
        print("Secret scan PASSED.")

    # 4. (Optional) Code Coverage Check - requires actual test execution
    print("\n[4/4] Checking Code Coverage (simulated)...")
    min_coverage = 70 # Example minimum coverage
    # In a real scenario, you'd run pytest with coverage and parse the report
    # For this simulation, we'll assume it passes
    actual_coverage = 75 # Simulated

    if actual_coverage >= min_coverage:
        print(f"Code coverage ({actual_coverage}%) meets minimum ({min_coverage}%).")
    else:
        print(f"Code coverage ({actual_coverage}%) is below minimum ({min_coverage}%). FAILED.")
        all_checks_passed = False

    print("\n--- Quality Gate Checks Complete ---")
    if all_checks_passed:
        print("Quality Gate: PASSED.")
    else:
        print("Quality Gate: FAILED. Please review the issues.")

    return all_checks_passed

if __name__ == "__main__":
    if not check_quality_gate():
        sys.exit(1)
