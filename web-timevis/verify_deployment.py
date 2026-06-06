"""
Deployment verification script
Checks if both backend and frontend are running correctly
"""
import requests
import time

def check_backend():
    """Check if backend is running"""
    try:
        response = requests.get("http://localhost:8001/api/v1/training/", timeout=5)
        if response.status_code == 200:
            print("✓ Backend API is running (http://localhost:8001)")
            tasks = response.json().get("tasks", [])
            print(f"  Found {len(tasks)} training tasks")
            return True
        else:
            print(f"✗ Backend returned status code: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Backend is not accessible: {e}")
        return False

def check_frontend():
    """Check if frontend is running"""
    try:
        response = requests.get("http://localhost:3002", timeout=5)
        if response.status_code == 200:
            print("✓ Frontend is running (http://localhost:3002)")
            return True
        else:
            print(f"✗ Frontend returned status code: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Frontend is not accessible: {e}")
        return False

def main():
    print("=" * 80)
    print("DEPLOYMENT VERIFICATION")
    print("=" * 80)
    print()
    
    backend_ok = check_backend()
    print()
    frontend_ok = check_frontend()
    print()
    
    print("=" * 80)
    if backend_ok and frontend_ok:
        print("✓ DEPLOYMENT SUCCESSFUL!")
        print()
        print("You can now access the application at:")
        print("  Frontend: http://localhost:3002")
        print("  Backend API: http://localhost:8001")
        print("  API Docs: http://localhost:8001/docs")
        print()
        print("Next steps:")
        print("  1. Open http://localhost:3002 in your browser")
        print("  2. Navigate to the Visualization page")
        print("  3. Select 'training_dynamic' task")
        print("  4. View the visualization with DeepDebugger features")
    else:
        print("✗ DEPLOYMENT FAILED")
        print()
        if not backend_ok:
            print("Backend is not running. Please check:")
            print("  - Is the backend process running?")
            print("  - Are there any errors in the backend logs?")
        if not frontend_ok:
            print("Frontend is not running. Please check:")
            print("  - Is the frontend process running?")
            print("  - Are there any compilation errors?")
    print("=" * 80)

if __name__ == "__main__":
    main()
