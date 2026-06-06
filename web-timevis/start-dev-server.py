#!/usr/bin/env python3
"""
Start the backend development server.
"""
import os
import subprocess
import sys
import shutil


DEFAULT_BACKEND_PORT = "8000"


def resolve_uvicorn() -> str:
    """Resolve uvicorn through the active Python interpreter."""
    return sys.executable


def main():
    """Start the backend development server."""
    backend_port = os.environ.get("BACKEND_PORT", DEFAULT_BACKEND_PORT)

    print("Starting Time-Travelling Visualization API dev server")
    print("=" * 60)

    backend_dir = os.path.join(os.path.dirname(__file__), "backend")
    os.chdir(backend_dir)

    print(f"Working directory: {os.getcwd()}")
    print(f"Server URL: http://localhost:{backend_port}")
    print(f"API docs: http://localhost:{backend_port}/docs")
    print(f"Health check: http://localhost:{backend_port}/health")
    print("-" * 60)
    print("Press Ctrl+C to stop")
    print()

    try:
      subprocess.run([
          resolve_uvicorn(),
          "-m",
          "uvicorn",
          "app.main:app",
          "--reload",
          "--host",
          "0.0.0.0",
          "--port",
          backend_port,
      ])
    except KeyboardInterrupt:
        print("\n\nServer stopped")
    except Exception as exc:
        print(f"\nFailed to start server: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
