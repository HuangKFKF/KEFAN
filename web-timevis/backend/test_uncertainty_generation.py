"""
Test script for uncertainty generation
"""
import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(__file__))

# Add Model directory to path for model import
model_dir = "../../training_dynamic/Model"
if model_dir not in sys.path:
    sys.path.insert(0, model_dir)

from app.services.data_generator import (
    generate_uncertainties,
    load_uncertainties
)

def test_uncertainty_generation():
    """Test uncertainty generation"""
    training_path = "../../training_dynamic"
    epoch = 3
    
    print("=" * 60)
    print("Testing Uncertainty Generation")
    print("=" * 60)
    
    # Test 1: Import model
    print("\n1. Importing model...")
    try:
        from model import resnet18
        model_class = resnet18
        print("   ✓ Model imported successfully")
    except Exception as e:
        print(f"   ✗ Could not import model: {e}")
        print("   Trying to generate without model class...")
        model_class = None
    
    # Test 2: Generate uncertainties
    print(f"\n2. Generating uncertainties for epoch {epoch}...")
    output_path = os.path.join(
        training_path,
        "Model",
        f"Epoch_{epoch}",
        "uncertainties.npy"
    )
    
    try:
        uncertainties = generate_uncertainties(
            training_path,
            epoch,
            model_class=model_class,
            device="cpu",
            output_path=output_path
        )
        print(f"   Generated shape: {uncertainties.shape}")
        print(f"   Min: {uncertainties.min():.4f}")
        print(f"   Max: {uncertainties.max():.4f}")
        print(f"   Mean: {uncertainties.mean():.4f}")
        print(f"   Std: {uncertainties.std():.4f}")
    except Exception as e:
        print(f"   ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 3: Load uncertainties
    print("\n3. Loading uncertainties...")
    try:
        loaded_uncertainties = load_uncertainties(training_path, epoch)
        print(f"   Loaded shape: {loaded_uncertainties.shape}")
    except Exception as e:
        print(f"   ✗ Error: {e}")
        return False
    
    # Test 4: Verify data integrity
    print("\n4. Verifying data integrity...")
    import numpy as np
    if np.allclose(uncertainties, loaded_uncertainties):
        print("   ✓ Data integrity verified!")
    else:
        print("   ✗ Data mismatch!")
        return False
    
    # Test 5: Check uncertainty properties
    print("\n5. Checking uncertainty properties...")
    print(f"   Range: [{uncertainties.min():.4f}, {uncertainties.max():.4f}]")
    print(f"   Expected range: [0.0, 1.0]")
    
    if uncertainties.min() >= 0.0 and uncertainties.max() <= 1.0:
        print("   ✓ Uncertainty values in valid range!")
    else:
        print("   ✗ Uncertainty values out of range!")
        return False
    
    # Test 6: Check distribution
    print("\n6. Checking uncertainty distribution...")
    low_uncertainty = (uncertainties < 0.1).sum()
    medium_uncertainty = ((uncertainties >= 0.1) & (uncertainties < 0.5)).sum()
    high_uncertainty = (uncertainties >= 0.5).sum()
    
    print(f"   Low uncertainty (<0.1): {low_uncertainty} ({low_uncertainty/len(uncertainties)*100:.1f}%)")
    print(f"   Medium uncertainty (0.1-0.5): {medium_uncertainty} ({medium_uncertainty/len(uncertainties)*100:.1f}%)")
    print(f"   High uncertainty (>=0.5): {high_uncertainty} ({high_uncertainty/len(uncertainties)*100:.1f}%)")
    
    print("\n" + "=" * 60)
    print("✓ All tests passed!")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    try:
        success = test_uncertainty_generation()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
