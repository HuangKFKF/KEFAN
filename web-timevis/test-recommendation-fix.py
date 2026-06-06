#!/usr/bin/env python3
"""Test recommendation API after path fix"""
import requests
import json

# Test with the new task ID
task_id = "b5c4f3c9-d37a-4803-aad9-07ff84edc0f0"
epoch = 1

print("Testing Active Learning recommendation...")
print(f"Task ID: {task_id}")
print(f"Epoch: {epoch}")
print()

# Test Active Learning
url = "http://localhost:8001/api/v1/recommendation/suggest"
payload = {
    "task_id": task_id,
    "epoch": epoch,
    "strategy": "random",  # Use random strategy for simplicity
    "budget": 10,
    "accepted_indices": [],
    "rejected_indices": []
}

try:
    response = requests.post(url, json=payload, timeout=30)
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Success!")
        print(f"  Suggested {len(data['suggested_indices'])} samples")
        print(f"  Sample indices: {data['suggested_indices'][:5]}...")
        print(f"  Computation time: {data['metadata']['computation_time']}s")
    else:
        print(f"✗ Error: {response.status_code}")
        print(f"  {response.text}")
except Exception as e:
    print(f"✗ Exception: {e}")

print()
print("Testing Anomaly Detection...")

# Test Anomaly Detection
url = "http://localhost:8001/api/v1/recommendation/anomaly/detect"
payload = {
    "task_id": task_id,
    "epoch": epoch,
    "method": "TBSampling",
    "budget": 10
}

try:
    response = requests.post(url, json=payload, timeout=30)
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Success!")
        print(f"  Found {len(data['anomaly_indices'])} anomalies")
        print(f"  Anomaly indices: {data['anomaly_indices'][:5]}...")
        print(f"  Computation time: {data['metadata']['computation_time']}s")
    else:
        print(f"✗ Error: {response.status_code}")
        print(f"  {response.text}")
except Exception as e:
    print(f"✗ Exception: {e}")
