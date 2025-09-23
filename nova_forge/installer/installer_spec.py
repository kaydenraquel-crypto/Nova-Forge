"""
PyInstaller specification for Nova Forge Installer
Creates a standalone .exe installer
"""

# installer_spec.py
import os
from pathlib import Path

# Get the installer directory
installer_dir = Path(__file__).parent
project_root = installer_dir.parent

a = Analysis(
    ['installer.py'],
    pathex=[str(installer_dir)],
    binaries=[],
    datas=[
        # Include docs for the installer
        (str(project_root / 'docs'), 'docs'),
        # Include icon if exists
        # (str(installer_dir / 'icon.ico'), '.'),
    ],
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
    console=False,  # GUI application
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # Add icon path here if you have one
    version='version_info.txt'  # We'll create this
)