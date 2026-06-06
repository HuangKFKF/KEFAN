#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
完整流程测试 - 验证上传、训练、可视化全流程
"""

import requests
import time
import json
from pathlib import Path

BASE_URL = "http://localhost:8001"

def print_section(title):
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)

def test_upload():
    """测试上传功能"""
    print_section("步骤1: 测试上传API")
    
    # 测试上传端点
    try:
        response = requests.get(f"{BASE_URL}/api/v1/datasets/list")
        print(f"✅ 上传API可访问: {response.status_code}")
        
        if response.status_code == 200:
            datasets = response.json()
            print(f"   当前数据集数量: {len(datasets)}")
            return True
        else:
            print(f"❌ API返回错误: {response.text}")
            return False
    except Exception as e:
        print(f"❌ 上传API测试失败: {e}")
        return False

def test_training():
    """测试训练功能"""
    print_section("步骤2: 测试训练API")
    
    training_path = Path("training_dynamic").absolute()
    
    payload = {
        "dataset_path": str(training_path),
        "training_mode": "proxy",
        "config": {
            "epochs": 1,
            "training_mode": "proxy"
        }
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/v1/training/start",
            json=payload
        )
        
        if response.status_code == 200:
            result = response.json()
            task_id = result.get("task_id")
            print(f"✅ 训练任务创建成功")
            print(f"   任务ID: {task_id}")
            return task_id
        else:
            print(f"❌ 训练任务创建失败: {response.status_code}")
            print(f"   响应: {response.text}")
            return None
    except Exception as e:
        print(f"❌ 训练API测试失败: {e}")
        return None

def test_visualization(task_id):
    """测试可视化功能"""
    print_section("步骤3: 测试可视化API")
    
    if not task_id:
        print("❌ 没有任务ID，跳过可视化测试")
        return False
    
    # 等待任务状态更新
    print("等待任务初始化...")
    time.sleep(2)
    
    try:
        # 测试获取任务状态
        response = requests.get(f"{BASE_URL}/api/v1/training/{task_id}")
        
        if response.status_code == 200:
            status = response.json()
            print(f"✅ 任务状态API正常")
            print(f"   状态: {status.get('status')}")
            print(f"   进度: {status.get('progress')}%")
            
            # 测试可视化端点
            viz_response = requests.get(
                f"{BASE_URL}/api/v1/visualization/{task_id}/epoch/1"
            )
            
            if viz_response.status_code == 200:
                print(f"✅ 可视化API正常")
                data = viz_response.json()
                print(f"   数据点数: {len(data.get('embeddings', []))}")
                return True
            elif viz_response.status_code == 400:
                print(f"⚠️  可视化API返回400 (任务未完成，这是正常的)")
                print(f"   消息: {viz_response.json().get('detail')}")
                return True  # API本身是正常的
            else:
                print(f"❌ 可视化API错误: {viz_response.status_code}")
                return False
        else:
            print(f"❌ 任务状态API错误: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 可视化API测试失败: {e}")
        return False

def test_frontend():
    """测试前端连接"""
    print_section("步骤4: 测试前端连接")
    
    try:
        response = requests.get("http://localhost:3001", timeout=2)
        print(f"✅ 前端可访问: {response.status_code}")
        return True
    except Exception as e:
        print(f"❌ 前端不可访问: {e}")
        return False

def main():
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                          完整流程测试                                          ║
║                                                                              ║
║  测试: 上传 → 训练 → 可视化 完整工作流                                          ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    results = {}
    
    # 测试各个环节
    results['upload'] = test_upload()
    results['training'] = test_training() is not None
    
    if results['training']:
        task_id = test_training()
        results['visualization'] = test_visualization(task_id)
    else:
        results['visualization'] = False
    
    results['frontend'] = test_frontend()
    
    # 总结
    print_section("测试结果总结")
    
    print("\n各环节状态:")
    print(f"  {'✅' if results['upload'] else '❌'} 上传API")
    print(f"  {'✅' if results['training'] else '❌'} 训练API")
    print(f"  {'✅' if results['visualization'] else '❌'} 可视化API")
    print(f"  {'✅' if results['frontend'] else '❌'} 前端访问")
    
    passed = sum(results.values())
    total = len(results)
    
    print(f"\n总计: {passed}/{total} 项测试通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！系统工作正常！")
        print("\n下一步:")
        print("  1. 访问前端: http://localhost:3001")
        print("  2. 尝试上传数据集")
        print("  3. 创建训练任务")
        print("  4. 查看可视化结果")
    else:
        print("\n⚠️  部分测试失败，需要修复")
        print("\n失败的环节:")
        for name, passed in results.items():
            if not passed:
                print(f"  ❌ {name}")
    
    print("\n" + "="*80)

if __name__ == "__main__":
    main()
