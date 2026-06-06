#!/usr/bin/env python3
"""
生成完整的可视化图（背景 + 样本点）
将所有图片保存到统一的文件夹
"""

import sys
import os
import json
import argparse
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import matplotlib.pyplot as plt
from PIL import Image
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_epoch_data(epoch_dir: Path):
    """加载 epoch 数据"""
    data = {}
    
    # 加载嵌入（所有样本）
    embedding_path = epoch_dir / 'embedding.npy'
    if embedding_path.exists():
        data['embedding'] = np.load(embedding_path)
    else:
        logger.warning(f"  embedding.npy not found in {epoch_dir}")
        return None
    
    # 加载标签（所有样本）
    train_labels_path = epoch_dir / 'train_labels.npy'
    if train_labels_path.exists():
        train_labels = np.load(train_labels_path)
        data['labels'] = train_labels
    else:
        logger.warning(f"  train_labels.npy not found in {epoch_dir}")
        return None
    
    # 加载预测（所有样本）
    train_pred_path = epoch_dir / 'train_pred.npy'
    if train_pred_path.exists():
        train_pred = np.load(train_pred_path)
        
        # 如果是概率分布，取 argmax
        if train_pred.ndim > 1:
            train_pred = train_pred.argmax(axis=1)
        
        data['predictions'] = train_pred
    else:
        logger.warning(f"  train_pred.npy not found in {epoch_dir}")
        # 预测不是必需的，可以继续
        data['predictions'] = None
    
    # 验证维度一致性
    n_embedding = len(data['embedding'])
    n_labels = len(data['labels'])
    
    if n_embedding != n_labels:
        logger.error(f"  Dimension mismatch: embedding={n_embedding}, labels={n_labels}")
        return None
    
    if data['predictions'] is not None:
        n_pred = len(data['predictions'])
        if n_pred != n_embedding:
            logger.error(f"  Dimension mismatch: embedding={n_embedding}, predictions={n_pred}")
            return None
    
    # 加载背景图
    bgimg_path = epoch_dir / 'bgimg.png'
    if bgimg_path.exists():
        data['background'] = Image.open(bgimg_path)
    else:
        logger.warning(f"  bgimg.png not found in {epoch_dir}")
        data['background'] = None
    
    return data


