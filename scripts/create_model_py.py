#!/usr/bin/env python3
"""
在 Model 目录创建 model.py 文件
"""

from pathlib import Path

model_py_content = '''"""
CIFAR-10 分类模型定义
ResNet-18 for CIFAR-10
"""

import torch.nn as nn
from torchvision.models import resnet18 as _resnet18


def resnet18(num_classes=10):
    """
    创建适用于 CIFAR-10 的 ResNet-18 模型
    
    Args:
        num_classes: 类别数量（默认 10）
    
    Returns:
        ResNet-18 模型
    """
    model = _resnet18(pretrained=False, num_classes=num_classes)
    
    # 修改第一层以适应 CIFAR-10 (32x32 输入)
    model.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
    model.maxpool = nn.Identity()
    
    return model
'''

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--content_path', type=str,
                       default='/root/autodl-tmp/training_classification',
                       help='Content path')
    args = parser.parse_args()
    
    model_dir = Path(args.content_path) / 'Model'
    model_py_path = model_dir / 'model.py'
    
    print(f"\nCreating model.py at: {model_py_path}")
    
    with open(model_py_path, 'w') as f:
        f.write(model_py_content)
    
    print(f"✓ Created model.py")
    print(f"\nNow you can regenerate backgrounds with:")
    print(f"  python scripts/batch_regenerate_backgrounds.py")

if __name__ == '__main__':
    main()
