#!/usr/bin/env python3
"""
可视化评价指标
"""

import json
import argparse
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

def plot_metrics(eval_file, output_dir):
    """
    绘制评价指标图表
    
    Args:
        eval_file: evaluation.json 文件路径
        output_dir: 输出目录
    """
    with open(eval_file, 'r') as f:
        evaluation = json.load(f)
    
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True, parents=True)
    
    # 提取 epochs
    epochs = sorted([int(k) for k in evaluation.get('train_acc', {}).keys()])
    
    if not epochs:
        print("❌ No evaluation data found")
        return
    
    print(f"Found {len(epochs)} epochs: {epochs}")
    
    # ========== 图 1：分类准确率 ==========
    fig, ax = plt.subplots(figsize=(10, 6))
    
    train_acc = [evaluation['train_acc'][str(e)] for e in epochs]
    test_acc = [evaluation['test_acc'][str(e)] for e in epochs]
    
    ax.plot(epochs, train_acc, 'o-', label='Train Accuracy', linewidth=2, markersize=6)
    ax.plot(epochs, test_acc, 's-', label='Test Accuracy', linewidth=2, markersize=6)
    
    ax.set_xlabel('Epoch', fontsize=12)
    ax.set_ylabel('Accuracy', fontsize=12)
    ax.set_title('Classification Accuracy', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'accuracy.png', dpi=150, bbox_inches='tight')
    plt.close()
    print(f"✓ Saved: {output_dir / 'accuracy.png'}")
    
    # ========== 图 2：预测保持率（PPR） ==========
    fig, ax = plt.subplots(figsize=(10, 6))
    
    ppr_train = [evaluation['ppr_train'][str(e)] for e in epochs]
    ppr_test = [evaluation['ppr_test'][str(e)] for e in epochs]
    
    ax.plot(epochs, ppr_train, 'o-', label='PPR Train', linewidth=2, markersize=6, color='#2ecc71')
    ax.plot(epochs, ppr_test, 's-', label='PPR Test', linewidth=2, markersize=6, color='#3498db')
    
    ax.set_xlabel('Epoch', fontsize=12)
    ax.set_ylabel('Prediction Preservation Rate', fontsize=12)
    ax.set_title('Prediction Preservation Rate (PPR)', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    ax.set_ylim([0.8, 1.0])
    
    plt.tight_layout()
    plt.savefig(output_dir / 'ppr.png', dpi=150, bbox_inches='tight')
    plt.close()
    print(f"✓ Saved: {output_dir / 'ppr.png'}")
    
    # ========== 图 3：邻域保持性（NN） ==========
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # 获取 n_neighbors 值
    first_epoch = str(epochs[0])
    n_neighbors_keys = list(evaluation['nn_train'][first_epoch].keys())
    n_neighbors = int(n_neighbors_keys[0]) if n_neighbors_keys else 15
    
    nn_train = [evaluation['nn_train'][str(e)][str(n_neighbors)] for e in epochs]
    nn_test = [evaluation['nn_test'][str(e)][str(n_neighbors)] for e in epochs]
    
    ax.plot(epochs, nn_train, 'o-', label=f'NN Train (k={n_neighbors})', linewidth=2, markersize=6, color='#e74c3c')
    ax.plot(epochs, nn_test, 's-', label=f'NN Test (k={n_neighbors})', linewidth=2, markersize=6, color='#9b59b6')
    
    ax.axhline(y=n_neighbors, color='gray', linestyle='--', alpha=0.5, label=f'Perfect (k={n_neighbors})')
    
    ax.set_xlabel('Epoch', fontsize=12)
    ax.set_ylabel('Preserved Neighbors', fontsize=12)
    ax.set_title(f'Neighbor Preservation (k={n_neighbors})', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    ax.set_ylim([0, n_neighbors + 1])
    
    plt.tight_layout()
    plt.savefig(output_dir / 'nn_preservation.png', dpi=150, bbox_inches='tight')
    plt.close()
    print(f"✓ Saved: {output_dir / 'nn_preservation.png'}")
    
    # ========== 图 4：可视化错误数量 ==========
    fig, ax = plt.subplots(figsize=(10, 6))
    
    vis_error_train = [evaluation['vis_error_train'][str(e)] for e in epochs]
    vis_error_test = [evaluation['vis_error_test'][str(e)] for e in epochs]
    
    ax.plot(epochs, vis_error_train, 'o-', label='Vis Error Train', linewidth=2, markersize=6, color='#e67e22')
    ax.plot(epochs, vis_error_test, 's-', label='Vis Error Test', linewidth=2, markersize=6, color='#f39c12')
    
    ax.set_xlabel('Epoch', fontsize=12)
    ax.set_ylabel('Number of Errors', fontsize=12)
    ax.set_title('Visualization Errors', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'vis_errors.png', dpi=150, bbox_inches='tight')
    plt.close()
    print(f"✓ Saved: {output_dir / 'vis_errors.png'}")
    
    # ========== 图 5：综合对比 ==========
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # 子图 1：准确率
    axes[0, 0].plot(epochs, train_acc, 'o-', label='Train', linewidth=2, markersize=5)
    axes[0, 0].plot(epochs, test_acc, 's-', label='Test', linewidth=2, markersize=5)
    axes[0, 0].set_xlabel('Epoch')
    axes[0, 0].set_ylabel('Accuracy')
    axes[0, 0].set_title('Classification Accuracy', fontweight='bold')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)
    
    # 子图 2：PPR
    axes[0, 1].plot(epochs, ppr_train, 'o-', label='Train', linewidth=2, markersize=5, color='#2ecc71')
    axes[0, 1].plot(epochs, ppr_test, 's-', label='Test', linewidth=2, markersize=5, color='#3498db')
    axes[0, 1].set_xlabel('Epoch')
    axes[0, 1].set_ylabel('PPR')
    axes[0, 1].set_title('Prediction Preservation Rate', fontweight='bold')
    axes[0, 1].legend()
    axes[0, 1].grid(True, alpha=0.3)
    axes[0, 1].set_ylim([0.8, 1.0])
    
    # 子图 3：NN
    axes[1, 0].plot(epochs, nn_train, 'o-', label='Train', linewidth=2, markersize=5, color='#e74c3c')
    axes[1, 0].plot(epochs, nn_test, 's-', label='Test', linewidth=2, markersize=5, color='#9b59b6')
    axes[1, 0].axhline(y=n_neighbors, color='gray', linestyle='--', alpha=0.5)
    axes[1, 0].set_xlabel('Epoch')
    axes[1, 0].set_ylabel('Preserved Neighbors')
    axes[1, 0].set_title(f'Neighbor Preservation (k={n_neighbors})', fontweight='bold')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)
    
    # 子图 4：可视化错误
    axes[1, 1].plot(epochs, vis_error_train, 'o-', label='Train', linewidth=2, markersize=5, color='#e67e22')
    axes[1, 1].plot(epochs, vis_error_test, 's-', label='Test', linewidth=2, markersize=5, color='#f39c12')
    axes[1, 1].set_xlabel('Epoch')
    axes[1, 1].set_ylabel('Number of Errors')
    axes[1, 1].set_title('Visualization Errors', fontweight='bold')
    axes[1, 1].legend()
    axes[1, 1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'metrics_summary.png', dpi=150, bbox_inches='tight')
    plt.close()
    print(f"✓ Saved: {output_dir / 'metrics_summary.png'}")
    
    # ========== 打印统计信息 ==========
    print("\n" + "="*70)
    print("Metrics Statistics")
    print("="*70)
    print(f"Train Accuracy: {np.mean(train_acc):.4f} ± {np.std(train_acc):.4f}")
    print(f"Test Accuracy:  {np.mean(test_acc):.4f} ± {np.std(test_acc):.4f}")
    print(f"PPR Train:      {np.mean(ppr_train):.4f} ± {np.std(ppr_train):.4f}")
    print(f"PPR Test:       {np.mean(ppr_test):.4f} ± {np.std(ppr_test):.4f}")
    print(f"NN Train:       {np.mean(nn_train):.2f} ± {np.std(nn_train):.2f} / {n_neighbors}")
    print(f"NN Test:        {np.mean(nn_test):.2f} ± {np.std(nn_test):.2f} / {n_neighbors}")
    print(f"Vis Error Train: {np.mean(vis_error_train):.0f} ± {np.std(vis_error_train):.0f}")
    print(f"Vis Error Test:  {np.mean(vis_error_test):.0f} ± {np.std(vis_error_test):.0f}")
    print("="*70 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description='Plot evaluation metrics'
    )
    parser.add_argument(
        '--eval_file',
        type=str,
        required=True,
        help='Path to evaluation.json or core_metrics.json'
    )
    parser.add_argument(
        '--output_dir',
        type=str,
        default=None,
        help='Output directory (default: same as eval_file directory)'
    )
    
    args = parser.parse_args()
    
    eval_file = Path(args.eval_file)
    
    if not eval_file.exists():
        print(f"❌ File not found: {eval_file}")
        return
    
    if args.output_dir is None:
        output_dir = eval_file.parent / 'evaluation_plots'
    else:
        output_dir = Path(args.output_dir)
    
    print("\n" + "="*70)
    print("Plotting Evaluation Metrics")
    print("="*70)
    print(f"Input: {eval_file}")
    print(f"Output: {output_dir}")
    print("="*70 + "\n")
    
    plot_metrics(eval_file, output_dir)
    
    print("\n" + "="*70)
    print("✓ Plots generated!")
    print("="*70 + "\n")


if __name__ == '__main__':
    main()
