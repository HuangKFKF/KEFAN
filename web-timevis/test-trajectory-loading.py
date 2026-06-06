#!/usr/bin/env python3
"""Test trajectory loading for the new task"""
import numpy as np
import os

# Convert WSL path to Windows path
training_path_wsl = "/mnt/d/training-visualizer-main/training_dynamic"
training_path = training_path_wsl.replace("/mnt/d/", "D:/").replace("/", "\\")

print(f"WSL path: {training_path_wsl}")
print(f"Windows path: {training_path}")

trajectory_path = os.path.join(training_path, "trajectory_embeddings.npy")

print(f"\nChecking trajectory file: {trajectory_path}")
print(f"File exists: {os.path.exists(trajectory_path)}")

if os.path.exists(trajectory_path):
    trajectories = np.load(trajectory_path)
    print(f"Trajectory shape: {trajectories.shape}")
    print(f"Trajectory dtype: {trajectories.dtype}")
    print(f"First sample, first epoch: {trajectories[0, 0, :]}")
else:
    print("Trajectory file not found!")
    
# Check if embeddings exist for each epoch
for epoch in [1, 2, 3]:
    embedding_path = os.path.join(training_path, "Model", f"Epoch_{epoch}", "embedding.npy")
    print(f"\nEpoch {epoch} embedding: {embedding_path}")
    print(f"  Exists: {os.path.exists(embedding_path)}")
    if os.path.exists(embedding_path):
        emb = np.load(embedding_path)
        print(f"  Shape: {emb.shape}")
