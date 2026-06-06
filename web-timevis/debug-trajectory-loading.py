#!/usr/bin/env python3
"""Debug trajectory loading issue"""
import sys
import os

# Add backend to path
sys.path.insert(0, 'web-timevis/backend')

from app.services.data_generator import get_available_epochs, generate_trajectory_embeddings
import numpy as np

# Test with converted Windows path
training_path = "D:\\training-visualizer-main\\training_dynamic"

print(f"Training path: {training_path}")
print(f"Path exists: {os.path.exists(training_path)}")
print()

# Test get_available_epochs
print("Testing get_available_epochs...")
try:
    epochs = get_available_epochs(training_path)
    print(f"✓ Found epochs: {epochs}")
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()
print()

# Test loading trajectory file
trajectory_path = os.path.join(training_path, "trajectory_embeddings.npy")
print(f"Trajectory file: {trajectory_path}")
print(f"File exists: {os.path.exists(trajectory_path)}")

if os.path.exists(trajectory_path):
    trajectories = np.load(trajectory_path)
    print(f"Trajectory shape: {trajectories.shape}")
    print(f"Trajectory dtype: {trajectories.dtype}")
    
    # Test slicing to epoch 1
    if len(epochs) > 0:
        sliced = trajectories[:, :1, :]
        print(f"Sliced to epoch 1: {sliced.shape}")
        print(f"Non-zero elements: {np.count_nonzero(sliced)}")
print()

# Test generate_trajectory_embeddings
print("Testing generate_trajectory_embeddings...")
try:
    if len(epochs) > 0:
        traj = generate_trajectory_embeddings(
            training_path,
            [epochs[0]],
            task_id="test",
            use_cache=False
        )
        print(f"✓ Generated trajectories: {traj.shape}")
        print(f"  Non-zero elements: {np.count_nonzero(traj)}")
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()
