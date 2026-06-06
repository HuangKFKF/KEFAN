"""
Quick test to verify training can be started
"""
import requests
import json
from pathlib import Path

BASE_URL = "http://localhost:8001"

def test_training_start():
    """Test if training can be started"""
    
    # Find training_dynamic path
    project_root = Path(__file__).parent.parent
    training_dynamic_path = project_root / "training_dynamic"
    
    if not training_dynamic_path.exists():
        print(f"Error: training_dynamic not found at {training_dynamic_path}")
        return
    
    print(f"Using training_dynamic at: {training_dynamic_path}")
    
    # Prepare request
    request_data = {
        "dataset_path": str(training_dynamic_path),
        "training_mode": "timevis",
        "config": {
            "epochs": 3,
            "training_mode": "timevis"
        }
    }
    
    print(f"\nSending request to: {BASE_URL}/api/v1/training/start")
    print(f"Payload:")
    print(json.dumps(request_data, indent=2))
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/v1/training/start",
            json=request_data,
            timeout=10
        )
        
        print(f"\nResponse Status: {response.status_code}")
        print(f"Response Body:")
        print(json.dumps(response.json(), indent=2))
        
        if response.status_code == 200:
            print("\n✓ Training started successfully!")
            task_id = response.json()["task_id"]
            print(f"Task ID: {task_id}")
            print(f"\nYou can check status with:")
            print(f"  GET {BASE_URL}/api/v1/training/{task_id}")
        else:
            print("\n✗ Failed to start training")
    
    except Exception as e:
        print(f"\n✗ Error: {e}")


if __name__ == "__main__":
    test_training_start()
