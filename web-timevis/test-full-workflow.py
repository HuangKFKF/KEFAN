#!/usr/bin/env python
"""
Test the full workflow: upload -> train -> visualize
"""
import requests
import time
import json

BASE_URL = "http://localhost:8001"

def test_workflow():
    print("=" * 60)
    print("Testing Full Workflow")
    print("=" * 60)
    
    # 1. Check API health
    print("\n1. Checking API health...")
    response = requests.get(f"{BASE_URL}/health")
    if response.status_code == 200:
        print("   ✓ API is healthy")
    else:
        print(f"   ✗ API health check failed: {response.status_code}")
        return
    
    # 2. List datasets
    print("\n2. Listing datasets...")
    response = requests.get(f"{BASE_URL}/api/v1/datasets/list")
    if response.status_code == 200:
        datasets = response.json()["datasets"]
        print(f"   ✓ Found {len(datasets)} dataset(s)")
        for ds in datasets:
            print(f"     - {ds['filename']} ({ds['size']} bytes)")
    else:
        print(f"   ✗ Failed to list datasets: {response.status_code}")
        return
    
    # 3. Create a training task
    print("\n3. Creating training task...")
    task_config = {
        "dataset_path": "training_dynamic",
        "training_mode": "proxy",
        "config": {
            "epochs": 1,
            "batch_size": 2000,
            "learning_rate": 0.01
        }
    }
    
    response = requests.post(
        f"{BASE_URL}/api/v1/training/start",
        json=task_config
    )
    
    if response.status_code == 200:
        task = response.json()
        task_id = task["task_id"]
        print(f"   ✓ Task created: {task_id}")
        print(f"     Status: {task['status']}")
        print(f"     Message: {task['message']}")
        
        # 4. Monitor task progress
        print("\n4. Monitoring task progress...")
        max_wait = 300  # 5 minutes
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            response = requests.get(f"{BASE_URL}/api/v1/training/tasks/{task_id}")
            if response.status_code == 200:
                task_status = response.json()
                status = task_status["status"]
                progress = task_status.get("progress", 0)
                
                print(f"   Status: {status}, Progress: {progress}%", end="\r")
                
                if status == "completed":
                    print(f"\n   ✓ Task completed successfully!")
                    print(f"     Total epochs: {task_status.get('total_epochs', 'N/A')}")
                    print(f"     Result path: {task_status.get('result_path', 'N/A')}")
                    break
                elif status == "failed":
                    print(f"\n   ✗ Task failed: {task_status.get('error', 'Unknown error')}")
                    break
                
                time.sleep(2)
            else:
                print(f"\n   ✗ Failed to get task status: {response.status_code}")
                break
        else:
            print(f"\n   ⚠ Task did not complete within {max_wait} seconds")
        
        # 5. List all tasks
        print("\n5. Listing all tasks...")
        response = requests.get(f"{BASE_URL}/api/v1/training/")
        if response.status_code == 200:
            tasks = response.json()["tasks"]
            print(f"   ✓ Found {len(tasks)} task(s)")
            for t in tasks:
                print(f"     - {t['task_id'][:8]}... ({t.get('mode', 'N/A')}, {t['status']})")
        
    else:
        print(f"   ✗ Failed to create task: {response.status_code}")
        print(f"     Response: {response.text}")
    
    print("\n" + "=" * 60)
    print("Test completed!")
    print("=" * 60)
    print("\n💡 You can now visit http://localhost:3000 to use the web interface")

if __name__ == "__main__":
    test_workflow()
