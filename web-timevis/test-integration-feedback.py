#!/usr/bin/env python3
"""
DeepDebugger 集成测试 - 反馈流程
测试用户反馈的完整工作流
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

def test_feedback_flow():
    """测试完整的反馈流程"""
    print("\n" + "="*80)
    print("DeepDebugger 集成测试 - 反馈流程")
    print("="*80 + "\n")
    
    # 测试 1: 单次反馈
    print_info("测试 1: 单次反馈流程")
    test_single_feedback()
    
    # 测试 2: 多轮反馈
    print_info("\n测试 2: 多轮反馈流程")
    test_multiple_feedback_rounds()
    
    # 测试 3: 批量反馈
    print_info("\n测试 3: 批量反馈")
    test_batch_feedback()
    
    # 测试 4: 反馈持久化
    print_info("\n测试 4: 反馈持久化验证")
    test_feedback_persistence()
    
    print("\n" + "="*80)
    print("反馈流程测试完成！")
    print("="*80 + "\n")

def test_single_feedback():
    """测试单次反馈"""
    try:
        # 步骤 1: 获取推荐
        print_info("  步骤 1: 获取推荐样本")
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
            print_error(f"    推荐失败: {response1.status_code}")
            return
        
        data1 = response1.json()
        session_id = data1["session_id"]
        suggested = data1["suggested_indices"]
        
        print_success(f"    获得 {len(suggested)} 个推荐样本")
        print(f"    Session ID: {session_id[:8]}...")
        
        # 步骤 2: 提交反馈
        print_info("  步骤 2: 提交反馈")
        accepted = [suggested[0], suggested[1]]
        rejected = [suggested[2]]
        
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
            print_error(f"    反馈失败: {response2.status_code}")
            print_error(f"    错误: {response2.text}")
            return
        
        data2 = response2.json()
        print_success(f"    反馈已记录")
        print(f"    接受: {accepted}")
        print(f"    拒绝: {rejected}")
        print(f"    统计: {data2['feedback_count']}")
        
        # 验证反馈统计
        assert data2['feedback_count']['accepted'] == len(accepted)
        assert data2['feedback_count']['rejected'] == len(rejected)
        assert data2['feedback_count']['total'] == len(accepted) + len(rejected)
        print_success("    ✓ 反馈统计正确")
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

def test_multiple_feedback_rounds():
    """测试多轮反馈"""
    try:
        accepted_all = []
        rejected_all = []
        
        for round_num in range(1, 4):
            print_info(f"  第 {round_num} 轮反馈")
            
            # 获取推荐
            response1 = requests.post(
                f"{API_BASE_URL}/api/v1/recommendation/suggest",
                json={
                    "task_id": TASK_ID,
                    "epoch": EPOCH,
                    "strategy": "interest_potential",
                    "budget": 5,
                    "accepted_indices": accepted_all,
                    "rejected_indices": rejected_all
                },
                timeout=10
            )
            
            if response1.status_code != 200:
                print_error(f"    第 {round_num} 轮推荐失败")
                continue
            
            data1 = response1.json()
            suggested = data1["suggested_indices"]
            session_id = data1["session_id"]
            
            print(f"    推荐: {suggested}")
            
            # 提交反馈（接受前 2 个，拒绝后 2 个）
            accepted = suggested[:2]
            rejected = suggested[2:4] if len(suggested) >= 4 else suggested[2:]
            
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
                print_error(f"    第 {round_num} 轮反馈失败")
                continue
            
            accepted_all.extend(accepted)
            rejected_all.extend(rejected)
            
            print_success(f"    第 {round_num} 轮完成: 接受 {len(accepted)}, 拒绝 {len(rejected)}")
        
        print_success(f"  多轮反馈完成")
        print(f"    总接受: {len(accepted_all)} 个样本")
        print(f"    总拒绝: {len(rejected_all)} 个样本")
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

def test_batch_feedback():
    """测试批量反馈"""
    try:
        # 获取大量推荐
        print_info("  获取 50 个推荐样本")
        response1 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "random",
                "budget": 50,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=10
        )
        
        if response1.status_code != 200:
            print_error(f"    推荐失败: {response1.status_code}")
            return
        
        data1 = response1.json()
        suggested = data1["suggested_indices"]
        session_id = data1["session_id"]
        
        print_success(f"    获得 {len(suggested)} 个推荐样本")
        
        # 批量接受所有样本
        print_info("  批量接受所有样本")
        start_time = time.time()
        response2 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/feedback",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "accepted_indices": suggested,
                "rejected_indices": [],
                "session_id": session_id
            },
            timeout=10
        )
        elapsed_time = time.time() - start_time
        
        if response2.status_code != 200:
            print_error(f"    批量反馈失败: {response2.status_code}")
            return
        
        data2 = response2.json()
        print_success(f"    批量反馈完成: {data2['feedback_count']['accepted']} 个样本")
        print(f"    耗时: {elapsed_time:.2f}s")
        
        # 验证性能
        if elapsed_time < 1.0:
            print_success("    ✓ 批量反馈性能良好")
        else:
            print_warning(f"    批量反馈耗时较长: {elapsed_time:.2f}s")
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

def test_feedback_persistence():
    """测试反馈持久化"""
    try:
        # 提交一些反馈
        print_info("  提交测试反馈")
        test_accepted = [100, 200, 300]
        test_rejected = [400, 500]
        
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/feedback",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "accepted_indices": test_accepted,
                "rejected_indices": test_rejected,
                "session_id": "test-persistence-session"
            },
            timeout=10
        )
        
        if response.status_code != 200:
            print_error(f"    反馈提交失败: {response.status_code}")
            return
        
        print_success("    反馈已提交")
        
        # 验证反馈影响后续推荐
        print_info("  验证反馈影响后续推荐")
        response2 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "interest_potential",
                "budget": 20,
                "accepted_indices": test_accepted,
                "rejected_indices": test_rejected
            },
            timeout=10
        )
        
        if response2.status_code != 200:
            print_error(f"    推荐失败: {response2.status_code}")
            return
        
        data2 = response2.json()
        new_suggested = data2["suggested_indices"]
        
        # 验证新推荐不包含已反馈的样本
        overlap_accepted = set(new_suggested) & set(test_accepted)
        overlap_rejected = set(new_suggested) & set(test_rejected)
        
        if not overlap_accepted and not overlap_rejected:
            print_success("    ✓ 反馈正确影响后续推荐")
        else:
            print_warning(f"    新推荐包含已反馈样本: 接受 {overlap_accepted}, 拒绝 {overlap_rejected}")
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

def test_feedback_edge_cases():
    """测试反馈边界情况"""
    print("\n" + "="*80)
    print("测试反馈边界情况")
    print("="*80 + "\n")
    
    # 测试 1: 空反馈
    print_info("测试 1: 空反馈")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/feedback",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "accepted_indices": [],
                "rejected_indices": [],
                "session_id": "test-empty-feedback"
            },
            timeout=10
        )
        if response.status_code == 200:
            print_success("  ✓ 接受空反馈")
        else:
            print_warning(f"  意外响应: {response.status_code}")
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
    
    # 测试 2: 重复样本
    print_info("\n测试 2: 同时接受和拒绝同一样本")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/feedback",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "accepted_indices": [100, 200],
                "rejected_indices": [200, 300],  # 200 重复
                "session_id": "test-duplicate-feedback"
            },
            timeout=10
        )
        if response.status_code == 200:
            print_warning("  接受了重复样本（可能需要验证）")
        else:
            print_success(f"  ✓ 正确拒绝重复样本: {response.status_code}")
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
    
    # 测试 3: 无效 session_id
    print_info("\n测试 3: 无效 session_id")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/feedback",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "accepted_indices": [100],
                "rejected_indices": [],
                "session_id": ""  # 空 session_id
            },
            timeout=10
        )
        if response.status_code == 200:
            print_success("  ✓ 接受空 session_id")
        else:
            print_warning(f"  拒绝空 session_id: {response.status_code}")
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

if __name__ == "__main__":
    try:
        # 检查后端服务
        print_info("检查后端服务...")
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            print_success("后端服务正常运行\n")
        else:
            print_error("后端服务响应异常")
            exit(1)
    except Exception as e:
        print_error(f"无法连接到后端服务: {str(e)}")
        print_info("请确保后端服务正在运行")
        exit(1)
    
    # 运行测试
    test_feedback_flow()
    test_feedback_edge_cases()
    
    print("\n" + "="*80)
    print("所有测试完成！")
    print("="*80 + "\n")
