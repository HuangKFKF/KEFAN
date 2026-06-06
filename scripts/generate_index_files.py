#!/usr/bin/env python3
"""
为已有的训练数据生成 index.json 文件
"""

import os
import json
import argparse
from pathlib import Path
import numpy as np
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def generate_index_file(epoch_dir: Path):
    """为指定 epoch 目录生成 index.json"""
    
    # 检查是否有训练数据
    train_data_path = epoch_dir / 'train_data.npy'
    if not train_data_path.exists():
        logger.warning(f"  ⚠️  train_data.npy not found in {epoch_dir}")
        return False
    
    # 加载训练数据获取样本数量
    try:
        train_data = np.load(train_data_path)
        train_num = len(train_data)
        
        # 创建 index.json - 必须是数组格式 [0, 1, 2, ..., train_num-1]
        # NormalDataProvider.train_num 通过 len(json.load(f)) 计算
        index_data = list(range(train_num))
        
        index_path = epoch_dir / 'index.json'
        with open(index_path, 'w') as f:
            json.dump(index_data, f)
        
        logger.info(f"  ✓ Created {index_path} (train_num={train_num})")
        return True
        
    except Exception as e:
        logger.error(f"  ❌ Failed to process {epoch_dir}: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Generate index.json files for existing training data'
    )
    parser.add_argument(
        '--model_dir',
        type=str,
        required=True,
        help='Model directory (e.g., /root/autodl-tmp/training_classification/Model)'
    )
    parser.add_argument(
        '--start_epoch',
        type=int,
        default=1,
        help='Start epoch (default: 1)'
    )
    parser.add_argument(
        '--end_epoch',
        type=int,
        default=100,
        help='End epoch (default: 100)'
    )
    
    args = parser.parse_args()
    
    model_dir = Path(args.model_dir)
    
    if not model_dir.exists():
        logger.error(f"Model directory not found: {model_dir}")
        return
    
    logger.info("\n" + "="*70)
    logger.info("Generating index.json files")
    logger.info("="*70)
    logger.info(f"Model directory: {model_dir}")
    logger.info(f"Epochs: {args.start_epoch} - {args.end_epoch}")
    logger.info("="*70 + "\n")
    
    success_count = 0
    fail_count = 0
    
    for epoch in range(args.start_epoch, args.end_epoch + 1):
        epoch_dir = model_dir / f'Epoch_{epoch}'
        
        if not epoch_dir.exists():
            logger.warning(f"Epoch directory not found: {epoch_dir}")
            fail_count += 1
            continue
        
        logger.info(f"Processing Epoch {epoch}...")
        
        if generate_index_file(epoch_dir):
            success_count += 1
        else:
            fail_count += 1
    
    logger.info("\n" + "="*70)
    logger.info("✓ Index file generation completed!")
    logger.info("="*70)
    logger.info(f"Success: {success_count} epochs")
    logger.info(f"Failed: {fail_count} epochs")
    logger.info("="*70)


if __name__ == '__main__':
    main()
