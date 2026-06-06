#!/usr/bin/env python3
"""
批量重新生成背景图
用于修复单色背景问题
"""

import sys
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
import matplotlib.pyplot as plt

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

from singleVis.SingleVisualizationModel import VisModel


def infer_vis_dims_from_state_dict(state_dict):
    def _sorted_weight_keys(prefix):
        keys = [
            k for k in state_dict.keys()
            if k.startswith(prefix) and k.endswith('.weight')
        ]
        return sorted(keys, key=lambda k: int(k.split('.')[1]))

    encoder_keys = _sorted_weight_keys('encoder.')
    decoder_keys = _sorted_weight_keys('decoder.')
    if not encoder_keys or not decoder_keys:
        raise ValueError("Could not infer VisModel dims from checkpoint state_dict")

    encoder_dims = [int(state_dict[encoder_keys[0]].shape[1])]
    encoder_dims.extend(int(state_dict[k].shape[0]) for k in encoder_keys)

    decoder_dims = [int(state_dict[decoder_keys[0]].shape[1])]
    decoder_dims.extend(int(state_dict[k].shape[0]) for k in decoder_keys)
    return encoder_dims, decoder_dims


def regenerate_background_for_epoch(
    content_path: Path,
    epoch: int,
    resolution: int = 400,
    device: str = 'cuda'
):
    """为单个 epoch 重新生成背景图"""
    
    epoch_dir = content_path / 'Model' / f'Epoch_{epoch}'
    
    # 检查必要文件
    if not (epoch_dir / 'embedding.npy').exists():
        return False, "Missing embedding.npy"
    vis_model_path = epoch_dir / 'proxy.pth'
    if not vis_model_path.exists():
        global_timevis = content_path / 'Model' / 'timevis.pth'
        if global_timevis.exists():
            vis_model_path = global_timevis
        else:
            return False, "Missing proxy.pth and Model/timevis.pth"
    if not (epoch_dir / 'subject_model.pth').exists():
        return False, "Missing subject_model.pth"
    
    try:
        # 1. 加载 2D 嵌入
        embedding_2d = np.load(epoch_dir / 'embedding.npy')
        
        x_min, x_max = embedding_2d[:, 0].min(), embedding_2d[:, 0].max()
        y_min, y_max = embedding_2d[:, 1].min(), embedding_2d[:, 1].max()
        
        # 扩展边界 10%
        x_range = x_max - x_min
        y_range = y_max - y_min
        x_min -= x_range * 0.1
        x_max += x_range * 0.1
        y_min -= y_range * 0.1
        y_max += y_range * 0.1
        
        # 2. 加载可视化模型
        checkpoint = torch.load(vis_model_path, map_location=device)
        encoder_dims, decoder_dims = infer_vis_dims_from_state_dict(checkpoint['state_dict'])
        vis_model = VisModel(encoder_dims, decoder_dims).to(device)
        vis_model.load_state_dict(checkpoint['state_dict'])
        vis_model.eval()
        
        # 3. 加载分类模型
        from torchvision.models import resnet18
        classifier = resnet18(pretrained=False, num_classes=10)
        classifier.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
        classifier.maxpool = nn.Identity()
        
        classifier.load_state_dict(torch.load(epoch_dir / 'subject_model.pth', map_location=device))
        classifier.to(device)
        classifier.eval()
        
        # 4. 创建网格
        xx, yy = np.meshgrid(
            np.linspace(x_min, x_max, resolution),
            np.linspace(y_min, y_max, resolution)
        )
        grid_2d = np.c_[xx.ravel(), yy.ravel()]
        
        # 5. 批量预测
        batch_size = 1000
        predictions = []
        all_probs = []
        
        grid_2d_tensor = torch.FloatTensor(grid_2d).to(device)
        
        with torch.no_grad():
            for i in range(0, len(grid_2d), batch_size):
                batch_2d = grid_2d_tensor[i:i+batch_size]
                
                # Decoder: 2D → 512D
                batch_features = vis_model.decoder(batch_2d)
                
                # Classifier: 512D → 10D
                logits = classifier.fc(batch_features)
                probs = torch.softmax(logits, dim=1)
                preds = torch.argmax(logits, dim=1).cpu().numpy()
                
                predictions.append(preds)
                all_probs.append(probs.cpu().numpy())
        
        predictions = np.concatenate(predictions)
        all_probs = np.concatenate(all_probs, axis=0).astype(np.float32) + 1e-8
        predictions = predictions.reshape(resolution, resolution)
        
        # 统计类别分布
        unique, counts = np.unique(predictions, return_counts=True)
        num_colors = len(unique)
        
        # 6. 生成带白色边界的背景图，和原版 TimeVis 一致
        cmap = plt.cm.get_cmap('tab10', 10)
        sort_preds = np.sort(all_probs, axis=1)
        diff = (sort_preds[:, -1] - sort_preds[:, -2]) / (sort_preds[:, -1] - sort_preds[:, 0] + 1e-8)
        border = np.zeros(len(diff), dtype=np.uint8) + 0.05
        border[diff < 0.15] = 1
        diff[border == 1] = 0.0
        diff = diff / (diff.max() + 1e-8)
        diff = diff * 0.9

        mesh_classes = np.argmax(all_probs, axis=1)
        mesh_max_class = max(int(mesh_classes.max()), 1)
        color = cmap(mesh_classes / mesh_max_class)[:, :3]
        diff = diff.reshape(-1, 1)
        color = diff * 0.5 * color + (1.0 - diff) * np.ones(color.shape, dtype=np.float32)
        background = np.clip(color.reshape(resolution, resolution, 3) * 255.0, 0, 255).astype(np.uint8)
        
        # 7. 保存图像
        output_path = epoch_dir / 'bgimg.png'
        img = Image.fromarray(background, mode='RGB')
        img.save(output_path)
        
        return True, f"{num_colors} colors, white-boundary ratio {float(np.mean(border == 1)):.3f}"
        
    except Exception as e:
        return False, str(e)


