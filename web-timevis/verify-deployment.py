#!/usr/bin/env python3
"""
部署验证脚本
Deployment Verification Script
"""

import requests
import time
import sys

def test_backend():
    """测试后端服务"""
    print("\n" + "="*60)
    print("🧪 测试后端服务")
    print("="*60)
    
    tests = []
    base_url = "http://localhost:8001"
    
    # 测试 1: 健康检查
    print("\n测试 1: 健康检查")
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ 健康检查通过: {data}")
            tests.append(("健康检查", True))
        else:
            print(f"❌ 健康检查失败: {response.status_code}")
            tests.append(("健康检查", False))
    except Exception as e:
        print(f"❌ 健康检查失败: {e}")
        tests.append(("健康检查", False))
    
    # 测试 2: API 文档
    print("\n测试 2: API 文档")
    try:
        response = requests.get(f"{base_url}/docs", timeout=5)
        if response.status_code == 200:
            print("✅ API 文档可访问")
            tests.append(("API 文档", True))
        else:
            print(f"❌ API 文档不可访问: {response.status_code}")
            tests.append(("API 文档", False))
    except Exception as e:
        print(f"❌ API 文档不可访问: {e}")
        tests.append(("API 文档", False))
    
    # 测试 3: 数据集列表
    print("\n测试 3: 数据集列表")
    try:
        response = requests.get(f"{base_url}/api/v1/datasets/list", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ 数据集列表: {len(data)} 个数据集")
            tests.append(("数据集列表", True))
        else:
            print(f"❌ 数据集列表失败: {response.status_code}")
            tests.append(("数据集列表", False))
    except Exception as e:
        print(f"❌ 数据集列表失败: {e}")
        tests.append(("数据集列表", False))
    
    # 测试 4: 训练任务列表
    print("\n测试 4: 训练任务列表")
    try:
        response = requests.get(f"{base_url}/api/v1/training/", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ 训练任务列表: {len(data)} 个任务")
            if len(data) > 0:
                print(f"   第一个任务: {data[0].get('task_id', 'N/A')}")
            tests.append(("训练任务列表", True))
        else:
            print(f"❌ 训练任务列表失败: {response.status_code}")
            tests.append(("训练任务列表", False))
    except Exception as e:
        print(f"❌ 训练任务列表失败: {e}")
        tests.append(("训练任务列表", False))
    
    # 测试 5: DeepDebugger 推荐端点
    print("\n测试 5: DeepDebugger 推荐端点")
    try:
        # 先获取一个任务 ID
        response = requests.get(f"{base_url}/api/v1/training/", timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            task_id = response.json()[0].get('task_id')
            
            # 测试推荐
            payload = {
                "task_id": task_id,
                "strategy": "random",
                "budget": 5
            }
            response = requests.post(
                f"{base_url}/api/v1/recommendation/suggest",
                json=payload,
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                print(f"✅ 推荐功能正常: 返回 {len(data.get('samples', []))} 个样本")
                tests.append(("DeepDebugger 推荐", True))
            else:
                print(f"❌ 推荐功能失败: {response.status_code}")
                tests.append(("DeepDebugger 推荐", False))
        else:
            print("⚠️  没有可用的训练任务，跳过推荐测试")
            tests.append(("DeepDebugger 推荐", None))
    except Exception as e:
        print(f"❌ 推荐功能失败: {e}")
        tests.append(("DeepDebugger 推荐", False))
    
    return tests

def main():
    """主函数"""
    print("="*60)
    print("🚀 部署验证")
    print("="*60)
    print("\n检查服务状态...")
    
    # 等待服务启动
    print("等待后端服务启动...")
    time.sleep(2)
    
    # 测试后端
    test_results = test_backend()
    
    # 打印总结
    print("\n" + "="*60)
    print("📊 测试总结")
    print("="*60)
    
    passed = sum(1 for _, result in test_results if result is True)
    failed = sum(1 for _, result in test_results if result is False)
    skipped = sum(1 for _, result in test_results if result is None)
    total = len(test_results)
    
    for test_name, result in test_results:
        if result is True:
            status = "✅ 通过"
        elif result is False:
            status = "❌ 失败"
        else:
            status = "⚠️  跳过"
        print(f"{status} - {test_name}")
    
    print(f"\n总计: {passed}/{total} 测试通过, {failed} 失败, {skipped} 跳过")
    
    if passed == total or (passed + skipped == total):
        print("\n✅ 部署验证成功！")
        print("\n访问地址:")
        print("  - 后端 API: http://localhost:8001")
        print("  - API 文档: http://localhost:8001/docs")
        print("  - 健康检查: http://localhost:8001/health")
        print("\n功能测试:")
        print("  - DeepDebugger 演示: python demo-deepdebugger.py")
        print("  - 集成测试: python run-integration-tests.py")
        return 0
    else:
        print("\n❌ 部署验证失败")
        print("\n请检查:")
        print("  1. 后端服务是否正常运行")
        print("  2. 数据库是否正确配置")
        print("  3. 查看服务日志获取详细错误信息")
        return 1

if __name__ == "__main__":
    sys.exit(main())
