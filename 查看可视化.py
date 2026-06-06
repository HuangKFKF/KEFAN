#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
直接查看训练可视化 - 无需Web界面
"""

import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import json

def load_and_visualize(epoch=1):
    """加载并可视化指定epoch的数据"""
    
    print(f"\n{'='*80}")
    print(f"  加载 Epoch {epoch} 可视化数据")
    print(f"{'='*80}\n")
    
    # 路径
    base_path = Path(f"training_dynamic/Model/Epoch_{epoch}")
    
    # 检查文件是否存在
    embedding_file = base_path / "embedding.npy"
    if not embedding_file.exists():
        print(f"❌ 文件不存在: {embedding_file}")
        return
    
    # 加载embedding（2D坐标）
    print("加载数据...")
    embedding = np.load(embedding_file)
    print(f"✅ 数据点数量: {len(embedding)}")
    print(f"   坐标范围: X[{embedding[:, 0].min():.2f}, {embedding[:, 0].max():.2f}], "
          f"Y[{embedding[:, 1].min():.2f}, {embedding[:, 1].max():.2f}]")
    
    # 加载评估数据
    eval_file = Path("training_dynamic/Model/evaluation_timevis.json")
    if eval_file.exists():
        with open(eval_file, 'r') as f:
            eval_data = json.load(f)
        
        train_acc = eval_data['train_acc'][str(epoch)]
        test_acc = eval_data['test_acc'][str(epoch)]
        
        print(f"✅ 训练准确率: {train_acc:.4f} ({train_acc*100:.2f}%)")
        print(f"✅ 测试准确率: {test_acc:.4f} ({test_acc*100:.2f}%)")
    else:
        train_acc = test_acc = 0
        print("⚠️  评估数据文件不存在")
    
    # 创建可视化
    print("\n生成可视化...")
    plt.figure(figsize=(14, 12))
    
    # 绘制散点图
    plt.scatter(embedding[:, 0], embedding[:, 1], 
                s=2, alpha=0.6, c='blue', edgecolors='none')
    
    # 设置标题和标签
    plt.title(f'Epoch {epoch} 可视化\n'
              f'训练准确率: {train_acc:.4f} | 测试准确率: {test_acc:.4f}',
              fontsize=16, pad=20)
    plt.xlabel('维度 1', fontsize=12)
    plt.ylabel('维度 2', fontsize=12)
    plt.grid(True, alpha=0.3, linestyle='--')
    
    # 添加统计信息
    info_text = f'数据点: {len(embedding)}\n'
    info_text += f'X范围: [{embedding[:, 0].min():.1f}, {embedding[:, 0].max():.1f}]\n'
    info_text += f'Y范围: [{embedding[:, 1].min():.1f}, {embedding[:, 1].max():.1f}]'
    
    plt.text(0.02, 0.98, info_text,
             transform=plt.gca().transAxes,
             fontsize=10,
             verticalalignment='top',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    plt.tight_layout()
    
    # 保存图片
    output_file = f'visualization_epoch_{epoch}.png'
    plt.savefig(output_file, dpi=150, bbox_inches='tight')
    print(f"✅ 可视化已保存到: {output_file}")
    
    # 显示图片
    print("\n正在显示可视化...")
    plt.show()
    
    print(f"\n{'='*80}")
    print("  完成！")
    print(f"{'='*80}\n")

def main():
    """主函数"""
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                          训练可视化查看器                                      ║
║                                                                              ║
║  直接加载和查看训练数据的2D可视化                                               ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    # 检查数据目录
    model_dir = Path("training_dynamic/Model")
    if not model_dir.exists():
        print("❌ 错误: training_dynamic/Model 目录不存在")
        print("   请确保在项目根目录运行此脚本")
        return
    
    # 查找可用的epochs
    available_epochs = []
    for i in range(1, 10):
        epoch_dir = model_dir / f"Epoch_{i}"
        if epoch_dir.exists() and (epoch_dir / "embedding.npy").exists():
            available_epochs.append(i)
    
    if not available_epochs:
        print("❌ 错误: 没有找到可用的训练数据")
        return
    
    print(f"找到 {len(available_epochs)} 个可用的Epoch: {available_epochs}")
    print()
    
    # 询问用户要查看哪个epoch
    if len(available_epochs) == 1:
        epoch = available_epochs[0]
        print(f"自动选择 Epoch {epoch}")
    else:
        print("请选择要查看的Epoch:")
        for i, e in enumerate(available_epochs, 1):
            print(f"  {i}. Epoch {e}")
        print(f"  0. 查看所有")
        
        try:
            choice = input("\n请输入选项 (默认=1): ").strip()
            if not choice:
                choice = "1"
            
            choice_num = int(choice)
            
            if choice_num == 0:
                # 查看所有
                for epoch in available_epochs:
                    load_and_visualize(epoch)
                return
            elif 1 <= choice_num <= len(available_epochs):
                epoch = available_epochs[choice_num - 1]
            else:
                print("无效选项，使用默认值")
                epoch = available_epochs[0]
        except:
            print("无效输入，使用默认值")
            epoch = available_epochs[0]
    
    # 加载并可视化
    load_and_visualize(epoch)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n用户中断")
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