def batch_regenerate(
    content_path: str,
    start_epoch: int = 1,
    end_epoch: int = 99,
    resolution: int = 400,
    device: str = 'cuda'
):
    """批量重新生成背景图"""
    
    content_path = Path(content_path)
    
    print(f"\n{'='*70}")
    print(f"Batch Regenerating Backgrounds")
    print(f"{'='*70}")
    print(f"Content path: {content_path}")
    print(f"Epochs: {start_epoch} - {end_epoch}")
    print(f"Resolution: {resolution}x{resolution}")
    print(f"Device: {device}")
    print(f"{'='*70}\n")
    
    results = []
    
    for epoch in range(start_epoch, end_epoch + 1):
        print(f"Processing Epoch {epoch}...", end=' ')
        
        success, message = regenerate_background_for_epoch(
            content_path, epoch, resolution, device
        )
        
        if success:
            print(f"✓ {message}")
            results.append((epoch, True, message))
        else:
            print(f"✗ {message}")
            results.append((epoch, False, message))
    
    # 统计
    successful = [e for e, s, m in results if s]
    failed = [e for e, s, m in results if not s]
    
    print(f"\n{'='*70}")
    print(f"Summary:")
    print(f"  Total epochs: {len(results)}")
    print(f"  Successful: {len(successful)}")
    print(f"  Failed: {len(failed)}")
    
    if failed:
        print(f"\n  Failed epochs: {failed}")
    
    # 检查单色背景
    single_color = []
    for epoch, success, message in results:
        if success and "1 colors" in message:
            single_color.append(epoch)
    
    if single_color:
        print(f"\n  ⚠️  Single color backgrounds: {single_color}")
        print(f"     These epochs may have poorly trained decoders")
    
    print(f"{'='*70}\n")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--content_path', type=str, 
                       default='/root/autodl-tmp/training_classification',
                       help='Content path')
    parser.add_argument('--start', type=int, default=1, help='Start epoch')
    parser.add_argument('--end', type=int, default=99, help='End epoch')
    parser.add_argument('--resolution', type=int, default=400, help='Resolution')
    parser.add_argument('--device', type=str, default='cuda', help='Device')
    args = parser.parse_args()
    
    batch_regenerate(
        args.content_path,
        args.start,
        args.end,
        args.resolution,
        args.device
    )
