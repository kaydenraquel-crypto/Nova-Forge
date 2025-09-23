#!/usr/bin/env python3
"""
Nova Forge Automated Code Review System Setup Script

Quick setup and validation script for the Nova Forge code review system.
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path
from typing import List, Tuple, Optional


class NovaForgeSetup:
    """Setup assistant for Nova Forge code review system."""

    def __init__(self):
        self.automation_dir = Path(__file__).parent
        self.project_root = self.automation_dir.parent
        self.errors: List[str] = []
        self.warnings: List[str] = []

    def run_setup(self) -> bool:
        """Run the complete setup process."""
        print("Nova Forge Automated Code Review System Setup")
        print("=" * 50)
        print()

        try:
            # Check system requirements
            if not self._check_system_requirements():
                return False

            # Install Python dependencies
            if not self._install_dependencies():
                return False

            # Set up configuration
            self._setup_configuration()

            # Install git hooks (optional)
            self._install_git_hooks()

            # Run validation
            if not self._run_validation():
                return False

            # Display summary
            self._display_summary()

            return True

        except Exception as e:
            print(f"❌ Setup failed with error: {e}")
            return False

    def _check_system_requirements(self) -> bool:
        """Check system requirements."""
        print("Checking system requirements...")

        # Check Python version
        python_version = sys.version_info
        if python_version < (3, 8):
            self.errors.append(f"Python 3.8+ required, found {python_version.major}.{python_version.minor}")
        else:
            print(f"✅ Python {python_version.major}.{python_version.minor}.{python_version.micro}")

        # Check git availability
        try:
            result = subprocess.run(["git", "--version"], capture_output=True, text=True, check=True)
            print(f"✅ Git available: {result.stdout.strip()}")
        except (subprocess.CalledProcessError, FileNotFoundError):
            self.warnings.append("Git not available - git hooks integration will be skipped")
            print("⚠️  Git not found - git hooks will be skipped")

        # Check pip availability
        try:
            subprocess.run([sys.executable, "-m", "pip", "--version"],
                         capture_output=True, check=True)
            print("✅ pip available")
        except subprocess.CalledProcessError:
            self.errors.append("pip not available - cannot install dependencies")

        if self.errors:
            print("\n❌ System requirements not met:")
            for error in self.errors:
                print(f"   - {error}")
            return False

        print("✅ System requirements check passed")
        print()
        return True

    def _install_dependencies(self) -> bool:
        """Install Python dependencies."""
        print("Installing Python dependencies...")

        requirements_file = self.automation_dir / "requirements.txt"
        if not requirements_file.exists():
            print("⚠️  requirements.txt not found, skipping dependency installation")
            return True

        try:
            # Install core dependencies
            cmd = [sys.executable, "-m", "pip", "install", "-r", str(requirements_file)]

            print("Installing packages...")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            if result.returncode == 0:
                print("✅ Dependencies installed successfully")
                return True
            else:
                print(f"❌ Failed to install dependencies: {result.stderr}")
                self.errors.append("Dependency installation failed")
                return False

        except subprocess.TimeoutExpired:
            print("❌ Dependency installation timed out")
            self.errors.append("Dependency installation timed out")
            return False
        except Exception as e:
            print(f"❌ Error installing dependencies: {e}")
            self.errors.append(f"Dependency installation error: {e}")
            return False

    def _setup_configuration(self):
        """Set up configuration files."""
        print("\nSetting up configuration...")

        config_source = self.automation_dir / "quality_gates" / "gate_policies.yaml"
        config_target = self.project_root / "nova_forge_config.yaml"

        if config_source.exists() and not config_target.exists():
            try:
                shutil.copy2(config_source, config_target)
                print(f"✅ Configuration copied to {config_target}")
            except Exception as e:
                print(f"⚠️  Could not copy configuration: {e}")
                self.warnings.append("Configuration file not copied")
        elif config_target.exists():
            print(f"✅ Configuration already exists at {config_target}")
        else:
            print("⚠️  Default configuration not found")
            self.warnings.append("No default configuration available")

    def _install_git_hooks(self):
        """Install git hooks (optional)."""
        print("\nSetting up git hooks...")

        # Check if we're in a git repository
        git_dir = None
        try:
            result = subprocess.run(
                ["git", "rev-parse", "--git-dir"],
                capture_output=True,
                text=True,
                check=True,
                cwd=self.project_root
            )
            git_dir = Path(result.stdout.strip())
            if not git_dir.is_absolute():
                git_dir = self.project_root / git_dir
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("⚠️  Not in a git repository - skipping git hooks installation")
            return

        # Ask user if they want to install git hooks
        try:
            response = input("Install git hooks for automated code review? (y/N): ").strip().lower()
            if response in ['y', 'yes']:
                install_script = self.automation_dir / "git_hooks" / "install_hooks.py"
                if install_script.exists():
                    try:
                        subprocess.run([sys.executable, str(install_script)],
                                     cwd=self.project_root, check=True)
                        print("✅ Git hooks installed successfully")
                    except subprocess.CalledProcessError as e:
                        print(f"⚠️  Git hooks installation failed: {e}")
                        self.warnings.append("Git hooks installation failed")
                else:
                    print("⚠️  Git hooks installer not found")
            else:
                print("⏭️  Skipping git hooks installation")
        except KeyboardInterrupt:
            print("\n⏭️  Skipping git hooks installation")

    def _run_validation(self) -> bool:
        """Run system validation."""
        print("\nRunning system validation...")

        validation_script = self.automation_dir / "tests" / "validation_suite.py"
        if not validation_script.exists():
            print("⚠️  Validation suite not found, skipping validation")
            return True

        try:
            # Run validation with timeout
            result = subprocess.run(
                [sys.executable, str(validation_script)],
                capture_output=True,
                text=True,
                timeout=300,
                cwd=self.automation_dir
            )

            if result.returncode == 0:
                print("✅ System validation passed")
                return True
            else:
                print("❌ System validation failed")
                print("Validation output:")
                print(result.stdout)
                if result.stderr:
                    print("Validation errors:")
                    print(result.stderr)
                self.errors.append("System validation failed")
                return False

        except subprocess.TimeoutExpired:
            print("⚠️  Validation timed out - system may still work")
            self.warnings.append("Validation timed out")
            return True
        except Exception as e:
            print(f"⚠️  Could not run validation: {e}")
            self.warnings.append(f"Validation error: {e}")
            return True

    def _display_summary(self):
        """Display setup summary."""
        print("\n" + "=" * 50)
        print("Setup Summary")
        print("=" * 50)

        if not self.errors and not self.warnings:
            print("🎉 Setup completed successfully!")
            print("\nYou can now use the Nova Forge code review system:")
            print(f"  python {self.automation_dir}/code_review/review_engine.py --help")
            print(f"  python {self.automation_dir}/tests/run_tests.py")
        else:
            if self.errors:
                print("❌ Setup completed with errors:")
                for error in self.errors:
                    print(f"   - {error}")

            if self.warnings:
                print("\n⚠️  Setup completed with warnings:")
                for warning in self.warnings:
                    print(f"   - {warning}")

        print("\nNext steps:")
        print("1. Review and customize the configuration file")
        print("2. Run a test review on your codebase")
        print("3. Set up CI/CD integration if needed")
        print("4. Configure quality gates for your project")

        print(f"\nDocumentation: {self.automation_dir}/README.md")

    def _check_optional_tools(self) -> List[Tuple[str, bool]]:
        """Check availability of optional static analysis tools."""
        tools = [
            ("bandit", "python -m bandit --version"),
            ("flake8", "python -m flake8 --version"),
            ("mypy", "python -m mypy --version"),
            ("pylint", "python -m pylint --version"),
            ("safety", "python -m safety --version")
        ]

        results = []
        for tool_name, command in tools:
            try:
                subprocess.run(command.split(), capture_output=True, check=True)
                results.append((tool_name, True))
            except (subprocess.CalledProcessError, FileNotFoundError):
                results.append((tool_name, False))

        return results


def main():
    """Main setup function."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Code Review System Setup")
    parser.add_argument("--check-only", action="store_true",
                       help="Only check requirements, don't install anything")
    parser.add_argument("--no-validation", action="store_true",
                       help="Skip validation step")
    parser.add_argument("--force", action="store_true",
                       help="Force setup even if requirements are not met")

    args = parser.parse_args()

    setup = NovaForgeSetup()

    if args.check_only:
        print("Checking system requirements only...")
        if setup._check_system_requirements():
            print("✅ System requirements check passed")
            sys.exit(0)
        else:
            print("❌ System requirements check failed")
            sys.exit(1)

    # Run full setup
    success = setup.run_setup()

    if success:
        print("\n✅ Setup completed successfully!")
        sys.exit(0)
    else:
        print("\n❌ Setup failed!")
        if not args.force:
            sys.exit(1)
        else:
            print("Continuing due to --force flag")
            sys.exit(0)


if __name__ == "__main__":
    main()