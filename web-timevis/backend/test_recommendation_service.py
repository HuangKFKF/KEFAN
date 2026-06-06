"""
Test script for RecommendationService

Tests:
1. Recommender initialization
2. Initial recommendation (no feedback)
3. Feedback-based recommendation
4. Random sampling strategy
5. Uncertainty sampling strategy
6. Recommender caching
7. Feedback recording
"""
import numpy as np
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

# Import paths configuration first to setup Vis module path
from app.core import paths

from app.services.recommendation_service import (
    RecommendationService,
    get_recommendation_service,
    FeedbackHistory
)

# Test configuration
TRAINING_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../training_dynamic'))
TASK_ID = "test_task"
EPOCH = 3
BUDGET = 10


def test_service_initialization():
    """Test 1: Service initialization"""
    print("\n" + "="*60)
    print("Test 1: Service Initialization")
    print("="*60)
    
    service = RecommendationService()
    assert service is not None
    assert len(service.recommenders) == 0
    assert len(service.feedback_history) == 0
    
    print("✓ Service initialized successfully")
    print(f"  - Recommenders cached: {len(service.recommenders)}")
    print(f"  - Feedback sessions: {len(service.feedback_history)}")
    
    return service


def test_recommender_creation(service):
    """Test 2: Recommender creation and caching"""
    print("\n" + "="*60)
    print("Test 2: Recommender Creation and Caching")
    print("="*60)
    
    # Create recommender
    recommender = service.get_or_create_recommender(
        task_id=TASK_ID,
        epoch=EPOCH,
        training_path=TRAINING_PATH
    )
    
    assert recommender is not None
    assert hasattr(recommender, 'uncertainty')
    assert hasattr(recommender, 'embeddings_2d')
    assert hasattr(recommender, 'predict_v_sub_labels')
    
    print("✓ Recommender created successfully")
    print(f"  - Train samples: {recommender.train_num}")
    print(f"  - Time steps: {recommender.time_steps}")
    print(f"  - Period: {recommender.period}")
    print(f"  - Clusters: {recommender.cls_num}")
    
    # Test caching
    recommender2 = service.get_or_create_recommender(
        task_id=TASK_ID,
        epoch=EPOCH,
        training_path=TRAINING_PATH
    )
    
    assert recommender is recommender2
    print("✓ Recommender caching works correctly")
    
    return recommender


def test_initial_recommendation(service):
    """Test 3: Initial recommendation (no feedback)"""
    print("\n" + "="*60)
    print("Test 3: Initial Recommendation (No Feedback)")
    print("="*60)
    
    acc_idxs = np.array([], dtype=np.int32)
    rej_idxs = np.array([], dtype=np.int32)
    
    indices, scores = service.suggest_samples(
        task_id=TASK_ID,
        epoch=EPOCH,
        strategy="interest_potential",
        budget=BUDGET,
        acc_idxs=acc_idxs,
        rej_idxs=rej_idxs,
        training_path=TRAINING_PATH
    )
    
    assert len(indices) == BUDGET
    assert len(scores) == BUDGET
    assert len(np.unique(indices)) == BUDGET  # No duplicates
    
    print("✓ Initial recommendation successful")
    print(f"  - Recommended samples: {BUDGET}")
    print(f"  - Sample indices: {indices[:5]}... (showing first 5)")
    print(f"  - Score range: [{scores.min():.4f}, {scores.max():.4f}]")
    print(f"  - Mean score: {scores.mean():.4f}")
    
    return indices, scores


