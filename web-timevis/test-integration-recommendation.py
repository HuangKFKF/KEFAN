#!/usr/bin/env python3
"""
DeepDebugger 集成测试 - 推荐流程
测试前后端联调，验证完整的推荐工作流
"""

import requests
import json
import time
from typing import Dict, List, Any

# 配置
API_BASE_URL = "http://localhost:8001"
TASK_ID = "training_dynamic"
EPOCH = 3

class Colors:
    """终端颜色"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'

def print_success(msg: str):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg: str):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_info(msg: str):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.END}")

def print_warning(msg: str):
    print(f"{Colors.YELLOW}⚠ {msg}{Colors.END}")

def test_recommendation_flow():
    """测试完整的推荐流程"""
    print("\n" + "="*80)
    print("DeepDebugger 集成测试 - 推荐流程")
    print("="*80 + "\n")
    
    # 测试 1: Interest Potential 策略
    print_info("测试 1: Interest Potential 策略推荐")
    test_strategy("interest_potential", budget=10)
    
    # 测试 2: Random 策略
    print_info("\n测试 2: Random 策略推荐")
    test_strategy("random", budget=10)
    
    # 测试 3: Uncertainty 策略
    print_info("\n测试 3: Uncertainty 策略推荐")
    test_strategy("uncertainty", budget=10)
    
    # 测试 4: 不同 budget
    print_info("\n测试 4: 不同 budget 值")
    for budget in [1, 5, 20, 50]:
        print_info(f"  测试 budget={budget}")
        test_strategy("interest_potential", budget=budget)
    
    # 测试 5: 基于反馈的推荐
    print_info("\n测试 5: 基于反馈的推荐")
    test_feedback_based_recommendation()
    
    print("\n" + "="*80)
    print("推荐流程测试完成！")
    print("="*80 + "\n")

def test_strategy(strategy: str, budget: int):
    """测试单个推荐策略"""
    try:
        # 发送推荐请求
        start_time = time.time()
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": strategy,
                "budget": budget,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=10
        )
        elapsed_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            
            # 验证响应格式
            assert "suggested_indices" in data, "缺少 suggested_indices"
            assert "scores" in data, "缺少 scores"
            assert "labels" in data, "缺少 labels"
            assert "predictions" in data, "缺少 predictions"
            assert "confidences" in data, "缺少 confidences"
            assert "metadata" in data, "缺少 metadata"
            assert "session_id" in data, "缺少 session_id"
            
            # 验证推荐数量
            suggested_count = len(data["suggested_indices"])
            assert suggested_count == budget, f"推荐数量不匹配: 期望 {budget}, 实际 {suggested_count}"
            
            # 验证数据一致性
            assert len(data["scores"]) == suggested_count, "scores 长度不匹配"
            assert len(data["labels"]) == suggested_count, "labels 长度不匹配"
            assert len(data["predictions"]) == suggested_count, "predictions 长度不匹配"
            assert len(data["confidences"]) == suggested_count, "confidences 长度不匹配"
            
            # 验证元数据
            metadata = data["metadata"]
            assert metadata["strategy"] == strategy, "策略不匹配"
            assert metadata["total_samples"] == suggested_count, "total_samples 不匹配"
            
            # 验证性能
            assert elapsed_time < 3.0, f"响应时间过长: {elapsed_time:.2f}s"
            
            print_success(f"  策略 {strategy}, budget {budget}: {suggested_count} 个样本, 耗时 {elapsed_time:.2f}s")
            
            # 显示部分推荐结果
            print(f"    前 3 个推荐: {data['suggested_indices'][:3]}")
            print(f"    推荐分数: {[f'{s:.3f}' for s in data['scores'][:3]]}")
            print(f"    Session ID: {data['session_id'][:8]}...")
            
            return data
        else:
            print_error(f"  请求失败: {response.status_code}")
            print_error(f"  错误信息: {response.text}")
            return None
            
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
        return None

def test_feedback_based_recommendation():
    """测试基于反馈的推荐流程"""
    try:
        # 步骤 1: 获取初始推荐
        print_info("  步骤 1: 获取初始推荐")
        response1 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "interest_potential",
                "budget": 10,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=10
        )
        
        if response1.status_code != 200:
            print_error(f"    初始推荐失败: {response1.status_code}")
            return
        
        data1 = response1.json()
        session_id = data1["session_id"]
        suggested_indices = data1["suggested_indices"]
        
        print_success(f"    获得 {len(suggested_indices)} 个推荐样本")
        print(f"    推荐样本: {suggested_indices[:5]}...")
        
        # 步骤 2: 提交反馈（接受前 5 个，拒绝后 5 个）
        print_info("  步骤 2: 提交用户反馈")
        accepted = suggested_indices[:5]
        rejected = suggested_indices[5:]
        
        response2 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/feedback",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "accepted_indices": accepted,
                "rejected_indices": rejected,
                "session_id": session_id
            },
            timeout=10
        )
        
        if response2.status_code != 200:
            print_error(f"    反馈提交失败: {response2.status_code}")
            return
        
        data2 = response2.json()
        print_success(f"    反馈已记录: {data2['feedback_count']}")
        print(f"    接受: {accepted}")
        print(f"    拒绝: {rejected}")
        
        # 步骤 3: 基于反馈获取新推荐
        print_info("  步骤 3: 基于反馈获取新推荐")
        response3 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "interest_potential",
                "budget": 10,
                "accepted_indices": accepted,
                "rejected_indices": rejected
            },
            timeout=10
        )
        
        if response3.status_code != 200:
            print_error(f"    新推荐失败: {response3.status_code}")
            return
        
        data3 = response3.json()
        new_suggested = data3["suggested_indices"]
        
        print_success(f"    获得 {len(new_suggested)} 个新推荐样本")
        print(f"    新推荐样本: {new_suggested[:5]}...")
        
        # 验证新推荐不包含已反馈的样本
        overlap_accepted = set(new_suggested) & set(accepted)
        overlap_rejected = set(new_suggested) & set(rejected)
        
        if overlap_accepted:
            print_warning(f"    警告: 新推荐包含已接受的样本: {overlap_accepted}")
        else:
            print_success("    ✓ 新推荐不包含已接受的样本")
        
        if overlap_rejected:
            print_warning(f"    警告: 新推荐包含已拒绝的样本: {overlap_rejected}")
        else:
            print_success("    ✓ 新推荐不包含已拒绝的样本")
        
        # 验证推荐结果有变化
        overlap_initial = set(new_suggested) & set(suggested_indices)
        if len(overlap_initial) == len(new_suggested):
            print_warning("    警告: 新推荐与初始推荐完全相同")
        else:
            print_success(f"    ✓ 新推荐与初始推荐有 {len(new_suggested) - len(overlap_initial)} 个不同")
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

def test_edge_cases():
    """测试边界情况"""
    print("\n" + "="*80)
    print("测试边界情况")
    print("="*80 + "\n")
    
    # 测试 1: budget = 0
    print_info("测试 1: budget = 0（应该报错）")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "interest_potential",
                "budget": 0,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=10
        )
        if response.status_code == 422:
            print_success("  ✓ 正确拒绝 budget=0")
        else:
            print_warning(f"  意外响应: {response.status_code}")
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
    
    # 测试 2: 无效策略
    print_info("\n测试 2: 无效策略（应该报错）")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "invalid_strategy",
                "budget": 10,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=10
        )
        if response.status_code in [400, 422]:
            print_success("  ✓ 正确拒绝无效策略")
        else:
            print_warning(f"  意外响应: {response.status_code}")
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
    
    # 测试 3: 大 budget
    print_info("\n测试 3: 大 budget (100)")
    test_strategy("interest_potential", budget=100)

if __name__ == "__main__":
    try:
        # 检查后端服务是否运行
        print_info("检查后端服务...")
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            print_success("后端服务正常运行\n")
        else:
            print_error("后端服务响应异常")
            exit(1)
    except Exception as e:
        print_error(f"无法连接到后端服务: {str(e)}")
        print_info("请确保后端服务正在运行: uvicorn app.main:app --host 0.0.0.0 --port 8001")
        exit(1)
    
    # 运行测试
    test_recommendation_flow()
    test_edge_cases()
    
    print("\n" + "="*80)
    print("所有测试完成！")
    print("="*80 + "\n")
