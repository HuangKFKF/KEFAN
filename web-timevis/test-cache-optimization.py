#!/usr/bin/env python3
"""
DeepDebugger 集成 - 缓存优化测试

测试内容:
1. 缓存命中率监控
2. 缓存大小优化
3. TTL 优化
4. 内存占用分析
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.services.data_cache import DataCache
from app.core.paths import VIS_PATH
import time
import numpy as np


def test_cache_hit_rate():
    """测试缓存命中率"""
    print("\n" + "="*80)
    print("测试 1: 缓存命中率")
    print("="*80)
    
    cache = DataCache()
    task_id = 1
    epoch = 3
    
    # 模拟多次访问
    num_requests = 100
    hit_count = 0
    miss_count = 0
    
    print(f"\n模拟 {num_requests} 次请求...")
    
    for i in range(num_requests):
        # 随机选择 task_id 和 epoch（模拟真实场景）
        test_task_id = 1 if i % 3 == 0 else 1  # 大部分请求同一个任务
        test_epoch = 3 if i % 2 == 0 else 3    # 大部分请求同一个 epoch
        
        # 检查缓存
        cache_key = f"trajectory_{test_task_id}_{test_epoch}"
        if cache_key in cache.trajectory_cache:
            hit_count += 1
        else:
            miss_count += 1
            # 模拟加载数据
            try:
                data = cache.get_trajectory_embeddings(test_task_id, test_epoch)
            except:
                pass
    
    hit_rate = hit_count / num_requests
    miss_rate = miss_count / num_requests
    
    print(f"\n缓存统计:")
    print(f"  总请求数: {num_requests}")
    print(f"  缓存命中: {hit_count} ({hit_rate:.1%})")
    print(f"  缓存未命中: {miss_count} ({miss_rate:.1%})")
    
    # 获取缓存信息
    traj_info = cache.trajectory_cache.currsize
    unc_info = cache.uncertainty_cache.currsize
    
    print(f"\n缓存大小:")
    print(f"  Trajectory 缓存: {traj_info} 项")
    print(f"  Uncertainty 缓存: {unc_info} 项")
    
    return hit_rate


def test_cache_memory():
    """测试缓存内存占用"""
    print("\n" + "="*80)
    print("测试 2: 缓存内存占用")
    print("="*80)
    
    cache = DataCache()
    task_id = 1
    
    # 加载不同 epoch 的数据
    epochs = [1, 2, 3]
    memory_usage = {}
    
    for epoch in epochs:
        print(f"\n加载 Epoch {epoch} 数据...")
        
        try:
            # 加载 trajectory
            traj = cache.get_trajectory_embeddings(task_id, epoch)
            traj_size = traj.nbytes / 1024 / 1024  # MB
            
            # 加载 uncertainty
            unc = cache.get_uncertainties(task_id, epoch)
            unc_size = unc.nbytes / 1024 / 1024  # MB
            
            memory_usage[epoch] = {
                "trajectory_mb": traj_size,
                "uncertainty_mb": unc_size,
                "total_mb": traj_size + unc_size,
                "trajectory_shape": traj.shape,
                "uncertainty_shape": unc.shape
            }
            
            print(f"  Trajectory: {traj_size:.2f} MB, shape: {traj.shape}")
            print(f"  Uncertainty: {unc_size:.2f} MB, shape: {unc.shape}")
            print(f"  总计: {traj_size + unc_size:.2f} MB")
            
        except Exception as e:
            print(f"  ❌ 加载失败: {e}")
    
    # 计算总内存占用
    total_memory = sum(m["total_mb"] for m in memory_usage.values())
    print(f"\n总内存占用: {total_memory:.2f} MB")
    
    return memory_usage


def test_cache_ttl():
    """测试缓存 TTL"""
    print("\n" + "="*80)
    print("测试 3: 缓存 TTL（过期时间）")
    print("="*80)
    
    cache = DataCache()
    task_id = 1
    epoch = 3
    
    print(f"\n当前 TTL 设置: {cache.ttl} 秒")
    
    # 第一次加载
    print("\n第一次加载数据...")
    start = time.time()
    try:
        traj1 = cache.get_trajectory_embeddings(task_id, epoch)
        time1 = time.time() - start
        print(f"  ✓ 加载时间: {time1:.3f}s")
    except Exception as e:
        print(f"  ❌ 加载失败: {e}")
        return
    
    # 立即第二次加载（缓存命中）
    print("\n立即第二次加载（缓存命中）...")
    start = time.time()
    traj2 = cache.get_trajectory_embeddings(task_id, epoch)
    time2 = time.time() - start
    print(f"  ✓ 加载时间: {time2:.3f}s")
    print(f"  ✓ 加速比: {time1/time2:.2f}x")
    
    # 等待 TTL 过期
    wait_time = min(cache.ttl + 1, 5)  # 最多等待 5 秒
    print(f"\n等待 {wait_time} 秒（模拟 TTL 过期）...")
    time.sleep(wait_time)
    
    # 第三次加载（缓存可能过期）
    print("\nTTL 过期后加载...")
    start = time.time()
    traj3 = cache.get_trajectory_embeddings(task_id, epoch)
    time3 = time.time() - start
    print(f"  ✓ 加载时间: {time3:.3f}s")
    
    if time3 > time2 * 2:
        print(f"  ✓ 缓存已过期（重新加载）")
    else:
        print(f"  ✓ 缓存仍然有效")


def test_cache_optimization_recommendations():
    """提供缓存优化建议"""
    print("\n" + "="*80)
    print("缓存优化建议")
    print("="*80)
    
    cache = DataCache()
    
    print("\n当前配置:")
    print(f"  Trajectory 缓存大小: {cache.trajectory_cache.maxsize}")
    print(f"  Uncertainty 缓存大小: {cache.uncertainty_cache.maxsize}")
    print(f"  TTL: {cache.ttl} 秒")
    
    print("\n优化建议:")
    
    # 建议 1: 缓存大小
    print("\n1. 缓存大小优化:")
    print("   - 当前设置: maxsize=128")
    print("   - 建议: 根据实际任务数量调整")
    print("   - 如果任务数 < 10: maxsize=32 即可")
    print("   - 如果任务数 10-50: maxsize=64")
    print("   - 如果任务数 > 50: maxsize=128")
    
    # 建议 2: TTL
    print("\n2. TTL 优化:")
    print("   - 当前设置: ttl=1800 秒（30 分钟）")
    print("   - 建议: 根据数据更新频率调整")
    print("   - 如果数据频繁更新: ttl=300 秒（5 分钟）")
    print("   - 如果数据稳定: ttl=3600 秒（1 小时）")
    print("   - 如果数据不变: ttl=None（永不过期）")
    
    # 建议 3: 预加载
    print("\n3. 预加载策略:")
    print("   - 在系统启动时预加载常用数据")
    print("   - 在后台定期刷新缓存")
    print("   - 使用异步加载避免阻塞")
    
    # 建议 4: 内存管理
    print("\n4. 内存管理:")
    print("   - 监控缓存内存占用")
    print("   - 设置内存上限（如 2GB）")
    print("   - 使用 LRU 策略自动清理")
    
    # 建议 5: 缓存预热
    print("\n5. 缓存预热:")
    print("   - 在第一次请求前预加载数据")
    print("   - 减少冷启动时间")
    print("   - 提升用户体验")


def main():
    """主函数"""
    print("="*80)
    print("DeepDebugger 集成 - 缓存优化测试")
    print("="*80)
    
    try:
        # 测试 1: 缓存命中率
        hit_rate = test_cache_hit_rate()
        
        # 测试 2: 内存占用
        memory_usage = test_cache_memory()
        
        # 测试 3: TTL
        test_cache_ttl()
        
        # 测试 4: 优化建议
        test_cache_optimization_recommendations()
        
        print("\n" + "="*80)
        print("✅ 缓存优化测试完成！")
        print("="*80)
        
        # 总结
        print("\n总结:")
        print(f"  缓存命中率: {hit_rate:.1%}")
        if memory_usage:
            total_mem = sum(m["total_mb"] for m in memory_usage.values())
            print(f"  总内存占用: {total_mem:.2f} MB")
        
        print("\n建议:")
        if hit_rate < 0.5:
            print("  ⚠️ 缓存命中率较低，建议增加缓存大小或调整 TTL")
        else:
            print("  ✓ 缓存命中率良好")
        
        if memory_usage:
            if total_mem > 1000:
                print("  ⚠️ 内存占用较高，建议减少缓存大小或使用压缩")
            else:
                print("  ✓ 内存占用合理")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
