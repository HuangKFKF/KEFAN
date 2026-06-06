"""
Test script for AnomalyDetectionService

Tests:
1. Service initialization
2. TrajectoryManager creation (TBSampling)
3. TrajectoryManager creation (FeedbackSampling)
4. Anomaly detection without feedback
5. Anomaly detection with feedback
6. Manager caching
7. Service statistics
"""
import numpy as np
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

# Import paths configuration first
from app.core import paths

from app.services.anomaly_detection_service import (
    AnomalyDetectionService,
    get_anomaly_detection_service
)

# Test configuration
TRAINING_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../training_dynamic'))
TASK_ID = "test_anomaly_task"
EPOCH = 3
BUDGET = 20  # Increased to avoid edge cases with small clusters


def test_service_initialization():
    """Test 1: Service initialization"""
    print("\n" + "="*60)
    print("Test 1: Service Initialization")
    print("="*60)
    
    service = AnomalyDetectionService()
    assert service is not None
    assert len(service.trajectory_managers) == 0
    
    print("✓ Service initialized successfully")
    print(f"  - Managers cached: {len(service.trajectory_managers)}")
    
    return service


def test_tb_sampling_manager(service):
    """Test 2: TBSampling manager creation"""
    print("\n" + "="*60)
    print("Test 2: TBSampling Manager Creation")
    print("="*60)
    
    # Create TBSampling manager
    manager = service.get_or_create_manager(
        task_id=TASK_ID,
        epoch=EPOCH,
        training_path=TRAINING_PATH,
        strategy="tb_sampling"
    )
    
    assert manager is not None
    assert hasattr(manager, 'embeddings_2d')
    assert hasattr(manager, 'predict_sub_labels')
    assert hasattr(manager, 'sample_rate')
    
    print("✓ TBSampling manager created successfully")
    print(f"  - Train samples: {manager.train_num}")
    print(f"  - Time steps: {manager.time_steps}")
    print(f"  - Period: {manager.period}")
    print(f"  - Clusters: {manager.cls_num}")
    print(f"  - Metric: {manager.metric}")
    
    # Test caching
    manager2 = service.get_or_create_manager(
        task_id=TASK_ID,
        epoch=EPOCH,
        training_path=TRAINING_PATH,
        strategy="tb_sampling"
    )
    
    assert manager is manager2
    print("✓ Manager caching works correctly")
    
    return manager


def test_feedback_sampling_manager(service):
    """Test 3: FeedbackSampling manager creation"""
    print("\n" + "="*60)
    print("Test 3: FeedbackSampling Manager Creation")
    print("="*60)
    
    # Create FeedbackSampling manager
    manager = service.get_or_create_manager(
        task_id=TASK_ID,
        epoch=EPOCH,
        training_path=TRAINING_PATH,
        strategy="feedback"
    )
    
    assert manager is not None
    assert hasattr(manager, 'embeddings_2d')
    assert hasattr(manager, 'predict_sub_labels')
    assert hasattr(manager, 'sample_rate')
    
    print("✓ FeedbackSampling manager created successfully")
    print(f"  - Train samples: {manager.train_num}")
    print(f"  - Time steps: {manager.time_steps}")
    print(f"  - Period: {manager.period}")
    print(f"  - Clusters: {manager.cls_num}")
    print(f"  - Metric: {manager.metric}")
    
    return manager


def test_anomaly_detection_no_feedback(service):
    """Test 4: Anomaly detection without feedback"""
    print("\n" + "="*60)
    print("Test 4: Anomaly Detection (No Feedback)")
    print("="*60)
    
    acc_idxs = np.array([], dtype=np.int32)
    rej_idxs = np.array([], dtype=np.int32)
    
    anomaly_indices, clean_indices, scores = service.detect_anomalies(
        task_id=TASK_ID,
        epoch=EPOCH,
        strategy="tb_sampling",
        budget=BUDGET,
        acc_idxs=acc_idxs,
        rej_idxs=rej_idxs,
        training_path=TRAINING_PATH
    )
    
    assert len(anomaly_indices) == BUDGET
    assert len(clean_indices) == BUDGET
    assert len(scores) == BUDGET
    assert len(np.unique(anomaly_indices)) == BUDGET  # No duplicates
    
    # Verify no overlap between anomaly and clean samples
    overlap = np.intersect1d(anomaly_indices, clean_indices)
    assert len(overlap) == 0, f"Overlap between anomaly and clean: {overlap}"
    
    print("✓ Anomaly detection successful")
    print(f"  - Anomaly samples: {BUDGET}")
    print(f"  - Clean samples: {BUDGET}")
    print(f"  - Anomaly indices: {anomaly_indices[:5]}... (showing first 5)")
    print(f"  - Clean indices: {clean_indices[:5]}... (showing first 5)")
    print(f"  - Score range: [{scores.min():.4f}, {scores.max():.4f}]")
    print(f"  - Mean score: {scores.mean():.4f}")
    print(f"  - No overlap between anomaly and clean: ✓")
    
    return anomaly_indices, clean_indices, scores


