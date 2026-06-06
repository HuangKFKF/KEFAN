"""
Test script for data caching
"""
import sys
import os
import time

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(__file__))

# Add Model directory to path for model import
model_dir = "../../training_dynamic/Model"
if model_dir not in sys.path:
    sys.path.insert(0, model_dir)

from app.services.data_generator import (
    generate_trajectory_embeddings,
    generate_uncertainties
)
from app.services.data_cache import get_cache, clear_cache, get_cache_stats

def test_cache():
    """Test data caching"""
    training_path = "../../training_dynamic"
    task_id = "test_task_123"
    epochs = [1, 2, 3]
    epoch = 3
    
    print("=" * 60)
    print("Testing Data Cache")
    print("=" * 60)
    
    # Clear cache before testing
    clear_cache()
    print("\n✓ Cache cleared")
    
    # Test 1: Generate trajectory embeddings (cache miss)
    print("\n1. First trajectory generation (cache miss)...")
    start_time = time.time()
    trajectories1 = generate_trajectory_embeddings(
        training_path,
        epochs,
        task_id=task_id,
        use_cache=True
    )
    time1 = time.time() - start_time
    print(f"   Time: {time1:.3f}s")
    print(f"   Shape: {trajectories1.shape}")
    
    # Test 2: Generate trajectory embeddings again (cache hit)
    print("\n2. Second trajectory generation (cache hit)...")
    start_time = time.time()
    trajectories2 = generate_trajectory_embeddings(
        training_path,
        epochs,
        task_id=task_id,
        use_cache=True
    )
    time2 = time.time() - start_time
    print(f"   Time: {time2:.3f}s")
    print(f"   Shape: {trajectories2.shape}")
    print(f"   Speedup: {time1/time2:.1f}x")
    
    # Verify data is the same
    import numpy as np
    if np.array_equal(trajectories1, trajectories2):
        print("   ✓ Data integrity verified!")
    else:
        print("   ✗ Data mismatch!")
        return False
    
    # Test 3: Generate uncertainties (cache miss)
    print("\n3. First uncertainty generation (cache miss)...")
    try:
        from model import resnet18
        model_class = resnet18
    except:
        model_class = None
    
    start_time = time.time()
    uncertainties1 = generate_uncertainties(
        training_path,
        epoch,
        model_class=model_class,
        task_id=task_id,
        use_cache=True
    )
    time3 = time.time() - start_time
    print(f"   Time: {time3:.3f}s")
    print(f"   Shape: {uncertainties1.shape}")
    
    # Test 4: Generate uncertainties again (cache hit)
    print("\n4. Second uncertainty generation (cache hit)...")
    start_time = time.time()
    uncertainties2 = generate_uncertainties(
        training_path,
        epoch,
        model_class=model_class,
        task_id=task_id,
        use_cache=True
    )
    time4 = time.time() - start_time
    print(f"   Time: {time4:.3f}s")
    print(f"   Shape: {uncertainties2.shape}")
    print(f"   Speedup: {time3/time4:.1f}x")
    
    # Verify data is the same
    if np.array_equal(uncertainties1, uncertainties2):
        print("   ✓ Data integrity verified!")
    else:
        print("   ✗ Data mismatch!")
        return False
    
    # Test 5: Check cache statistics
    print("\n5. Cache statistics...")
    stats = get_cache_stats()
    print(f"   Trajectory cache:")
    print(f"     - Hits: {stats['trajectory']['hits']}")
    print(f"     - Misses: {stats['trajectory']['misses']}")
    print(f"     - Hit rate: {stats['trajectory']['hit_rate']:.1%}")
    print(f"     - Cache size: {stats['trajectory']['cache_size']}")
    print(f"   Uncertainty cache:")
    print(f"     - Hits: {stats['uncertainty']['hits']}")
    print(f"     - Misses: {stats['uncertainty']['misses']}")
    print(f"     - Hit rate: {stats['uncertainty']['hit_rate']:.1%}")
    print(f"     - Cache size: {stats['uncertainty']['cache_size']}")
    
    # Test 6: Test cache with different task_id (cache miss)
    print("\n6. Different task_id (cache miss)...")
    start_time = time.time()
    trajectories3 = generate_trajectory_embeddings(
        training_path,
        epochs,
        task_id="different_task",
        use_cache=True
    )
    time5 = time.time() - start_time
    print(f"   Time: {time5:.3f}s")
    
    # Test 7: Test without cache
    print("\n7. Without cache...")
    start_time = time.time()
    trajectories4 = generate_trajectory_embeddings(
        training_path,
        epochs,
        task_id=task_id,
        use_cache=False
    )
    time6 = time.time() - start_time
    print(f"   Time: {time6:.3f}s")
    
    # Final statistics
    print("\n8. Final cache statistics...")
    stats = get_cache_stats()
    print(f"   Trajectory cache:")
    print(f"     - Total requests: {stats['trajectory']['total']}")
    print(f"     - Hit rate: {stats['trajectory']['hit_rate']:.1%}")
    print(f"     - Cache size: {stats['trajectory']['cache_size']}")
    print(f"   Uncertainty cache:")
    print(f"     - Total requests: {stats['uncertainty']['total']}")
    print(f"     - Hit rate: {stats['uncertainty']['hit_rate']:.1%}")
    print(f"     - Cache size: {stats['uncertainty']['cache_size']}")
    
    print("\n" + "=" * 60)
    print("✓ All cache tests passed!")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    try:
        success = test_cache()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
