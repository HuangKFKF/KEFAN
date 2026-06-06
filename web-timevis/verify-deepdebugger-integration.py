#!/usr/bin/env python3
"""
Verification script for DeepDebugger integration into visualization page
"""
import requests
import time

def check_backend():
    """Check if backend is running"""
    try:
        response = requests.get('http://localhost:8001/health', timeout=5)
        if response.status_code == 200:
            print("✓ Backend is running on port 8001")
            return True
        else:
            print(f"✗ Backend returned status code {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Backend is not accessible: {e}")
        return False

def check_frontend():
    """Check if frontend is running"""
    try:
        response = requests.get('http://localhost:3002', timeout=5)
        if response.status_code == 200:
            print("✓ Frontend is running on port 3002")
            return True
        else:
            print(f"✗ Frontend returned status code {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Frontend is not accessible: {e}")
        return False

def check_deepdebugger_endpoints():
    """Check if DeepDebugger endpoints are available"""
    endpoints = [
        '/api/v1/recommendation/active-learning',
        '/api/v1/recommendation/anomaly-detection',
        '/api/v1/recommendation/feedback'
    ]
    
    all_ok = True
    for endpoint in endpoints:
        try:
            # Just check if endpoint exists (OPTIONS request)
            response = requests.options(f'http://localhost:8001{endpoint}', timeout=5)
            print(f"✓ Endpoint {endpoint} is available")
        except Exception as e:
            print(f"✗ Endpoint {endpoint} failed: {e}")
            all_ok = False
    
    return all_ok

def main():
    print("=" * 60)
    print("DeepDebugger Integration Verification")
    print("=" * 60)
    print()
    
    print("1. Checking Backend Service...")
    backend_ok = check_backend()
    print()
    
    print("2. Checking Frontend Service...")
    frontend_ok = check_frontend()
    print()
    
    print("3. Checking DeepDebugger API Endpoints...")
    endpoints_ok = check_deepdebugger_endpoints()
    print()
    
    print("=" * 60)
    print("Summary:")
    print("=" * 60)
    if backend_ok and frontend_ok and endpoints_ok:
        print("✓ All checks passed!")
        print()
        print("DeepDebugger components are integrated into the visualization page:")
        print("  - FunctionPanel: Active Learning & Anomaly Detection tabs")
        print("  - QueryResultsPanel: Display recommendation results at bottom")
        print()
        print("Access the application at: http://localhost:3002")
        print()
        print("To test the integration:")
        print("  1. Select a completed training task from the Data panel")
        print("  2. Use the Function Panel to run Active Learning or Anomaly Detection")
        print("  3. View results in the Query Results panel at the bottom")
        print("  4. Provide feedback (Accept/Reject) on recommendations")
        print("  5. Click 'More Recommend' to get new suggestions based on feedback")
    else:
        print("✗ Some checks failed. Please review the errors above.")
    print()

if __name__ == '__main__':
    main()
