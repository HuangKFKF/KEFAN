#!/usr/bin/env python
"""
Check task details
"""
import requests
import json

BASE_URL = "http://localhost:8001"

# List all tasks
response = requests.get(f"{BASE_URL}/api/v1/training/")
if response.status_code == 200:
    tasks = response.json()["tasks"]
    print(f"Found {len(tasks)} task(s):\n")
    
    for task in tasks:
        print("=" * 60)
        print(json.dumps(task, indent=2))
        print("=" * 60)
        
        # Try to get results if completed
        if task["status"] == "completed":
            task_id = task["task_id"]
            print(f"\nFetching results for task {task_id}...")
            result_response = requests.get(f"{BASE_URL}/api/v1/training/{task_id}/results")
            if result_response.status_code == 200:
                results = result_response.json()
                print(f"Results keys: {list(results.keys())}")
                if "epochs" in results:
                    print(f"Epochs: {results['epochs']}")
                if "embeddings" in results:
                    print(f"Embeddings count: {len(results['embeddings'])}")
                if "background_images" in results:
                    print(f"Background images count: {len(results['background_images'])}")
            else:
                print(f"Failed to get results: {result_response.status_code}")
else:
    print(f"Failed to list tasks: {response.status_code}")
