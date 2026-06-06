#!/usr/bin/env python3
"""
Start the frontend development server.
"""
import os
import subprocess
import sys
import shutil


DEFAULT_FRONTEND_PORT = "3000"
DEFAULT_BACKEND_PORT = "8000"


def resolve_npm() -> str:
    """Resolve an npm executable that works reliably on Windows."""
    npm_path = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_path:
        raise FileNotFoundError("npm executable not found")
    return npm_path


def main():
    """Start the frontend development server."""
    frontend_port = os.environ.get("FRONTEND_PORT", DEFAULT_FRONTEND_PORT)
    backend_port = os.environ.get("BACKEND_PORT", DEFAULT_BACKEND_PORT)

    print("Starting Time-Travelling Visualization frontend dev server")
    print("=" * 60)

    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
    if not os.path.exists(frontend_dir):
        print("Frontend directory does not exist")
        return 1

    os.chdir(frontend_dir)

    print(f"Working directory: {os.getcwd()}")
    print(f"Frontend URL: http://localhost:{frontend_port}")
    print(f"API proxy target: http://localhost:{backend_port}")
    print("-" * 60)
    print("Press Ctrl+C to stop")
    print()

    if not os.path.exists("node_modules"):
        print("Installing frontend dependencies...")
        try:
            subprocess.run([resolve_npm(), "install"], check=True)
            print("Dependencies installed")
        except subprocess.CalledProcessError:
            print("Dependency installation failed")
            return 1
        except FileNotFoundError:
            print("npm not found, please install Node.js first")
            return 1

    env = os.environ.copy()
    env["PORT"] = frontend_port
    env["BROWSER"] = "none"
    env["REACT_APP_API_URL"] = "http://127.0.0.1:8000"
    env["REACT_APP_WS_URL"] = "ws://127.0.0.1:8000"
    env["REACT_APP_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

    try:
        subprocess.run([resolve_npm(), "start"], env=env)
    except KeyboardInterrupt:
        print("\n\nFrontend server stopped")
    except FileNotFoundError:
        print("npm executable not found, please install Node.js first")
        return 1
    except Exception as exc:
        print(f"\nFailed to start frontend server: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
