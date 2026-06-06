"""
创建快速测试数据集
用于验证训练功能，大幅减少数据量和训练时间
"""
import os
import json
import shutil
import numpy as np
import torch
from pathlib import Path


def create_quick_test_dataset(
    source_dir="training_dynamic",
    output_dir="training_dynamic_quick_test",
    train_samples=1000,  # 减少到 1000（原来 50000）
    test_samples=200     # 减少到 200（原来 10000）
):
    """
    创建快速测试数据集
    
    Args:
        source_dir: 源数据集目录
        output_dir: 输出目录
        train_samples: 训练样本数量
        test_samples: 测试样本数量
    """
    source_path = Path(source_dir)
    output_path = Path(output_dir)
    
    print("="*60)
    print("创建快速测试数据集")
    print("="*60)
    print()
    
    # 检查源目录
    if not source_path.exists():
        print(f"❌ 源目录不存在: {source_path}")
        return
    
    print(f"📂 源目录: {source_path}")
    print(f"📂 输出目录: {output_path}")
    print(f"📊 训练样本: {train_samples}")
    print(f"📊 测试样本: {test_samples}")
    print()
    
    # 创建输出目录
    output_path.mkdir(parents=True, exist_ok=True)
    
    # 1. 复制并修改 config.json
    print("[1/6] 处理配置文件...")
    config_path = source_path / "config.json"
    if config_path.exists():
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # 修改训练参数以加快速度
        if "TRAINING" in config:
            config["TRAINING"]["train_num"] = train_samples
            config["TRAINING"]["test_num"] = test_samples
            # 增加 batch size
            if "loader_tr_args" in config["TRAINING"]:
                config["TRAINING"]["loader_tr_args"]["batch_size"] = 256
            if "loader_te_args" in config["TRAINING"]:
                config["TRAINING"]["loader_te_args"]["batch_size"] = 256
        
        # 修改 TimeVis 参数
        if "TimeVis" in config:
            config["TimeVis"]["EPOCH_START"] = 1
            config["TimeVis"]["EPOCH_END"] = 2  # 只训练 2 个 epochs
            config["TimeVis"]["EPOCH_PERIOD"] = 1
            if "TRAINING" in config["TimeVis"]:
                config["TimeVis"]["TRAINING"]["train_num"] = train_samples
                config["TimeVis"]["TRAINING"]["test_num"] = test_samples
        
        # 保存修改后的配置
        with open(output_path / "config.json", 'w') as f:
            json.dump(config, f, indent=2)
        
        print("✅ 配置文件已创建")
    else:
        print("❌ 配置文件不存在")
        return
    
    # 2. 处理标签文件
    print("\n[2/6] 处理标签文件...")
    for label_file in ["clean_label.json", "noisy_label.json"]:
        label_path = source_path / label_file
        if label_path.exists():
            with open(label_path, 'r') as f:
                labels = json.load(f)
            
            # 只保留前 N 个样本的标签
            if isinstance(labels, list):
                labels = labels[:train_samples + test_samples]
            elif isinstance(labels, dict):
                # 如果是字典格式，保留前 N 个键
                keys = list(labels.keys())[:train_samples + test_samples]
                labels = {k: labels[k] for k in keys}
            
            with open(output_path / label_file, 'w') as f:
                json.dump(labels, f)
            
            print(f"✅ {label_file} 已创建")
    
    # 3. 处理训练数据
    print("\n[3/6] 处理训练数据...")
    train_data_dir = source_path / "Training_data"
    output_train_dir = output_path / "Training_data"
    output_train_dir.mkdir(exist_ok=True)
    
    if train_data_dir.exists():
        # 加载并裁剪训练数据
        data_file = train_data_dir / "training_dataset_data.pth"
        label_file = train_data_dir / "training_dataset_label.pth"
        
        if data_file.exists() and label_file.exists():
            data = torch.load(data_file, map_location='cpu')
            labels = torch.load(label_file, map_location='cpu')
            
            # 只保留前 N 个样本
            data = data[:train_samples]
            labels = labels[:train_samples]
            
            # 保存
            torch.save(data, output_train_dir / "training_dataset_data.pth")
            torch.save(labels, output_train_dir / "training_dataset_label.pth")
            
            print(f"✅ 训练数据已创建: {train_samples} 样本")
            print(f"   数据形状: {data.shape}")
        else:
            print("❌ 训练数据文件不存在")
    
    # 4. 处理测试数据
    print("\n[4/6] 处理测试数据...")
    test_data_dir = source_path / "Testing_data"
    output_test_dir = output_path / "Testing_data"
    output_test_dir.mkdir(exist_ok=True)
    
    if test_data_dir.exists():
        # 加载并裁剪测试数据
        data_file = test_data_dir / "testing_dataset_data.pth"
        label_file = test_data_dir / "testing_dataset_label.pth"
        
        if data_file.exists() and label_file.exists():
            data = torch.load(data_file, map_location='cpu')
            labels = torch.load(label_file, map_location='cpu')
            
            # 只保留前 N 个样本
            data = data[:test_samples]
            labels = labels[:test_samples]
            
            # 保存
            torch.save(data, output_test_dir / "testing_dataset_data.pth")
            torch.save(labels, output_test_dir / "testing_dataset_label.pth")
            
            print(f"✅ 测试数据已创建: {test_samples} 样本")
            print(f"   数据形状: {data.shape}")
        else:
            print("❌ 测试数据文件不存在")
    
    # 5. 创建 Model 目录
    print("\n[5/6] 创建 Model 目录...")
    model_dir = output_path / "Model"
    model_dir.mkdir(exist_ok=True)
    print("✅ Model 目录已创建")
    
    # 6. 复制 sprites（如果存在且需要）
    print("\n[6/6] 处理 sprites...")
    sprites_dir = source_path / "sprites"
    if sprites_dir.exists():
        output_sprites_dir = output_path / "sprites"
        output_sprites_dir.mkdir(exist_ok=True)
        
        # 只复制前 100 个 sprites（用于可视化）
        sprite_files = sorted(sprites_dir.glob("*.png"))[:100]
        for sprite_file in sprite_files:
            shutil.copy(sprite_file, output_sprites_dir / sprite_file.name)
        
        print(f"✅ 已复制 {len(sprite_files)} 个 sprites")
    else:
        print("ℹ️  源目录没有 sprites")
    
    print()
    print("="*60)
    print("✅ 快速测试数据集创建完成！")
    print("="*60)
    print()
    print(f"📂 输出目录: {output_path.absolute()}")
    print(f"📊 总样本数: {train_samples + test_samples}")
    print(f"📊 训练样本: {train_samples}")
    print(f"📊 测试样本: {test_samples}")
    print()
    print("预计训练时间: 5-10 分钟（取决于硬件）")
    print()
    print("下一步:")
    print("1. 打包数据集:")
    print(f"   powershell Compress-Archive -Path {output_dir} -DestinationPath {output_dir}.zip")
    print("2. 在 Web 界面上传 ZIP 文件")
    print("3. 创建训练任务（使用 2 个 epochs）")
    print()


if __name__ == "__main__":
    import sys
    
    # 检查依赖
    try:
        import torch
        import numpy as np
    except ImportError as e:
        print(f"❌ 缺少依赖: {e}")
        print("\n请安装:")
        print("  pip install torch numpy")
        sys.exit(1)
    
    # 创建快速测试数据集
    create_quick_test_dataset()
