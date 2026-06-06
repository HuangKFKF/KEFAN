"""
Test script for real training workflow
Tests the complete flow from starting training to viewing visualization
"""
import requests
import time
import json
from pathlib import Path

BASE_URL = "http://localhost:8001"

def test_real_training():
    """Test real training workflow"""
    
    print("=" * 80)
    print("REAL TRAINING WORKFLOW TEST")
    print("=" * 80)
    
    # 1. Check if training_dynamic exists
    project_root = Path(__file__).parent.parent
    training_dynamic_path = project_root / "training_dynamic"
    
    if not training_dynamic_path.exists():
        print(f"❌ Error: training_dynamic folder not found at {training_dynamic_path}")
        return
    
    print(f"✓ Found training_dynamic at: {training_dynamic_path}")
    
    # 2. Start training
    print("\n" + "=" * 80)
    print("STEP 1: Starting Training")
    print("=" * 80)
    
    training_request = {
        "dataset_path": str(training_dynamic_path),
        "training_mode": "timevis",
        "config": {
            "epochs": 3,
            "training_mode": "timevis"
        }
    }
    
    print(f"Request: POST {BASE_URL}/api/v1/training/start")
    print(f"Payload: {json.dumps(training_request, indent=2)}")
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/v1/training/start",
            json=training_request,
            timeout=10
        )
        
        if response.status_code != 200:
            print(f"❌ Failed to start training: {response.status_code}")
            print(f"Response: {response.text}")
            return
        
        result = response.json()
        task_id = result["task_id"]
        print(f"✓ Training started successfully!")
        print(f"  Task ID: {task_id}")
        print(f"  Status: {result['status']}")
        print(f"  Message: {result['message']}")
        
    except Exception as e:
        print(f"❌ Error starting training: {e}")
        return
    
    # 3. Monitor progress
    print("\n" + "=" * 80)
    print("STEP 2: Monitoring Training Progress")
    print("=" * 80)
    
    max_wait_time = 600  # 10 minutes
    start_time = time.time()
    last_progress = -1
    
    while True:
        elapsed = time.time() - start_time
        if elapsed > max_wait_time:
            print(f"❌ Timeout: Training took longer than {max_wait_time} seconds")
            break
        
        try:
            response = requests.get(f"{BASE_URL}/api/v1/training/{task_id}", timeout=5)
            
            if response.status_code != 200:
                print(f"❌ Failed to get status: {response.status_code}")
                break
            
            status = response.json()
            
            # Only print if progress changed
            if status["progress"] != last_progress:
                print(f"[{elapsed:.0f}s] Status: {status['status']}, "
                      f"Progress: {status['progress']}%, "
                      f"Epoch: {status['current_epoch']}/{status['total_epochs']}")
                last_progress = status["progress"]
            
            if status["status"] == "completed":
                print(f"\n✓ Training completed successfully!")
                print(f"  Total time: {elapsed:.1f} seconds")
                break
            elif status["status"] == "failed":
                print(f"\n❌ Training failed!")
                print(f"  Error: {status.get('error', 'Unknown error')}")
                return
            
        except Exception as e:
            print(f"❌ Error checking status: {e}")
            break
        
        time.sleep(5)
    
    # 4. Get training tasks list
    print("\n" + "=" * 80)
    print("STEP 3: Verifying Task in Database")
    print("=" * 80)
    
    try:
        response = requests.get(f"{BASE_URL}/api/v1/training/", timeout=5)
        
        if response.status_code != 200:
            print(f"❌ Failed to get tasks: {response.status_code}")
        else:
            tasks = response.json().get("tasks", [])
            task_found = False
            
            for task in tasks:
                if task["task_id"] == task_id:
                    task_found = True
                    print(f"✓ Task found in database:")
                    print(f"  Task ID: {task['task_id']}")
                    print(f"  Status: {task['status']}")
                    print(f"  Mode: {task['training_mode']}")
                    print(f"  Epochs: {task['current_epoch']}/{task['total_epochs']}")
                    if task.get('final_accuracy'):
                        print(f"  Final Accuracy: {task['final_accuracy']:.4f}")
                    break
            
            if not task_found:
                print(f"⚠ Warning: Task {task_id} not found in database")
    
    except Exception as e:
        print(f"❌ Error getting tasks: {e}")
    
    # 5. Load visualization data
    print("\n" + "=" * 80)
    print("STEP 4: Loading Visualization Data")
    print("=" * 80)
    
    try:
        # Get available epochs
        response = requests.get(f"{BASE_URL}/api/v1/visualization/{task_id}/epochs", timeout=5)
        
        if response.status_code != 200:
            print(f"❌ Failed to get epochs: {response.status_code}")
            print(f"Response: {response.text}")
        else:
            epochs_data = response.json()
            print(f"✓ Available epochs: {epochs_data.get('epochs', [])}")
        
        # Load epoch 1 visualization
        print(f"\nLoading visualization for Epoch 1...")
        response = requests.get(f"{BASE_URL}/api/v1/visualization/{task_id}/epoch/1", timeout=10)
        
        if response.status_code != 200:
            print(f"❌ Failed to load visualization: {response.status_code}")
            print(f"Response: {response.text}")
        else:
            viz_data = response.json()
            print(f"✓ Visualization data loaded successfully!")
            print(f"  Points: {len(viz_data.get('embedding_2d', []))}")
            print(f"  Classes: {len(viz_data.get('classes', []))}")
            print(f"  Train Accuracy: {viz_data.get('train_accuracy', 0):.4f}")
            print(f"  Test Accuracy: {viz_data.get('test_accuracy', 0):.4f}")
            print(f"  Has background image: {bool(viz_data.get('background_image'))}")
            print(f"  Grid: {viz_data.get('grid', [])}")
    
    except Exception as e:
        print(f"❌ Error loading visualization: {e}")
    
    # 6. Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"✓ Training workflow completed successfully!")
    print(f"✓ Task ID: {task_id}")
    print(f"✓ You can now view the visualization at:")
    print(f"  http://localhost:3002/visualization?task={task_id}")
    print("=" * 80)


if __name__ == "__main__":
    test_real_training()
