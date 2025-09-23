"""
Build script for Nova Forge Installer
Creates the standalone .exe installer
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def build_installer():
    """Build the Nova Forge installer executable"""

    installer_dir = Path(__file__).parent
    project_root = installer_dir.parent

    print("Building Nova Forge Installer...")
    print(f"Installer directory: {installer_dir}")
    print(f"Project root: {project_root}")

    # Change to installer directory
    os.chdir(installer_dir)

    # Check if PyInstaller is installed
    try:
        import PyInstaller
        print(f"PyInstaller found: {PyInstaller.__version__}")
    except ImportError:
        print("PyInstaller not found. Installing...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)
        print("PyInstaller installed")

    # Create the spec file content
    spec_content = '''# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['installer.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.messagebox',
        'tkinter.filedialog',
        'winreg',
        'urllib.request',
        'zipfile',
        'shutil',
        'json',
        'threading',
        'subprocess',
        'pathlib',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='NovaForgeInstaller',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
    version='version_info.txt'
)
'''

    # Write the spec file
    spec_file = installer_dir / "installer.spec"
    with open(spec_file, 'w') as f:
        f.write(spec_content)

    print("Created installer.spec")

    # Clean previous builds
    build_dir = installer_dir / "build"
    dist_dir = installer_dir / "dist"

    if build_dir.exists():
        shutil.rmtree(build_dir)
        print("Cleaned build directory")

    if dist_dir.exists():
        shutil.rmtree(dist_dir)
        print("Cleaned dist directory")

    # Build the executable
    print("Building executable...")
    try:
        result = subprocess.run([
            sys.executable, "-m", "PyInstaller",
            "--clean",
            "installer.spec"
        ], check=True, capture_output=True, text=True)

        print("✅ Build completed successfully!")

        # Check if executable was created
        exe_path = dist_dir / "NovaForgeInstaller.exe"
        if exe_path.exists():
            exe_size = exe_path.stat().st_size / (1024 * 1024)  # MB
            print(f"📦 Installer created: {exe_path}")
            print(f"📊 Size: {exe_size:.1f} MB")

            # Copy to project root for easy access
            final_installer = project_root / "NovaForgeInstaller.exe"
            shutil.copy2(exe_path, final_installer)
            print(f"📋 Copied to: {final_installer}")

            return final_installer
        else:
            print("❌ Executable not found in dist directory")
            return None

    except subprocess.CalledProcessError as e:
        print(f"❌ Build failed: {e}")
        print(f"📜 stdout: {e.stdout}")
        print(f"📜 stderr: {e.stderr}")
        return None

def create_installer_package():
    """Create a complete installer package with dependencies check"""

    installer_dir = Path(__file__).parent
    project_root = installer_dir.parent

    # Create package directory
    package_dir = project_root / "NovaForgeInstaller_Package"
    package_dir.mkdir(exist_ok=True)

    print(f"📦 Creating installer package in {package_dir}")

    # Build the installer
    installer_exe = build_installer()
    if not installer_exe:
        print("❌ Failed to build installer")
        return None

    # Copy installer to package
    package_installer = package_dir / "NovaForgeInstaller.exe"
    shutil.copy2(installer_exe, package_installer)

    # Create README for the package
    readme_content = """# Nova Forge Installer Package

## What's Included
- NovaForgeInstaller.exe - The main installer executable
- Prerequisites_Check.bat - Check if required software is installed
- README.txt - This file

## Prerequisites
Before running the installer, make sure you have:
- Python 3.11 or higher
- Node.js 18 or higher
- Git

You can check if these are installed by running: Prerequisites_Check.bat

## Installation Steps
1. Double-click NovaForgeInstaller.exe
2. Follow the installation wizard
3. The installer will:
   - Check prerequisites
   - Install Nova Forge to your chosen directory
   - Create virtual environment and install dependencies
   - Set up the database
   - Create desktop shortcuts

## After Installation
- Use the desktop shortcut "Nova Forge" to launch
- Or run "Launch Nova Forge.bat" from the installation directory
- Access the dashboard at: http://localhost:3001

## Troubleshooting
If you encounter issues:
1. Make sure all prerequisites are installed
2. Run as Administrator if needed
3. Check Windows firewall settings
4. Ensure ports 3001 and 8000 are available

## Support
For support and documentation:
- GitHub: https://github.com/kaydenraquel-crypto/Nova-Forge
- Documentation: See docs folder in installation directory
"""

    readme_path = package_dir / "README.txt"
    with open(readme_path, 'w') as f:
        f.write(readme_content)

    # Create prerequisites check script
    prereq_check = '''@echo off
echo Nova Forge Prerequisites Check
echo ================================
echo.

echo Checking Python...
python --version 2>nul
if %errorlevel%==0 (
    echo ✓ Python is installed
) else (
    echo ✗ Python not found
    echo   Download from: https://python.org/downloads
)
echo.

echo Checking Node.js...
node --version 2>nul
if %errorlevel%==0 (
    echo ✓ Node.js is installed
) else (
    echo ✗ Node.js not found
    echo   Download from: https://nodejs.org
)
echo.

echo Checking Git...
git --version 2>nul
if %errorlevel%==0 (
    echo ✓ Git is installed
) else (
    echo ✗ Git not found
    echo   Download from: https://git-scm.com/downloads
)
echo.

echo Prerequisites check complete.
echo If any items show ✗, please install them before running the installer.
echo.
pause
'''

    prereq_path = package_dir / "Prerequisites_Check.bat"
    with open(prereq_path, 'w') as f:
        f.write(prereq_check)

    print("✅ Installer package created successfully!")
    print(f"📁 Package location: {package_dir}")
    print(f"📦 Package contents:")
    for item in package_dir.iterdir():
        print(f"   - {item.name}")

    return package_dir

if __name__ == "__main__":
    print("Nova Forge Installer Build Script")
    print("=" * 40)

    # Check if we're in the right directory
    installer_dir = Path(__file__).parent
    if not (installer_dir / "installer.py").exists():
        print("❌ installer.py not found. Please run from the installer directory.")
        sys.exit(1)

    # Build the complete package
    package = create_installer_package()

    if package:
        print("🎉 Build complete!")
        print(f"📍 Your installer package is ready at: {package}")
        print("💡 Tip: Distribute the entire package folder to users")
    else:
        print("❌ Build failed!")
        sys.exit(1)