#!/usr/bin/env python3
"""
DeepDebugger 集成 - 性能测试脚本

测试内容:
1. 不同样本数量的推荐性能
2. 不同 budget 值的推荐性能
3. 并发请求性能
4. 缓存性能
5. 内存占用
"""

import requests
import time
import statistics
import concurrent.futures
from typing import List, Dict, Any
import psutil
import os

# API 配置
BASE_URL = "http://localhost:8001"
API_PREFIX = "/api/v1"

# 测试配置
TASK_ID = 1  # training_dynamic 任务 ID
EPOCH = 3    # 使用 Epoch 3


class PerformanceTest:
    """性能测试类"""
    
    def __init__(self):
        self.results = []
        self.process = psutil.Process(os.getpid())
    
    def get_memory_usage(self) -> float:
        """获取当前内存占用（MB）"""
        return self.process.memory_info().rss / 1024 / 1024
    
    def test_recommendation_performance(
        self,
        strategy: str,
        budget: int,
        num_runs: int = 5
    ) -> Dict[str, Any]:
        """测试推荐性能"""
        print(f"\n测试推荐性能: strategy={strategy}, budget={budget}, runs={num_runs}")
        
        times = []
        memory_before = self.get_memory_usage()
        
        for i in range(num_runs):
            start_time = time.time()
            
            response = requests.post(
                f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
                json={
                    "task_id": TASK_ID,
                    "epoch": EPOCH,
                    "strategy": strategy,
                    "budget": budget
                }
            )
            
            elapsed = time.time() - start_time
            times.append(elapsed)
            
            if response.status_code != 200:
                print(f"  ❌ 运行 {i+1} 失败: {response.status_code}")
                continue
            
            data = response.json()
            print(f"  ✓ 运行 {i+1}: {elapsed:.3f}s, 推荐 {len(data['samples'])} 个样本")
        
        memory_after = self.get_memory_usage()
        
        result = {
            "strategy": strategy,
            "budget": budget,
            "num_runs": num_runs,
            "times": times,
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "memory_before": memory_before,
            "memory_after": memory_after,
            "memory_delta": memory_after - memory_before
        }
        
        self.results.append(result)
        return result
    
    def test_concurrent_requests(
        self,
        strategy: str,
        budget: int,
        num_concurrent: int = 5
    ) -> Dict[str, Any]:
        """测试并发请求性能"""
        print(f"\n测试并发请求: strategy={strategy}, budget={budget}, concurrent={num_concurrent}")
        
        def make_request():
            start_time = time.time()
            response = requests.post(
                f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
                json={
                    "task_id": TASK_ID,
                    "epoch": EPOCH,
                    "strategy": strategy,
                    "budget": budget
                }
            )
            elapsed = time.time() - start_time
            return {
                "status": response.status_code,
                "time": elapsed,
                "success": response.status_code == 200
            }
        
        memory_before = self.get_memory_usage()
        start_time = time.time()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=num_concurrent) as executor:
            futures = [executor.submit(make_request) for _ in range(num_concurrent)]
            results = [f.result() for f in concurrent.futures.as_completed(futures)]
        
        total_time = time.time() - start_time
        memory_after = self.get_memory_usage()
        
        times = [r["time"] for r in results]
        success_count = sum(1 for r in results if r["success"])
        
        result = {
            "strategy": strategy,
            "budget": budget,
            "num_concurrent": num_concurrent,
            "total_time": total_time,
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "success_count": success_count,
            "success_rate": success_count / num_concurrent,
            "requests_per_second": num_concurrent / total_time,
            "memory_before": memory_before,
            "memory_after": memory_after,
            "memory_delta": memory_after - memory_before
        }
        
        print(f"  ✓ 完成: {total_time:.3f}s, 成功率 {result['success_rate']:.1%}, {result['requests_per_second']:.2f} req/s")
        
        self.results.append(result)
        return result
    
    def test_cache_performance(
        self,
        strategy: str,
        budget: int
    ) -> Dict[str, Any]:
        """测试缓存性能"""
        print(f"\n测试缓存性能: strategy={strategy}, budget={budget}")
        
        # 第一次请求（冷启动）
        start_time = time.time()
        response1 = requests.post(
            f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": strategy,
                "budget": budget
            }
        )
        cold_time = time.time() - start_time
        
        # 第二次请求（缓存命中）
        start_time = time.time()
        response2 = requests.post(
            f"{BASE_URL}{API_PREFIX}/recommendation/suggest",
            json={
                "task_id": TASK_ID,
                "epoch": EPOCH,
                "strategy": strategy,
                "budget": budget
            }
        )
        warm_time = time.time() - start_time
        
        speedup = cold_time / warm_time if warm_time > 0 else 0
        
        result = {
            "strategy": strategy,
            "budget": budget,
            "cold_time": cold_time,
            "warm_time": warm_time,
            "speedup": speedup
        }
        
        print(f"  ✓ 冷启动: {cold_time:.3f}s, 缓存命中: {warm_time:.3f}s, 加速: {speedup:.2f}x")
        
        self.results.append(result)
        return result
    
    def print_summary(self):
        """打印测试总结"""
        print("\n" + "="*80)
        print("性能测试总结")
        print("="*80)
        
        # 推荐性能总结
        print("\n推荐性能:")
        print(f"{'策略':<20} {'Budget':<10} {'平均时间':<12} {'最小时间':<12} {'最大时间':<12} {'标准差':<10}")
        print("-" * 80)
        
        for result in self.results:
            if "avg_time" in result and "strategy" in result:
                print(f"{result['strategy']:<20} {result['budget']:<10} "
                      f"{result['avg_time']:.3f}s      {result['min_time']:.3f}s      "
                      f"{result['max_time']:.3f}s      {result['std_dev']:.3f}s")
        
        # 并发性能总结
        print("\n并发性能:")
        print(f"{'策略':<20} {'并发数':<10} {'总时间':<12} {'成功率':<12} {'请求/秒':<12}")
        print("-" * 80)
        
        for result in self.results:
            if "num_concurrent" in result:
                print(f"{result['strategy']:<20} {result['num_concurrent']:<10} "
                      f"{result['total_time']:.3f}s      {result['success_rate']:.1%}        "
                      f"{result['requests_per_second']:.2f}")
        
        # 缓存性能总结
        print("\n缓存性能:")
        print(f"{'策略':<20} {'Budget':<10} {'冷启动':<12} {'缓存命中':<12} {'加速比':<10}")
        print("-" * 80)
        
        for result in self.results:
            if "cold_time" in result:
                print(f"{result['strategy']:<20} {result['budget']:<10} "
                      f"{result['cold_time']:.3f}s      {result['warm_time']:.3f}s      "
                      f"{result['speedup']:.2f}x")