def test_feedback_based_recommendation(service, initial_indices):
    """Test 4: Feedback-based recommendation"""
    print("\n" + "="*60)
    print("Test 4: Feedback-Based Recommendation")
    print("="*60)
    
    # Simulate user feedback: accept first 5, reject next 5
    acc_idxs = initial_indices[:5]
    rej_idxs = initial_indices[5:10]
    
    # Record feedback
    service.record_feedback(
        task_id=TASK_ID,
        epoch=EPOCH,
        acc_idxs=acc_idxs,
        rej_idxs=rej_idxs
    )
    
    print(f"✓ Feedback recorded")
    print(f"  - Accepted: {len(acc_idxs)} samples")
    print(f"  - Rejected: {len(rej_idxs)} samples")
    
    # Get new recommendations based on feedback
    indices, scores = service.suggest_samples(
        task_id=TASK_ID,
        epoch=EPOCH,
        strategy="interest_potential",
        budget=BUDGET,
        acc_idxs=acc_idxs,
        rej_idxs=rej_idxs,
        training_path=TRAINING_PATH
    )
    
    assert len(indices) == BUDGET
    assert len(scores) == BUDGET
    assert len(np.unique(indices)) == BUDGET
    
    # Verify no overlap with feedback samples
    overlap_acc = np.intersect1d(indices, acc_idxs)
    overlap_rej = np.intersect1d(indices, rej_idxs)
    assert len(overlap_acc) == 0, f"Overlap with accepted: {overlap_acc}"
    assert len(overlap_rej) == 0, f"Overlap with rejected: {overlap_rej}"
    
    print("✓ Feedback-based recommendation successful")
    print(f"  - New recommended samples: {BUDGET}")
    print(f"  - Sample indices: {indices[:5]}... (showing first 5)")
    print(f"  - Score range: [{scores.min():.4f}, {scores.max():.4f}]")
    print(f"  - Mean score: {scores.mean():.4f}")
    print(f"  - No overlap with feedback samples: ✓")
    
    return indices, scores


def test_random_sampling(service):
    """Test 5: Random sampling strategy"""
    print("\n" + "="*60)
    print("Test 5: Random Sampling Strategy")
    print("="*60)
    
    acc_idxs = np.array([], dtype=np.int32)
    rej_idxs = np.array([], dtype=np.int32)
    
    indices, scores = service.suggest_samples(
        task_id=TASK_ID,
        epoch=EPOCH,
        strategy="random",
        budget=BUDGET,
        acc_idxs=acc_idxs,
        rej_idxs=rej_idxs,
        training_path=TRAINING_PATH
    )
    
    assert len(indices) == BUDGET
    assert len(scores) == BUDGET
    assert len(np.unique(indices)) == BUDGET
    assert np.all(scores == 1.0)  # Random sampling has uniform scores
    
    print("✓ Random sampling successful")
    print(f"  - Recommended samples: {BUDGET}")
    print(f"  - Sample indices: {indices[:5]}... (showing first 5)")
    print(f"  - All scores are 1.0 (uniform): ✓")
    
    return indices, scores


def test_uncertainty_sampling(service):
    """Test 6: Uncertainty sampling strategy"""
    print("\n" + "="*60)
    print("Test 6: Uncertainty Sampling Strategy")
    print("="*60)
    
    acc_idxs = np.array([], dtype=np.int32)
    rej_idxs = np.array([], dtype=np.int32)
    
    indices, scores = service.suggest_samples(
        task_id=TASK_ID,
        epoch=EPOCH,
        strategy="uncertainty",
        budget=BUDGET,
        acc_idxs=acc_idxs,
        rej_idxs=rej_idxs,
        training_path=TRAINING_PATH
    )
    
    assert len(indices) == BUDGET
    assert len(scores) == BUDGET
    assert len(np.unique(indices)) == BUDGET
    
    # Verify scores are sorted in descending order (highest uncertainty first)
    assert np.all(scores[:-1] >= scores[1:]), "Scores should be in descending order"
    
    print("✓ Uncertainty sampling successful")
    print(f"  - Recommended samples: {BUDGET}")
    print(f"  - Sample indices: {indices[:5]}... (showing first 5)")
    print(f"  - Score range: [{scores.min():.4f}, {scores.max():.4f}]")
    print(f"  - Mean score: {scores.mean():.4f}")
    print(f"  - Scores in descending order: ✓")
    
    return indices, scores


