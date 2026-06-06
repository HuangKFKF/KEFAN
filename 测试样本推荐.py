"""
测试样本推荐功能 - 检测任务
"""
import requests
import json

BASE_URL = "http://localhost:8001"

def test_suggest_samples():
    """测试样本推荐 API"""
    print("=" * 60)
    print("测试 1: 样本推荐 (检测任务)")
    print("=" * 60)
    
    url = f"{BASE_URL}/api/v1/recommendation/suggest"
    payload = {
        "task_id": "training_dynamic_detection_real",
        "epoch": 1,
        "strategy": "random",
        "budget": 5
    }
    
    print(f"\n请求 URL: {url}")
    print(f"请求参数: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        print(f"\n响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print("\n✅ 成功！")
            print(f"推荐样本数量: {len(data['suggested_indices'])}")
            print(f"推荐样本索引: {data['suggested_indices']}")
            print(f"推荐分数: {data['scores']}")
            print(f"标签: {data['labels']}")
            print(f"置信度: {data['confidences']}")
            
            # 检测任务特有字段
            if 'bounding_boxes' in data:
                print(f"边界框: {data['bounding_boxes'][:2]}...")  # 只显示前2个
            if 'image_ids' in data:
                print(f"图像ID: {data['image_ids']}")
            
            print(f"\n元数据: {json.dumps(data['metadata'], indent=2)}")
            print(f"会话ID: {data['session_id']}")
            
            return data
        else:
            print(f"\n❌ 失败！")
            print(f"错误信息: {response.text}")
            return None
            
    except Exception as e:
        print(f"\n❌ 异常: {e}")
        return None


def test_anomaly_detection():
    """测试异常检测 API"""
    print("\n" + "=" * 60)
    print("测试 2: 异常检测 (检测任务)")
    print("=" * 60)
    
    url = f"{BASE_URL}/api/v1/recommendation/anomaly/detect"
    payload = {
        "task_id": "training_dynamic_detection_real",
        "epoch": 1,
        "strategy": "tb_sampling",
        "budget": 5
    }
    
    print(f"\n请求 URL: {url}")
    print(f"请求参数: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        print(f"\n响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print("\n✅ 成功！")
            print(f"异常样本数量: {len(data['anomaly_indices'])}")
            print(f"异常样本索引: {data['anomaly_indices']}")
            print(f"干净样本索引: {data['clean_indices']}")
            print(f"异常分数: {data['scores']}")
            print(f"标签: {data['labels']}")
            
            # 检测任务特有字段
            if 'bounding_boxes' in data:
                print(f"边界框: {data['bounding_boxes'][:2]}...")  # 只显示前2个
            if 'image_ids' in data:
                print(f"图像ID: {data['image_ids']}")
            
            print(f"\n元数据: {json.dumps(data['metadata'], indent=2)}")
            
            return data
        else:
            print(f"\n❌ 失败！")
            print(f"错误信息: {response.text}")
            return None
            
    except Exception as e:
        print(f"\n❌ 异常: {e}")
        return None


def test_feedback():
    """测试反馈 API"""
    print("\n" + "=" * 60)
    print("测试 3: 提交反馈")
    print("=" * 60)
    
    url = f"{BASE_URL}/api/v1/recommendation/feedback"
    payload = {
        "task_id": "training_dynamic_detection_real",
        "epoch": 1,
        "accepted_indices": [0, 1],
        "rejected_indices": [2, 3]
    }
    
    print(f"\n请求 URL: {url}")
    print(f"请求参数: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        print(f"\n响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print("\n✅ 成功！")
            print(f"状态: {data['status']}")
            print(f"消息: {data['message']}")
            print(f"反馈统计: {json.dumps(data['feedback_count'], indent=2)}")
            
            return data
        else:
            print(f"\n❌ 失败！")
            print(f"错误信息: {response.text}")
            return None
            
    except Exception as e:
        print(f"\n❌ 异常: {e}")
        return None


def test_uncertainty_strategy():
    """测试不确定性策略"""
    print("\n" + "=" * 60)
    print("测试 4: 不确定性策略推荐")
    print("=" * 60)
    
    url = f"{BASE_URL}/api/v1/recommendation/suggest"
    payload = {
        "task_id": "training_dynamic_detection_real",
        "epoch": 1,
        "strategy": "uncertainty",
        "budget": 5
    }
    
    print(f"\n请求 URL: {url}")
    print(f"请求参数: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        print(f"\n响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print("\n✅ 成功！")
            print(f"推荐样本数量: {len(data['suggested_indices'])}")
            print(f"推荐样本索引: {data['suggested_indices']}")
            print(f"推荐分数 (不确定性): {data['scores']}")
            
            return data
        else:
            print(f"\n❌ 失败！")
            print(f"错误信息: {response.text}")
            return None
            
    except Exception as e:
        print(f"\n❌ 异常: {e}")
        return None


if __name__ == "__main__":
    print("\n🚀 开始测试样本推荐功能...\n")
    
    # 测试 1: 随机采样推荐
    result1 = test_suggest_samples()
    
    # 测试 2: 异常检测
    result2 = test_anomaly_detection()
    
    # 测试 3: 提交反馈
    result3 = test_feedback()
    
    # 测试 4: 不确定性策略
    result4 = test_uncertainty_strategy()
    
    # 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    results = {
        "随机采样推荐": "✅ 通过" if result1 else "❌ 失败",
        "异常检测": "✅ 通过" if result2 else "❌ 失败",
        "提交反馈": "✅ 通过" if result3 else "❌ 失败",
        "不确定性策略": "✅ 通过" if result4 else "❌ 失败"
    }
    
    for test_name, status in results.items():
        print(f"{test_name}: {status}")
    
    all_passed = all([result1, result2, result3, result4])
    
    if all_passed:
        print("\n🎉 所有测试通过！检测任务的样本推荐功能已成功扩展！")
    else:
        print("\n⚠️ 部分测试失败，请检查错误信息。")
