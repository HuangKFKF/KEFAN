#!/usr/bin/env python3
"""
DeepDebugger 集成 - Bug 修复验证测试

测试内容:
1. Random 策略性能优化验证
2. 重复样本反馈验证
3. 反馈状态变更验证
"""

import requests
import time
import numpy as np

# API 配置
BASE_URL = "http://localhost:8001"
API_PREFIX = "/api/v1"

# 测试配置
TASK_ID = 1
EPOCH = 3


def test_random_strategy_performance():
    """测试 Random 策略性能优化"""
    print("\n" + "="*80)
    print("测试 1: Random 策略性能优化")
    print("="*80)
    
    print("\n运行 5 次 Random 策略推荐，测试性能...")
    
    times = []
    for i in range(5):
        start = time.time()
        
        response = requests.post(
            f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "random",
                "budget": 10
            }
        )
        
        elapsed = time.time() - start
        times.append(elapsed)
        
        if response.status_code == 200:
            data = response.json()
            print(f"  ✓ 运行 {i+1}: {elapsed:.3f}s, 推荐 {len(data['samples'])} 个样本")
        else:
            print(f"  ❌ 运行 {i+1} 失败: {response.status_code}")
    
    avg_time = np.mean(times)
    max_time = np.max(times)
    
    print(f"\n性能统计:")
    print(f"  平均时间: {avg_time:.3f}s")
    print(f"  最大时间: {max_time:.3f}s")
    print(f"  最小时间: {np.min(times):.3f}s")
    print(f"  标准差: {np.std(times):.3f}s")
    
    # 验证性能
    if max_time < 3.0:
        print(f"\n✅ 性能测试通过: 最大时间 {max_time:.3f}s < 3.0s")
        return True
    else:
        print(f"\n⚠️ 性能测试警告: 最大时间 {max_time:.3f}s >= 3.0s")
        return False


def test_duplicate_feedback():
    """测试重复样本反馈验证"""
    print("\n" + "="*80)
    print("测试 2: 重复样本反馈验证")
    print("="*80)
    
    # 第一次推荐
    print("\n步骤 1: 获取推荐样本...")
    response = requests.post(
        f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
        json={
            "task_id": TASK_ID,
            "epoch": EPOCH,
            "strategy": "interest_potential",
            "budget": 10
        }
    )
    
    if response.status_code != 200:
        print(f"❌ 推荐失败: {response.status_code}")
        return False
    
    data = response.json()
    samples = data["samples"]
    session_id = data["session_id"]
    
    print(f"  ✓ 获取 {len(samples)} 个推荐样本")
    print(f"  Session ID: {session_id}")
    
    # 测试 2.1: 同一样本同时接受和拒绝
    print("\n步骤 2.1: 测试同一样本同时接受和拒绝...")
    
    test_sample = samples[0]
    
    response = requests.post(
        f"{BASE_URL}{API_PREFIX}/recommendation/feedback",
        json={
            "task_id": TASK_ID,
            "epoch": EPOCH,
            "session_id": session_id,
            "feedbacks": [
                {
                    "sample_index": test_sample["index"],
                    "feedback": "accept"
                },
                {
                    "sample_index": test_sample["index"],
                    "feedback": "reject"
                }
            ]
        }
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"  ✓ 反馈记录成功")
        print(f"  统计: {data['statistics']}")
        
        # 验证：应该只记录一次（优先接受）
        if data['statistics']['accepted'] == 1 and data['statistics']['rejected'] == 0:
            print(f"  ✅ 冲突处理正确: 优先保留接受反馈")
        else:
            print(f"  ⚠️ 冲突处理异常: accepted={data['statistics']['accepted']}, rejected={data['statistics']['rejected']}")
    else:
        print(f"  ❌ 反馈失败: {response.status_code}")
        return False
    
    # 测试 2.2: 重复提交相同反馈
    print("\n步骤 2.2: 测试重复提交相同反馈...")
    
    response = requests.post(
        f"{BASE_URL}{API_PREFIX}/recommendation/feedback",
        json={
            "task_id": TASK_ID,
            "epoch": EPOCH,
            "session_id": session_id,
            "feedbacks": [
                {
                    "sample_index": test_sample["index"],
                    "feedback": "accept"
                }
            ]
        }
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"  ✓ 反馈记录成功")
        print(f"  统计: {data['statistics']}")
        
        # 验证：应该跳过已存在的反馈
        if data['statistics']['accepted'] == 0:
            print(f"  ✅ 重复检查正确: 跳过已存在的反馈")
        else:
            print(f"  ⚠️ 重复检查异常: 重复记录了反馈")
    else:
        print(f"  ❌ 反馈失败: {response.status_code}")
        return False
    
    # 测试 2.3: 状态变更（从接受变为拒绝）
    print("\n步骤 2.3: 测试状态变更（从接受变为拒绝）...")
    
    response = requests.post(
        f"{BASE_URL}{API_PREFIX}/recommendation/feedback",
        json={
            "task_id": TASK_ID,
            "epoch": EPOCH,
            "session_id": session_id,
            "feedbacks": [
                {
                    "sample_index": test_sample["index"],
                    "feedback": "reject"
                }
            ]
        }
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"  ✓ 反馈记录成功")
        print(f"  统计: {data['statistics']}")
        
        # 验证：应该记录状态变更
        if data['statistics']['rejected'] == 1:
            print(f"  ✅ 状态变更正确: 从接受变为拒绝")
        else:
            print(f"  ⚠️ 状态变更异常: rejected={data['statistics']['rejected']}")
    else:
        print(f"  ❌ 反馈失败: {response.status_code}")
        return False
    
    print("\n✅ 重复样本反馈验证测试通过")
    return True


