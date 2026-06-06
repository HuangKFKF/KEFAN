"""
Test script for Recommendation API endpoints

Tests:
1. POST /api/v1/recommendation/suggest (interest_potential)
2. POST /api/v1/recommendation/suggest (random)
3. POST /api/v1/recommendation/suggest (uncertainty)
4. POST /api/v1/recommendation/feedback
5. POST /api/v1/recommendation/anomaly/detect (tb_sampling)
6. POST /api/v1/recommendation/anomaly/detect (feedback)
"""
import requests
import json
import sys

# API base URL
BASE_URL = "http://localhost:8001/api/v1"

# Test configuration
TASK_ID = "training_dynamic"  # Use existing task
EPOCH = 3
BUDGET = 10


def test_suggest_interest_potential():
    """Test 1: Suggest samples with interest_potential strategy"""
    print("\n" + "="*60)
    print("Test 1: Suggest Samples (Interest Potential)")
    print("="*60)
    
    url = f"{BASE_URL}/recommendation/suggest"
    payload = {
        "task_id": TASK_ID,
        "epoch": EPOCH,
        "strategy": "interest_potential",
        "budget": BUDGET,
        "accepted_indices": [],
        "rejected_indices": []
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Request successful")
        print(f"  - Suggested samples: {len(data['suggested_indices'])}")
        print(f"  - Sample indices: {data['suggested_indices'][:5]}... (first 5)")
        print(f"  - Score range: [{min(data['scores']):.4f}, {max(data['scores']):.4f}]")
        print(f"  - Session ID: {data['session_id']}")
        print(f"  - Computation time: {data['metadata']['computation_time']}s")
        return data
    else:
        print(f"✗ Request failed: {response.status_code}")
        print(f"  Error: {response.text}")
        return None


def test_suggest_random():
    """Test 2: Suggest samples with random strategy"""
    print("\n" + "="*60)
    print("Test 2: Suggest Samples (Random)")
    print("="*60)
    
    url = f"{BASE_URL}/recommendation/suggest"
    payload = {
        "task_id": TASK_ID,
        "epoch": EPOCH,
        "strategy": "random",
        "budget": BUDGET,
        "accepted_indices": [],
        "rejected_indices": []
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Request successful")
        print(f"  - Suggested samples: {len(data['suggested_indices'])}")
        print(f"  - Sample indices: {data['suggested_indices'][:5]}... (first 5)")
        print(f"  - All scores are 1.0: {all(s == 1.0 for s in data['scores'])}")
        print(f"  - Session ID: {data['session_id']}")
        return data
    else:
        print(f"✗ Request failed: {response.status_code}")
        print(f"  Error: {response.text}")
        return None


def test_suggest_uncertainty():
    """Test 3: Suggest samples with uncertainty strategy"""
    print("\n" + "="*60)
    print("Test 3: Suggest Samples (Uncertainty)")
    print("="*60)
    
    url = f"{BASE_URL}/recommendation/suggest"
    payload = {
        "task_id": TASK_ID,
        "epoch": EPOCH,
        "strategy": "uncertainty",
        "budget": BUDGET,
        "accepted_indices": [],
        "rejected_indices": []
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Request successful")
        print(f"  - Suggested samples: {len(data['suggested_indices'])}")
        print(f"  - Sample indices: {data['suggested_indices'][:5]}... (first 5)")
        print(f"  - Score range: [{min(data['scores']):.4f}, {max(data['scores']):.4f}]")
        print(f"  - Session ID: {data['session_id']}")
        return data
    else:
        print(f"✗ Request failed: {response.status_code}")
        print(f"  Error: {response.text}")
        return None


def test_submit_feedback(suggested_data):
    """Test 4: Submit user feedback"""
    print("\n" + "="*60)
    print("Test 4: Submit Feedback")
    print("="*60)
    
    if not suggested_data:
        print("✗ Skipping test (no suggested data)")
        return None
    
    url = f"{BASE_URL}/recommendation/feedback"
    
    # Accept first 5, reject next 5
    indices = suggested_data['suggested_indices']
    payload = {
        "task_id": TASK_ID,
        "epoch": EPOCH,
        "accepted_indices": indices[:5],
        "rejected_indices": indices[5:10] if len(indices) >= 10 else [],
        "session_id": suggested_data['session_id']
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Request successful")
        print(f"  - Status: {data['status']}")
        print(f"  - Message: {data['message']}")
        print(f"  - Feedback count: {data['feedback_count']}")
        return data
    else:
        print(f"✗ Request failed: {response.status_code}")
        print(f"  Error: {response.text}")
        return None


def test_detect_anomalies_tb():
    """Test 5: Detect anomalies with tb_sampling strategy"""
    print("\n" + "="*60)
    print("Test 5: Detect Anomalies (TB Sampling)")
    print("="*60)
    
    url = f"{BASE_URL}/recommendation/anomaly/detect"
    payload = {
        "task_id": TASK_ID,
        "epoch": EPOCH,
        "strategy": "tb_sampling",
        "budget": BUDGET,
        "accepted_indices": [],
        "rejected_indices": []
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Request successful")
        print(f"  - Anomaly samples: {len(data['anomaly_indices'])}")
        print(f"  - Clean samples: {len(data['clean_indices'])}")
        print(f"  - Anomaly indices: {data['anomaly_indices'][:5]}... (first 5)")
        print(f"  - Clean indices: {data['clean_indices'][:5]}... (first 5)")
        print(f"  - Score range: [{min(data['scores']):.4f}, {max(data['scores']):.4f}]")
        print(f"  - Computation time: {data['metadata']['computation_time']}s")
        return data
    else:
        print(f"✗ Request failed: {response.status_code}")
        print(f"  Error: {response.text}")
        return None


def test_detect_anomalies_feedback(anomaly_data):
    """Test 6: Detect anomalies with feedback strategy"""
    print("\n" + "="*60)
    print("Test 6: Detect Anomalies (Feedback)")
    print("="*60)
    
    if not anomaly_data:
        print("✗ Skipping test (no anomaly data)")
        return None
    
    url = f"{BASE_URL}/recommendation/anomaly/detect"
    
    # Use previous anomalies as feedback
    indices = anomaly_data['anomaly_indices']
    payload = {
        "task_id": TASK_ID,
        "epoch": EPOCH,
        "strategy": "feedback",
        "budget": BUDGET,
        "accepted_indices": indices[:5],
        "rejected_indices": indices[5:10] if len(indices) >= 10 else []
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        print("✓ Request successful")
        print(f"  - Anomaly samples: {len(data['anomaly_indices'])}")
        print(f"  - Clean samples: {len(data['clean_indices'])}")
        print(f"  - Anomaly indices: {data['anomaly_indices'][:5]}... (first 5)")
        print(f"  - Score range: [{min(data['scores']):.4f}, {max(data['scores']):.4f}]")
        return data
    else:
        print(f"✗ Request failed: {response.status_code}")
        print(f"  Error: {response.text}")
        return None


def run_all_tests():
    """Run all API tests"""
    print("\n" + "="*60)
    print("RECOMMENDATION API TEST SUITE")
    print("="*60)
    print(f"Base URL: {BASE_URL}")
    print(f"Task ID: {TASK_ID}")
    print(f"Epoch: {EPOCH}")
    print(f"Budget: {BUDGET}")
    
    try:
        # Test 1: Interest potential recommendation
        interest_data = test_suggest_interest_potential()
        
        # Test 2: Random recommendation
        random_data = test_suggest_random()
        
        # Test 3: Uncertainty recommendation
        uncertainty_data = test_suggest_uncertainty()
        
        # Test 4: Submit feedback
        feedback_data = test_submit_feedback(interest_data)
        
        # Test 5: TB sampling anomaly detection
        tb_anomaly_data = test_detect_anomalies_tb()
        
        # Test 6: Feedback anomaly detection
        feedback_anomaly_data = test_detect_anomalies_feedback(tb_anomaly_data)
        
        # Summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        
        tests_passed = sum([
            interest_data is not None,
            random_data is not None,
            uncertainty_data is not None,
            feedback_data is not None,
            tb_anomaly_data is not None,
            feedback_anomaly_data is not None
        ])
        
        print(f"Tests passed: {tests_passed}/6")
        
        if tests_passed == 6:
            print("✓ All tests passed successfully!")
            return True
        else:
            print("✗ Some tests failed")
            return False
        
    except Exception as e:
        print(f"\n✗ Test suite failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\nMake sure the backend server is running on http://localhost:8001")
    print("Press Enter to continue or Ctrl+C to cancel...")
    try:
        input()
    except KeyboardInterrupt:
        print("\nTest cancelled")
        sys.exit(0)
    
    success = run_all_tests()
    sys.exit(0 if success else 1)
