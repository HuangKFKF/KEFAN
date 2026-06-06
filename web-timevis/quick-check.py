#!/usr/bin/env python3
"""快速检查脚本 - 验证环境和服务状态"""

import sys
import os
from pathlib import Path

print("=" * 80)
print("环境检查".center(80))
print("=" * 80)

# 检查 Python 版本
print(f"\nPython 版本: {sys.version}")
print(f"Python 路径: {sys.executable}")

# 检查当前目录
print(f"\n当前目录: {os.getcwd()}")

# 检查数据文件
data_path = Path("../training_dynamic")
print(f"\n数据目录: {data_path.absolute()}")
print(f"数据目录存在: {data_path.exists()}")

if data_path.exists():
    config_file = data_path / "config.json"
    print(f"配置文件存在: {config_file.exists()}")
    
    epoch_dirs = list((data_path / "Model").glob("Epoch_*"))
    print(f"Epoch 目录数量: {len(epoch_dirs)}")

# 检查后端文件
backend_path = Path("backend")
print(f"\n后端目录: {backend_path.absolute()}")
print(f"后端目录存在: {backend_path.exists()}")

if backend_path.exists():
    main_file = backend_path / "app" / "main.py"
    print(f"主文件存在: {main_file.exists()}")

# 检查测试脚本
test_scripts = [
    "test-integration-recommendation.py",
    "test-integration-feedback.py",
    "test-integration-anomaly.py",
    "run-integration-tests.py"
]

print(f"\n测试脚本:")
for script in test_scripts:
    exists = Path(script).exists()
    status = "✓" if exists else "✗"
    print(f"  {status} {script}")

# 检查关键 Python 包
print(f"\nPython 包检查:")
packages = ["fastapi", "uvicorn", "sqlalchemy", "numpy", "torch"]
for package in packages:
    try:
        __import__(package)
        print(f"  ✓ {package}")
    except ImportError:
        print(f"  ✗ {package} - 未安装")

print("\n" + "=" * 80)
print("检查完成".center(80))
print("=" * 80)
