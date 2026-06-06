#!/usr/bin/env python3
"""
Test script to verify the web-timevis setup
"""
import os
import sys
import subprocess
import time
import requests
from pathlib import Path

def run_command(cmd, cwd=None):
    """Run a shell command and return the result"""
    try:
        result = subprocess.run(
            cmd, 
            shell=True, 
            cwd=cwd,
            capture_output=True, 
            text=True,
            timeout=30
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"

def test_docker_compose():
    """Test if docker-compose is available and can parse the file"""
    print("Testing Docker Compose setup...")
    
    # Check if docker-compose is available
    success, stdout, stderr = run_command("docker-compose --version")
    if not success:
        print(f"❌ Docker Compose not available: {stderr}")
        return False
    
    print(f"✅ Docker Compose version: {stdout.strip()}")
    
    # Validate docker-compose.yml
    success, stdout, stderr = run_command("docker-compose config", cwd=".")
    if not success:
        print(f"❌ Docker Compose config invalid: {stderr}")
        return False
    
    print("✅ Docker Compose configuration is valid")
    return True

def test_file_structure():
    """Test if all required files are present"""
    print("Testing file structure...")
    
    required_files = [
        "docker-compose.yml",
        "Dockerfile.api",
        "Dockerfile.worker",
        "nginx.conf",
        ".env.example",
        "backend/requirements.txt",
        "backend/app/main.py",
        "backend/app/core/config.py",
        "backend/app/core/database.py",
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
    
    if missing_files:
        print(f"❌ Missing files: {missing_files}")
        return False
    
    print("✅ All required files are present")
    return True

def test_python_syntax():
    """Test Python syntax for key files"""
    print("Testing Python syntax...")
    
    python_files = [
        "backend/app/main.py",
        "backend/app/core/config.py",
        "backend/app/core/database.py",
        "backend/app/models/dataset.py",
        "backend/app/api/v1/endpoints/datasets.py",
    ]
    
    for file_path in python_files:
        success, stdout, stderr = run_command(f"python -m py_compile {file_path}")
        if not success:
            print(f"❌ Syntax error in {file_path}: {stderr}")
            return False
    
    print("✅ All Python files have valid syntax")
    return True

def main():
    """Run all tests"""
    print("🚀 Testing Time-Travelling Visualization Web Platform Setup\n")
    
    tests = [
        ("File Structure", test_file_structure),
        ("Python Syntax", test_python_syntax),
        ("Docker Compose", test_docker_compose),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n📋 {test_name}")
        print("-" * 50)
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ Test failed with exception: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    passed = 0
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name:<20} {status}")
        if result:
            passed += 1
    
    print(f"\nResults: {passed}/{len(results)} tests passed")
    
    if passed == len(results):
        print("\n🎉 All tests passed! The setup is ready for deployment.")
        print("\nNext steps:")
        print("1. Copy .env.example to .env and configure your settings")
        print("2. Run: docker-compose up -d")
        print("3. Access the API at: http://localhost:8000/docs")
    else:
        print("\n⚠️  Some tests failed. Please fix the issues before deployment.")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())