"""
Nova Forge Professional Installer
Creates a complete Windows installation with one-click launcher
"""

import os
import sys
import subprocess
import urllib.request
import zipfile
import shutil
import json
import winreg
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import time

class NovaForgeInstaller:
    def __init__(self):
        self.install_dir = Path("C:/Program Files/Nova Forge")
        self.data_dir = Path(os.path.expanduser("~/Nova Forge"))
        self.python_path = None
        self.node_path = None
        self.git_path = None

        # Create main window
        self.root = tk.Tk()
        self.root.title("Nova Forge Installer")
        self.root.geometry("600x500")
        self.root.resizable(False, False)

        # Progress tracking
        self.progress_var = tk.StringVar(value="Ready to install")
        self.progress_percent = tk.DoubleVar(value=0)

        self.setup_ui()

    def setup_ui(self):
        """Create the installer UI"""
        # Header
        header_frame = ttk.Frame(self.root)
        header_frame.pack(fill=tk.X, padx=20, pady=20)

        title_label = ttk.Label(header_frame, text="Nova Forge Installer",
                               font=("Arial", 16, "bold"))
        title_label.pack()

        subtitle_label = ttk.Label(header_frame,
                                  text="AI Orchestration Platform - Professional Installation")
        subtitle_label.pack(pady=(5, 0))

        # Installation directory selection
        dir_frame = ttk.LabelFrame(self.root, text="Installation Directory")
        dir_frame.pack(fill=tk.X, padx=20, pady=10)

        self.install_dir_var = tk.StringVar(value=str(self.install_dir))
        ttk.Label(dir_frame, text="Install to:").pack(anchor=tk.W, padx=10, pady=(10, 5))

        dir_entry_frame = ttk.Frame(dir_frame)
        dir_entry_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.dir_entry = ttk.Entry(dir_entry_frame, textvariable=self.install_dir_var)
        self.dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        browse_btn = ttk.Button(dir_entry_frame, text="Browse...",
                               command=self.browse_directory)
        browse_btn.pack(side=tk.RIGHT, padx=(5, 0))

        # Prerequisites check
        prereq_frame = ttk.LabelFrame(self.root, text="Prerequisites Check")
        prereq_frame.pack(fill=tk.X, padx=20, pady=10)

        self.prereq_text = tk.Text(prereq_frame, height=8, state=tk.DISABLED)
        self.prereq_text.pack(fill=tk.BOTH, padx=10, pady=10)

        check_btn = ttk.Button(prereq_frame, text="Check Prerequisites",
                              command=self.check_prerequisites)
        check_btn.pack(pady=(0, 10))

        # Progress section
        progress_frame = ttk.LabelFrame(self.root, text="Installation Progress")
        progress_frame.pack(fill=tk.X, padx=20, pady=10)

        self.progress_label = ttk.Label(progress_frame, textvariable=self.progress_var)
        self.progress_label.pack(pady=(10, 5))

        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_percent,
                                           maximum=100)
        self.progress_bar.pack(fill=tk.X, padx=10, pady=(0, 10))

        # Buttons
        button_frame = ttk.Frame(self.root)
        button_frame.pack(fill=tk.X, padx=20, pady=20)

        self.install_btn = ttk.Button(button_frame, text="Install Nova Forge",
                                     command=self.start_installation)
        self.install_btn.pack(side=tk.RIGHT, padx=(5, 0))

        self.cancel_btn = ttk.Button(button_frame, text="Cancel",
                                    command=self.root.quit)
        self.cancel_btn.pack(side=tk.RIGHT)

        # Check prerequisites on startup
        self.root.after(1000, self.check_prerequisites)

    def browse_directory(self):
        """Browse for installation directory"""
        directory = filedialog.askdirectory(initialdir=str(self.install_dir.parent))
        if directory:
            self.install_dir = Path(directory) / "Nova Forge"
            self.install_dir_var.set(str(self.install_dir))

    def check_prerequisites(self):
        """Check if required software is installed"""
        self.prereq_text.config(state=tk.NORMAL)
        self.prereq_text.delete(1.0, tk.END)

        # Check Python
        python_status = self.check_python()
        self.prereq_text.insert(tk.END, f"Python 3.11+: {python_status}\\n")

        # Check Node.js
        node_status = self.check_node()
        self.prereq_text.insert(tk.END, f"Node.js 18+: {node_status}\\n")

        # Check Git
        git_status = self.check_git()
        self.prereq_text.insert(tk.END, f"Git: {git_status}\\n")

        # Check if installation is possible
        all_good = all([
            "✓" in python_status,
            "✓" in node_status,
            "✓" in git_status
        ])

        if all_good:
            self.prereq_text.insert(tk.END, "\\n✅ All prerequisites met! Ready to install.\\n")
            self.install_btn.config(state=tk.NORMAL)
        else:
            self.prereq_text.insert(tk.END, "\\n❌ Missing prerequisites. Please install required software first.\\n")
            self.prereq_text.insert(tk.END, "\\nDownload links:\\n")
            self.prereq_text.insert(tk.END, "Python: https://python.org/downloads\\n")
            self.prereq_text.insert(tk.END, "Node.js: https://nodejs.org\\n")
            self.prereq_text.insert(tk.END, "Git: https://git-scm.com/downloads\\n")
            self.install_btn.config(state=tk.DISABLED)

        self.prereq_text.config(state=tk.DISABLED)

    def check_python(self):
        """Check Python installation"""
        try:
            result = subprocess.run([sys.executable, "--version"],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                version = result.stdout.strip().split()[1]
                major, minor = map(int, version.split('.')[:2])
                if major >= 3 and minor >= 11:
                    self.python_path = sys.executable
                    return f"✓ Found Python {version}"
                else:
                    return f"❌ Python {version} (need 3.11+)"
            else:
                return "❌ Not found"
        except Exception:
            return "❌ Not found"

    def check_node(self):
        """Check Node.js installation"""
        try:
            result = subprocess.run(["node", "--version"],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                version = result.stdout.strip().replace('v', '')
                major = int(version.split('.')[0])
                if major >= 18:
                    self.node_path = "node"
                    return f"✓ Found Node.js {version}"
                else:
                    return f"❌ Node.js {version} (need 18+)"
            else:
                return "❌ Not found"
        except Exception:
            return "❌ Not found"

    def check_git(self):
        """Check Git installation"""
        try:
            result = subprocess.run(["git", "--version"],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                version = result.stdout.strip().split()[2]
                self.git_path = "git"
                return f"✓ Found Git {version}"
            else:
                return "❌ Not found"
        except Exception:
            return "❌ Not found"

    def start_installation(self):
        """Start the installation process in a separate thread"""
        self.install_btn.config(state=tk.DISABLED)
        self.cancel_btn.config(state=tk.DISABLED)

        install_thread = threading.Thread(target=self.install_nova_forge)
        install_thread.daemon = True
        install_thread.start()

    def update_progress(self, message, percent):
        """Update installation progress"""
        self.progress_var.set(message)
        self.progress_percent.set(percent)
        self.root.update()

    def install_nova_forge(self):
        """Main installation process"""
        try:
            # Step 1: Create directories
            self.update_progress("Creating installation directories...", 10)
            self.install_dir.mkdir(parents=True, exist_ok=True)
            self.data_dir.mkdir(parents=True, exist_ok=True)

            # Step 2: Download/copy Nova Forge source
            self.update_progress("Installing Nova Forge source code...", 20)
            self.install_source_code()

            # Step 3: Create Python virtual environment
            self.update_progress("Creating Python virtual environment...", 30)
            self.create_venv()

            # Step 4: Install Python dependencies
            self.update_progress("Installing Python dependencies...", 40)
            self.install_python_deps()

            # Step 5: Install Node.js dependencies
            self.update_progress("Installing Node.js dependencies...", 60)
            self.install_node_deps()

            # Step 6: Initialize database
            self.update_progress("Initializing database...", 70)
            self.init_database()

            # Step 7: Create launcher
            self.update_progress("Creating launcher and shortcuts...", 80)
            self.create_launcher()

            # Step 8: Create desktop shortcuts
            self.update_progress("Creating desktop shortcuts...", 90)
            self.create_shortcuts()

            # Step 9: Complete
            self.update_progress("Installation complete!", 100)

            messagebox.showinfo("Installation Complete",
                               "Nova Forge has been successfully installed!\\n\\n"
                               "You can now launch it from the desktop shortcut or Start menu.")

        except Exception as e:
            messagebox.showerror("Installation Error", f"Installation failed: {str(e)}")
        finally:
            self.install_btn.config(state=tk.NORMAL)
            self.cancel_btn.config(state=tk.NORMAL)

    def install_source_code(self):
        """Copy or download Nova Forge source code"""
        # If running from Nova Forge directory, copy it
        current_dir = Path(__file__).parent.parent
        if (current_dir / "backend").exists() and (current_dir / "ui").exists():
            # Copy current installation
            shutil.copytree(current_dir, self.install_dir, dirs_exist_ok=True)
        else:
            # This would download from GitHub in a real scenario
            raise Exception("Source code not found. Please run installer from Nova Forge directory.")

    def create_venv(self):
        """Create Python virtual environment"""
        venv_path = self.install_dir / ".venv"
        subprocess.run([self.python_path, "-m", "venv", str(venv_path)], check=True)

    def install_python_deps(self):
        """Install Python dependencies"""
        venv_python = self.install_dir / ".venv" / "Scripts" / "python.exe"
        venv_pip = self.install_dir / ".venv" / "Scripts" / "pip.exe"

        # Upgrade pip
        subprocess.run([str(venv_pip), "install", "--upgrade", "pip"], check=True)

        # Install requirements
        req_file = self.install_dir / "backend" / "forge_orchestrator" / "requirements.txt"
        if req_file.exists():
            subprocess.run([str(venv_pip), "install", "-r", str(req_file)], check=True)

        # Install authentication dependencies
        subprocess.run([str(venv_pip), "install", "passlib[bcrypt]", "pydantic[email]", "PyJWT"], check=True)

        # Install the package
        backend_dir = self.install_dir / "backend" / "forge_orchestrator"
        subprocess.run([str(venv_pip), "install", "-e", str(backend_dir)], check=True)

    def install_node_deps(self):
        """Install Node.js dependencies"""
        ui_dir = self.install_dir / "ui"
        subprocess.run(["npm", "install"], cwd=str(ui_dir), check=True)

    def init_database(self):
        """Initialize the database"""
        venv_python = self.install_dir / ".venv" / "Scripts" / "python.exe"
        backend_dir = self.install_dir / "backend" / "forge_orchestrator"

        # Run Alembic migrations
        subprocess.run([str(venv_python), "-m", "alembic", "upgrade", "head"],
                      cwd=str(backend_dir), check=True)

    def create_launcher(self):
        """Create the one-click launcher"""
        launcher_content = f'''@echo off
title Nova Forge Launcher
echo Starting Nova Forge...
echo.

REM Set installation directory
set INSTALL_DIR={self.install_dir}
set DATA_DIR={self.data_dir}

REM Create data directory if it doesn't exist
if not exist "%DATA_DIR%" mkdir "%DATA_DIR%"

REM Change to installation directory
cd /d "%INSTALL_DIR%"

echo [1/3] Starting backend API server...
start "Nova Forge Backend" cmd /k "%INSTALL_DIR%\\.venv\\Scripts\\python.exe" -m uvicorn forge_orchestrator.app:app --host 0.0.0.0 --port 8000 --reload --app-dir "%INSTALL_DIR%\\backend\\forge_orchestrator"

REM Wait for backend to start
timeout /t 5 /nobreak >nul

echo [2/3] Starting frontend UI...
cd /d "%INSTALL_DIR%\\ui"
start "Nova Forge Frontend" cmd /k npm run dev

REM Wait for frontend to start
timeout /t 10 /nobreak >nul

echo [3/3] Opening Nova Forge dashboard...
start "" "http://localhost:3001"

echo.
echo ✅ Nova Forge is now running!
echo.
echo 📊 Dashboard: http://localhost:3001
echo 📡 API Docs:  http://localhost:8000/docs
echo ❤️  Health:   http://localhost:8000/api/health
echo.
echo Press any key to exit launcher...
pause >nul
'''

        launcher_path = self.install_dir / "Launch Nova Forge.bat"
        with open(launcher_path, 'w') as f:
            f.write(launcher_content)

        # Create PowerShell launcher (alternative)
        ps_launcher_content = f'''# Nova Forge PowerShell Launcher
Write-Host "Nova Forge Launcher" -ForegroundColor Cyan
Write-Host "AI Orchestration Platform" -ForegroundColor Gray
Write-Host ""

$installDir = "{self.install_dir}"
$dataDir = "{self.data_dir}"

# Create data directory
if (!(Test-Path $dataDir)) {{
    New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
}}

Set-Location $installDir

Write-Host "[1/3] Starting backend API server..." -ForegroundColor Yellow
$backend = Start-Process -FilePath "$installDir\\.venv\\Scripts\\python.exe" -ArgumentList "-m", "uvicorn", "forge_orchestrator.app:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--app-dir", "$installDir\\backend\\forge_orchestrator" -WindowStyle Normal -PassThru

Start-Sleep -Seconds 5

Write-Host "[2/3] Starting frontend UI..." -ForegroundColor Yellow
Set-Location "$installDir\\ui"
$frontend = Start-Process -FilePath "npm" -ArgumentList "run", "dev" -WindowStyle Normal -PassThru

Start-Sleep -Seconds 10

Write-Host "[3/3] Opening Nova Forge dashboard..." -ForegroundColor Yellow
Start-Process "http://localhost:3001"

Write-Host ""
Write-Host "✅ Nova Forge is now running!" -ForegroundColor Green
Write-Host ""
Write-Host "📊 Dashboard: http://localhost:3001" -ForegroundColor Cyan
Write-Host "📡 API Docs:  http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "❤️  Health:   http://localhost:8000/api/health" -ForegroundColor Cyan
Write-Host ""

# Keep launcher open
Write-Host "Press Ctrl+C to stop Nova Forge..." -ForegroundColor Gray
try {{
    while ($true) {{
        Start-Sleep -Seconds 1
    }}
}} finally {{
    Write-Host "Stopping Nova Forge..." -ForegroundColor Yellow
    if ($backend -and !$backend.HasExited) {{ $backend.Kill() }}
    if ($frontend -and !$frontend.HasExited) {{ $frontend.Kill() }}
    Write-Host "Nova Forge stopped." -ForegroundColor Red
}}
'''

        ps_launcher_path = self.install_dir / "Launch Nova Forge.ps1"
        with open(ps_launcher_path, 'w') as f:
            f.write(ps_launcher_content)

    def create_shortcuts(self):
        """Create desktop and start menu shortcuts"""
        try:
            import winshell
            from win32com.client import Dispatch

            # Desktop shortcut
            desktop = winshell.desktop()
            shortcut_path = os.path.join(desktop, "Nova Forge.lnk")

            shell = Dispatch('WScript.Shell')
            shortcut = shell.CreateShortCut(shortcut_path)
            shortcut.Targetpath = str(self.install_dir / "Launch Nova Forge.bat")
            shortcut.WorkingDirectory = str(self.install_dir)
            shortcut.IconLocation = str(self.install_dir / "Launch Nova Forge.bat")
            shortcut.Description = "Nova Forge - AI Orchestration Platform"
            shortcut.save()

            # Start menu shortcut
            start_menu = winshell.start_menu()
            start_shortcut_path = os.path.join(start_menu, "Nova Forge.lnk")

            start_shortcut = shell.CreateShortCut(start_shortcut_path)
            start_shortcut.Targetpath = str(self.install_dir / "Launch Nova Forge.bat")
            start_shortcut.WorkingDirectory = str(self.install_dir)
            start_shortcut.IconLocation = str(self.install_dir / "Launch Nova Forge.bat")
            start_shortcut.Description = "Nova Forge - AI Orchestration Platform"
            start_shortcut.save()

        except ImportError:
            # Fallback: create simple batch file shortcut
            desktop_path = Path.home() / "Desktop" / "Nova Forge.bat"
            shutil.copy2(self.install_dir / "Launch Nova Forge.bat", desktop_path)

    def run(self):
        """Run the installer"""
        self.root.mainloop()

if __name__ == "__main__":
    installer = NovaForgeInstaller()
    installer.run()