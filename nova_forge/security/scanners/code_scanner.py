# This script will scan the code for potential security vulnerabilities.

import json
import subprocess
import sys
from pathlib import Path
import re

def extract_json_from_output(output: str) -> dict:
    """
    Extracts the JSON object from the noisy output of the 'bandit' command.
    """
    # Use a regex to find the first JSON object in the output
    match = re.search(r'({.*})', output, re.DOTALL)
    if not match:
        return {"error": "No JSON object found in the output."}
    
    json_string = match.group(0)

    try:
        return json.loads(json_string)
    except (json.JSONDecodeError, IndexError) as e:
        print(f"Error parsing extracted JSON: {e}", file=sys.stderr)
        return {"error": "Failed to parse extracted JSON.", "details": output}

def run_code_scan(targets: list[str]) -> dict:
    """
    Scans the specified Python code directories for common security issues using bandit.

    Args:
        targets: A list of directory paths to scan.

    Returns:
        A dictionary containing the bandit report in JSON format.
    """
    project_root = Path(__file__).parent.parent.parent
    
    # Resolve target paths relative to the project root
    absolute_targets = [str(project_root / target) for target in targets]

    command = [
        "python", "-m", "bandit",
        "-r",  # recursive
        "-f", "json", # format
        *absolute_targets
    ]
    
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True
        )
        
        # No need to print raw output for debugging anymore
        
        if result.returncode != 0 and result.stdout:
             # Bandit exits with 1 if issues are found, 0 if not.
             # So a non-zero exit code is expected on success (with findings).
             pass
        elif result.returncode not in [0, 1]:
            print(f"Error running bandit: {result.stderr}", file=sys.stderr)
            return {"error": "Failed to run bandit scan", "details": result.stderr}

        return extract_json_from_output(result.stdout)

    except FileNotFoundError:
        print("Error: 'bandit' command not found. Is it installed?", file=sys.stderr)
        return {"error": "Bandit command not found."}
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        return {"error": "An unexpected error occurred during the scan.", "details": str(e)}

def main():
    """
    Main function to run the code scan and print the report.
    """
    print("Running static code analysis with bandit...")
    scan_targets = ["backend", "connectors"]
    report = run_code_scan(scan_targets)
    print(json.dumps(report, indent=4))

    if report.get("results"):
        print(f"\nFound {len(report.get('results', []))} potential issues.")
        sys.exit(1)
    elif "error" in report:
        print(f"\nAn error occurred: {report['error']}")
        sys.exit(1)
    else:
        print("\nNo potential issues found.")
        sys.exit(0)

if __name__ == "__main__":
    main()
