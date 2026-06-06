#!/usr/bin/env python3
"""
一键训练真实 COCO 检测数据集
自动下载、预处理、训练
"""

import os
import sys
import subprocess
from pathlib import Path
import argparse


def print_section(title):
    """打印分隔线"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70 + "\n")


def run_command(cmd, description):
    """运行命令"""
    print(f"▶ {description}")
    print(f"  命令: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=False)
        print(f"\n✅ {description} - 完成!\n")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n❌ {description} - 失败!")
        print(f"  错误: {e}\n")
        return False
    except FileNotFoundError:
        print(f"\n❌ 找不到命令: {cmd[0]}")
        print(f"  请确保已安装所需依赖\n")
        return False


def check_coco_exists(coco_root):
    """检查 COCO 数据集是否存在"""
    coco_path = Path(coco_root)
    val_images = coco_path / 'val2017'
    annotations = coco_path / 'annotations' / 'instances_val2017.json'
    
    if val_images.exists() and annotations.exists():
        num_images = len(list(val_images.glob('*.jpg')))
        print(f"✅ 找到 COCO 数据集: {coco_path}")
        print(f"   - 验证集图像: {num_images} 张")
        print(f"   - 标注文件: {annotations}")
        return True
    else:
        print(f"❌ COCO 数据集不存在: {coco_path}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='一键训练真实 COCO 检测数据集',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 快速测试 (100 张图像, 1 个 epoch)
  python 训练真实检测数据集.py --num-images 100 --epochs 1
  
  # 中等规模 (500 张图像, 3 个 epochs)
  python 训练真实检测数据集.py --num-images 500 --epochs 3
  
  # 完整训练 (1000 张图像, 10 个 epochs)
  python 训练真实检测数据集.py --num-images 1000 --epochs 10
        """
    )
    
    parser.add_argument(
        '--coco-root',
        type=str,
        default='./data/coco',
        help='COCO 数据集根目录 (默认: ./data/coco)'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        default='./training_dynamic_detection_real',
        help='输出目录 (默认: ./training_dynamic_detection_real)'
    )
    
    parser.add_argument(
        '--num-images',
        type=int,
        default=100,
        help='使用的图像数量 (默认: 100, 推荐: 100-1000)'
    )
    
    parser.add_argument(
        '--epochs',
        type=int,
        default=3,
        help='训练 epochs 数量 (默认: 3)'
    )
    
    parser.add_argument(
        '--skip-download',
        action='store_true',
        help='跳过 COCO 下载 (如果已下载)'
    )
    
    parser.add_argument(
        '--skip-preprocess',
        action='store_true',
        help='跳过数据预处理 (如果已预处理)'
    )
    
    parser.add_argument(
        '--use-ground-truth',
        action='store_true',
        help='使用 ground truth 标注 (而非模型检测)'
    )
    
    parser.add_argument(
        '--device',
        type=str,
        default='cuda',
        choices=['cuda', 'cpu'],
        help='计算设备 (默认: cuda)'
    )
    
    args = parser.parse_args()
    
    # 打印配置
    print_section("🎯 真实 COCO 检测数据集训练")
    print(f"📁 COCO 根目录: {args.coco_root}")
    print(f"📁 输出目录: {args.output_dir}")
    print(f"🖼️  图像数量: {args.num_images}")
    print(f"🔄 Epochs: {args.epochs}")
    print(f"💻 设备: {args.device}")
    print(f"📊 使用 Ground Truth: {'是' if args.use_ground_truth else '否'}")
    
    # 步骤 1: 检查/下载 COCO 数据集
    print_section("步骤 1/3: 准备 COCO 数据集")
    
    if args.skip_download:
        print("⏭️  跳过下载步骤")
        if not check_coco_exists(args.coco_root):
            print("\n❌ 错误: COCO 数据集不存在，但指定了 --skip-download")
            print("   请先下载 COCO 数据集或移除 --skip-download 参数")
            return False
    else:
        if check_coco_exists(args.coco_root):
            print("✅ COCO 数据集已存在，跳过下载")
        else:
            print("📥 开始下载 COCO 数据集...")
            print("   注意: 这可能需要较长时间 (~1.5 GB)")
            
            cmd = [
                sys.executable,
                'scripts/download_coco.py',
                '--output-dir', args.coco_root
            ]
            
            if not run_command(cmd, "下载 COCO 数据集"):
                print("\n❌ 下载失败，请检查网络连接或手动下载")
                print("   手动下载地址:")
                print("   - 图像: http://images.cocodataset.org/zips/val2017.zip")
                print("   - 标注: http://images.cocodataset.org/annotations/annotations_trainval2017.zip")
                return False
    
    # 步骤 2: 预处理数据
    print_section("步骤 2/3: 预处理检测数据")
    
    if args.skip_preprocess:
        print("⏭️  跳过预处理步骤")
        output_path = Path(args.output_dir)
        if not (output_path / 'config.json').exists():
            print("\n❌ 错误: 输出目录不存在或未预处理，但指定了 --skip-preprocess")
            return False
    else:
        print(f"🔄 预处理 {args.num_images} 张图像...")
        
        cmd = [
            sys.executable,
            'scripts/prepare_detection_data.py',
            '--coco-root', args.coco_root,
            '--output-dir', args.output_dir,
            '--max-images', str(args.num_images)
        ]
        
        if not run_command(cmd, "预处理检测数据"):
            return False
    
    # 步骤 3: 训练 TimeVis
    print_section("步骤 3/3: 训练 Detection TimeVis")
    
    print(f"🚀 开始训练 (Epochs 1-{args.epochs})...")
    
    cmd = [
        sys.executable,
        'scripts/train_detection_timevis.py',
        '--content_path', args.output_dir,
        '--start_epoch', '1',
        '--end_epoch', str(args.epochs),
        '--device', args.device
    ]
    
    if args.use_ground_truth:
        cmd.append('--use_ground_truth')
    
    if not run_command(cmd, "训练 Detection TimeVis"):
        return False
    
    # 完成!
    print_section("✅ 训练完成!")
    
    print("📊 训练结果:")
    print(f"   - 数据集目录: {Path(args.output_dir).absolute()}")
    print(f"   - 模型目录: {Path(args.output_dir).absolute() / 'Model'}")
    print(f"   - Epochs: 1-{args.epochs}")
    
    print("\n🌐 下一步:")
    print("   1. 启动 Web 服务:")
    print("      .\\一键启动.bat")
    print()
    print("   2. 访问浏览器:")
    print("      http://localhost:3000")
    print()
    print(f"   3. 选择数据集:")
    print(f"      {Path(args.output_dir).name}")
    print()
    print("   4. 查看检测可视化结果! 🎉")
    
    return True


if __name__ == '__main__':
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
