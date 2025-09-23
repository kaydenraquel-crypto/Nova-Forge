# Nova Forge Installer Build Instructions

This guide explains how to build the Nova Forge installer executable and create a professional installation package.

## Overview

The Nova Forge installer system includes:
- **GUI Installer** (`installer.py`) - Professional installation wizard
- **One-Click Launcher** (`nova_forge_launcher.py`) - GUI launcher for services
- **Build Scripts** - Automated executable creation
- **Package Creator** - Complete distribution package

## Prerequisites

### For Building the Installer
- Python 3.11+
- PyInstaller (`pip install pyinstaller`)
- All Nova Forge dependencies installed

### For End Users (Installer Prerequisites)
- Python 3.11+
- Node.js 18+
- Git
- Windows 10/11

## Build Process

### Step 1: Prepare the Environment

```bash
# Navigate to installer directory
cd installer

# Install PyInstaller if not already installed
pip install pyinstaller

# Install additional dependencies for GUI
pip install requests
```

### Step 2: Build the Installer Executable

```bash
# Run the build script
python build_installer.py
```

This will:
1. ✅ Install PyInstaller if needed
2. ✅ Create the PyInstaller spec file
3. ✅ Clean previous builds
4. ✅ Build the executable
5. ✅ Create a complete installer package
6. ✅ Copy files to distribution directory

### Step 3: Package Contents

After building, you'll get:

```
NovaForgeInstaller_Package/
├── NovaForgeInstaller.exe          # Main installer executable
├── Prerequisites_Check.bat         # Check if required software is installed
└── README.txt                      # Installation instructions
```

### Step 4: Alternative - Manual Build

If the automated build script doesn't work, you can build manually:

```bash
# Create the spec file manually
pyinstaller --name="NovaForgeInstaller" --onefile --windowed --version-file=version_info.txt installer.py

# Build the launcher separately
pyinstaller --name="NovaForgeLauncher" --onefile --windowed nova_forge_launcher.py
```

## Installer Features

### Installation Wizard Features
- ✅ **Prerequisites Check** - Verifies Python, Node.js, and Git
- ✅ **Custom Installation Directory** - User selectable install location
- ✅ **Progress Tracking** - Real-time installation progress
- ✅ **Dependency Management** - Automatic virtual environment creation
- ✅ **Database Setup** - Automatic database initialization
- ✅ **Shortcut Creation** - Desktop and Start Menu shortcuts
- ✅ **Professional UI** - Clean, modern installation interface

### One-Click Launcher Features
- ✅ **Service Management** - Start/Stop/Restart Nova Forge services
- ✅ **Real-time Status** - Live service status monitoring
- ✅ **Health Checks** - Built-in system health verification
- ✅ **Quick Access** - Direct links to dashboard and documentation
- ✅ **System Logs** - Real-time log viewing
- ✅ **Auto-Launch** - Automatically opens dashboard when ready

## Distribution

### For End Users

1. **Download** the `NovaForgeInstaller_Package` folder
2. **Check Prerequisites** by running `Prerequisites_Check.bat`
3. **Install Required Software** if any prerequisites are missing:
   - Python 3.11+: https://python.org/downloads
   - Node.js 18+: https://nodejs.org
   - Git: https://git-scm.com/downloads
4. **Run Installer** by double-clicking `NovaForgeInstaller.exe`
5. **Launch Nova Forge** using the desktop shortcut or Start Menu

### Installation Process

The installer performs these steps automatically:

1. **Directory Creation** - Creates installation and data directories
2. **Source Installation** - Copies Nova Forge source code
3. **Virtual Environment** - Creates isolated Python environment
4. **Dependency Installation** - Installs all Python and Node.js dependencies
5. **Database Initialization** - Sets up SQLite database with migrations
6. **Launcher Creation** - Creates batch and PowerShell launchers
7. **Shortcut Creation** - Adds desktop and Start Menu shortcuts

## Customization

### Modifying the Installer

To customize the installer:

1. **Edit `installer.py`** for installation logic changes
2. **Update `version_info.txt`** for version information
3. **Modify `build_installer.py`** for build process changes

### Customizing the Launcher

To customize the launcher:

1. **Edit `nova_forge_launcher.py`** for launcher functionality
2. **Update UI elements** in the `setup_ui()` method
3. **Modify service startup** in the `_start_services_thread()` method

### Adding Icons

To add custom icons:

1. Create `.ico` files for installer and launcher
2. Update PyInstaller spec files to include `--icon=path/to/icon.ico`
3. Rebuild using the build script

## Troubleshooting

### Build Issues

**PyInstaller Import Errors:**
```bash
# Install missing dependencies
pip install pyinstaller[encryption]
pip install pywin32
```

**Module Not Found Errors:**
- Add missing imports to `hiddenimports` in the spec file
- Rebuild after modifications

**Large Executable Size:**
- Use `--exclude-module` to remove unnecessary modules
- Consider using `--onedir` instead of `--onefile`

### Installation Issues

**Prerequisites Not Met:**
- Run `Prerequisites_Check.bat` to verify requirements
- Install missing software before running installer

**Permission Errors:**
- Run installer as Administrator
- Choose installation directory with write permissions

**Port Conflicts:**
- Ensure ports 8000 and 3001 are available
- Check for other services using these ports

### Runtime Issues

**Services Won't Start:**
- Check if Python virtual environment was created correctly
- Verify Node.js dependencies were installed
- Check system logs in the launcher

**Dashboard Won't Load:**
- Wait for services to fully initialize (30-60 seconds)
- Check Windows Firewall settings
- Verify localhost access is not blocked

## Advanced Configuration

### Custom Installation Paths

The installer uses these default paths:
- **Installation**: `C:\\Program Files\\Nova Forge`
- **Data Directory**: `%USERPROFILE%\\Nova Forge`

Users can customize the installation path during setup.

### Environment Variables

The installer sets up these environment variables:
- Virtual environment path
- Database URL
- Configuration paths

### Service Configuration

The launcher automatically configures:
- Backend API server (Port 8000)
- Frontend UI server (Port 3001)
- Database connections
- Logging setup

## Testing the Installer

### Test Installation Process

1. **Clean Environment** - Test on clean Windows VM
2. **Prerequisites** - Test with/without required software
3. **Installation** - Test different installation paths
4. **Launch** - Verify one-click launcher works
5. **Services** - Test start/stop/restart functionality

### Validation Checklist

- [ ] Installer executable runs without errors
- [ ] Prerequisites check works correctly
- [ ] Installation completes successfully
- [ ] Desktop shortcuts are created
- [ ] One-click launcher starts services
- [ ] Dashboard opens automatically
- [ ] Health checks pass
- [ ] Services can be stopped and restarted

## Distribution Package Structure

```
NovaForgeInstaller_Package/
├── NovaForgeInstaller.exe          # Main installer (15-25 MB)
├── Prerequisites_Check.bat         # Prerequisites verification
├── README.txt                      # User instructions
└── [Optional]
    ├── Nova_Forge_User_Guide.pdf   # Documentation
    ├── CHANGELOG.txt               # Version history
    └── LICENSE.txt                 # License information
```

## Version Management

To update versions:

1. **Update `version_info.txt`** with new version numbers
2. **Modify installer version** in `installer.py`
3. **Update documentation** with new features
4. **Rebuild installer** with build script

## Support

For build support:
- Check PyInstaller documentation
- Review Windows packaging best practices
- Test on multiple Windows versions
- Validate with antivirus software

---

*Build Instructions Version: 1.0.0*
*Last Updated: January 2024*