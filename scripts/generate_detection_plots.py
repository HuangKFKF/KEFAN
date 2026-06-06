#!/usr/bin/env python3
"""
生成检测任务可视化图片
读取训练好的嵌入和背景图，生成最终的可视化图片
"""

import sys
import os
import json
import argparse
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DetectionPlotGenerator:
    """检测任务可视化图片生成器"""
    
    def __init__(self, content_path: str):
        """
        初始化生成器
        
        Args:
            content_path: 数据目录
        """
        self.content_path = Path(content_path)
        self.model_dir = self.content_path / 'Model'
        
        # 获取所有可用的 epochs
        self.available_epochs = self._get_available_epochs()
        
        logger.info(f"DetectionPlotGenerator initialized")
        logger.info(f"Content path: {self.content_path}")
        logger.info(f"Available epochs: {self.available_epochs}")
    
    def _get_available_epochs(self):
        """获取所有可用的 epoch"""
        epochs = []
        for epoch_dir in sorted(self.model_dir.glob('Epoch_*')):
            try:
                epoch_num = int(epoch_dir.name.split('_')[1])
                # 检查是否有嵌入文件
                if (epoch_dir / 'embedding.npy').exists():
                    epochs.append(epoch_num)
            except (ValueError, IndexError):
                continue
        return sorted(epochs)
    
    def generate_plot(self, epoch: int, output_path: str = None):
        """
        生成指定 epoch 的可视化图片
        
        Args:
            epoch: Epoch 编号
            output_path: 输出路径（可选）
        """
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        # 1. 加载数据
        embedding = np.load(epoch_dir / 'embedding.npy')
        
        # 尝试加载标签
        if (epoch_dir / 'vis_labels.npy').exists():
            labels = np.load(epoch_dir / 'vis_labels.npy')
        elif (epoch_dir / 'instance_labels.npy').exists():
            labels = np.load(epoch_dir / 'instance_labels.npy')
        else:
            logger.warning(f"No labels found for epoch {epoch}, using default")
            labels = np.zeros(len(embedding), dtype=np.int32)
        
        logger.info(f"Generating plot for Epoch {epoch}...")
        logger.info(f"  Original embedding shape: {embedding.shape}")
        logger.info(f"  Original labels shape: {labels.shape}")
        
        # 2. 使用实例 ID 严格对齐（避免强制截断破坏顺序）
        # 尝试加载采样实例列表
        sampled_instances_path = self.model_dir / 'sampled_instances.json'
        if sampled_instances_path.exists():
            logger.info(f"  Using sampled instances for strict alignment")
            
            # 加载采样实例列表
            with open(sampled_instances_path, 'r') as f:
                sampled_instances = json.load(f)
            
            # 找出当前 epoch 应该有的实例
            valid_indices = []
            valid_labels = []
            
            for inst_id, inst_data in sampled_instances.items():
                # 检查该实例是否在当前 epoch 出现
                if str(epoch) in inst_data.get('indices', {}):
                    idx = inst_data['indices'][str(epoch)]
                    # 确保索引在有效范围内
                    if idx < len(embedding) and idx < len(labels):
                        valid_indices.append(idx)
                        valid_labels.append(inst_data['class_id'])
            
            if len(valid_indices) > 0:
                # 按实例 ID 对齐
                valid_indices = np.array(valid_indices)
                valid_labels = np.array(valid_labels)
                
                embedding = embedding[valid_indices]
                labels = valid_labels
                
                logger.info(f"  Aligned by instance IDs: {len(embedding)} instances")
            else:
                logger.warning(f"  No valid instances found in sampled_instances.json")
                # 回退到简单对齐
                min_len = min(len(embedding), len(labels))
                if len(embedding) != len(labels):
                    logger.warning(f"  Dimension mismatch! Aligning to {min_len}")
                    embedding = embedding[:min_len]
                    labels = labels[:min_len]
        else:
            # 没有采样实例文件，使用简单对齐
            logger.info(f"  No sampled_instances.json found, using simple alignment")
            min_len = min(len(embedding), len(labels))
            if len(embedding) != len(labels):
                logger.warning(f"  Dimension mismatch! Aligning to {min_len}")
                embedding = embedding[:min_len]
                labels = labels[:min_len]
        
        logger.info(f"  Final embedding shape: {embedding.shape}")
        logger.info(f"  Final labels shape: {labels.shape}")
        
        # 检查是否有有效数据
        if len(embedding) == 0 or len(labels) == 0:
            logger.warning(f"No valid data for epoch {epoch}, skipping")
            return None
        
        # 3. 采样控制点数（每类500个，总点数1500-2000）
        unique_labels = np.unique(labels)
        selected_classes = [0, 2, 3, 7]  # person, car, dog, cat
        
        sampled_points = []
        sampled_labels = []
        
        for label in unique_labels:
            # 只选择代表性类别
            if label not in selected_classes:
                continue
            
            # 选当前类的所有点
            mask = labels == label
            class_points = embedding[mask]
            class_labels = labels[mask]
            
            # 每类最多采样500个
            if len(class_points) > 500:
                np.random.seed(42)  # 固定种子保证可复现
                sample_idx = np.random.choice(len(class_points), 500, replace=False)
                class_points = class_points[sample_idx]
                class_labels = class_labels[sample_idx]
            
            if len(class_points) > 0:
                sampled_points.append(class_points)
                sampled_labels.append(class_labels)
                logger.info(f"  Class {label}: sampled {len(class_points)} points")
        
        # 合并采样结果
        if len(sampled_points) == 0:
            logger.warning(f"No valid classes found for epoch {epoch}, skipping")
            return None
        
        embedding = np.concatenate(sampled_points)
        labels = np.concatenate(sampled_labels)
        
        logger.info(f"  Final sampled points: {len(embedding)}")
        
        # 4. 加载缩放参数
        if (epoch_dir / 'scale.npy').exists():
            scale = np.load(epoch_dir / 'scale.npy')
            x_min, y_min, x_max, y_max = scale
        else:
            x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
            y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
            # 扩展 5%
            x_range = x_max - x_min
            y_range = y_max - y_min
            x_min -= x_range * 0.05
            x_max += x_range * 0.05
            y_min -= y_range * 0.05
            y_max += y_range * 0.05
        
        logger.info(f"  Range: x=[{x_min:.2f}, {x_max:.2f}], y=[{y_min:.2f}, {y_max:.2f}]")
        
        # 5. 创建图像
        fig, ax = plt.subplots(figsize=(12, 12), dpi=100)
        
        # 设置白色背景
        ax.set_facecolor('white')
        
        # 6. 加载并显示凸包背景（如果存在）
        bgimg_path = epoch_dir / 'bgimg.png'
        if bgimg_path.exists():
            try:
                bgimg = Image.open(bgimg_path)
                ax.imshow(bgimg, extent=[x_min, x_max, y_min, y_max], 
                         aspect='auto', alpha=0.6, zorder=0)
                logger.info(f"  Loaded convex hull background: {bgimg.size}")
            except Exception as e:
                logger.warning(f"Failed to load background image: {e}")
        
        # 7. 绘制样本点
        unique_labels = np.unique(labels)
        cmap = plt.cm.get_cmap('tab10', 10)
        
        for label in unique_labels:
            mask = labels == label
            points = embedding[mask]
            
            color = cmap(int(label))
            ax.scatter(points[:, 0], points[:, 1], 
                      c=[color], s=40, alpha=0.8, 
                      edgecolors='white', linewidths=0.8,
                      label=f'Class {label}', zorder=2)
        
        # 8. 设置坐标轴
        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_aspect('equal')
        ax.set_xlabel('Dimension 1', fontsize=12)
        ax.set_ylabel('Dimension 2', fontsize=12)
        ax.set_title(f'Detection Visualization - Epoch {epoch} ({len(embedding)} instances)', 
                    fontsize=14, fontweight='bold')
        
        # 9. 添加图例
        if len(unique_labels) <= 10:
            ax.legend(loc='upper right', fontsize=10, framealpha=0.9)
        
        # 10. 添加网格
        ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)
        
        # 11. 保存图片
        if output_path is None:
            output_path = epoch_dir / f'visualization_epoch_{epoch}.png'
        else:
            output_path = Path(output_path)
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        logger.info(f"✓ Saved visualization to {output_path}")
        
        return output_path
    
    def generate_all_plots(self, output_dir: str = None):
        """
        生成所有 epochs 的可视化图片
        
        Args:
            output_dir: 输出目录（可选）
        """
        logger.info("\n" + "="*70)
        logger.info("Generating Detection Visualization Plots")
        logger.info("="*70)
        logger.info(f"Epochs: {self.available_epochs}")
        logger.info("="*70 + "\n")
        
        if output_dir:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
        
        for epoch in self.available_epochs:
            try:
                if output_dir:
                    output_path = output_dir / f'visualization_epoch_{epoch}.png'
                else:
                    output_path = None
                
                self.generate_plot(epoch, output_path)
                
            except Exception as e:
                logger.error(f"Failed to generate plot for epoch {epoch}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        logger.info("\n" + "="*70)
        logger.info("✓ All plots generated!")
        logger.info("="*70)


def main():
    parser = argparse.ArgumentParser(
        description='Generate detection visualization plots'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory (training_detection)'
    )
    parser.add_argument(
        '--epoch',
        type=int,
        default=None,
        help='Generate plot for specific epoch (default: all epochs)'
    )
    parser.add_argument(
        '--output_dir',
        type=str,
        default=None,
        help='Output directory for plots (default: save in epoch directories)'
    )
    
    args = parser.parse_args()
    
    # 创建生成器
    generator = DetectionPlotGenerator(content_path=args.content_path)
    
    # 生成图片
    try:
        if args.epoch is not None:
            # 生成单个 epoch
            if args.output_dir:
                output_path = Path(args.output_dir) / f'visualization_epoch_{args.epoch}.png'
            else:
                output_path = None
            
            generator.generate_plot(args.epoch, output_path)
        else:
            # 生成所有 epochs
            generator.generate_all_plots(args.output_dir)
            
    except Exception as e:
        logger.error(f"Plot generation failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
