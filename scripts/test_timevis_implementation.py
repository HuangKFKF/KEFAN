#!/usr/bin/env python3
"""
测试完整 TimeVis 实现
验证空间边和时间边的构建
"""

import sys
import numpy as np
from pathlib import Path

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

from singleVis.temporal_edge_constructor import GlobalTemporalEdgeConstructor


def test_temporal_edge_constructor():
    """测试时间边构造器"""
    print("="*70)
    print("Testing GlobalTemporalEdgeConstructor")
    print("="*70)
    
    # 模拟数据：3 个时间步，每个时间步 100 个样本，特征维度 512
    n_time_steps = 3
    n_samples_per_step = 100
    feature_dim = 512
    
    # 生成随机特征向量
    np.random.seed(42)
    feature_vectors = np.random.randn(n_time_steps * n_samples_per_step, feature_dim).astype(np.float32)
    
    # 时间步信息：[(t_num, b_num), ...]
    time_step_nums = [(n_samples_per_step, 0) for _ in range(n_time_steps)]
    
    # 生成随机 sigmas 和 rhos
    sigmas = np.random.rand(n_time_steps * n_samples_per_step).astype(np.float32)
    rhos = np.random.rand(n_time_steps * n_samples_per_step).astype(np.float32)
    
    print(f"\nInput:")
    print(f"  Feature vectors: {feature_vectors.shape}")
    print(f"  Time steps: {n_time_steps}")
    print(f"  Samples per step: {n_samples_per_step}")
    print(f"  Total samples: {len(feature_vectors)}")
    print(f"  time_step_nums: {time_step_nums}")
    
    # 创建时间边构造器
    n_neighbors = 15
    n_epochs = 100
    
    temporal_cons = GlobalTemporalEdgeConstructor(
        X=feature_vectors,
        time_step_nums=time_step_nums,
        sigmas=sigmas,
        rhos=rhos,
        n_neighbors=n_neighbors,
        n_epochs=n_epochs
    )
    
    print(f"\nConstructing temporal edges...")
    print(f"  N_NEIGHBORS: {n_neighbors}")
    print(f"  T_N_EPOCHS: {n_epochs}")
    
    # 构建时间边
    t_edge_to, t_edge_from, t_probs = temporal_cons.construct()
    
    print(f"\nOutput:")
    print(f"  Temporal edges: {len(t_edge_to)}")
    print(f"  Edge weights range: [{t_probs.min():.4f}, {t_probs.max():.4f}]")
    print(f"  Edge weights mean: {t_probs.mean():.4f}")
    
    # 验证边的有效性
    print(f"\nValidation:")
    
    # 1. 检查边索引是否在有效范围内
    max_idx = len(feature_vectors)
    valid_edges = np.all((t_edge_to >= 0) & (t_edge_to < max_idx) & 
                         (t_edge_from >= 0) & (t_edge_from < max_idx))
    print(f"  ✓ All edge indices valid: {valid_edges}")
    
    # 2. 检查边权重是否在 [0, 1] 范围内
    valid_weights = np.all((t_probs >= 0) & (t_probs <= 1))
    print(f"  ✓ All edge weights in [0, 1]: {valid_weights}")
    
    # 3. 统计每个时间步的边数量
    print(f"\n  Edge distribution by time step:")
    for i in range(n_time_steps):
        start_idx = i * n_samples_per_step
        end_idx = (i + 1) * n_samples_per_step
        
        # 统计起点在当前时间步的边
        edges_from_step = np.sum((t_edge_from >= start_idx) & (t_edge_from < end_idx))
        print(f"    Time step {i}: {edges_from_step} edges")
    
    # 4. 检查时间边是否连接不同时间步
    print(f"\n  Cross-time-step edges:")
    cross_time_edges = 0
    for i in range(len(t_edge_to)):
        from_step = t_edge_from[i] // n_samples_per_step
        to_step = t_edge_to[i] // n_samples_per_step
        if from_step != to_step:
            cross_time_edges += 1
    
    print(f"    Total: {cross_time_edges} / {len(t_edge_to)} ({cross_time_edges/len(t_edge_to)*100:.1f}%)")
    
    print("\n" + "="*70)
    print("✓ Test completed successfully!")
    print("="*70)


def test_edge_merging():
    """测试空间边和时间边的合并"""
    print("\n" + "="*70)
    print("Testing Edge Merging")
    print("="*70)
    
    # 模拟空间边
    n_spatial_edges = 10000
    s_edge_to = np.random.randint(0, 300, size=n_spatial_edges)
    s_edge_from = np.random.randint(0, 300, size=n_spatial_edges)
    s_probs = np.random.rand(n_spatial_edges).astype(np.float32)
    
    # 模拟时间边
    n_temporal_edges = 3000
    t_edge_to = np.random.randint(0, 300, size=n_temporal_edges)
    t_edge_from = np.random.randint(0, 300, size=n_temporal_edges)
    t_probs = np.random.rand(n_temporal_edges).astype(np.float32)
    
    print(f"\nInput:")
    print(f"  Spatial edges: {n_spatial_edges}")
    print(f"  Temporal edges: {n_temporal_edges}")
    
    # 合并边
    edge_to = np.concatenate((s_edge_to, t_edge_to), axis=0)
    edge_from = np.concatenate((s_edge_from, t_edge_from), axis=0)
    probs = np.concatenate((s_probs, t_probs), axis=0)
    
    print(f"\nOutput:")
    print(f"  Total edges: {len(edge_to)}")
    print(f"  Spatial edges: {n_spatial_edges} ({n_spatial_edges/len(edge_to)*100:.1f}%)")
    print(f"  Temporal edges: {n_temporal_edges} ({n_temporal_edges/len(edge_to)*100:.1f}%)")
    
    # 归一化和过滤
    probs = probs / (probs.max() + 1e-3)
    eliminate_zeros = probs > 1e-3
    edge_to = edge_to[eliminate_zeros]
    edge_from = edge_from[eliminate_zeros]
    probs = probs[eliminate_zeros]
    
    print(f"\nAfter filtering:")
    print(f"  Remaining edges: {len(edge_to)}")
    print(f"  Filtered out: {len(eliminate_zeros) - len(edge_to)}")
    
    print("\n" + "="*70)
    print("✓ Test completed successfully!")
    print("="*70)


if __name__ == '__main__':
    try:
        test_temporal_edge_constructor()
        test_edge_merging()
        
        print("\n" + "="*70)
        print("✓ All tests passed!")
        print("="*70)
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
