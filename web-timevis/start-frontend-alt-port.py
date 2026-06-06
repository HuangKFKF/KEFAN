#!/usr/bin/env python3
"""
Start the frontend on an alternate port.
"""

import os
import subprocess
import sys
from pathlib import Path
import shutil


DEFAULT_BACKEND_PORT = "8000"


def resolve_npm() -> str:
    """Resolve an npm executable that works reliably on Windows."""
    npm_path = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_path:
        raise FileNotFoundError("npm executable not found")
    return npm_path


def main():
    """Start the frontend on port 3001."""
    backend_port = os.environ.get("BACKEND_PORT", DEFAULT_BACKEND_PORT)

    print("=" * 60)
    print("Starting frontend app on port 3001")
    print("=" * 60)

    frontend_dir = Path(__file__).parent / "frontend"
    os.chdir(frontend_dir)
    print(f"Working directory: {frontend_dir}\n")

    env = os.environ.copy()
    env["PORT"] = "3001"
    env["BROWSER"] = "none"
    env["REACT_APP_API_URL"] = "http://127.0.0.1:8000"
    env["REACT_APP_WS_URL"] = "ws://127.0.0.1:8000"
    env["REACT_APP_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"

    print("Starting React dev server...")
    print("Port: 3001")
    print("Frontend URL: http://localhost:3001")
    print(f"API proxy target: http://localhost:{backend_port}")
    print("\nPress Ctrl+C to stop\n")
    print("=" * 60)

    try:
        subprocess.run([resolve_npm(), "start"], env=env, check=True)
    except KeyboardInterrupt:
        print("\n\nServer stopped")
    except FileNotFoundError:
        print("npm executable not found, please install Node.js first")
        return 1
    except subprocess.CalledProcessError as exc:
        print(f"\nFailed to start: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
