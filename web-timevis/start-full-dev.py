#!/usr/bin/env python3
"""
Start the full development environment (frontend + backend).
"""
import os
import subprocess
import sys
import threading
import time
import shutil


DEFAULT_FRONTEND_PORT = "3000"
DEFAULT_BACKEND_PORT = "8000"


def resolve_npm() -> str:
    """Resolve an npm executable that works reliably on Windows."""
    npm_path = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_path:
        raise FileNotFoundError("npm executable not found")
    return npm_path


def start_backend(project_root: str, backend_port: str):
    """Start the backend server."""
    print("Starting backend API server...")

    backend_dir = os.path.join(project_root, "backend")
    os.chdir(backend_dir)

    try:
        subprocess.run([
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--reload",
            "--host",
            "0.0.0.0",
            "--port",
            backend_port,
        ])
    except Exception as exc:
        print(f"Backend server failed to start: {exc}")


def start_frontend(project_root: str, frontend_port: str, backend_port: str):
    """Start the frontend server."""
    print("Starting frontend development server...")

    frontend_dir = os.path.join(project_root, "frontend")
    if not os.path.exists(frontend_dir):
        print("Frontend directory does not exist")
        return

    os.chdir(frontend_dir)

    if not os.path.exists("node_modules"):
        print("Installing frontend dependencies...")
        try:
            subprocess.run([resolve_npm(), "install"], check=True)
            print("Frontend dependencies installed")
        except subprocess.CalledProcessError:
            print("Frontend dependency installation failed")
            return
        except FileNotFoundError:
            print("npm not found, please install Node.js first")
            return

    time.sleep(3)

    env = os.environ.copy()
    env["PORT"] = frontend_port
    env["BROWSER"] = "none"
    env["REACT_APP_API_URL"] = "http://127.0.0.1:8000"
    env["REACT_APP_WS_URL"] = "ws://127.0.0.1:8000"
    env["REACT_APP_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

    try:
        subprocess.run([resolve_npm(), "start"], env=env)
    except Exception as exc:
        print(f"Frontend server failed to start: {exc}")


def main():
    """Start the full development environment."""
    project_root = os.path.dirname(__file__)
    frontend_port = os.environ.get("FRONTEND_PORT", DEFAULT_FRONTEND_PORT)
    backend_port = os.environ.get("BACKEND_PORT", DEFAULT_BACKEND_PORT)

    print("Time-Travelling Visualization full dev environment")
    print("=" * 60)
    print(f"Backend API: http://localhost:{backend_port}")
    print(f"Frontend app: http://localhost:{frontend_port}")
    print(f"API docs: http://localhost:{backend_port}/docs")
    print("=" * 60)
    print("Press Ctrl+C to stop all servers")
    print()

    try:
        backend_thread = threading.Thread(
            target=start_backend,
            args=(project_root, backend_port),
            daemon=True,
        )
        backend_thread.start()

        time.sleep(2)

        start_frontend(project_root, frontend_port, backend_port)
    except KeyboardInterrupt:
        print("\n\nAll servers stopped")
    except Exception as exc:
        print(f"\nUnexpected startup error: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
