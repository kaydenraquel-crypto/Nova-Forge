"""
Nova Forge One-Click Launcher
Professional launcher with GUI for starting Nova Forge services
"""

import os
import sys
import subprocess
import threading
import time
import webbrowser
import requests
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

class NovaForgeLauncher:
    def __init__(self):
        # Determine installation directory
        if getattr(sys, 'frozen', False):
            # Running as compiled executable
            self.install_dir = Path(sys.executable).parent
        else:
            # Running as script
            self.install_dir = Path(__file__).parent.parent

        self.backend_process = None
        self.frontend_process = None
        self.is_running = False

        # Create main window
        self.root = tk.Tk()
        self.root.title("Nova Forge Launcher")
        self.root.geometry("700x600")
        self.root.resizable(True, True)

        # Status variables
        self.status_var = tk.StringVar(value="Ready to launch")
        self.backend_status = tk.StringVar(value="Stopped")
        self.frontend_status = tk.StringVar(value="Stopped")

        self.setup_ui()
        self.check_installation()

    def setup_ui(self):
        """Create the launcher UI"""
        # Header
        header_frame = ttk.Frame(self.root)
        header_frame.pack(fill=tk.X, padx=20, pady=20)

        title_label = ttk.Label(header_frame, text="Nova Forge",
                               font=("Arial", 18, "bold"))
        title_label.pack()

        subtitle_label = ttk.Label(header_frame,
                                  text="AI Orchestration Platform")
        subtitle_label.pack(pady=(5, 0))

        # Status section
        status_frame = ttk.LabelFrame(self.root, text="Service Status")
        status_frame.pack(fill=tk.X, padx=20, pady=10)

        # Backend status
        backend_frame = ttk.Frame(status_frame)
        backend_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(backend_frame, text="Backend API:").pack(side=tk.LEFT)
        self.backend_status_label = ttk.Label(backend_frame, textvariable=self.backend_status,
                                             font=("Arial", 9, "bold"))
        self.backend_status_label.pack(side=tk.LEFT, padx=(10, 0))

        # Frontend status
        frontend_frame = ttk.Frame(status_frame)
        frontend_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(frontend_frame, text="Frontend UI:").pack(side=tk.LEFT)
        self.frontend_status_label = ttk.Label(frontend_frame, textvariable=self.frontend_status,
                                              font=("Arial", 9, "bold"))
        self.frontend_status_label.pack(side=tk.LEFT, padx=(10, 0))

        # Main status
        main_status_frame = ttk.Frame(status_frame)
        main_status_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Label(main_status_frame, text="Status:").pack(side=tk.LEFT)
        self.status_label = ttk.Label(main_status_frame, textvariable=self.status_var,
                                     font=("Arial", 10, "bold"))
        self.status_label.pack(side=tk.LEFT, padx=(10, 0))

        # Control buttons
        control_frame = ttk.LabelFrame(self.root, text="Controls")
        control_frame.pack(fill=tk.X, padx=20, pady=10)

        button_frame = ttk.Frame(control_frame)
        button_frame.pack(padx=10, pady=10)

        self.start_btn = ttk.Button(button_frame, text="🚀 Start Nova Forge",
                                   command=self.start_services, style="Accent.TButton")
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.stop_btn = ttk.Button(button_frame, text="⏹ Stop Services",
                                  command=self.stop_services, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.restart_btn = ttk.Button(button_frame, text="🔄 Restart",
                                     command=self.restart_services, state=tk.DISABLED)
        self.restart_btn.pack(side=tk.LEFT, padx=(0, 10))

        # Quick access buttons
        access_frame = ttk.LabelFrame(self.root, text="Quick Access")
        access_frame.pack(fill=tk.X, padx=20, pady=10)

        access_button_frame = ttk.Frame(access_frame)
        access_button_frame.pack(padx=10, pady=10)

        self.dashboard_btn = ttk.Button(access_button_frame, text="📊 Open Dashboard",
                                       command=self.open_dashboard, state=tk.DISABLED)
        self.dashboard_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.api_docs_btn = ttk.Button(access_button_frame, text="📚 API Documentation",
                                      command=self.open_api_docs, state=tk.DISABLED)
        self.api_docs_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.health_btn = ttk.Button(access_button_frame, text="❤️ Health Check",
                                    command=self.check_health, state=tk.DISABLED)
        self.health_btn.pack(side=tk.LEFT)

        # Log section
        log_frame = ttk.LabelFrame(self.root, text="System Log")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        self.log_text = ScrolledText(log_frame, height=10, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Footer
        footer_frame = ttk.Frame(self.root)
        footer_frame.pack(fill=tk.X, padx=20, pady=(0, 20))

        ttk.Label(footer_frame, text="Installation: " + str(self.install_dir),
                 font=("Arial", 8)).pack(side=tk.LEFT)

        quit_btn = ttk.Button(footer_frame, text="Exit", command=self.quit_application)
        quit_btn.pack(side=tk.RIGHT)

    def check_installation(self):
        """Check if Nova Forge is properly installed"""
        backend_dir = self.install_dir / "backend" / "forge_orchestrator"
        ui_dir = self.install_dir / "ui"
        venv_dir = self.install_dir / ".venv"

        missing = []
        if not backend_dir.exists():
            missing.append("Backend directory")
        if not ui_dir.exists():
            missing.append("UI directory")
        if not venv_dir.exists():
            missing.append("Python virtual environment")

        if missing:
            self.log(f"❌ Installation incomplete. Missing: {', '.join(missing)}")
            self.status_var.set("Installation incomplete")
            messagebox.showerror("Installation Error",
                               f"Nova Forge installation is incomplete.\\n\\n"
                               f"Missing components:\\n" + "\\n".join(f"• {item}" for item in missing))
        else:
            self.log("✅ Installation check passed")
            self.status_var.set("Ready to launch")

    def log(self, message):
        """Add message to log"""
        timestamp = time.strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\\n"

        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

        # Also print to console
        print(log_entry.strip())

    def start_services(self):
        """Start Nova Forge services"""
        if self.is_running:
            self.log("⚠️ Services are already running")
            return

        self.log("🚀 Starting Nova Forge services...")
        self.status_var.set("Starting services...")

        # Disable start button, enable stop button
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.restart_btn.config(state=tk.NORMAL)

        # Start services in separate thread
        start_thread = threading.Thread(target=self._start_services_thread)
        start_thread.daemon = True
        start_thread.start()

    def _start_services_thread(self):
        """Start services in background thread"""
        try:
            # Start backend
            self.log("📡 Starting backend API server...")
            self.backend_status.set("Starting...")

            backend_dir = self.install_dir / "backend" / "forge_orchestrator"
            venv_python = self.install_dir / ".venv" / "Scripts" / "python.exe"

            backend_cmd = [
                str(venv_python), "-m", "uvicorn",
                "forge_orchestrator.app:app",
                "--host", "0.0.0.0",
                "--port", "8000",
                "--reload"
            ]

            self.backend_process = subprocess.Popen(
                backend_cmd,
                cwd=str(backend_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            # Wait for backend to start
            self.log("⏳ Waiting for backend to initialize...")
            backend_ready = self.wait_for_service("http://localhost:8000/api/health", timeout=30)

            if backend_ready:
                self.log("✅ Backend API server started successfully")
                self.backend_status.set("Running")
            else:
                self.log("❌ Backend failed to start")
                self.backend_status.set("Failed")
                raise Exception("Backend startup failed")

            # Start frontend
            self.log("🌐 Starting frontend UI...")
            self.frontend_status.set("Starting...")

            ui_dir = self.install_dir / "ui"
            frontend_cmd = ["npm", "run", "dev"]

            self.frontend_process = subprocess.Popen(
                frontend_cmd,
                cwd=str(ui_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            # Wait for frontend to start
            self.log("⏳ Waiting for frontend to initialize...")
            frontend_ready = self.wait_for_service("http://localhost:3001", timeout=30)

            if frontend_ready:
                self.log("✅ Frontend UI started successfully")
                self.frontend_status.set("Running")
            else:
                self.log("❌ Frontend failed to start")
                self.frontend_status.set("Failed")
                raise Exception("Frontend startup failed")

            # Services started successfully
            self.is_running = True
            self.status_var.set("✅ Nova Forge is running")
            self.log("🎉 All services started successfully!")

            # Enable access buttons
            self.dashboard_btn.config(state=tk.NORMAL)
            self.api_docs_btn.config(state=tk.NORMAL)
            self.health_btn.config(state=tk.NORMAL)

            # Auto-open dashboard after a delay
            time.sleep(3)
            self.log("🌐 Opening Nova Forge dashboard...")
            webbrowser.open("http://localhost:3001")

        except Exception as e:
            self.log(f"❌ Failed to start services: {str(e)}")
            self.status_var.set("❌ Startup failed")
            self.stop_services()

    def wait_for_service(self, url, timeout=30):
        """Wait for a service to become available"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                response = requests.get(url, timeout=2)
                if response.status_code == 200:
                    return True
            except:
                pass
            time.sleep(1)
        return False

    def stop_services(self):
        """Stop Nova Forge services"""
        self.log("⏹ Stopping Nova Forge services...")
        self.status_var.set("Stopping services...")

        # Stop backend
        if self.backend_process:
            self.log("📡 Stopping backend API server...")
            self.backend_process.terminate()
            try:
                self.backend_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.backend_process.kill()
            self.backend_process = None
            self.backend_status.set("Stopped")

        # Stop frontend
        if self.frontend_process:
            self.log("🌐 Stopping frontend UI...")
            self.frontend_process.terminate()
            try:
                self.frontend_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.frontend_process.kill()
            self.frontend_process = None
            self.frontend_status.set("Stopped")

        self.is_running = False
        self.status_var.set("⏹ Services stopped")
        self.log("✅ All services stopped")

        # Update button states
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.restart_btn.config(state=tk.DISABLED)
        self.dashboard_btn.config(state=tk.DISABLED)
        self.api_docs_btn.config(state=tk.DISABLED)
        self.health_btn.config(state=tk.DISABLED)

    def restart_services(self):
        """Restart Nova Forge services"""
        self.log("🔄 Restarting Nova Forge services...")
        self.stop_services()
        time.sleep(2)
        self.start_services()

    def open_dashboard(self):
        """Open Nova Forge dashboard"""
        webbrowser.open("http://localhost:3001")
        self.log("🌐 Opened Nova Forge dashboard")

    def open_api_docs(self):
        """Open API documentation"""
        webbrowser.open("http://localhost:8000/docs")
        self.log("📚 Opened API documentation")

    def check_health(self):
        """Check system health"""
        try:
            response = requests.get("http://localhost:8000/api/health", timeout=5)
            if response.status_code == 200:
                health_data = response.json()
                self.log("❤️ Health check passed - All systems operational")
                messagebox.showinfo("Health Check", "✅ All systems are healthy!")
            else:
                self.log("⚠️ Health check warning - Some issues detected")
                messagebox.showwarning("Health Check", "⚠️ Some system issues detected")
        except Exception as e:
            self.log(f"❌ Health check failed: {str(e)}")
            messagebox.showerror("Health Check", f"❌ Health check failed:\\n{str(e)}")

    def quit_application(self):
        """Quit the launcher application"""
        if self.is_running:
            if messagebox.askyesno("Confirm Exit", "Nova Forge services are running. Stop them and exit?"):
                self.stop_services()
                self.root.quit()
        else:
            self.root.quit()

    def run(self):
        """Run the launcher"""
        self.root.protocol("WM_DELETE_WINDOW", self.quit_application)
        self.root.mainloop()

if __name__ == "__main__":
    launcher = NovaForgeLauncher()
    launcher.run()