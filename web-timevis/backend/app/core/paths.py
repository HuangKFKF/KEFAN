"""
Path configuration for importing original Vis modules
"""
import sys
import os
from pathlib import Path

# Get the project root directory (training-visualizer-main)
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent  # web-timevis/backend
PROJECT_ROOT = BACKEND_DIR.parent.parent  # training-visualizer-main

# Path to original Vis module
VIS_PATH = PROJECT_ROOT / "Vis"

# Add Vis path to sys.path if not already present
if str(VIS_PATH) not in sys.path:
    sys.path.insert(0, str(VIS_PATH))
    print(f"✓ Added Vis module path: {VIS_PATH}")

# Verify Vis module can be imported
try:
    from singleVis import trajectory_manager, active_sampling
    print("✓ Successfully imported singleVis.trajectory_manager")
    print("✓ Successfully imported singleVis.active_sampling")
    VIS_MODULE_AVAILABLE = True
except ImportError as e:
    print(f"✗ Failed to import Vis modules: {e}")
    VIS_MODULE_AVAILABLE = False

# Export paths
__all__ = [
    'PROJECT_ROOT',
    'VIS_PATH',
    'VIS_MODULE_AVAILABLE'
]
