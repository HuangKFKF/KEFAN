"""
Test script for trajectory embeddings generation
"""
import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from app.services.data_generator import (
    generate_trajectory_embeddings,
    get_train_num,
    get_available_epochs,
    load_trajectory_embeddings
)

def test_trajectory_generation():
    """Test trajectory embeddings generation"""
    training_path = "../../training_dynamic"
    
    print("=" * 60)
    print("Testing Trajectory Embeddings Generation")
    print("=" * 60)
    
    # Test 1: Get available epochs
    print("\n1. Getting available epochs...")
    epochs = get_available_epochs(training_path)
    print(f"   Available epochs: {epochs}")
    
    # Test 2: Get training sample count
    print("\n2. Getting training sample count...")
    train_num = get_train_num(training_path)
    print(f"   Training samples: {train_num}")
    
    # Test 3: Generate trajectory embeddings
    print("\n3. Generating trajectory embeddings...")
    output_path = os.path.join(training_path, "trajectory_embeddings.npy")
    trajectories = generate_trajectory_embeddings(
        training_path,
        epochs,
        output_path
    )
    print(f"   Generated shape: {trajectories.shape}")
    print(f"   Expected shape: ({train_num}, {len(epochs)}, 2)")
    
    # Test 4: Load trajectory embeddings
    print("\n4. Loading trajectory embeddings...")
    loaded_trajectories = load_trajectory_embeddings(training_path)
    print(f"   Loaded shape: {loaded_trajectories.shape}")
    
    # Test 5: Verify data integrity
    print("\n5. Verifying data integrity...")
    import numpy as np
    if np.allclose(trajectories, loaded_trajectories):
        print("   ✓ Data integrity verified!")
    else:
        print("   ✗ Data mismatch!")
        return False
    
    # Test 6: Check trajectory properties
    print("\n6. Checking trajectory properties...")
    print(f"   Min value: {trajectories.min():.4f}")
    print(f"   Max value: {trajectories.max():.4f}")
    print(f"   Mean value: {trajectories.mean():.4f}")
    print(f"   Std value: {trajectories.std():.4f}")
    
    # Test 7: Compute velocity and acceleration
    print("\n7. Computing velocity and acceleration...")
    v = trajectories[:, 1:, :] - trajectories[:, :-1, :]
    a = v[:, 1:, :] - v[:, :-1, :]
    print(f"   Velocity shape: {v.shape}")
    print(f"   Acceleration shape: {a.shape}")
    print(f"   Velocity mean: {v.mean():.4f}")
    print(f"   Acceleration mean: {a.mean():.4f}")
    
    print("\n" + "=" * 60)
    print("✓ All tests passed!")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    try:
        success = test_trajectory_generation()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
