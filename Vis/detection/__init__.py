"""
Detection module for object detection visualization
"""

from .feature_extractor import DetectionFeatureExtractor
from .data_loader import COCODetectionDataset
from .timevis_adapter import TimeVisDetectionAdapter

__all__ = [
    'DetectionFeatureExtractor',
    'COCODetectionDataset',
    'TimeVisDetectionAdapter'
]