def main():
    """主函数"""
    print("="*80)
    print("DeepDebugger 集成 - 性能测试")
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
    
    tester = PerformanceTest()
    
    # 测试 1: 不同 budget 值的推荐性能
    print("\n" + "="*80)
    print("测试 1: 不同 Budget 值的推荐性能")
    print("="*80)
    
    for budget in [1, 5, 10, 20, 50, 100]:
        tester.test_recommendation_performance("interest_potential", budget, num_runs=3)
    
    # 测试 2: 不同策略的推荐性能
    print("\n" + "="*80)
    print("测试 2: 不同策略的推荐性能")
    print("="*80)
    
    for strategy in ["interest_potential", "random", "uncertainty"]:
        tester.test_recommendation_performance(strategy, 10, num_runs=5)
    
    # 测试 3: 并发请求性能
    print("\n" + "="*80)
    print("测试 3: 并发请求性能")
    print("="*80)
    
    for num_concurrent in [1, 2, 5, 10]:
        tester.test_concurrent_requests("interest_potential", 10, num_concurrent)
    
    # 测试 4: 缓存性能
    print("\n" + "="*80)
    print("测试 4: 缓存性能")
    print("="*80)
    
    tester.test_cache_performance("interest_potential", 10)
    tester.test_cache_performance("random", 10)
    tester.test_cache_performance("uncertainty", 10)
    
    # 打印总结
    tester.print_summary()
    
    print("\n" + "="*80)
    print("✅ 性能测试完成！")
    print("="*80)


if __name__ == "__main__":
    main()
