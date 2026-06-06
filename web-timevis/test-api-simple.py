#!/usr/bin/env python3
"""
Simple API test script
"""
import requests
import json

def test_api():
    """Test the API endpoints"""
    base_url = "http://localhost:8001"
    
    print("🧪 Testing Time-Travelling Visualization API")
    print("=" * 50)
    
    # Test root endpoint
    try:
        response = requests.get(f"{base_url}/")
        print(f"✅ Root endpoint: {response.status_code}")
        print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ Root endpoint failed: {e}")
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/health")
        print(f"✅ Health endpoint: {response.status_code}")
        print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ Health endpoint failed: {e}")
    
    # Test API health endpoint
    try:
        response = requests.get(f"{base_url}/api/v1/health")
        print(f"✅ API health endpoint: {response.status_code}")
        print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ API health endpoint failed: {e}")
    
    # Test datasets list endpoint
    try:
        response = requests.get(f"{base_url}/api/v1/datasets/list")
        print(f"✅ Datasets list endpoint: {response.status_code}")
        print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ Datasets list endpoint failed: {e}")
    
    # Test training tasks list endpoint
    try:
        response = requests.get(f"{base_url}/api/v1/training/")
        print(f"✅ Training tasks endpoint: {response.status_code}")
        print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ Training tasks endpoint failed: {e}")

if __name__ == "__main__":
    test_api()