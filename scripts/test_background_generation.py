#!/usr/bin/env python3
"""
测试背景生成逻辑
"""

import sys
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

from singleVis.SingleVisualizationModel import VisModel

def test_background(epoch=34):
    """测试指定 epoch 的背景生成"""
    
    content_path = Path('/root/autodl-tmp/training_classification')
    epoch_dir = content_path / 'Model' / f'Epoch_{epoch}'
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    print(f"\n{'='*70}")
    print(f"Testing Background Generation for Epoch {epoch}")
    print(f"{'='*70}\n")
    
    # 1. 加载真实特征
    train_data = np.load(epoch_dir / 'train_data.npy')
    train_labels = np.load(epoch_dir / 'train_labels.npy')
    print(f"Train data shape: {train_data.shape}")
    print(f"Train data range: [{train_data.min():.3f}, {train_data.max():.3f}]")
    print(f"Train data mean: {train_data.mean():.3f}, std: {train_data.std():.3f}\n")
    
    # 2. 加载可视化模型
    encoder_dims = [512, 512, 256, 2]
    decoder_dims = [2, 256, 512, 512]
    vis_model = VisModel(encoder_dims, decoder_dims).to(device)
    
    checkpoint = torch.load(epoch_dir / 'proxy.pth', map_location=device)
    vis_model.load_state_dict(checkpoint['state_dict'])
    vis_model.eval()
    print("✓ Loaded visualization model\n")
    
    # 3. 测试 Encoder + Decoder 重构
    sample_features = torch.FloatTensor(train_data[:100]).to(device)
    with torch.no_grad():
        embeddings = vis_model.encoder(sample_features)
        reconstructed = vis_model.decoder(embeddings)
    
    sample_features_np = sample_features.cpu().numpy()
    reconstructed_np = reconstructed.cpu().numpy()
    
    print("Reconstruction Test (100 samples):")
    print(f"  Original range: [{sample_features_np.min():.3f}, {sample_features_np.max():.3f}]")
    print(f"  Reconstructed range: [{reconstructed_np.min():.3f}, {reconstructed_np.max():.3f}]")
    print(f"  Reconstruction error: {np.mean((sample_features_np - reconstructed_np)**2):.6f}\n")
    
    # 4. 加载分类模型
    from torchvision.models import resnet18
    classifier = resnet18(pretrained=False, num_classes=10)
    classifier.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
    classifier.maxpool = nn.Identity()
    
    classifier.load_state_dict(torch.load(epoch_dir / 'subject_model.pth', map_location=device))
    classifier.to(device)
    classifier.eval()
    print("✓ Loaded classification model\n")
    
    # 5. 测试真实特征的分类
    with torch.no_grad():
        logits_real = classifier.fc(sample_features)
        preds_real = torch.argmax(logits_real, dim=1).cpu().numpy()
    
    print("Classification Test (真实特征):")
    unique, counts = np.unique(preds_real, return_counts=True)
    print(f"  Predicted classes: {dict(zip(unique.tolist(), counts.tolist()))}")
    print(f"  True labels: {dict(zip(*np.unique(train_labels[:100], return_counts=True)))}\n")
    
    # 6. 测试重构特征的分类
    with torch.no_grad():
        logits_recon = classifier.fc(reconstructed)
        preds_recon = torch.argmax(logits_recon, dim=1).cpu().numpy()
    
    print("Classification Test (重构特征):")
    unique, counts = np.unique(preds_recon, return_counts=True)
    print(f"  Predicted classes: {dict(zip(unique.tolist(), counts.tolist()))}\n")
    
    # 7. 测试网格点的分类
    embedding_2d = np.load(epoch_dir / 'embedding.npy')
    x_min, x_max = embedding_2d[:, 0].min(), embedding_2d[:, 0].max()
    y_min, y_max = embedding_2d[:, 1].min(), embedding_2d[:, 1].max()
    
    # 创建小网格测试
    resolution = 50
    xx, yy = np.meshgrid(
        np.linspace(x_min, x_max, resolution),
        np.linspace(y_min, y_max, resolution)
    )
    grid_2d = np.c_[xx.ravel(), yy.ravel()]
    
    grid_2d_tensor = torch.FloatTensor(grid_2d).to(device)
    with torch.no_grad():
        grid_features = vis_model.decoder(grid_2d_tensor)
        grid_logits = classifier.fc(grid_features)
        grid_preds = torch.argmax(grid_logits, dim=1).cpu().numpy()
    
    grid_features_np = grid_features.cpu().numpy()
    
    print(f"Grid Test ({resolution}x{resolution} = {len(grid_2d)} points):")
    print(f"  Grid 2D range: x=[{x_min:.3f}, {x_max:.3f}], y=[{y_min:.3f}, {y_max:.3f}]")
    print(f"  Decoder output range: [{grid_features_np.min():.3f}, {grid_features_np.max():.3f}]")
    print(f"  Decoder output mean: {grid_features_np.mean():.3f}, std: {grid_features_np.std():.3f}")
    
    unique, counts = np.unique(grid_preds, return_counts=True)
    print(f"  Predicted classes: {dict(zip(unique.tolist(), counts.tolist()))}")
    
    if len(unique) == 1:
        print(f"\n⚠️  WARNING: All grid points predicted as class {unique[0]}!")
        print("  This indicates the decoder output is not diverse enough.")
    else:
        print(f"\n✓ Grid predictions are diverse ({len(unique)} classes)")
    
    print(f"\n{'='*70}")
    print("Test completed")
    print(f"{'='*70}\n")


if __name__ == '__main__':
    test_background()
