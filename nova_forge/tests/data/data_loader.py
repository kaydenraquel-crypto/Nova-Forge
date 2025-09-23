import json
import yaml
from pathlib import Path
from typing import Dict, Any, List, Union

class DataLoader:
    """
    A utility class to load test data from various sources (JSON, YAML).
    """
    def __init__(self, base_path: Union[str, Path] = "tests/data/fixtures"):
        self.base_path = Path(base_path)

    def load_json(self, filename: str) -> Union[Dict, List, None]:
        """
        Loads data from a JSON file.
        """
        filepath = self.base_path / filename
        if not filepath.is_file():
            print(f"Warning: JSON file not found: {filepath}")
            return None
        with open(filepath, 'r') as f:
            return json.load(f)

    def load_yaml(self, filename: str) -> Union[Dict, List, None]:
        """
        Loads data from a YAML file.
        """
        filepath = self.base_path / filename
        if not filepath.is_file():
            print(f"Warning: YAML file not found: {filepath}")
            return None
        with open(filepath, 'r') as f:
            return yaml.safe_load(f)

    def load_data(self, filename: str) -> Union[Dict, List, None]:
        """
        Loads data based on file extension.
        """
        if filename.endswith(".json"):
            return self.load_json(filename)
        elif filename.endswith(".yaml") or filename.endswith(".yml"):
            return self.load_yaml(filename)
        else:
            print(f"Error: Unsupported file type for {filename}")
            return None

def main():
    """
    Demonstrates the DataLoader class.
    """
    # Create some dummy fixture files for demonstration
    fixture_dir = Path("tests/data/fixtures")
    fixture_dir.mkdir(parents=True, exist_ok=True)

    json_data = {"users": [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]}
    with open(fixture_dir / "users.json", 'w') as f:
        json.dump(json_data, f, indent=2)

    yaml_data = """\
tasks:
  - id: 101
    description: "Clean up database"
  - id: 102
    description: "Optimize queries"
"""
    with open(fixture_dir / "tasks.yaml", 'w') as f:
        f.write(yaml_data)

    data_loader = DataLoader()

    # Load JSON data
    users = data_loader.load_data("users.json")
    print("\nLoaded Users (JSON):")
    print(json.dumps(users, indent=2))

    # Load YAML data
    tasks = data_loader.load_data("tasks.yaml")
    print("\nLoaded Tasks (YAML):")
    print(json.dumps(tasks, indent=2))

    # Clean up dummy files
    (fixture_dir / "users.json").unlink()
    (fixture_dir / "tasks.yaml").unlink()
    fixture_dir.rmdir()

if __name__ == "__main__":
    main()
