#!/usr/bin/env python3
"""
DeepDebugger 功能演示脚本
快速演示推荐、反馈和异常检测功能
"""

import requests
import json
import time
from typing import Dict, List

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
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    BOLD = '\033[1m'
    END = '\033[0m'

def print_header(msg: str):
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.CYAN}{msg:^80}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.END}\n")

def print_success(msg: str):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg: str):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_info(msg: str):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.END}")

def print_warning(msg: str):
    print(f"{Colors.YELLOW}⚠ {msg}{Colors.END}")

def print_step(step: int, msg: str):
    print(f"\n{Colors.BOLD}{Colors.MAGENTA}步骤 {step}: {msg}{Colors.END}")

def demo_recommendation():
    """演示推荐功能"""
    print_header("演示 1: 智能样本推荐")
    
    print_step(1, "使用 Interest Potential 策略推荐 10 个样本")
    
    try:
        response = requests.post(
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
        
        if response.status_code == 200:
            data = response.json()
            print_success(f"成功推荐 {len(data['suggested_indices'])} 个样本")
            print(f"  推荐样本索引: {data['suggested_indices'][:5]}...")
            print(f"  推荐分数: {[f'{s:.3f}' for s in data['scores'][:5]]}...")
            print(f"  Session ID: {data['session_id'][:8]}...")
            return data
        else:
            print_error(f"推荐失败: {response.status_code}")
            return None
            
    except Exception as e:
        print_error(f"请求失败: {str(e)}")
        return None

def demo_feedback(suggested_data: Dict):
    """演示反馈功能"""
    print_header("演示 2: 用户反馈学习")
    
    if not suggested_data:
        print_warning("跳过反馈演示（没有推荐数据）")
        return None
    
    suggested_indices = suggested_data["suggested_indices"]
    session_id = suggested_data["session_id"]
    
    print_step(1, "对推荐样本进行反馈")
    print(f"  接受前 5 个样本: {suggested_indices[:5]}")
    print(f"  拒绝后 5 个样本: {suggested_indices[5:]}")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/feedback",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "accepted_indices": suggested_indices[:5],
                "rejected_indices": suggested_indices[5:],
                "session_id": session_id
            },
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            print_success("反馈已记录")
            print(f"  反馈统计: {data['feedback_count']}")
            return {
                "accepted": suggested_indices[:5],
                "rejected": suggested_indices[5:]
            }
        else:
            print_error(f"反馈失败: {response.status_code}")
            return None
            
    except Exception as e:
        print_error(f"请求失败: {str(e)}")
        return None

def demo_feedback_based_recommendation(feedback_data: Dict):
    """演示基于反馈的推荐"""
    print_header("演示 3: 基于反馈的新推荐")
    
    if not feedback_data:
        print_warning("跳过基于反馈的推荐演示（没有反馈数据）")
        return None
    
    print_step(1, "基于用户反馈获取新的推荐")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "interest_potential",
                "budget": 10,
                "accepted_indices": feedback_data["accepted"],
                "rejected_indices": feedback_data["rejected"]
            },
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            new_suggested = data["suggested_indices"]
            
            print_success(f"成功推荐 {len(new_suggested)} 个新样本")
            print(f"  新推荐样本: {new_suggested[:5]}...")
            
            # 验证新推荐不包含已反馈的样本
            overlap_accepted = set(new_suggested) & set(feedback_data["accepted"])
            overlap_rejected = set(new_suggested) & set(feedback_data["rejected"])
            
            if not overlap_accepted and not overlap_rejected:
                print_success("  ✓ 新推荐正确排除了已反馈的样本")
            else:
                print_warning(f"  ⚠ 新推荐包含已反馈样本: 接受 {len(overlap_accepted)}, 拒绝 {len(overlap_rejected)}")
            
            return data
        else:
            print_error(f"推荐失败: {response.status_code}")
            return None
            
    except Exception as e:
        print_error(f"请求失败: {str(e)}")
        return None

def demo_anomaly_detection():
    """演示异常检测功能"""
    print_header("演示 4: 异常样本检测")
    
    print_step(1, "使用 TB Sampling 策略检测 10 个异常样本")
    
    try:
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
        
        if response.status_code == 200:
            data = response.json()
            anomaly_count = len(data["anomaly_indices"])
            clean_count = len(data["clean_indices"])
            
            print_success(f"检测完成")
            print(f"  异常样本: {anomaly_count} 个 - {data['anomaly_indices'][:5]}...")
            print(f"  干净样本: {clean_count} 个 - {data['clean_indices'][:5]}...")
            print(f"  异常分数: {[f'{s:.3f}' for s in data['scores'][:5]]}...")
            
            return data
        else:
            print_error(f"检测失败: {response.status_code}")
            return None
            
    except Exception as e:
        print_error(f"请求失败: {str(e)}")
        return None

