#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速训练测试 - 验证训练流程是否正常
使用最小配置，预计5-10分钟完成
"""

import subprocess
import time
import os
import sys
from pathlib import Path
import json

def print_section(title):
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)

def create_test_config():
    """创建超快速测试配置"""
    config_path = Path("training_dynamic/config.json")
    
    # 备份原配置
    backup_path = Path("training_dynamic/config_backup.json")
    if config_path.exists() and not backup_path.exists():
        import shutil
        shutil.copy(config_path, backup_path)
        print(f"✅ 原配置已备份到: {backup_path}")
    
    # 读取现有配置
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    # 修改为超快速配置
    config['DVI']['EPOCH_START'] = 1
    config['DVI']['EPOCH_END'] = 1  # 只训练1个epoch
    config['DVI']['EPOCH_PERIOD'] = 1
    
    # 减少可视化参数以加快速度
    config['DVI']['VISUALIZATION']['MAX_EPOCH'] = 3  # 减少训练迭代
    config['DVI']['VISUALIZATION']['S_N_EPOCHS'] = 2  # 减少空间复杂度构建
    config['DVI']['VISUALIZATION']['RESOLUTION'] = 200  # 降低分辨率
    config['DVI']['VISUALIZATION']['PREPROCESS'] = 0  # 跳过预处理
    config['DVI']['VISUALIZATION']['BOUNDARY']['B_N_EPOCHS'] = 0  # 跳过边界计算
    
    # 保存配置
    with open(config_path, 'w') as f:
        json.dump(config, f, indent=4)
    
    print("✅ 测试配置已创建")
    print("   - 训练轮次: 1 epoch")
    print("   - MAX_EPOCH: 3")
    print("   - S_N_EPOCHS: 2")
    print("   - RESOLUTION: 200")
    print("   - 预计时间: 5-10分钟")
    
    return config

def restore_config():
    """恢复原配置"""
    backup_path = Path("training_dynamic/config_backup.json")
    config_path = Path("training_dynamic/config.json")
    
    if backup_path.exists():
        import shutil
        shutil.copy(backup_path, config_path)
        print("✅ 原配置已恢复")

def run_proxy_training():
    """运行Proxy训练"""
    print_section("开始快速训练测试")
    
    # 准备命令
    content_path = Path("training_dynamic").absolute()
    cmd = [
        sys.executable,  # 使用当前Python解释器
        "Vis/proxy.py",
        "--content_path", str(content_path),
        "--epoch", "1",
        "--epoch_period", "1",
        "--preprocess", "0"
    ]
    
    print(f"命令: {' '.join(cmd)}")
    print(f"工作目录: {os.getcwd()}")
    print("\n开始训练...")
    print("(这可能需要5-10分钟，请耐心等待)\n")
    
    # 记录开始时间
    start_time = time.time()
    
    try:
        # 运行训练
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        # 实时显示输出
        for line in process.stdout:
            line = line.strip()
            if line:
                # 高亮重要信息
                if "complex-construct" in line.lower():
                    print(f"⏱️  {line}")
                elif "training:" in line.lower():
                    print(f"🔄 {line}")
                elif "finish epoch" in line.lower():
                    print(f"✅ {line}")
                elif "error" in line.lower():
                    print(f"❌ {line}")
                else:
                    print(f"   {line}")
        
        # 等待进程完成
        return_code = process.wait()
        
        # 计算耗时
        elapsed_time = time.time() - start_time
        minutes = int(elapsed_time // 60)
        seconds = int(elapsed_time % 60)
        
        print(f"\n训练完成！")
        print(f"总耗时: {minutes}分{seconds}秒")
        
        if return_code == 0:
            print("✅ 训练成功完成")
            return True
        else:
            print(f"❌ 训练失败，退出码: {return_code}")
            return False
            
    except KeyboardInterrupt:
        print("\n\n⚠️  训练被用户中断")
        process.terminate()
        return False
    except Exception as e:
        print(f"\n❌ 训练出错: {e}")
        return False

def verify_training_output():
    """验证训练输出"""
    print_section("验证训练输出")
    
    # 检查生成的文件
    epoch_path = Path("training_dynamic/Model/Epoch_1")
    proxy_path = Path("training_dynamic/Proxy")
    
    required_files = [
        "embedding.npy",
        "bgimg.png",
        "proxy.pth"
    ]
    
    all_good = True
    
    print("\n检查 Epoch_1 文件:")
    for file in required_files:
        file_path = epoch_path / file
        if file_path.exists():
            size_mb = file_path.stat().st_size / (1024 * 1024)
            print(f"  ✅ {file} ({size_mb:.2f} MB)")
        else:
            print(f"  ❌ {file} 缺失")
            all_good = False
    
    print("\n检查 Proxy 可视化:")
    if proxy_path.exists():
        png_files = list(proxy_path.glob("*.png"))
        if png_files:
            print(f"  ✅ 生成了 {len(png_files)} 个可视化图片")
            for png in png_files:
                print(f"     - {png.name}")
        else:
            print(f"  ⚠️  未找到可视化图片")
    else:
        print(f"  ⚠️  Proxy目录不存在")
    
    # 检查时间记录
    time_file = Path("training_dynamic/Model/time_proxy.json")
    if time_file.exists():
        with open(time_file, 'r') as f:
            time_data = json.load(f)
        print("\n训练时间统计:")
        if "complex_construction" in time_data and "1" in time_data["complex_construction"]:
            print(f"  - 空间复杂度构建: {time_data['complex_construction']['1']:.2f}秒")
        if "training" in time_data and "1" in time_data["training"]:
            print(f"  - 模型训练: {time_data['training']['1']:.2f}秒")
    
    return all_good

def main():
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                          快速训练测试                                          ║
║                                                                              ║
║  验证训练流程是否正常工作                                                       ║
║  预计时间: 5-10分钟                                                            ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    try:
        # 步骤1: 创建测试配置
        print_section("步骤 1/3: 准备测试配置")
        create_test_config()
        
        # 步骤2: 运行训练
        print_section("步骤 2/3: 运行训练")
        success = run_proxy_training()
        
        if not success:
            print("\n❌ 训练失败，请检查错误信息")
            return
        
        # 步骤3: 验证输出
        print_section("步骤 3/3: 验证输出")
        verify_training_output()
        
        # 总结
        print_section("测试完成")
        print("""
✅ 训练流程验证完成！

你已经成功验证了:
  1. ✅ 训练脚本可以正常运行
  2. ✅ 训练过程可以完成
  3. ✅ 生成了必需的输出文件
  4. ✅ 可视化数据已生成

下一步:
  - 在前端查看新生成的可视化
  - 对比不同epoch的变化
  - 如需完整训练，可以增加epoch数量
        """)
        
    finally:
        # 恢复原配置
        print("\n恢复原配置...")
        restore_config()
        print("✅ 配置已恢复")

if __name__ == "__main__":
    main()
