"""
快速测试检测任务的样本推荐功能
"""
import requests
import json

BASE_URL = "http://localhost:8001"

def test_detection_recommendation():
    """测试检测任务的样本推荐"""
    print("=" * 60)
    print("快速测试: 检测任务样本推荐")
    print("=" * 60)
    
    # 测试随机采样
    print("\n1. 测试随机采样...")
    response = requests.post(
        f"{BASE_URL}/api/v1/recommendation/suggest",
        json={
            "task_id": "training_dynamic_detection_real",
            "epoch": 1,
            "strategy": "random",
            "budget": 3
        },
        timeout=30
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ 成功！推荐了 {len(data['suggested_indices'])} 个样本")
        print(f"   样本索引: {data['suggested_indices']}")
        print(f"   标签: {data['labels']}")
        print(f"   置信度: {[f'{c:.3f}' for c in data['confidences']]}")
        print(f"   图像ID: {data['image_ids']}")
        print(f"   任务类型: {data['metadata']['task_type']}")
    else:
        print(f"❌ 失败: {response.text}")
        return False
    
    # 测试不确定性采样
    print("\n2. 测试不确定性采样...")
    response = requests.post(
        f"{BASE_URL}/api/v1/recommendation/suggest",
        json={
            "task_id": "training_dynamic_detection_real",
            "epoch": 1,
            "strategy": "uncertainty",
            "budget": 3
        },
        timeout=30
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ 成功！推荐了 {len(data['suggested_indices'])} 个样本")
        print(f"   样本索引: {data['suggested_indices']}")
        print(f"   不确定性分数: {[f'{s:.4f}' for s in data['scores']]}")
    else:
        print(f"❌ 失败: {response.text}")
        return False
    
    print("\n" + "=" * 60)
    print("✅ 所有测试通过！检测任务样本推荐功能正常工作！")
    print("=" * 60)
    return True


if __name__ == "__main__":
    try:
        test_detection_recommendation()
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
