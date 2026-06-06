#!/usr/bin/env python3
"""
一键设置检测数据集
自动执行下载、预处理和 sprites 生成
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path


def run_command(cmd: list, description: str) -> bool:
    """
    运行命令并显示进度
    
    Args:
        cmd: 命令列表
        description: 描述
    
    Returns:
        是否成功
    """
    print("\n" + "=" * 60)
    print(f"{description}")
    print("=" * 60)
    print(f"Command: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(cmd, check=True)
        print(f"\n✓ {description} completed!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n✗ {description} failed!")
        print(f"Error: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='One-click setup for detection dataset'
    )
    parser.add_argument(
        '--coco-root',
        type=str,
        default='./data/coco',
        help='COCO dataset root directory'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='./training_dynamic_detection',
        help='Output directory'
    )
    parser.add_argument(
        '--max-images',
        type=int,
        default=1000,
        help='Maximum number of images'
    )
    parser.add_argument(
        '--skip-download',
        action='store_true',
        help='Skip COCO download (if already downloaded)'
    )
    parser.add_argument(
        '--skip-preprocess',
        action='store_true',
        help='Skip data preprocessing'
    )
    parser.add_argument(
        '--skip-sprites',
        action='store_true',
        help='Skip sprite generation'
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("Detection Dataset Setup")
    print("=" * 60)
    print(f"COCO root: {args.coco_root}")
    print(f"Output dir: {args.output_dir}")
    print(f"Max images: {args.max_images}")
    print("=" * 60)
    
    # Step 1: Download COCO dataset
    if not args.skip_download:
        cmd = [
            sys.executable,
            'scripts/download_coco.py',
            '--output-dir', args.coco_root,
            '--info'
        ]
        if not run_command(cmd, "Step 1/3: Download COCO dataset"):
            print("\n✗ Setup failed at download step")
            return False
    else:
        print("\n[Step 1/3] Skipping COCO download")
    
    # Step 2: Preprocess data
    if not args.skip_preprocess:
        cmd = [
            sys.executable,
            'scripts/prepare_detection_data.py',
            '--coco-root', args.coco_root,
            '--output-dir', args.output_dir,
            '--max-images', str(args.max_images)
        ]
        if not run_command(cmd, "Step 2/3: Preprocess detection data"):
            print("\n✗ Setup failed at preprocessing step")
            return False
    else:
        print("\n[Step 2/3] Skipping data preprocessing")
    
    # Step 3: Generate sprites
    if not args.skip_sprites:
        cmd = [
            sys.executable,
            'scripts/generate_detection_sprites.py',
            '--coco-root', args.coco_root,
            '--output-dir', args.output_dir
        ]
        if not run_command(cmd, "Step 3/3: Generate sprites"):
            print("\n✗ Setup failed at sprite generation step")
            return False
    else:
        print("\n[Step 3/3] Skipping sprite generation")
    
    # Success!
    print("\n" + "=" * 60)
    print("✓ Detection dataset setup completed successfully!")
    print("=" * 60)
    print(f"\nDataset location: {Path(args.output_dir).absolute()}")
    print("\nNext steps:")
    print("1. Train detection model:")
    print(f"   python scripts/train_detection_timevis.py --content_path {args.output_dir}")
    print("\n2. View results in the web interface")
    
    return True


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