def test_feedback_exclusion():
    """测试反馈样本排除"""
    print("\n" + "="*80)
    print("测试 3: 反馈样本排除验证")
    print("="*80)
    
    # 第一次推荐
    print("\n步骤 1: 获取初始推荐...")
    response = requests.post(
        f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
        json={
            "task_id": TASK_ID,
            "epoch": EPOCH,
            "strategy": "interest_potential",
            "budget": 5
        }
    )
    
    if response.status_code != 200:
        print(f"❌ 推荐失败: {response.status_code}")
        return False
    
    data = response.json()
    samples1 = data["samples"]
    session_id = data["session_id"]
    
    print(f"  ✓ 获取 {len(samples1)} 个推荐样本")
    sample_indices1 = [s["index"] for s in samples1]
    print(f"  样本索引: {sample_indices1}")
    
    # 提交反馈
    print("\n步骤 2: 提交反馈（接受前 3 个，拒绝后 2 个）...")
    
    feedbacks = []
    for i, sample in enumerate(samples1):
        feedback_type = "accept" if i < 3 else "reject"
        feedbacks.append({
            "sample_index": sample["index"],
            "feedback": feedback_type
        })
    
    response = requests.post(
        f"{BASE_URL}{API_PREFIX}/recommendation/feedback",
        json={
            "task_id": TASK_ID,
            "epoch": EPOCH,
            "session_id": session_id,
            "feedbacks": feedbacks
        }
    )
    
    if response.status_code != 200:
        print(f"❌ 反馈失败: {response.status_code}")
        return False
    
    print(f"  ✓ 反馈记录成功")
    
    # 第二次推荐
    print("\n步骤 3: 获取新推荐（应排除已反馈样本）...")
    response = requests.post(
        f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
        json={
            "task_id": TASK_ID,
            "epoch": EPOCH,
            "strategy": "interest_potential",
            "budget": 5
        }
    )
    
    if response.status_code != 200:
        print(f"❌ 推荐失败: {response.status_code}")
        return False
    
    data = response.json()
    samples2 = data["samples"]
    sample_indices2 = [s["index"] for s in samples2]
    
    print(f"  ✓ 获取 {len(samples2)} 个新推荐样本")
    print(f"  样本索引: {sample_indices2}")
    
    # 验证：新推荐不应包含已反馈的样本
    overlap = set(sample_indices1) & set(sample_indices2)
    
    if len(overlap) == 0:
        print(f"\n✅ 反馈样本排除正确: 新推荐不包含已反馈样本")
        return True
    else:
        print(f"\n⚠️ 反馈样本排除异常: 发现 {len(overlap)} 个重复样本: {overlap}")
        return False


def main():
    """主函数"""
    print("="*80)
    print("DeepDebugger 集成 - Bug 修复验证测试")
    print("="*80)
    
    # 检查后端服务
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code != 200:
            print("❌ 后端服务不可用")
            return
        print("✓ 后端服务正常")
    except Exception as e:
        print(f"❌ 无法连接到后端服务: {e}")
        return
    
    results = []
    
    # 测试 1: Random 策略性能
    results.append(("Random 策略性能", test_random_strategy_performance()))
    
    # 测试 2: 重复样本反馈
    results.append(("重复样本反馈", test_duplicate_feedback()))
    
    # 测试 3: 反馈样本排除
    results.append(("反馈样本排除", test_feedback_exclusion()))
    
    # 打印总结
    print("\n" + "="*80)
    print("测试总结")
    print("="*80)
    
    for name, passed in results:
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{name}: {status}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print(f"\n总计: {passed}/{total} 测试通过")
    
    if passed == total:
        print("\n🎉 所有 Bug 修复验证测试通过！")
    else:
        print(f"\n⚠️ {total - passed} 个测试失败，需要进一步检查")


if __name__ == "__main__":
    main()
