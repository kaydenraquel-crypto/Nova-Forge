# This script will scan for vulnerabilities in the project's dependencies.

import json
import subprocess
import sys
from pathlib import Path

def extract_json_from_output(output: str) -> dict:
    """
    Extracts the JSON object from the noisy output of the 'safety check' command.
    """
    try:
        # The JSON output starts with '{'
        json_start_index = output.find('{')
        if json_start_index == -1:
            return {"error": "No JSON object found in the output."}
        
        # We need to find the matching '}' for the start
        # This is a bit naive, but should work for this specific output structure
        brace_count = 0
        json_end_index = -1
        for i, char in enumerate(output[json_start_index:]):
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
            
            if brace_count == 0:
                json_end_index = json_start_index + i + 1
                break
        
        if json_end_index == -1:
            return {"error": "Could not find the end of the JSON object."}

        json_string = output[json_start_index:json_end_index]
        return json.loads(json_string)
    except (json.JSONDecodeError, IndexError) as e:
        print(f"Error parsing extracted JSON: {e}", file=sys.stderr)
        return {"error": "Failed to parse extracted JSON.", "details": output}

def run_dependency_scan() -> dict:
    """
    Scans the project's dependencies for known security vulnerabilities using the deprecated 'safety check' command.
    """
    script_dir = Path(__file__).parent.parent.parent
    requirements_path = script_dir / "backend" / "forge_orchestrator" / "requirements.txt"

    if not requirements_path.is_file():
        print(f"Error: {requirements_path} not found.", file=sys.stderr)
        return {"error": "Requirements file not found."}

    try:
        with open(requirements_path, 'r') as f:
            result = subprocess.run(
                ["python", "-m", "safety", "check", "--stdin", "--json"],
                stdin=f,
                capture_output=True,
                text=True,
                # We don't use check=True because it might exit with non-zero on vulnerabilities
            )
        
        return extract_json_from_output(result.stdout)
    except FileNotFoundError:
        print("Error: 'safety' command not found. Is it installed and in your PATH?", file=sys.stderr)
        return {"error": "Safety command not found."}
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        return {"error": "An unexpected error occurred during the scan.", "details": str(e)}

def main():
    """
    Main function to run the dependency scan and print the report.
    """
    print("Running dependency scan with deprecated 'safety check'...")
    report = run_dependency_scan()
    print(json.dumps(report, indent=4))

    # The 'check' command's JSON output has a 'vulnerabilities' key
    if report.get("vulnerabilities"):
        print(f"\nFound {len(report.get('vulnerabilities', []))} vulnerabilities.")
        sys.exit(1)
    elif "error" in report:
        print(f"\nAn error occurred: {report['error']}")
        sys.exit(1)
    else:
        print("\nNo vulnerabilities found.")
        sys.exit(0)

if __name__ == "__main__":
    main()
