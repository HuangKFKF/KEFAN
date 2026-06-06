#!/usr/bin/env python3
"""
API测试脚本 - 测试Time-Travelling Visualization平台的API端点
"""
import requests
import json
import time
import sys
from pathlib import Path

# API基础URL
BASE_URL = "http://localhost:8000"

def test_health_check():
    """测试健康检查端点"""
    print("🔍 测试健康检查...")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=10)
        if response.status_code == 200:
            print("✅ 健康检查通过")
            print(f"   响应: {response.json()}")
            return True
        else:
            print(f"❌ 健康检查失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 健康检查异常: {e}")
        return False

def test_api_docs():
    """测试API文档端点"""
    print("🔍 测试API文档...")
    try:
        response = requests.get(f"{BASE_URL}/docs", timeout=10)
        if response.status_code == 200:
            print("✅ API文档可访问")
            return True
        else:
            print(f"❌ API文档不可访问: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ API文档异常: {e}")
        return False

def test_dataset_endpoints():
    """测试数据集端点"""
    print("🔍 测试数据集端点...")
    try:
        # 测试获取数据集列表
        response = requests.get(f"{BASE_URL}/api/v1/datasets/", timeout=10)
        if response.status_code == 200:
            print("✅ 数据集列表端点正常")
            datasets = response.json()
            print(f"   当前数据集数量: {len(datasets)}")
            return True
        else:
            print(f"❌ 数据集列表端点失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 数据集端点异常: {e}")
        return False

def test_training_endpoints():
    """测试训练端点"""
    print("🔍 测试训练端点...")
    try:
        # 测试获取训练任务列表
        response = requests.get(f"{BASE_URL}/api/v1/training/", timeout=10)
        if response.status_code == 200:
            print("✅ 训练任务列表端点正常")
            tasks = response.json()
            print(f"   当前训练任务数量: {len(tasks)}")
            return True
        else:
            print(f"❌ 训练任务列表端点失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 训练端点异常: {e}")
        return False

def test_visualization_endpoints():
    """测试可视化端点"""
    print("🔍 测试可视化端点...")
    try:
        # 由于可视化端点需要task_id，我们只测试是否能正确处理无效请求
        response = requests.get(f"{BASE_URL}/api/v1/visualization/task/invalid-id", timeout=10)
        # 期望返回404或422，表示端点存在但参数无效
        if response.status_code in [404, 422]:
            print("✅ 可视化端点正常响应")
            return True
        else:
            print(f"❌ 可视化端点异常响应: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 可视化端点异常: {e}")
        return False

def create_test_dataset():
    """创建测试数据集"""
    print("🔍 创建测试数据集...")
    try:
        # 创建一个简单的测试文件
        test_content = "test,data\n1,2\n3,4\n"
        
        files = {
            'file': ('test_dataset.csv', test_content, 'text/csv')
        }
        data = {
            'name': 'Test Dataset',
            'description': 'API测试数据集'
        }
        
        response = requests.post(
            f"{BASE_URL}/api/v1/datasets/upload",
            files=files,
            data=data,
            timeout=30
        )
        
        if response.status_code == 200:
            dataset = response.json()
            print("✅ 测试数据集创建成功")
            print(f"   数据集ID: {dataset['id']}")
            print(f"   数据集名称: {dataset['name']}")
            return dataset['id']
        else:
            print(f"❌ 测试数据集创建失败: {response.status_code}")
            print(f"   错误信息: {response.text}")
            return None
    except Exception as e:
        print(f"❌ 创建测试数据集异常: {e}")
        return None

def create_test_training_task(dataset_id):
    """创建测试训练任务"""
    print("🔍 创建测试训练任务...")
    try:
        task_data = {
            "dataset_id": dataset_id,
            "task_name": "API测试训练任务",
            "training_mode": "proxy",
            "config": {
                "epochs": 2,
                "batch_size": 64,
                "learning_rate": 0.01,
                "use_gpu": False
            }
        }
        
        response = requests.post(
            f"{BASE_URL}/api/v1/training/start",
            json=task_data,
            timeout=30
        )
        
        if response.status_code == 200:
            task = response.json()
            print("✅ 测试训练任务创建成功")
            print(f"   任务ID: {task['id']}")
            print(f"   任务状态: {task['status']}")
            return task['id']
        else:
            print(f"❌ 测试训练任务创建失败: {response.status_code}")
            print(f"   错误信息: {response.text}")
            return None
    except Exception as e:
        print(f"❌ 创建测试训练任务异常: {e}")
        return None

def monitor_training_task(task_id, max_wait_time=60):
    """监控训练任务进度"""
    print(f"🔍 监控训练任务进度 (最多等待{max_wait_time}秒)...")
    start_time = time.time()
    
    while time.time() - start_time < max_wait_time:
        try:
            response = requests.get(f"{BASE_URL}/api/v1/training/{task_id}", timeout=10)
            if response.status_code == 200:
                task = response.json()
                status = task['status']
                progress = task['progress']
                
                print(f"   状态: {status}, 进度: {progress:.1f}%")
                
                if status in ['completed', 'failed', 'cancelled']:
                    if status == 'completed':
                        print("✅ 训练任务完成")
                        return True
                    else:
                        print(f"❌ 训练任务失败: {status}")
                        return False
                
                time.sleep(5)  # 等待5秒后再次检查
            else:
                print(f"❌ 获取任务状态失败: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ 监控任务异常: {e}")
            return False
    
    print("⏰ 监控超时，任务可能仍在运行")
    return False

def run_comprehensive_test():
    """运行综合测试"""
    print("🚀 开始API综合测试")
    print("=" * 50)
    
    tests = [
        ("健康检查", test_health_check),
        ("API文档", test_api_docs),
        ("数据集端点", test_dataset_endpoints),
        ("训练端点", test_training_endpoints),
        ("可视化端点", test_visualization_endpoints),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n📋 {test_name}")
        print("-" * 30)
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ 测试异常: {e}")
            results.append((test_name, False))
    
    # 如果基础测试通过，进行端到端测试
    basic_tests_passed = all(result for _, result in results)
    
    if basic_tests_passed:
        print(f"\n📋 端到端测试")
        print("-" * 30)
        
        # 创建测试数据集
        dataset_id = create_test_dataset()
        if dataset_id:
            # 创建训练任务
            task_id = create_test_training_task(dataset_id)
            if task_id:
                # 监控训练进度
                training_success = monitor_training_task(task_id, max_wait_time=120)
                results.append(("端到端测试", training_success))
            else:
                results.append(("端到端测试", False))
        else:
            results.append(("端到端测试", False))
    
    # 显示测试结果
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = 0
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name:<20} {status}")
        if result:
            passed += 1
    
    print(f"\n结果: {passed}/{len(results)} 项测试通过")
    
    if passed == len(results):
        print("\n🎉 所有测试通过！API运行正常。")
        return 0
    else:
        print("\n⚠️ 部分测试失败，请检查系统状态。")
        return 1

if __name__ == "__main__":
    try:
        exit_code = run_comprehensive_test()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⚠️ 测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ 测试过程中发生异常: {e}")
        sys.exit(1)