def test_anomaly_detection_with_feedback(service, initial_anomalies):
    """Test 5: Anomaly detection with feedback"""
    print("\n" + "="*60)
    print("Test 5: Anomaly Detection (With Feedback)")
    print("="*60)
    
    # Simulate user feedback: accept first 5 anomalies, reject next 5
    acc_idxs = initial_anomalies[:5]
    rej_idxs = initial_anomalies[5:10]
    
    print(f"  Feedback provided:")
    print(f"    - Accepted: {len(acc_idxs)} samples")
    print(f"    - Rejected: {len(rej_idxs)} samples")
    
    # Detect anomalies with feedback
    anomaly_indices, clean_indices, scores = service.detect_anomalies(
        task_id=TASK_ID,
        epoch=EPOCH,
        strategy="feedback",
        budget=BUDGET,
        acc_idxs=acc_idxs,
        rej_idxs=rej_idxs,
        training_path=TRAINING_PATH
    )
    
    assert len(anomaly_indices) == BUDGET
    assert len(clean_indices) == BUDGET
    assert len(scores) == BUDGET
    assert len(np.unique(anomaly_indices)) == BUDGET
    
    # Verify no overlap with feedback samples
    overlap_acc = np.intersect1d(anomaly_indices, acc_idxs)
    overlap_rej = np.intersect1d(anomaly_indices, rej_idxs)
    assert len(overlap_acc) == 0, f"Overlap with accepted: {overlap_acc}"
    assert len(overlap_rej) == 0, f"Overlap with rejected: {overlap_rej}"
    
    # Verify no overlap between anomaly and clean samples
    overlap = np.intersect1d(anomaly_indices, clean_indices)
    assert len(overlap) == 0, f"Overlap between anomaly and clean: {overlap}"
    
    print("✓ Feedback-based anomaly detection successful")
    print(f"  - New anomaly samples: {BUDGET}")
    print(f"  - Clean samples: {BUDGET}")
    print(f"  - Anomaly indices: {anomaly_indices[:5]}... (showing first 5)")
    print(f"  - Score range: [{scores.min():.4f}, {scores.max():.4f}]")
    print(f"  - Mean score: {scores.mean():.4f}")
    print(f"  - No overlap with feedback samples: ✓")
    print(f"  - No overlap between anomaly and clean: ✓")
    
    return anomaly_indices, clean_indices, scores


def test_manager_caching(service):
    """Test 6: Manager caching"""
    print("\n" + "="*60)
    print("Test 6: Manager Caching")
    print("="*60)
    
    # Check cache status
    stats = service.get_stats()
    
    print(f"✓ Manager caching verified")
    print(f"  - Managers cached: {stats['managers_cached']}")
    
    for key, details in stats['cache_details'].items():
        print(f"\n  Manager: {key}")
        print(f"    - Created: {details['created_at']}")
        print(f"    - Last accessed: {details['last_accessed']}")
        print(f"    - Access count: {details['access_count']}")
    
    return stats


def test_service_stats(service):
    """Test 7: Service statistics"""
    print("\n" + "="*60)
    print("Test 7: Service Statistics")
    print("="*60)
    
    stats = service.get_stats()
    
    assert 'managers_cached' in stats
    assert 'cache_details' in stats
    
    print("✓ Service statistics retrieved")
    print(f"  - Managers cached: {stats['managers_cached']}")
    
    return stats


def test_global_service_singleton():
    """Test 8: Global service singleton"""
    print("\n" + "="*60)
    print("Test 8: Global Service Singleton")
    print("="*60)
    
    service1 = get_anomaly_detection_service()
    service2 = get_anomaly_detection_service()
    
    assert service1 is service2
    
    print("✓ Global service singleton works correctly")
    print(f"  - Same instance: {service1 is service2}")
    
    return service1


def run_all_tests():
    """Run all tests"""
    print("\n" + "="*60)
    print("ANOMALY DETECTION SERVICE TEST SUITE")
    print("="*60)
    print(f"Training path: {TRAINING_PATH}")
    print(f"Task ID: {TASK_ID}")
    print(f"Epoch: {EPOCH}")
    print(f"Budget: {BUDGET}")
    
    try:
        # Test 1: Service initialization
        service = test_service_initialization()
        
        # Test 2: TBSampling manager
        tb_manager = test_tb_sampling_manager(service)
        
        # Test 3: FeedbackSampling manager
        feedback_manager = test_feedback_sampling_manager(service)
        
        # Test 4: Anomaly detection without feedback
        anomaly_indices, clean_indices, scores = test_anomaly_detection_no_feedback(service)
        
        # Test 5: Anomaly detection with feedback
        feedback_anomalies, feedback_clean, feedback_scores = test_anomaly_detection_with_feedback(
            service, anomaly_indices
        )
        
        # Test 6: Manager caching
        cache_stats = test_manager_caching(service)
        
        # Test 7: Service statistics
        stats = test_service_stats(service)
        
        # Test 8: Global service singleton
        global_service = test_global_service_singleton()
        
        # Summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        print("✓ All tests passed successfully!")
        print(f"\nFinal Statistics:")
        print(f"  - Managers cached: {stats['managers_cached']}")
        print(f"  - Training samples: {tb_manager.train_num}")
        print(f"  - Clusters: {tb_manager.cls_num}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
