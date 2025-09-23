#!/usr/bin/env python3
"""
Nova Forge Git Hooks Installer

This script installs the Nova Forge pre-commit and pre-push hooks
into the local git repository.
"""

import os
import sys
import shutil
import subprocess
import stat
from pathlib import Path
from typing import Optional


def find_git_dir() -> Optional[Path]:
    """Find the .git directory for the current repository."""
    current_dir = Path.cwd()

    # Check if we're in a git repository
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True,
            text=True,
            check=True,
            cwd=current_dir
        )
        git_dir = Path(result.stdout.strip())

        # Handle relative paths
        if not git_dir.is_absolute():
            git_dir = current_dir / git_dir

        return git_dir.resolve()

    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def make_executable(file_path: Path) -> None:
    """Make a file executable on Unix-like systems."""
    if os.name != 'nt':  # Not Windows
        current_mode = file_path.stat().st_mode
        file_path.chmod(current_mode | stat.S_IEXEC)


def install_hook(hook_name: str, source_dir: Path, git_hooks_dir: Path) -> bool:
    """Install a specific git hook."""
    source_file = source_dir / hook_name
    target_file = git_hooks_dir / hook_name

    if not source_file.exists():
        print(f"❌ Source hook file not found: {source_file}")
        return False

    try:
        # Create hooks directory if it doesn't exist
        git_hooks_dir.mkdir(parents=True, exist_ok=True)

        # Copy the hook file
        shutil.copy2(source_file, target_file)

        # Make it executable
        make_executable(target_file)

        print(f"✅ Installed {hook_name} hook")
        return True

    except Exception as e:
        print(f"❌ Failed to install {hook_name} hook: {e}")
        return False


def backup_existing_hook(hook_path: Path) -> bool:
    """Backup an existing git hook."""
    if not hook_path.exists():
        return True

    backup_path = hook_path.with_suffix('.backup')
    counter = 1

    # Find a unique backup name
    while backup_path.exists():
        backup_path = hook_path.with_suffix(f'.backup.{counter}')
        counter += 1

    try:
        shutil.move(str(hook_path), str(backup_path))
        print(f"📁 Backed up existing hook to {backup_path.name}")
        return True

    except Exception as e:
        print(f"❌ Failed to backup existing hook: {e}")
        return False


def check_python_availability() -> bool:
    """Check if Python is available and can import required modules."""
    try:
        # Check if Python is available
        result = subprocess.run(
            [sys.executable, "--version"],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✅ Python available: {result.stdout.strip()}")

        # Check if we can import the review modules
        test_script = """
import sys
from pathlib import Path

# Add automation directory to path
automation_dir = Path(__file__).parent.parent
sys.path.insert(0, str(automation_dir))

try:
    from code_review.review_engine import ReviewEngine
    from quality_gates.gate_controller import QualityGateController
    print("✅ Nova Forge modules available")
except ImportError as e:
    print(f"❌ Nova Forge modules not available: {e}")
    sys.exit(1)
"""

        hooks_dir = Path(__file__).parent
        result = subprocess.run(
            [sys.executable, "-c", test_script],
            capture_output=True,
            text=True,
            cwd=hooks_dir
        )

        if result.returncode == 0:
            print(result.stdout.strip())
            return True
        else:
            print(result.stdout.strip())
            print(result.stderr.strip())
            return False

    except Exception as e:
        print(f"❌ Python check failed: {e}")
        return False


def create_hook_config() -> bool:
    """Create a configuration file for the hooks."""
    config_content = """# Nova Forge Git Hooks Configuration

# Enable/disable specific hooks
ENABLE_PRE_COMMIT=true
ENABLE_PRE_PUSH=true

# Quality gate thresholds for hooks
HOOK_CRITICAL_FINDINGS_MAX=0
HOOK_SECURITY_FINDINGS_MAX=0
HOOK_QUALITY_SCORE_MIN=0.7

# Hook behavior
BLOCK_ON_CRITICAL=true
BLOCK_ON_SECURITY=true
SHOW_WARNINGS=true

# Skip patterns (files to ignore during hooks)
SKIP_PATTERNS="**/test_*.py,**/conftest.py,**/migrations/*.py"

# Performance settings
HOOK_TIMEOUT_SECONDS=300
MAX_FILES_TO_REVIEW=50
"""

    try:
        config_path = Path.cwd() / ".nova_forge_hooks.conf"
        if not config_path.exists():
            with open(config_path, 'w') as f:
                f.write(config_content)
            print(f"✅ Created hook configuration: {config_path}")
        else:
            print(f"📁 Hook configuration already exists: {config_path}")

        return True

    except Exception as e:
        print(f"❌ Failed to create hook configuration: {e}")
        return False


def main():
    """Main installation function."""
    print("Nova Forge Git Hooks Installer")
    print("=" * 40)

    # Find git directory
    git_dir = find_git_dir()
    if not git_dir:
        print("❌ Not in a git repository or git not available")
        sys.exit(1)

    print(f"📁 Git directory: {git_dir}")

    # Check Python and module availability
    if not check_python_availability():
        print("❌ Python or Nova Forge modules not available")
        print("Please ensure the automation modules are properly installed.")
        sys.exit(1)

    # Get paths
    hooks_source_dir = Path(__file__).parent
    git_hooks_dir = git_dir / "hooks"

    print(f"📁 Installing hooks from: {hooks_source_dir}")
    print(f"📁 Installing hooks to: {git_hooks_dir}")

    # Install hooks
    hooks_to_install = ["pre-commit", "pre-push"]
    installed_count = 0

    for hook_name in hooks_to_install:
        target_path = git_hooks_dir / hook_name

        # Backup existing hook if it exists
        if target_path.exists():
            print(f"📁 Found existing {hook_name} hook")
            if not backup_existing_hook(target_path):
                continue

        # Install the hook
        if install_hook(hook_name, hooks_source_dir, git_hooks_dir):
            installed_count += 1

    # Create configuration file
    create_hook_config()

    # Summary
    print("\n" + "=" * 40)
    if installed_count == len(hooks_to_install):
        print("✅ All hooks installed successfully!")
    else:
        print(f"⚠️  Installed {installed_count}/{len(hooks_to_install)} hooks")

    print("\nInstalled hooks:")
    for hook_name in hooks_to_install:
        target_path = git_hooks_dir / hook_name
        if target_path.exists():
            print(f"  ✅ {hook_name}")
        else:
            print(f"  ❌ {hook_name}")

    print("\nTo test the hooks:")
    print("  git commit -m 'Test commit'  # Tests pre-commit hook")
    print("  git push                     # Tests pre-push hook")

    print("\nTo disable hooks temporarily:")
    print("  git commit --no-verify")
    print("  git push --no-verify")

    print("\nTo uninstall hooks:")
    print("  Remove files from:", git_hooks_dir)


if __name__ == "__main__":
    main()