def test_feedback_history(service):
    """Test 7: Feedback history management"""
    print("\n" + "="*60)
    print("Test 7: Feedback History Management")
    print("="*60)
    
    # Get feedback history
    history = service.get_feedback_history(TASK_ID, EPOCH)
    
    assert history is not None
    assert isinstance(history, FeedbackHistory)
    assert len(history.accepted_indices) > 0
    assert len(history.rejected_indices) > 0
    
    print("✓ Feedback history retrieved")
    print(f"  - Accepted samples: {len(history.accepted_indices)}")
    print(f"  - Rejected samples: {len(history.rejected_indices)}")
    print(f"  - Total queried: {len(history.get_all_queried())}")
    print(f"  - Timeline entries: {len(history.feedback_timeline)}")
    
    # Test feedback arrays
    acc_array = history.get_accepted_array()
    rej_array = history.get_rejected_array()
    
    assert len(acc_array) == len(history.accepted_indices)
    assert len(rej_array) == len(history.rejected_indices)
    
    print("✓ Feedback arrays generated correctly")
    
    return history


def test_service_stats(service):
    """Test 8: Service statistics"""
    print("\n" + "="*60)
    print("Test 8: Service Statistics")
    print("="*60)
    
    stats = service.get_stats()
    
    assert 'recommenders_cached' in stats
    assert 'feedback_sessions' in stats
    assert 'total_feedback_count' in stats
    
    print("✓ Service statistics retrieved")
    print(f"  - Recommenders cached: {stats['recommenders_cached']}")
    print(f"  - Feedback sessions: {stats['feedback_sessions']}")
    print(f"  - Total feedback count: {stats['total_feedback_count']}")
    
    return stats


def test_global_service_singleton():
    """Test 9: Global service singleton"""
    print("\n" + "="*60)
    print("Test 9: Global Service Singleton")
    print("="*60)
    
    service1 = get_recommendation_service()
    service2 = get_recommendation_service()
    
    assert service1 is service2
    
    print("✓ Global service singleton works correctly")
    print(f"  - Same instance: {service1 is service2}")
    
    return service1


def run_all_tests():
    """Run all tests"""
    print("\n" + "="*60)
    print("RECOMMENDATION SERVICE TEST SUITE")
    print("="*60)
    print(f"Training path: {TRAINING_PATH}")
    print(f"Task ID: {TASK_ID}")
    print(f"Epoch: {EPOCH}")
    print(f"Budget: {BUDGET}")
    
    try:
        # Test 1: Service initialization
        service = test_service_initialization()
        
        # Test 2: Recommender creation
        recommender = test_recommender_creation(service)
        
        # Test 3: Initial recommendation
        initial_indices, initial_scores = test_initial_recommendation(service)
        
        # Test 4: Feedback-based recommendation
        feedback_indices, feedback_scores = test_feedback_based_recommendation(
            service, initial_indices
        )
        
        # Test 5: Random sampling
        random_indices, random_scores = test_random_sampling(service)
        
        # Test 6: Uncertainty sampling
        uncertainty_indices, uncertainty_scores = test_uncertainty_sampling(service)
        
        # Test 7: Feedback history
        history = test_feedback_history(service)
        
        # Test 8: Service statistics
        stats = test_service_stats(service)
        
        # Test 9: Global service singleton
        global_service = test_global_service_singleton()
        
        # Summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        print("✓ All tests passed successfully!")
        print(f"\nFinal Statistics:")
        print(f"  - Recommenders cached: {stats['recommenders_cached']}")
        print(f"  - Feedback sessions: {stats['feedback_sessions']}")
        print(f"  - Total feedback count: {stats['total_feedback_count']}")
        print(f"  - Training samples: {recommender.train_num}")
        print(f"  - Clusters: {recommender.cls_num}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
