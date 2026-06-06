#!/usr/bin/env python3
"""
生成单个 epoch 的可视化图片（用于快速测试）
"""

import sys
sys.path.insert(0, 'scripts')

from generate_classification_plots import plot_epoch_visualization, load_epoch_data
from pathlib import Path
import json

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--epoch', type=int, default=34, help='Epoch number')
    parser.add_argument('--content_path', type=str, 
                       default='/root/autodl-tmp/training_classification',
                       help='Content path')
    parser.add_argument('--dpi', type=int, default=150, help='DPI')
    args = parser.parse_args()
    
    content_path = Path(args.content_path)
    epoch_dir = content_path / 'Model' / f'Epoch_{args.epoch}'
    output_dir = content_path / 'visualizations'
    output_dir.mkdir(exist_ok=True)
    
    # 加载配置
    config_path = content_path / 'config.json'
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    dvi_config = config.get('DVI', config)
    class_names = dvi_config.get('CLASSES', [
        'airplane', 'automobile', 'bird', 'cat', 'deer',
        'dog', 'frog', 'horse', 'ship', 'truck'
    ])
    
    print(f"\nGenerating visualization for Epoch {args.epoch}...")
    
    # 加载数据
    data = load_epoch_data(epoch_dir)
    
    if 'embedding' not in data or 'labels' not in data:
        print(f"❌ Missing data for Epoch {args.epoch}")
        return
    
    # 生成可视化
    output_path = output_dir / f'epoch_{args.epoch:03d}.png'
    plot_epoch_visualization(
        epoch=args.epoch,
        data=data,
        class_names=class_names,
        output_path=output_path,
        dpi=args.dpi
    )
    
    print(f"\n✓ Done! Output: {output_path}")
    print(f"\nDownload:")
    print(f"  scp root@autodl:{output_path} ./")

if __name__ == '__main__':
    main()