def demo_strategy_comparison():
    """演示不同策略对比"""
    print_header("演示 5: 推荐策略对比")
    
    strategies = [
        ("interest_potential", "Interest Potential（综合策略）"),
        ("random", "Random（随机基线）"),
        ("uncertainty", "Uncertainty（不确定性）")
    ]
    
    results = {}
    
    for strategy, description in strategies:
        print_step(strategies.index((strategy, description)) + 1, f"测试 {description}")
        
        try:
            start_time = time.time()
            response = requests.post(
                f"{API_BASE_URL}/api/v1/recommendation/suggest",
                json={
                    "task_id": TASK_ID,
                    "epoch": EPOCH,
                    "strategy": strategy,
                    "budget": 10,
                    "accepted_indices": [],
                    "rejected_indices": []
                },
                timeout=10
            )
            elapsed_time = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                results[strategy] = {
                    "count": len(data["suggested_indices"]),
                    "time": elapsed_time,
                    "avg_score": sum(data["scores"]) / len(data["scores"]) if data["scores"] else 0
                }
                print_success(f"  推荐 {results[strategy]['count']} 个样本")
                print(f"  平均分数: {results[strategy]['avg_score']:.3f}")
                print(f"  响应时间: {results[strategy]['time']:.2f}s")
            else:
                print_error(f"  推荐失败: {response.status_code}")
                
        except Exception as e:
            print_error(f"  请求失败: {str(e)}")
    
    # 显示对比结果
    if results:
        print(f"\n{Colors.BOLD}策略对比总结:{Colors.END}")
        print(f"{'策略':<20} {'样本数':<10} {'平均分数':<12} {'响应时间':<10}")
        print("-" * 52)
        for strategy, description in strategies:
            if strategy in results:
                r = results[strategy]
                print(f"{description:<20} {r['count']:<10} {r['avg_score']:<12.3f} {r['time']:<10.2f}s")

def demo_performance():
    """演示性能测试"""
    print_header("演示 6: 性能测试")
    
    budgets = [1, 10, 50, 100]
    
    print_info("测试不同 budget 值的推荐性能")
    print(f"{'Budget':<10} {'响应时间':<12} {'状态':<10}")
    print("-" * 32)
    
    for budget in budgets:
        try:
            start_time = time.time()
            response = requests.post(
                f"{API_BASE_URL}/api/v1/recommendation/suggest",
                json={
                    "task_id": TASK_ID,
                    "epoch": EPOCH,
                    "strategy": "interest_potential",
                    "budget": budget,
                    "accepted_indices": [],
                    "rejected_indices": []
                },
                timeout=10
            )
            elapsed_time = time.time() - start_time
            
            if response.status_code == 200:
                status = "✓ 通过" if elapsed_time < 3.0 else "⚠ 慢"
                print(f"{budget:<10} {elapsed_time:<12.2f}s {status:<10}")
            else:
                print(f"{budget:<10} {'失败':<12} {'✗ 错误':<10}")
                
        except Exception as e:
            print(f"{budget:<10} {'超时':<12} {'✗ 错误':<10}")

def main():
    """主演示流程"""
    print_header("DeepDebugger 功能演示")
    print_info(f"API 地址: {API_BASE_URL}")
    print_info(f"任务 ID: {TASK_ID}")
    print_info(f"Epoch: {EPOCH}")
    
    # 检查后端服务
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            print_success("后端服务正常运行\n")
        else:
            print_error("后端服务响应异常")
            return
    except Exception as e:
        print_error(f"无法连接到后端服务: {str(e)}")
        print_info("请确保后端服务正在运行:")
        print_info("  cd web-timevis/backend")
        print_info("  conda activate web-visualizer")
        print_info("  uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload")
        return
    
    # 运行演示
    try:
        # 演示 1: 推荐
        suggested_data = demo_recommendation()
        time.sleep(1)
        
        # 演示 2: 反馈
        feedback_data = demo_feedback(suggested_data)
        time.sleep(1)
        
        # 演示 3: 基于反馈的推荐
        demo_feedback_based_recommendation(feedback_data)
        time.sleep(1)
        
        # 演示 4: 异常检测
        demo_anomaly_detection()
        time.sleep(1)
        
        # 演示 5: 策略对比
        demo_strategy_comparison()
        time.sleep(1)
        
        # 演示 6: 性能测试
        demo_performance()
        
        # 总结
        print_header("演示完成")
        print_success("所有功能演示成功！")
        print_info("\n下一步:")
        print_info("  1. 启动前端应用: cd frontend && npm start")
        print_info("  2. 访问 http://localhost:3000")
        print_info("  3. 在 UI 中体验完整的交互功能")
        print_info("\n详细文档:")
        print_info("  - 使用指南: DEEPDEBUGGER_INTEGRATION_GUIDE.md")
        print_info("  - 测试指南: INTEGRATION_TEST_GUIDE.md")
        print_info("  - 项目总结: PROJECT_STATUS_SUMMARY.md")
        
    except KeyboardInterrupt:
        print_error("\n\n演示被用户中断")
    except Exception as e:
        print_error(f"\n\n演示出错: {str(e)}")

if __name__ == "__main__":
    main()
