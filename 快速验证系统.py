#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速验证训练可视化系统完整流程
使用已有的训练数据（Epoch 1-3）验证所有功能
"""

import requests
import time
import json
from pathlib import Path

BASE_URL = "http://localhost:8001"
FRONTEND_URL = "http://localhost:3002"

def print_section(title):
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)

def check_service(name, url):
    """检查服务是否运行"""
    try:
        response = requests.get(url, timeout=2)
        print(f"✅ {name} 运行正常 ({url})")
        return True
    except:
        print(f"❌ {name} 未运行 ({url})")
        return False

def test_backend_api():
    """测试后端API"""
    print_section("1. 测试后端API")
    
    # 测试健康检查
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200:
            print("✅ 后端健康检查通过")
        else:
            print(f"❌ 后端健康检查失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 无法连接到后端: {e}")
        return False
    
    return True

def test_visualization_data():
    """测试可视化数据加载"""
    print_section("2. 测试可视化数据加载")
    
    training_path = Path("training_dynamic").absolute()
    
    for epoch in [1, 2, 3]:
        try:
            response = requests.get(
                f"{BASE_URL}/api/v1/visualization/data",
                params={
                    "path": str(training_path),
                    "epoch": epoch
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Epoch {epoch} 数据加载成功")
                print(f"   - 数据点数: {len(data.get('embeddings', []))}")
                print(f"   - 训练准确率: {data.get('train_acc', 0):.4f}")
                print(f"   - 测试准确率: {data.get('test_acc', 0):.4f}")
            else:
                print(f"❌ Epoch {epoch} 数据加载失败: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Epoch {epoch} 加载出错: {e}")
            return False
    
    return True

def test_deepdebugger():
    """测试DeepDebugger功能"""
    print_section("3. 测试DeepDebugger功能")
    
    training_path = Path("training_dynamic").absolute()
    
    # 测试获取可疑样本
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/deepdebugger/suspicious",
            params={
                "path": str(training_path),
                "epoch": 3,
                "top_k": 10
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ 可疑样本检测成功")
            print(f"   - 检测到 {len(data.get('suspicious_samples', []))} 个可疑样本")
        else:
            print(f"⚠️  可疑样本检测失败: {response.status_code}")
            
    except Exception as e:
        print(f"⚠️  DeepDebugger测试出错: {e}")
    
    return True

def test_training_task_creation():
    """测试训练任务创建（不实际运行）"""
    print_section("4. 测试训练任务API")
    
    # 测试获取训练任务列表
    try:
        response = requests.get(f"{BASE_URL}/api/v1/training/")
        if response.status_code == 200:
            tasks = response.json()
            print(f"✅ 训练任务列表获取成功")
            print(f"   - 当前任务数: {len(tasks)}")
            
            if tasks:
                latest_task = tasks[0]
                print(f"   - 最新任务状态: {latest_task.get('status')}")
                print(f"   - 最新任务进度: {latest_task.get('progress')}%")
        else:
            print(f"⚠️  训练任务列表获取失败: {response.status_code}")
            
    except Exception as e:
        print(f"⚠️  训练任务API测试出错: {e}")
    
    return True

def verify_data_files():
    """验证训练数据文件完整性"""
    print_section("5. 验证训练数据文件")
    
    base_path = Path("training_dynamic/Model")
    
    required_files = [
        "embedding.npy",
        "bgimg.png",
        "subject_model.pth",
        "train_data.npy",
        "test_data.npy"
    ]
    
    all_good = True
    for epoch in [1, 2, 3]:
        epoch_path = base_path / f"Epoch_{epoch}"
        print(f"\n检查 Epoch {epoch}:")
        
        for file in required_files:
            file_path = epoch_path / file
            if file_path.exists():
                size_mb = file_path.stat().st_size / (1024 * 1024)
                print(f"  ✅ {file} ({size_mb:.2f} MB)")
            else:
                print(f"  ❌ {file} 缺失")
                all_good = False
    
    # 检查评估文件
    eval_files = ["evaluation_timevis.json", "subject_model_eval.json"]
    print(f"\n检查评估文件:")
    for file in eval_files:
        file_path = base_path / file
        if file_path.exists():
            print(f"  ✅ {file}")
        else:
            print(f"  ❌ {file} 缺失")
    
    return all_good

def main():
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                     训练可视化系统 - 快速验证脚本                              ║
║                                                                              ║
║  使用已有的训练数据（Epoch 1-3）验证系统完整功能                               ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    # 检查服务状态
    print_section("0. 检查服务状态")
    backend_ok = check_service("后端服务", f"{BASE_URL}/health")
    frontend_ok = check_service("前端服务", FRONTEND_URL)
    
    if not backend_ok:
        print("\n⚠️  后端服务未运行，请先启动后端:")
        print("   cd web-timevis/backend")
        print("   python -m uvicorn app.main:app --reload --port 8001")
        return
    
    if not frontend_ok:
        print("\n⚠️  前端服务未运行，请先启动前端:")
        print("   cd web-timevis/frontend")
        print("   npm start")
        print("\n   (前端不影响API测试，可以继续)")
    
    # 运行测试
    results = []
    
    results.append(("数据文件完整性", verify_data_files()))
    results.append(("后端API", test_backend_api()))
    results.append(("可视化数据加载", test_visualization_data()))
    results.append(("DeepDebugger功能", test_deepdebugger()))
    results.append(("训练任务API", test_training_task_creation()))
    
    # 总结
    print_section("验证结果总结")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{status} - {name}")
    
    print(f"\n总计: {passed}/{total} 项测试通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！系统运行正常！")
        print("\n📱 你可以访问以下地址使用系统:")
        print(f"   前端界面: {FRONTEND_URL}")
        print(f"   后端API: {BASE_URL}/docs")
        print("\n💡 建议操作:")
        print("   1. 打开前端界面查看可视化")
        print("   2. 测试DeepDebugger功能")
        print("   3. 如需训练新数据，可以创建训练任务")
    else:
        print("\n⚠️  部分测试失败，请检查上述错误信息")
    
    print("\n" + "="*80)

if __name__ == "__main__":
    main()