def generate_visualization(
    epoch: int,
    embedding: np.ndarray,
    labels: np.ndarray,
    predictions: np.ndarray,
    background: Image.Image,
    output_path: Path,
    class_names: list,
    dpi: int = 150,
    correct_size: int = 5,
    incorrect_outer_size: int = 7,
    incorrect_inner_size: int = 6,
    alpha: float = 0.8
):
    """
    生成完整的可视化图（背景 + 样本点）
    
    着色规则（与 TimeVis 原始可视化一致）：
    - 预测正确（labels == predictions）：实心点，颜色为真实标签
    - 预测错误（labels != predictions）：
      * 外圆（大圆）：颜色为真实标签（markeredgecolor）
      * 内圆（小点）：颜色为预测标签
    
    Args:
        epoch: Epoch 编号
        embedding: 2D 嵌入 (N, 2)
        labels: 真实标签 (N,)
        predictions: 预测标签 (N,) 或 None
        background: 背景图像
        output_path: 输出路径
        class_names: 类别名称列表
        dpi: 图像分辨率
        correct_size: 预测正确的点大小（ms，markersize）
        incorrect_outer_size: 预测错误的外圆大小（ms）
        incorrect_inner_size: 预测错误的内圆大小（ms）
        alpha: 点的透明度
    """
    # 获取类别数量
    num_classes = len(class_names)
    colors = plt.cm.tab10(np.arange(num_classes))
    
    # 将 markersize (ms) 转换为 scatter 的 s 参数（面积）
    # scatter 的 s 是面积，plot 的 ms 是直径
    # 为了视觉一致，使用 s = ms^2
    correct_s = correct_size ** 2
    incorrect_outer_s = incorrect_outer_size ** 2
    incorrect_inner_s = incorrect_inner_size ** 2
    
    # 创建图形
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    
    # 计算嵌入的边界
    x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
    y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
    
    # 扩展边界 10%
    x_range = x_max - x_min
    y_range = y_max - y_min
    x_min -= x_range * 0.1
    x_max += x_range * 0.1
    y_min -= y_range * 0.1
    y_max += y_range * 0.1
    
    # ========== 左图：背景 + 真实标签 ==========
    ax1 = axes[0]
    
    # 显示背景
    if background is not None:
        ax1.imshow(background, extent=[x_min, x_max, y_min, y_max],
                   aspect='auto', origin='lower', alpha=0.3)
    
    # 绘制样本点（按真实标签着色）
    for class_id in range(num_classes):
        mask = labels == class_id
        if np.any(mask):
            ax1.scatter(
                embedding[mask, 0],
                embedding[mask, 1],
                c=[colors[class_id]],
                label=class_names[class_id],
                s=correct_s,
                alpha=alpha,
                edgecolors='none'
            )
    
    ax1.set_xlim(x_min, x_max)
    ax1.set_ylim(y_min, y_max)
    ax1.set_title(f'Epoch {epoch} - Ground Truth Labels', fontsize=14, fontweight='bold')
    ax1.set_xlabel('Dimension 1', fontsize=12)
    ax1.set_ylabel('Dimension 2', fontsize=12)
    ax1.legend(loc='upper right', fontsize=8, markerscale=3, framealpha=0.8)
    ax1.grid(True, alpha=0.3)
    
    # ========== 右图：背景 + 预测结果（内圆外圆着色） ==========
    ax2 = axes[1]
    
    # 显示背景
    if background is not None:
        ax2.imshow(background, extent=[x_min, x_max, y_min, y_max],
                   aspect='auto', origin='lower', alpha=0.3)
    
    if predictions is not None:
        # 1. 先绘制预测正确的点（labels == predictions）
        # 对应原代码：sample_plots[c] - labels == c AND labels == pred
        for class_id in range(num_classes):
            correct_mask = np.logical_and(labels == class_id, predictions == class_id)
            if np.any(correct_mask):
                ax2.scatter(
                    embedding[correct_mask, 0],
                    embedding[correct_mask, 1],
                    c=[colors[class_id]],
                    s=correct_s,
                    alpha=alpha,
                    edgecolors='none',
                    marker='.',
                    zorder=2
                )
        
        # 2. 绘制预测错误的外圆（真实标签的颜色）
        # 对应原代码：sample_plots[class_num+c] - labels == c AND labels != pred
        for label_id in range(num_classes):
            incorrect_mask = np.logical_and(labels == label_id, predictions != label_id)
            if np.any(incorrect_mask):
                ax2.scatter(
                    embedding[incorrect_mask, 0],
                    embedding[incorrect_mask, 1],
                    facecolors='none',  # 空心
                    edgecolors=[colors[label_id]],
                    s=incorrect_outer_s,
                    linewidths=2.5,
                    alpha=alpha,
                    marker='o',
                    zorder=3
                )
        
        # 3. 绘制预测错误的内圆（预测标签的颜色）
        # 对应原代码：sample_plots[2*class_num+c] - pred == c AND labels != pred
        for pred_id in range(num_classes):
            incorrect_mask = np.logical_and(predictions == pred_id, labels != predictions)
            if np.any(incorrect_mask):
                ax2.scatter(
                    embedding[incorrect_mask, 0],
                    embedding[incorrect_mask, 1],
                    c=[colors[pred_id]],
                    s=incorrect_inner_s,
                    alpha=alpha,
                    edgecolors='none',
                    marker='.',
                    zorder=4
                )
        
        # 添加图例（只显示类别，不区分正确/错误）
        for class_id in range(num_classes):
            ax2.scatter([], [], c=[colors[class_id]], s=30, 
                       label=class_names[class_id], edgecolors='none')
        
        # 计算准确率
        accuracy = np.mean(labels == predictions) * 100
        title = f'Epoch {epoch} - Predictions (Acc: {accuracy:.2f}%)'
    else:
        # 如果没有预测，使用真实标签
        for class_id in range(num_classes):
            mask = labels == class_id
            if np.any(mask):
                ax2.scatter(
                    embedding[mask, 0],
                    embedding[mask, 1],
                    c=[colors[class_id]],
                    label=class_names[class_id],
                    s=correct_s,
                    alpha=alpha,
                    edgecolors='none'
                )
        title = f'Epoch {epoch} - Ground Truth Labels'
    
    ax2.set_xlim(x_min, x_max)
    ax2.set_ylim(y_min, y_max)
    ax2.set_title(title, fontsize=14, fontweight='bold')
    ax2.set_xlabel('Dimension 1', fontsize=12)
    ax2.set_ylabel('Dimension 2', fontsize=12)
    ax2.legend(loc='upper right', fontsize=8, markerscale=2, framealpha=0.8)
    ax2.grid(True, alpha=0.3)
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图像
    plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
    plt.close(fig)
    
    logger.info(f"  ✓ Saved: {output_path.name}")


