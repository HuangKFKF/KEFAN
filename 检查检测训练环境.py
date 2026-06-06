#!/usr/bin/env python3
"""
检测训练环境检查脚本
验证所有依赖和工具是否就绪
"""

import sys
import os
from pathlib import Path
import importlib


def print_section(title):
    """打印分隔线"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def check_python_version():
    """检查 Python 版本"""
    print("\n📌 检查 Python 版本...")
    version = sys.version_info
    print(f"   Python {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("   ❌ 需要 Python 3.8 或更高版本")
        return False
    
    print("   ✅ Python 版本符合要求")
    return True


def check_package(package_name, import_name=None):
    """检查 Python 包是否安装"""
    if import_name is None:
        import_name = package_name
    
    try:
        module = importlib.import_module(import_name)
        version = getattr(module, '__version__', 'unknown')
        print(f"   ✅ {package_name}: {version}")
        return True
    except ImportError:
        print(f"   ❌ {package_name}: 未安装")
        return False


def check_dependencies():
    """检查所有依赖包"""
    print("\n📦 检查依赖包...")
    
    packages = [
        ('torch', 'torch'),
        ('torchvision', 'torchvision'),
        ('numpy', 'numpy'),
        ('PIL', 'PIL'),
        ('tqdm', 'tqdm'),
        ('scipy', 'scipy'),
        ('scikit-learn', 'sklearn'),
    ]
    
    all_ok = True
    for package_name, import_name in packages:
        if not check_package(package_name, import_name):
            all_ok = False
    
    return all_ok


def check_cuda():
    """检查 CUDA 是否可用"""
    print("\n🎮 检查 CUDA...")
    
    try:
        import torch
        if torch.cuda.is_available():
            print(f"   ✅ CUDA 可用")
            print(f"   - CUDA 版本: {torch.version.cuda}")
            print(f"   - GPU 数量: {torch.cuda.device_count()}")
            for i in range(torch.cuda.device_count()):
                print(f"   - GPU {i}: {torch.cuda.get_device_name(i)}")
            return True
        else:
            print("   ⚠️  CUDA 不可用 (将使用 CPU)")
            return False
    except Exception as e:
        print(f"   ❌ 检查 CUDA 时出错: {e}")
        return False


def check_scripts():
    """检查必需的脚本文件"""
    print("\n📄 检查脚本文件...")
    
    scripts = [
        'scripts/download_coco.py',
        'scripts/prepare_detection_data.py',
        'scripts/train_detection_timevis.py',
        '训练真实检测数据集.py'
    ]
    
    all_ok = True
    for script in scripts:
        script_path = Path(script)
        if script_path.exists():
            print(f"   ✅ {script}")
        else:
            print(f"   ❌ {script}: 文件不存在")
            all_ok = False
    
    return all_ok


def check_detection_module():
    """检查检测模块"""
    print("\n🔍 检查检测模块...")
    
    vis_path = Path('Vis')
    if not vis_path.exists():
        print("   ❌ Vis 目录不存在")
        return False
    
    detection_path = vis_path / 'detection'
    if not detection_path.exists():
        print("   ❌ Vis/detection 目录不存在")
        return False
    
    modules = [
        'feature_extractor.py',
        'data_loader.py',
        'timevis_adapter.py'
    ]
    
    all_ok = True
    for module in modules:
        module_path = detection_path / module
        if module_path.exists():
            print(f"   ✅ {module}")
        else:
            print(f"   ❌ {module}: 文件不存在")
            all_ok = False
    
    return all_ok


def check_disk_space():
    """检查磁盘空间"""
    print("\n💾 检查磁盘空间...")
    
    try:
        import shutil
        total, used, free = shutil.disk_usage(".")
        
        free_gb = free / (1024**3)
        print(f"   可用空间: {free_gb:.2f} GB")
        
        if free_gb < 5:
            print("   ⚠️  磁盘空间不足 (建议至少 5 GB)")
            return False
        else:
            print("   ✅ 磁盘空间充足")
            return True
    except Exception as e:
        print(f"   ⚠️  无法检查磁盘空间: {e}")
        return True


def check_coco_dataset():
    """检查 COCO 数据集"""
    print("\n📊 检查 COCO 数据集...")
    
    coco_path = Path('data/coco')
    val_images = coco_path / 'val2017'
    annotations = coco_path / 'annotations' / 'instances_val2017.json'
    
    if val_images.exists() and annotations.exists():
        num_images = len(list(val_images.glob('*.jpg')))
        print(f"   ✅ COCO 数据集已存在")
        print(f"   - 图像数量: {num_images}")
        print(f"   - 标注文件: {annotations}")
        return True
    else:
        print("   ⚠️  COCO 数据集未下载")
        print("   - 运行训练脚本时会自动下载")
        return False


def print_summary(results):
    """打印检查摘要"""
    print_section("检查摘要")
    
    all_passed = all(results.values())
    
    for check, passed in results.items():
        status = "✅" if passed else "❌"
        print(f"{status} {check}")
    
    print()
    if all_passed:
        print("🎉 所有检查通过！可以开始训练。")
        print()
        print("下一步:")
        print("  python 训练真实检测数据集.py --num-images 100 --epochs 1")
    else:
        print("⚠️  部分检查未通过，请先解决上述问题。")
        print()
        print("安装缺失的依赖:")
        print("  pip install torch torchvision numpy pillow tqdm scipy scikit-learn")


def main():
    print_section("🔍 检测训练环境检查")
    
    results = {
        "Python 版本": check_python_version(),
        "依赖包": check_dependencies(),
        "CUDA": check_cuda(),
        "脚本文件": check_scripts(),
        "检测模块": check_detection_module(),
        "磁盘空间": check_disk_space(),
        "COCO 数据集": check_coco_dataset()
    }
    
    print_summary(results)
    
    return all(results.values())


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
