#!/usr/bin/env python3
"""
检查现有背景图的内容
"""

from pathlib import Path
import numpy as np
from PIL import Image

def check_background(epoch=34):
    """检查背景图"""
    
    epoch_dir = Path(f'/root/autodl-tmp/training_classification/Model/Epoch_{epoch}')
    bgimg_path = epoch_dir / 'bgimg.png'
    
    print(f"\n{'='*70}")
    print(f"Checking Background Image for Epoch {epoch}")
    print(f"{'='*70}\n")
    
    if not bgimg_path.exists():
        print(f"❌ Background image not found: {bgimg_path}")
        return
    
    # 加载图片
    img = Image.open(bgimg_path)
    img_array = np.array(img)
    
    print(f"Image path: {bgimg_path}")
    print(f"Image size: {img.size}")
    print(f"Image mode: {img.mode}")
    print(f"Array shape: {img_array.shape}")
    print(f"Array dtype: {img_array.dtype}\n")
    
    # 分析颜色分布
    if len(img_array.shape) == 3:
        # RGB 图像
        print("Color Analysis (RGB):")
        
        # 统计唯一颜色
        pixels = img_array.reshape(-1, 3)
        unique_colors = np.unique(pixels, axis=0)
        
        print(f"  Unique colors: {len(unique_colors)}")
        print(f"  Top 10 colors (RGB):")
        
        # 统计每种颜色的像素数
        color_counts = {}
        for color in unique_colors:
            mask = np.all(pixels == color, axis=1)
            count = mask.sum()
            color_counts[tuple(color)] = count
        
        # 排序
        sorted_colors = sorted(color_counts.items(), key=lambda x: x[1], reverse=True)
        
        for i, (color, count) in enumerate(sorted_colors[:10]):
            percentage = 100 * count / len(pixels)
            print(f"    {i+1}. RGB{color}: {count} pixels ({percentage:.2f}%)")
        
        # 检查是否是单色
        if len(unique_colors) == 1:
            print(f"\n⚠️  WARNING: Image is single color! RGB{tuple(unique_colors[0])}")
            print(f"  This indicates all grid points were predicted as the same class.")
            print(f"  Possible causes:")
            print(f"    1. Decoder output is not diverse enough")
            print(f"    2. Classifier is biased towards one class")
            print(f"    3. Training not converged yet")
        elif len(unique_colors) < 5:
            print(f"\n⚠️  WARNING: Very few colors ({len(unique_colors)}), may not show clear boundaries")
        else:
            print(f"\n✓ Image has {len(unique_colors)} colors, should show boundaries")
    
    elif len(img_array.shape) == 2:
        # 灰度图像
        print("Color Analysis (Grayscale):")
        unique_values = np.unique(img_array)
        print(f"  Unique values: {len(unique_values)}")
        print(f"  Value range: [{img_array.min()}, {img_array.max()}]")
        
        if len(unique_values) == 1:
            print(f"\n⚠️  WARNING: Image is single value! Value={unique_values[0]}")
    
    print(f"\n{'='*70}\n")


def check_multiple_epochs(epochs):
    """检查多个 epoch 的背景图"""
    print(f"\n{'='*70}")
    print(f"Checking Multiple Epochs")
    print(f"{'='*70}\n")
    
    results = []
    for epoch in epochs:
        epoch_dir = Path(f'/root/autodl-tmp/training_classification/Model/Epoch_{epoch}')
        bgimg_path = epoch_dir / 'bgimg.png'
        
        if not bgimg_path.exists():
            results.append((epoch, 0, "Not found"))
            continue
        
        try:
            img = Image.open(bgimg_path)
            img_array = np.array(img)
            
            if len(img_array.shape) == 3:
                pixels = img_array.reshape(-1, 3)
                unique_colors = np.unique(pixels, axis=0)
                num_colors = len(unique_colors)
                
                if num_colors == 1:
                    status = f"SINGLE COLOR: RGB{tuple(unique_colors[0])}"
                else:
                    status = "OK"
                
                results.append((epoch, num_colors, status))
            else:
                results.append((epoch, 0, "Grayscale"))
        except Exception as e:
            results.append((epoch, 0, f"Error: {e}"))
    
    # 打印结果
    print(f"{'Epoch':<10} {'Colors':<10} {'Status'}")
    print("-" * 70)
    for epoch, num_colors, status in results:
        print(f"{epoch:<10} {num_colors:<10} {status}")
    
    # 统计
    single_color_epochs = [e for e, n, s in results if n == 1]
    multi_color_epochs = [e for e, n, s in results if n > 1]
    
    print(f"\n{'='*70}")
    print(f"Summary:")
    print(f"  Single color epochs: {len(single_color_epochs)} - {single_color_epochs}")
    print(f"  Multi color epochs: {len(multi_color_epochs)} - {multi_color_epochs}")
    print(f"{'='*70}\n")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--epoch', type=int, default=None, help='Single epoch number')
    parser.add_argument('--epochs', type=str, default=None, help='Multiple epochs (e.g., "1,5,10,20,34")')
    parser.add_argument('--range', type=str, default=None, help='Epoch range (e.g., "1-10")')
    args = parser.parse_args()
    
    if args.epochs:
        epochs = [int(e.strip()) for e in args.epochs.split(',')]
        check_multiple_epochs(epochs)
    elif args.range:
        start, end = map(int, args.range.split('-'))
        epochs = list(range(start, end + 1))
        check_multiple_epochs(epochs)
    else:
        epoch = args.epoch if args.epoch else 34
        check_background(epoch)