def main():
    parser = argparse.ArgumentParser(
        description='Generate visualization plots (background + sample points)'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Content directory (e.g., /root/autodl-tmp/training_classification)'
    )
    parser.add_argument(
        '--output_dir',
        type=str,
        default=None,
        help='Output directory (default: content_path/Model/visualizations)'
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
    parser.add_argument(
        '--dpi',
        type=int,
        default=150,
        help='Image resolution (default: 150)'
    )
    parser.add_argument(
        '--correct_size',
        type=int,
        default=5,
        help='Marker size (ms) for correctly predicted points (default: 5)'
    )
    parser.add_argument(
        '--incorrect_outer_size',
        type=int,
        default=7,
        help='Marker size (ms) for outer circle of incorrectly predicted points (default: 7)'
    )
    parser.add_argument(
        '--incorrect_inner_size',
        type=int,
        default=6,
        help='Marker size (ms) for inner circle of incorrectly predicted points (default: 6)'
    )
    parser.add_argument(
        '--alpha',
        type=float,
        default=0.8,
        help='Point transparency (default: 0.8)'
    )
    
    args = parser.parse_args()
    
    content_path = Path(args.content_path)
    model_dir = content_path / 'Model'
    
    if not model_dir.exists():
        logger.error(f"Model directory not found: {model_dir}")
        return
    
    # 加载配置以获取类别名称
    config_path = content_path / 'config.json'
    if config_path.exists():
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # 获取类别名称
        class_names = config.get('CLASSES', [str(i) for i in range(10)])
    else:
        logger.warning(f"Config file not found: {config_path}")
        logger.warning("Using default class names: 0-9")
        class_names = [str(i) for i in range(10)]
    
    # 设置输出目录
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = model_dir / 'visualizations'
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info("\n" + "="*70)
    logger.info("Generating Visualization Plots")
    logger.info("="*70)
    logger.info(f"Model directory: {model_dir}")
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Epochs: {args.start_epoch} - {args.end_epoch}")
    logger.info(f"DPI: {args.dpi}")
    logger.info(f"Correct point size: {args.correct_size}")
    logger.info(f"Incorrect outer size: {args.incorrect_outer_size}")
    logger.info(f"Incorrect inner size: {args.incorrect_inner_size}")
    logger.info(f"Alpha: {args.alpha}")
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
        
        # 加载数据
        data = load_epoch_data(epoch_dir)
        if data is None:
            logger.error(f"  ❌ Failed to load data for Epoch {epoch}")
            fail_count += 1
            continue
        
        # 生成可视化
        try:
            output_path = output_dir / f'epoch_{epoch:03d}.png'
            generate_visualization(
                epoch=epoch,
                embedding=data['embedding'],
                labels=data['labels'],
                predictions=data['predictions'],
                background=data['background'],
                output_path=output_path,
                class_names=class_names,
                dpi=args.dpi,
                correct_size=args.correct_size,
                incorrect_outer_size=args.incorrect_outer_size,
                incorrect_inner_size=args.incorrect_inner_size,
                alpha=args.alpha
            )
            success_count += 1
            
        except Exception as e:
            logger.error(f"  ❌ Failed to generate visualization: {e}")
            import traceback
            traceback.print_exc()
            fail_count += 1
        
        # 每 10 个 epoch 报告一次进度
        if epoch % 10 == 0:
            logger.info(f"  Progress: {epoch}/{args.end_epoch} epochs")
    
    logger.info("\n" + "="*70)
    logger.info("✓ Visualization generation completed!")
    logger.info("="*70)
    logger.info(f"Success: {success_count} epochs")
    logger.info(f"Failed: {fail_count} epochs")
    logger.info(f"Output directory: {output_dir}")
    logger.info("="*70)


if __name__ == '__main__':
    main()
