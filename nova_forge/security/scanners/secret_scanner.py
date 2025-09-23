import json
import subprocess
import sys
from pathlib import Path

def run_secret_scan(target_path: str = ".") -> dict:
    """
    Scans the specified path for hardcoded secrets using detect-secrets.

    Args:
        target_path: The path to scan (directory or file).

    Returns:
        A dictionary containing the detect-secrets report in JSON format.
    """
    project_root = Path(__file__).parent.parent.parent
    absolute_target_path = project_root / target_path

    command = [
        "python", "-m", "detect_secrets",
        "scan",
        str(absolute_target_path),
        "--all-files"
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True
        )
        return json.loads(result.stdout)
    except FileNotFoundError:
        print("Error: 'detect-secrets' command not found. Is it installed?", file=sys.stderr)
        return {"error": "Detect-secrets command not found."}
    except subprocess.CalledProcessError as e:
        print(f"Error running detect-secrets: {e.stderr}", file=sys.stderr)
        try:
            return json.loads(e.stdout) # Try to parse partial JSON even on error
        except json.JSONDecodeError:
            return {"error": "Failed to run secret scan", "details": e.stderr}
    except json.JSONDecodeError:
        print(f"Error parsing detect-secrets output as JSON: {result.stdout}", file=sys.stderr)
        return {"error": "Failed to parse JSON output."}
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        return {"error": "An unexpected error occurred during the scan.", "details": str(e)}

def main():
    """
    Main function to run the secret scan and print the report.
    """
    print("Running secret scan with detect-secrets...")
    report = run_secret_scan()
    print(json.dumps(report, indent=4))

    if report.get("results") and any(report["results"].values()):
        print(f"\nFound potential secrets!")
        sys.exit(1)
    elif "error" in report:
        print(f"\nAn error occurred: {report['error']}")
        sys.exit(1)
    else:
        print("\nNo potential secrets found.")
        sys.exit(0)

if __name__ == "__main__":
    main()
