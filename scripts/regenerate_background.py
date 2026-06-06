#!/usr/bin/env python3
"""
重新生成指定 epoch 的背景图
使用更高分辨率和更好的可视化
"""

import sys
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
import matplotlib.pyplot as plt
from PIL import Image

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

from singleVis.SingleVisualizationModel import VisModel


def regenerate_background(epoch=34, resolution=400):
    """重新生成背景图"""
    
    content_path = Path('/root/autodl-tmp/training_classification')
    epoch_dir = content_path / 'Model' / f'Epoch_{epoch}'
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    print(f"\n{'='*70}")
    print(f"Regenerating Background for Epoch {epoch}")
    print(f"Resolution: {resolution}x{resolution}")
    print(f"{'='*70}\n")
    
    # 1. 加载 2D 嵌入
    embedding_2d = np.load(epoch_dir / 'embedding.npy')
    print(f"Loaded embedding: {embedding_2d.shape}")
    
    x_min, x_max = embedding_2d[:, 0].min(), embedding_2d[:, 0].max()
    y_min, y_max = embedding_2d[:, 1].min(), embedding_2d[:, 1].max()
    
    # 扩展边界 10%
    x_range = x_max - x_min
    y_range = y_max - y_min
    x_min -= x_range * 0.1
    x_max += x_range * 0.1
    y_min -= y_range * 0.1
    y_max += y_range * 0.1
    
    print(f"2D range: x=[{x_min:.3f}, {x_max:.3f}], y=[{y_min:.3f}, {y_max:.3f}]\n")
    
    # 2. 加载可视化模型
    encoder_dims = [512, 512, 256, 2]
    decoder_dims = [2, 256, 512, 512]
    vis_model = VisModel(encoder_dims, decoder_dims).to(device)
    
    checkpoint = torch.load(epoch_dir / 'proxy.pth', map_location=device)
    vis_model.load_state_dict(checkpoint['state_dict'])
    vis_model.eval()
    print("✓ Loaded visualization model\n")
    
    # 3. 加载分类模型
    from torchvision.models import resnet18
    classifier = resnet18(pretrained=False, num_classes=10)
    classifier.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
    classifier.maxpool = nn.Identity()
    
    classifier.load_state_dict(torch.load(epoch_dir / 'subject_model.pth', map_location=device))
    classifier.to(device)
    classifier.eval()
    print("✓ Loaded classification model\n")
    
    # 4. 创建网格
    print(f"Creating {resolution}x{resolution} grid...")
    xx, yy = np.meshgrid(
        np.linspace(x_min, x_max, resolution),
        np.linspace(y_min, y_max, resolution)
    )
    grid_2d = np.c_[xx.ravel(), yy.ravel()]
    
    # 5. 批量预测
    print("Predicting classes for grid points...")
    batch_size = 1000
    predictions = []
    
    grid_2d_tensor = torch.FloatTensor(grid_2d).to(device)
    
    with torch.no_grad():
        for i in range(0, len(grid_2d), batch_size):
            if (i // batch_size) % 10 == 0:
                print(f"  Progress: {i}/{len(grid_2d)} ({100*i/len(grid_2d):.1f}%)")
            
            batch_2d = grid_2d_tensor[i:i+batch_size]
            
            # Decoder: 2D → 512D
            batch_features = vis_model.decoder(batch_2d)
            
            # Classifier: 512D → 10D
            logits = classifier.fc(batch_features)
            preds = torch.argmax(logits, dim=1).cpu().numpy()
            
            predictions.append(preds)
    
    predictions = np.concatenate(predictions)
    predictions = predictions.reshape(resolution, resolution)
    
    # 统计类别分布
    unique, counts = np.unique(predictions, return_counts=True)
    print(f"\n✓ Prediction completed")
    print(f"  Class distribution: {dict(zip(unique.tolist(), counts.tolist()))}\n")
    
    # 6. 生成彩色背景图
    print("Generating background image...")
    
    # CIFAR-10 类别颜色（使用 tab10 colormap）
    cmap = plt.cm.get_cmap('tab10', 10)
    colors = [cmap(i)[:3] for i in range(10)]  # RGB
    
    # 创建背景图像
    background = np.zeros((resolution, resolution, 3), dtype=np.uint8)
    for i in range(10):
        mask = predictions == i
        background[mask] = (np.array(colors[i]) * 255).astype(np.uint8)
    
    # 7. 保存图像
    output_path = epoch_dir / 'bgimg.png'
    img = Image.fromarray(background, mode='RGB')
    img.save(output_path)
    
    print(f"✓ Background saved to: {output_path}")
    
    # 8. 生成预览图（带样本点）
    print("\nGenerating preview with sample points...")
    
    fig, ax = plt.subplots(1, 1, figsize=(10, 10), dpi=100)
    
    # 显示背景
    extent = [x_min, x_max, y_min, y_max]
    ax.imshow(background, extent=extent, origin='lower', alpha=0.7, aspect='auto')
    
    # 加载标签并绘制样本点
    train_labels = np.load(epoch_dir / 'train_labels.npy')
    
    # 只显示部分样本点（避免太密集）
    sample_indices = np.random.choice(len(embedding_2d), size=min(1000, len(embedding_2d)), replace=False)
    sample_embedding = embedding_2d[sample_indices]
    sample_labels = train_labels[sample_indices]
    
    # 为每个类别绘制点
    for class_id in range(10):
        mask = sample_labels == class_id
        if mask.sum() > 0:
            ax.scatter(
                sample_embedding[mask, 0],
                sample_embedding[mask, 1],
                c=[colors[class_id]],
                s=20,
                alpha=0.8,
                edgecolors='white',
                linewidths=0.5,
                label=f'Class {class_id}'
            )
    
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_title(f'Epoch {epoch} - Decision Boundary with Samples', fontsize=14)
    ax.legend(loc='upper right', fontsize=8)
    ax.grid(True, alpha=0.3)
    
    preview_path = epoch_dir / 'bgimg_preview.png'
    plt.savefig(preview_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"✓ Preview saved to: {preview_path}")
    
    print(f"\n{'='*70}")
    print("Background regeneration completed!")
    print(f"{'='*70}\n")
    print(f"Files:")
    print(f"  Background: {output_path}")
    print(f"  Preview: {preview_path}")
    print(f"\nYou can download:")
    print(f"  scp root@autodl:{output_path} ./")
    print(f"  scp root@autodl:{preview_path} ./")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--epoch', type=int, default=34, help='Epoch number')
    parser.add_argument('--resolution', type=int, default=400, help='Image resolution')
    args = parser.parse_args()
    
    regenerate_background(args.epoch, args.resolution)
