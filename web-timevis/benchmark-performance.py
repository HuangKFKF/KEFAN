#!/usr/bin/env python3
"""
DeepDebugger 性能基准测试
测试不同场景下的系统性能
"""

import requests
import time
import statistics
from typing import List, Dict
import json

# 配置
API_BASE_URL = "http://localhost:8001"
TASK_ID = "training_dynamic"
EPOCH = 3

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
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

def benchmark_recommendation(strategy: str, budget: int, iterations: int = 5) -> Dict:
    """基准测试推荐性能"""
    times = []
    
    for i in range(iterations):
        try:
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
                timeout=30
            )
            elapsed_time = time.time() - start_time
            
            if response.status_code == 200:
                times.append(elapsed_time)
            else:
                print_error(f"  迭代 {i+1} 失败: {response.status_code}")
                
        except Exception as e:
            print_error(f"  迭代 {i+1} 错误: {str(e)}")
    
    if times:
        return {
            "min": min(times),
            "max": max(times),
            "mean": statistics.mean(times),
            "median": statistics.median(times),
            "stdev": statistics.stdev(times) if len(times) > 1 else 0,
            "count": len(times)
        }
    else:
        return None

def benchmark_feedback(sample_count: int, iterations: int = 5) -> Dict:
    """基准测试反馈性能"""
    times = []
    
    # 先获取一些样本索引
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": "random",
                "budget": sample_count,
                "accepted_indices": [],
                "rejected_indices": []
            },
            timeout=10
        )
        
        if response.status_code != 200:
            print_error("无法获取样本索引")
            return None
        
        indices = response.json()["suggested_indices"]
        session_id = response.json()["session_id"]
        
    except Exception as e:
        print_error(f"获取样本失败: {str(e)}")
        return None
    
    # 测试反馈性能
    for i in range(iterations):
        try:
            start_time = time.time()
            response = requests.post(
                f"{API_BASE_URL}/api/v1/recommendation/feedback",
                json={
                    "task_id": TASK_ID,
                    "epoch": EPOCH,
                    "accepted_indices": indices[:sample_count//2],
                    "rejected_indices": indices[sample_count//2:],
                    "session_id": f"{session_id}_{i}"
                },
                timeout=10
            )
            elapsed_time = time.time() - start_time
            
            if response.status_code == 200:
                times.append(elapsed_time)
            else:
                print_error(f"  迭代 {i+1} 失败: {response.status_code}")
                
        except Exception as e:
            print_error(f"  迭代 {i+1} 错误: {str(e)}")
    
    if times:
        return {
            "min": min(times),
            "max": max(times),
            "mean": statistics.mean(times),
            "median": statistics.median(times),
            "stdev": statistics.stdev(times) if len(times) > 1 else 0,
            "count": len(times)
        }
    else:
        return None

def benchmark_anomaly_detection(strategy: str, budget: int, iterations: int = 5) -> Dict:
    """基准测试异常检测性能"""
    times = []
    
    for i in range(iterations):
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
                timeout=30
            )
            elapsed_time = time.time() - start_time
            
            if response.status_code == 200:
                times.append(elapsed_time)
            else:
                print_error(f"  迭代 {i+1} 失败: {response.status_code}")
                
        except Exception as e:
            print_error(f"  迭代 {i+1} 错误: {str(e)}")
    
    if times:
        return {
            "min": min(times),
            "max": max(times),
            "mean": statistics.mean(times),
            "median": statistics.median(times),
            "stdev": statistics.stdev(times) if len(times) > 1 else 0,
            "count": len(times)
        }
    else:
        return None

def print_benchmark_result(name: str, result: Dict, target: float = None):
    """打印基准测试结果"""
    if not result:
        print_error(f"{name}: 测试失败")
        return
    
    print(f"\n{Colors.BOLD}{name}{Colors.END}")
    print(f"  最小值: {result['min']:.3f}s")
    print(f"  最大值: {result['max']:.3f}s")
    print(f"  平均值: {result['mean']:.3f}s")
    print(f"  中位数: {result['median']:.3f}s")
    print(f"  标准差: {result['stdev']:.3f}s")
    print(f"  迭代数: {result['count']}")
    
    if target:
        if result['mean'] < target:
            print_success(f"  ✓ 性能达标 (目标: < {target}s)")
        else:
            print_error(f"  ✗ 性能未达标 (目标: < {target}s)")

def run_recommendation_benchmarks():
    """运行推荐性能基准测试"""
    print_header("推荐性能基准测试")
    
    test_cases = [
        ("Interest Potential (budget=10)", "interest_potential", 10, 3.0),
        ("Interest Potential (budget=50)", "interest_potential", 50, 3.0),
        ("Interest Potential (budget=100)", "interest_potential", 100, 3.0),
        ("Random (budget=10)", "random", 10, 1.0),
        ("Uncertainty (budget=10)", "uncertainty", 10, 3.0),
    ]
    
    results = {}
    
    for name, strategy, budget, target in test_cases:
        print_info(f"测试: {name}")
        result = benchmark_recommendation(strategy, budget, iterations=3)
        results[name] = result
        print_benchmark_result(name, result, target)
        time.sleep(1)
    
    return results

def run_feedback_benchmarks():
    """运行反馈性能基准测试"""
    print_header("反馈性能基准测试")
    
    test_cases = [
        ("反馈 10 个样本", 10, 1.0),
        ("反馈 50 个样本", 50, 1.0),
        ("反馈 100 个样本", 100, 2.0),
    ]
    
    results = {}
    
    for name, count, target in test_cases:
        print_info(f"测试: {name}")
        result = benchmark_feedback(count, iterations=3)
        results[name] = result
        print_benchmark_result(name, result, target)
        time.sleep(1)
    
    return results

def run_anomaly_benchmarks():
    """运行异常检测性能基准测试"""
    print_header("异常检测性能基准测试")
    
    test_cases = [
        ("TB Sampling (budget=10)", "tb_sampling", 10, 3.0),
        ("TB Sampling (budget=50)", "tb_sampling", 50, 3.0),
        ("Feedback Sampling (budget=10)", "feedback", 10, 3.0),
    ]
    
    results = {}
    
    for name, strategy, budget, target in test_cases:
        print_info(f"测试: {name}")
        result = benchmark_anomaly_detection(strategy, budget, iterations=3)
        results[name] = result
        print_benchmark_result(name, result, target)
        time.sleep(1)
    
    return results

def generate_summary(all_results: Dict):
    """生成性能总结"""
    print_header("性能基准测试总结")
    
    # 统计通过/失败
    targets = {
        "Interest Potential (budget=10)": 3.0,
        "Interest Potential (budget=50)": 3.0,
        "Interest Potential (budget=100)": 3.0,
        "Random (budget=10)": 1.0,
        "Uncertainty (budget=10)": 3.0,
        "反馈 10 个样本": 1.0,
        "反馈 50 个样本": 1.0,
        "反馈 100 个样本": 2.0,
        "TB Sampling (budget=10)": 3.0,
        "TB Sampling (budget=50)": 3.0,
        "Feedback Sampling (budget=10)": 3.0,
    }
    
    passed = 0
    failed = 0
    
    for category, results in all_results.items():
        for name, result in results.items():
            if result and name in targets:
                if result['mean'] < targets[name]:
                    passed += 1
                else:
                    failed += 1
    
    total = passed + failed
    
    print(f"总测试数: {total}")
    print(f"通过: {Colors.GREEN}{passed}{Colors.END}")
    print(f"失败: {Colors.RED}{failed}{Colors.END}")
    print(f"通过率: {passed / total * 100:.1f}%\n")
    
    # 性能等级
    if passed == total:
        print_success("✓ 性能优秀！所有测试都达标")
    elif passed / total >= 0.8:
        print_success("✓ 性能良好！大部分测试达标")
    elif passed / total >= 0.6:
        print_info("⚠ 性能一般，部分测试未达标")
    else:
        print_error("✗ 性能较差，需要优化")
    
    # 保存结果到文件
    try:
        with open("benchmark_results.json", "w") as f:
            json.dump(all_results, f, indent=2)
        print_info("\n结果已保存到: benchmark_results.json")
    except Exception as e:
        print_error(f"保存结果失败: {str(e)}")

def main():
    """主函数"""
    print_header("DeepDebugger 性能基准测试")
    print_info(f"API 地址: {API_BASE_URL}")
    print_info(f"任务 ID: {TASK_ID}")
    print_info(f"Epoch: {EPOCH}\n")
    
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
        print_info("请确保后端服务正在运行")
        return
    
    # 运行基准测试
    all_results = {}
    
    try:
        all_results["推荐"] = run_recommendation_benchmarks()
        all_results["反馈"] = run_feedback_benchmarks()
        all_results["异常检测"] = run_anomaly_benchmarks()
        
        # 生成总结
        generate_summary(all_results)
        
        print_header("完成")
        print_success("性能基准测试完成！")
        print_info("\n建议:")
        print_info("  1. 查看 benchmark_results.json 了解详细结果")
        print_info("  2. 如果性能未达标，考虑优化缓存策略")
        print_info("  3. 检查系统资源使用情况")
        
    except KeyboardInterrupt:
        print_error("\n\n测试被用户中断")
    except Exception as e:
        print_error(f"\n\n测试出错: {str(e)}")

if __name__ == "__main__":
    main()
