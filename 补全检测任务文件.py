"""
补全检测任务的缺失文件

用法:
    python 补全检测任务文件.py --dataset training_dynamic_detection_real
"""
import os
import sys
import argparse
import torch
import numpy as np
from PIL import Image
from pathlib import Path

def generate_sprites(dataset_path, output_dir, sprite_size=(32, 32)):
    """生成检测实例的缩略图"""
    print("\n" + "="*60)
    print("1. 生成 sprites/"