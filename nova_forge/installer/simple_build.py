"""
Simple build script for Nova Forge Installer
Creates the standalone .exe installer without Unicode characters
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def main():
    print("Nova Forge Installer Build Script")
    print("=" * 40)

    installer_dir = Path(__file__).parent
    project_root = installer_dir.parent

    print(f"Installer directory: {installer_dir}")
    print(f"Project root: {project_root}")

    # Change to installer directory
    os.chdir(installer_dir)

    # Check if PyInstaller is installed
    try:
        import PyInstaller
        print(f"PyInstaller found: {PyInstaller.__version__}")
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)
        print("PyInstaller installed")

    # Clean previous builds
    build_dir = installer_dir / "build"
    dist_dir = installer_dir / "dist"

    if build_dir.exists():
        shutil.rmtree(build_dir)
        print("Cleaned build directory")

    if dist_dir.exists():
        shutil.rmtree(dist_dir)
        print("Cleaned dist directory")

    # Build the installer executable
    print("Building installer executable...")
    try:
        result = subprocess.run([
            sys.executable, "-m", "PyInstaller",
            "--name=NovaForgeInstaller",
            "--onefile",
            "--windowed",
            "--clean",
            "installer.py"
        ], check=True, capture_output=True, text=True)

        print("Installer build completed successfully!")

        # Check if executable was created
        exe_path = dist_dir / "NovaForgeInstaller.exe"
        if exe_path.exists():
            exe_size = exe_path.stat().st_size / (1024 * 1024)  # MB
            print(f"Installer created: {exe_path}")
            print(f"Size: {exe_size:.1f} MB")

            # Copy to project root for easy access
            final_installer = project_root / "NovaForgeInstaller.exe"
            shutil.copy2(exe_path, final_installer)
            print(f"Copied to: {final_installer}")

        else:
            print("ERROR: Executable not found in dist directory")
            return False

    except subprocess.CalledProcessError as e:
        print(f"Build failed: {e}")
        if e.stdout:
            print(f"stdout: {e.stdout}")
        if e.stderr:
            print(f"stderr: {e.stderr}")
        return False

    # Build the launcher executable
    print("Building launcher executable...")
    try:
        result = subprocess.run([
            sys.executable, "-m", "PyInstaller",
            "--name=NovaForgeLauncher",
            "--onefile",
            "--windowed",
            "--clean",
            "nova_forge_launcher.py"
        ], check=True, capture_output=True, text=True)

        print("Launcher build completed successfully!")

        # Check if launcher executable was created
        launcher_exe_path = dist_dir / "NovaForgeLauncher.exe"
        if launcher_exe_path.exists():
            launcher_size = launcher_exe_path.stat().st_size / (1024 * 1024)  # MB
            print(f"Launcher created: {launcher_exe_path}")
            print(f"Size: {launcher_size:.1f} MB")

            # Copy to project root
            final_launcher = project_root / "NovaForgeLauncher.exe"
            shutil.copy2(launcher_exe_path, final_launcher)
            print(f"Copied to: {final_launcher}")

        else:
            print("ERROR: Launcher executable not found")
            return False

    except subprocess.CalledProcessError as e:
        print(f"Launcher build failed: {e}")
        return False

    print("All builds completed successfully!")
    return True

if __name__ == "__main__":
    success = main()
    if success:
        print("Build complete! Check the project root for the executables.")
    else:
        print("Build failed!")
        sys.exit(1)