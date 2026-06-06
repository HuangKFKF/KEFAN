#!/usr/bin/env python3
"""
DeepDebugger 集成测试 - 异常检测流程
测试异常检测的完整工作流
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

def test_anomaly_detection_flow():
    """测试完整的异常检测流程"""
    print("\n" + "="*80)
    print("DeepDebugger 集成测试 - 异常检测流程")
    print("="*80 + "\n")
    
    # 测试 1: TB Sampling 策略
    print_info("测试 1: TB Sampling 策略（无记忆）")
    test_tb_sampling()
    
    # 测试 2: Feedback Sampling 策略
    print_info("\n测试 2: Feedback Sampling 策略（有记忆）")
    test_feedback_sampling()
    
    # 测试 3: 不同 budget
    print_info("\n测试 3: 不同 budget 值")
    for budget in [5, 10, 20, 50]:
        print_info(f"  测试 budget={budget}")
        test_anomaly_strategy("tb_sampling", budget=budget)
    
    # 测试 4: 异常检测与推荐结合
    print_info("\n测试 4: 异常检测与推荐结合")
    test_anomaly_with_recommendation()
    
    print("\n" + "="*80)
    print("异常检测流程测试完成！")
    print("="*80 + "\n")

def test_tb_sampling():
    """测试 TB Sampling 策略"""
    try:
        print_info("  执行 TB Sampling 异常检测")
        start_time = time.time()
        
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "tb_sampling",
                "budget": 10,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=15
        )
        
        elapsed_time = time.time() - start_time
        
        if response.status_code != 200:
            print_error(f"    检测失败: {response.status_code}")
            print_error(f"    错误: {response.text}")
            return
        
        data = response.json()
        
        # 验证响应格式
        assert "anomaly_indices" in data, "缺少 anomaly_indices"
        assert "clean_indices" in data, "缺少 clean_indices"
        assert "scores" in data, "缺少 scores"
        assert "labels" in data, "缺少 labels"
        assert "metadata" in data, "缺少 metadata"
        
        anomaly_count = len(data["anomaly_indices"])
        clean_count = len(data["clean_indices"])
        
        print_success(f"    检测完成: {anomaly_count} 个异常, {clean_count} 个干净样本")
        print(f"    耗时: {elapsed_time:.2f}s")
        print(f"    异常样本: {data['anomaly_indices'][:5]}...")
        print(f"    干净样本: {data['clean_indices'][:5]}...")
        
        # 验证数据一致性
        assert len(data["scores"]) == anomaly_count, "scores 长度不匹配"
        assert len(data["labels"]) == anomaly_count, "labels 长度不匹配"
        
        # 验证元数据
        metadata = data["metadata"]
        assert metadata["strategy"] == "tb_sampling", "策略不匹配"
        assert metadata["total_anomalies"] == anomaly_count, "异常数量不匹配"
        
        # 验证性能
        if elapsed_time < 3.0:
            print_success("    ✓ 检测性能良好")
        else:
            print_warning(f"    检测耗时较长: {elapsed_time:.2f}s")
        
        return data
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
        return None

def test_feedback_sampling():
    """测试 Feedback Sampling 策略"""
    try:
        # 步骤 1: 无反馈的异常检测
        print_info("  步骤 1: 无反馈的异常检测")
        response1 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "feedback",
                "budget": 10,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=15
        )
        
        if response1.status_code != 200:
            print_error(f"    检测失败: {response1.status_code}")
            return
        
        data1 = response1.json()
        anomaly1 = data1["anomaly_indices"]
        clean1 = data1["clean_indices"]
        
        print_success(f"    初始检测: {len(anomaly1)} 个异常, {len(clean1)} 个干净样本")
        
        # 步骤 2: 提交反馈（接受一些异常样本，拒绝一些干净样本）
        print_info("  步骤 2: 提交反馈")
        accepted = anomaly1[:3]  # 接受前 3 个异常样本
        rejected = clean1[:3]    # 拒绝前 3 个干净样本
        
        print(f"    接受异常样本: {accepted}")
        print(f"    拒绝干净样本: {rejected}")
        
        # 步骤 3: 基于反馈的异常检测
        print_info("  步骤 3: 基于反馈的异常检测")
        response2 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "feedback",
                "budget": 10,
                "accepted_indices": accepted,
                "rejected_indices": rejected
            },
            timeout=15
        )
        
        if response2.status_code != 200:
            print_error(f"    检测失败: {response2.status_code}")
            return
        
        data2 = response2.json()
        anomaly2 = data2["anomaly_indices"]
        clean2 = data2["clean_indices"]
        
        print_success(f"    反馈后检测: {len(anomaly2)} 个异常, {len(clean2)} 个干净样本")
        
        # 验证反馈影响
        overlap_anomaly = set(anomaly2) & set(accepted)
        overlap_clean = set(clean2) & set(rejected)
        
        if not overlap_anomaly:
            print_success("    ✓ 新异常不包含已接受的样本")
        else:
            print_warning(f"    新异常包含已接受样本: {overlap_anomaly}")
        
        if not overlap_clean:
            print_success("    ✓ 新干净样本不包含已拒绝的样本")
        else:
            print_warning(f"    新干净样本包含已拒绝样本: {overlap_clean}")
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

def test_anomaly_strategy(strategy: str, budget: int):
    """测试单个异常检测策略"""
    try:
        start_time = time.time()
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": strategy,
                "budget": budget,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=15
        )
        elapsed_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            anomaly_count = len(data["anomaly_indices"])
            clean_count = len(data["clean_indices"])
            
            print_success(f"    策略 {strategy}, budget {budget}: {anomaly_count} 异常, {clean_count} 干净, 耗时 {elapsed_time:.2f}s")
            return data
        else:
            print_error(f"    请求失败: {response.status_code}")
            return None
            
    except Exception as e:
        print_error(f"    测试失败: {str(e)}")
        return None

def test_anomaly_with_recommendation():
    """测试异常检测与推荐结合"""
    try:
        # 步骤 1: 异常检测
        print_info("  步骤 1: 执行异常检测")
        response1 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "tb_sampling",
                "budget": 10,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=15
        )
        
        if response1.status_code != 200:
            print_error(f"    异常检测失败: {response1.status_code}")
            return
        
        data1 = response1.json()
        anomaly_indices = data1["anomaly_indices"]
        clean_indices = data1["clean_indices"]
        
        print_success(f"    检测到 {len(anomaly_indices)} 个异常样本")
        
        # 步骤 2: 对异常样本进行推荐
        print_info("  步骤 2: 对异常样本进行推荐")
        # 假设用户接受了一些异常样本，拒绝了一些干净样本
        accepted = anomaly_indices[:3]
        rejected = clean_indices[:3]
        
        response2 = requests.post(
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
        
        if response2.status_code != 200:
            print_error(f"    推荐失败: {response2.status_code}")
            return
        
        data2 = response2.json()
        suggested = data2["suggested_indices"]
        
        print_success(f"    获得 {len(suggested)} 个推荐样本")
        
        # 验证推荐不包含已反馈的样本
        overlap_accepted = set(suggested) & set(accepted)
        overlap_rejected = set(suggested) & set(rejected)
        
        if not overlap_accepted and not overlap_rejected:
            print_success("    ✓ 推荐正确排除已反馈样本")
        else:
            print_warning(f"    推荐包含已反馈样本: 接受 {overlap_accepted}, 拒绝 {overlap_rejected}")
        
        # 步骤 3: 再次异常检测（基于反馈）
        print_info("  步骤 3: 基于反馈的异常检测")
        response3 = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "feedback",
                "budget": 10,
                "accepted_indices": accepted,
                "rejected_indices": rejected
            },
            timeout=15
        )
        
        if response3.status_code != 200:
            print_error(f"    异常检测失败: {response3.status_code}")
            return
        
        data3 = response3.json()
        new_anomaly = data3["anomaly_indices"]
        
        print_success(f"    新检测到 {len(new_anomaly)} 个异常样本")
        
        # 验证新异常不包含已接受的样本
        overlap = set(new_anomaly) & set(accepted)
        if not overlap:
            print_success("    ✓ 新异常正确排除已接受样本")
        else:
            print_warning(f"    新异常包含已接受样本: {overlap}")
        
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")

def test_anomaly_edge_cases():
    """测试异常检测边界情况"""
    print("\n" + "="*80)
    print("测试异常检测边界情况")
    print("="*80 + "\n")
    
    # 测试 1: 无效策略
    print_info("测试 1: 无效策略（应该报错）")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "invalid_strategy",
                "budget": 10,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=15
        )
        if response.status_code in [400, 422]:
            print_success("  ✓ 正确拒绝无效策略")
        else:
            print_warning(f"  意外响应: {response.status_code}")
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
    
    # 测试 2: budget = 0
    print_info("\n测试 2: budget = 0（应该报错）")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/anomaly/detect",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "tb_sampling",
                "budget": 0,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=15
        )
        if response.status_code == 422:
            print_success("  ✓ 正确拒绝 budget=0")
        else:
            print_warning(f"  意外响应: {response.status_code}")
    except Exception as e:
        print_error(f"  测试失败: {str(e)}")
    
    # 测试 3: 大 budget
    print_info("\n测试 3: 大 budget (100)")
    test_anomaly_strategy("tb_sampling", budget=100)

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
    test_anomaly_detection_flow()
    test_anomaly_edge_cases()
    
    print("\n" + "="*80)
    print("所有测试完成！")
    print("="*80 + "\n")
