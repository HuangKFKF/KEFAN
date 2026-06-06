#!/usr/bin/env python3
"""
诊断 TimeVis 可视化模型训练质量
分析训练日志，判断训练是否充分
"""

import argparse
from pathlib import Path
import json
import numpy as np
import matplotlib.pyplot as plt

def analyze_training_log(log_file):
    """
    分析训练日志文件
    
    Args:
        log_file: 日志文件路径
    """
    print(f"\n{'='*70}")
    print(f"Training Quality Diagnosis")
    print(f"{'='*70}\n")
    
    # 读取日志文件
    with open(log_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # 解析损失值
    epochs = []
    umap_losses = []
    recon_losses = []
    temporal_losses = []
    total_losses = []
    
    for line in lines:
        if 'umap:' in line and 'recon_l:' in line and 'loss:' in line:
            try:
                # 解析格式：umap:0.3000  recon_l:0.0500  temporal_l:0.0200  loss:0.3700
                parts = line.split()
                umap = float(parts[0].split(':')[1])
                recon = float(parts[1].split(':')[1])
                temporal = float(parts[2].split(':')[1])
                total = float(parts[3].split(':')[1])
                
                epochs.append(len(epochs) + 1)
                umap_losses.append(umap)
                recon_losses.append(recon)
                temporal_losses.append(temporal)
                total_losses.append(total)
            except:
                continue
    
    if len(epochs) == 0:
        print("❌ No training data found in log file!")
        return
    
    # 分析结果
    print(f"📊 Training Statistics:")
    print(f"  Total Epochs: {len(epochs)}")
    print(f"  Initial Loss: {total_losses[0]:.4f}")
    print(f"  Final Loss: {total_losses[-1]:.4f}")
    print(f"  Loss Reduction: {total_losses[0] - total_losses[-1]:.4f} ({(1 - total_losses[-1]/total_losses[0])*100:.1f}%)")
    print()
    
    # 检查收敛情况
    print(f"📈 Convergence Analysis:")
    
    # UMAP Loss
    umap_initial = umap_losses[0]
    umap_final = umap_losses[-1]
    umap_reduction = (1 - umap_final/umap_initial) * 100
    print(f"  UMAP Loss:")
    print(f"    Initial: {umap_initial:.4f}")
    print(f"    Final: {umap_final:.4f}")
    print(f"    Reduction: {umap_reduction:.1f}%")
    if umap_final < 0.5:
        print(f"    Status: ✅ Good (< 0.5)")
    elif umap_final < 1.0:
        print(f"    Status: ⚠️  Acceptable (0.5-1.0)")
    else:
        print(f"    Status: ❌ Poor (> 1.0) - Training insufficient!")
    print()
    
    # Recon Loss
    recon_initial = recon_losses[0]
    recon_final = recon_losses[-1]
    recon_reduction = (1 - recon_final/recon_initial) * 100
    print(f"  Reconstruction Loss:")
    print(f"    Initial: {recon_initial:.4f}")
    print(f"    Final: {recon_final:.4f}")
    print(f"    Reduction: {recon_reduction:.1f}%")
    if recon_final < 0.1:
        print(f"    Status: ✅ Good (< 0.1)")
    elif recon_final < 0.3:
        print(f"    Status: ⚠️  Acceptable (0.1-0.3)")
    else:
        print(f"    Status: ❌ Poor (> 0.3) - Training insufficient!")
    print()
    
    # Total Loss
    total_initial = total_losses[0]
    total_final = total_losses[-1]
    total_reduction = (1 - total_final/total_initial) * 100
    print(f"  Total Loss:")
    print(f"    Initial: {total_initial:.4f}")
    print(f"    Final: {total_final:.4f}")
    print(f"    Reduction: {total_reduction:.1f}%")
    if total_final < 0.7:
        print(f"    Status: ✅ Good (< 0.7)")
    elif total_final < 1.5:
        print(f"    Status: ⚠️  Acceptable (0.7-1.5)")
    else:
        print(f"    Status: ❌ Poor (> 1.5) - Training insufficient!")
    print()
    
    # 检查早停
    print(f"🛑 Early Stopping Analysis:")
    if len(epochs) < 10:
        print(f"  ⚠️  WARNING: Only {len(epochs)} epochs trained!")
        print(f"  This is likely too few. Recommended: 15-20 epochs minimum.")
    else:
        print(f"  ✅ Trained {len(epochs)} epochs (sufficient)")
    
    # 检查最后几个 epochs 的损失变化
    if len(epochs) >= 5:
        last_5_losses = total_losses[-5:]
        loss_changes = [last_5_losses[i] - last_5_losses[i+1] for i in range(len(last_5_losses)-1)]
        avg_change = np.mean(loss_changes)
        
        print(f"  Last 5 epochs loss change: {avg_change:.6f}")
        if avg_change < 0.001:
            print(f"  Status: ✅ Converged (change < 0.001)")
        elif avg_change < 0.005:
            print(f"  Status: ⚠️  Slow convergence (0.001-0.005)")
        else:
            print(f"  Status: ❌ Still decreasing (> 0.005) - May need more epochs!")
    print()
    
    # 总体评估
    print(f"🎯 Overall Assessment:")
    
    issues = []
    if len(epochs) < 10:
        issues.append("Too few epochs")
    if umap_final > 1.0:
        issues.append("UMAP loss too high")
    if recon_final > 0.3:
        issues.append("Reconstruction loss too high")
    if total_final > 1.5:
        issues.append("Total loss too high")
    if len(epochs) >= 5 and np.mean(loss_changes) > 0.005:
        issues.append("Loss still decreasing significantly")
    
    if len(issues) == 0:
        print(f"  ✅ Training quality: GOOD")
        print(f"  The model is well-trained and should produce good visualizations.")
    else:
        print(f"  ❌ Training quality: INSUFFICIENT")
        print(f"  Issues found:")
        for issue in issues:
            print(f"    - {issue}")
        print()
        print(f"  💡 Recommendations:")
        print(f"    1. Increase MAX_EPOCH to 30")
        print(f"    2. Increase S_N_EPOCHS to 15")
        print(f"    3. Increase PATIENT to 5")
        print(f"    4. Check if early stopping threshold is too large (should be 1e-3)")
    
    print(f"\n{'='*70}\n")
    
    # 绘制损失曲线
    plot_losses(epochs, umap_losses, recon_losses, temporal_losses, total_losses)


def plot_losses(epochs, umap_losses, recon_losses, temporal_losses, total_losses):
    """
    绘制损失曲线
    """
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # UMAP Loss
    axes[0, 0].plot(epochs, umap_losses, 'b-', linewidth=2, marker='o', markersize=4)
    axes[0, 0].axhline(y=0.5, color='g', linestyle='--', label='Good threshold (0.5)')
    axes[0, 0].axhline(y=1.0, color='orange', linestyle='--', label='Acceptable threshold (1.0)')
    axes[0, 0].set_xlabel('Epoch')
    axes[0, 0].set_ylabel('UMAP Loss')
    axes[0, 0].set_title('UMAP Loss (Topology Preservation)')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)
    
    # Reconstruction Loss
    axes[0, 1].plot(epochs, recon_losses, 'r-', linewidth=2, marker='o', markersize=4)
    axes[0, 1].axhline(y=0.1, color='g', linestyle='--', label='Good threshold (0.1)')
    axes[0, 1].axhline(y=0.3, color='orange', linestyle='--', label='Acceptable threshold (0.3)')
    axes[0, 1].set_xlabel('Epoch')
    axes[0, 1].set_ylabel('Reconstruction Loss')
    axes[0, 1].set_title('Reconstruction Loss')
    axes[0, 1].legend()
    axes[0, 1].grid(True, alpha=0.3)
    
    # Temporal Loss
    axes[1, 0].plot(epochs, temporal_losses, 'g-', linewidth=2, marker='o', markersize=4)
    axes[1, 0].set_xlabel('Epoch')
    axes[1, 0].set_ylabel('Temporal Loss')
    axes[1, 0].set_title('Temporal Loss (Consistency)')
    axes[1, 0].grid(True, alpha=0.3)
    
    # Total Loss
    axes[1, 1].plot(epochs, total_losses, 'purple', linewidth=2, marker='o', markersize=4)
    axes[1, 1].axhline(y=0.7, color='g', linestyle='--', label='Good threshold (0.7)')
    axes[1, 1].axhline(y=1.5, color='orange', linestyle='--', label='Acceptable threshold (1.5)')
    axes[1, 1].set_xlabel('Epoch')
    axes[1, 1].set_ylabel('Total Loss')
    axes[1, 1].set_title('Total Loss')
    axes[1, 1].legend()
    axes[1, 1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('training_loss_curves.png', dpi=150, bbox_inches='tight')
    print(f"📊 Loss curves saved to: training_loss_curves.png")


def check_config(config_path):
    """
    检查配置文件参数
    """
    print(f"\n{'='*70}")
    print(f"Configuration Check")
    print(f"{'='*70}\n")
    
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    # 获取 DVI 配置
    if 'DVI' in config:
        vis_config = config['DVI'].get('VISUALIZATION', {})
    else:
        vis_config = config.get('VISUALIZATION', {})
    
    # 检查关键参数
    params = {
        'MAX_EPOCH': (vis_config.get('MAX_EPOCH', 'Not set'), 20, 30),
        'S_N_EPOCHS': (vis_config.get('S_N_EPOCHS', 'Not set'), 10, 15),
        'PATIENT': (vis_config.get('PATIENT', 'Not set'), 3, 5),
        'N_NEIGHBORS': (vis_config.get('N_NEIGHBORS', 'Not set'), 15, 20),
        'LAMBDA1': (vis_config.get('LAMBDA1', 'Not set'), 1.0, 1.0),
        'LAMBDA2': (vis_config.get('LAMBDA2', 'Not set'), 1.0, 1.0),
    }
    
    print(f"📋 Current Configuration:")
    print(f"{'Parameter':<15} {'Current':<12} {'Recommended':<15} {'High Quality':<15} {'Status'}")
    print(f"{'-'*70}")
    
    for param, (current, recommended, high_quality) in params.items():
        if current == 'Not set':
            status = "❌ Not set"
        elif isinstance(current, (int, float)):
            if current >= recommended:
                status = "✅ Good"
            else:
                status = f"⚠️  Low (< {recommended})"
        else:
            status = "❓ Unknown"
        
        print(f"{param:<15} {str(current):<12} {str(recommended):<15} {str(high_quality):<15} {status}")
    
    print(f"\n{'='*70}\n")


def main():
    parser = argparse.ArgumentParser(
        description='Diagnose TimeVis training quality'
    )
    parser.add_argument(
        '--log',
        type=str,
        help='Path to training log file'
    )
    parser.add_argument(
        '--config',
        type=str,
        help='Path to config.json file'
    )
    
    args = parser.parse_args()
    
    if args.config:
        check_config(args.config)
    
    if args.log:
        analyze_training_log(args.log)
    
    if not args.log and not args.config:
        print("Please provide --log or --config argument")
        print("Example:")
        print("  python diagnose_training_quality.py --log training.log")
        print("  python diagnose_training_quality.py --config config.json")
        print("  python diagnose_training_quality.py --log training.log --config config.json")


if __name__ == '__main__':
    main()
