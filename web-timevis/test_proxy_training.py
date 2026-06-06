"""
Test proxy training directly
"""
import requests
import time
import json
from pathlib import Path

BASE_URL = "http://localhost:8001"

def test_proxy_training():
    """Test proxy training"""
    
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
        "training_mode": "proxy",
        "config": {
            "epochs": 1,  # Start with just 1 epoch for testing
            "training_mode": "proxy"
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
            
            # Monitor progress
            print("\nMonitoring progress...")
            for i in range(60):  # Check for up to 5 minutes
                time.sleep(5)
                
                status_response = requests.get(f"{BASE_URL}/api/v1/training/{task_id}")
                if status_response.status_code == 200:
                    status = status_response.json()
                    print(f"[{i*5}s] Status: {status['status']}, Progress: {status['progress']}%, Epoch: {status['current_epoch']}/{status['total_epochs']}")
                    
                    if status['status'] in ['completed', 'failed']:
                        print(f"\nTraining {status['status']}!")
                        if status['status'] == 'failed':
                            print(f"Error: {status.get('error', 'Unknown')}")
                        break
                else:
                    print(f"Failed to get status: {status_response.status_code}")
                    break
        else:
            print("\n✗ Failed to start training")
    
    except Exception as e:
        print(f"\n✗ Error: {e}")


if __name__ == "__main__":
    test_proxy_training()
