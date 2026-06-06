#!/usr/bin/env python3
"""
计算 TimeVis 核心评价指标（简化版）
只计算4个核心指标：
1. 空间邻域保持率（NN preserving）
2. 边界距离保持率（Boundary preservation）  
3. 逆投影保持率（Inverse projection）
4. 时间连续性保持率（Temporal continuity）
"""

import sys
import os
import json
import argparse
from pathlib import Path
import logging
import numpy as np

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

try:
    from singleVis.eval.evaluator import Evaluator
    from singleVis.data import NormalDataProvider
    from singleVis.projector import TimeVisProjector
except ImportError as e:
    logging.error(f"Failed to import modules: {e}")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description='Calculate core evaluation metrics for TimeVis (simplified)'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory (training_classification_xxx)'
    )
    parser.add_argument(
        '--device',
        type=str,
        default='cuda',
        help='Device (cuda or cpu)'
    )
    parser.add_argument(
        '--n_neighbors',
        type=int,
        default=15,
        help='Number of neighbors for NN preservation (default: 15)'
    )
    parser.add_argument(
        '--temporal_k',
        type=int,
        default=5,
        help='Number of temporal neighbors (default: 5)'
    )
    parser.add_argument(
        '--epochs',
        type=str,
        default=None,
        help='Epochs to evaluate (e.g., "1,10,20,30" or "1-30" or "all")'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='core_metrics',
        help='Output file name (default: core_metrics.json)'
    )
    
    args = parser.parse_args()
    
    content_path = Path(args.content_path)
    model_dir = content_path / 'Model'
    
    # 加载配置
    config_path = content_path / 'config.json'
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    # 获取 epoch 范围
    if 'VISUALIZATION' in config:
        vis_config = config['VISUALIZATION']
    else:
        vis_config = config.get('DVI', config)
    
    epoch_start = vis_config.get('EPOCH_START', 1)
    epoch_end = vis_config.get('EPOCH_END', 30)
    epoch_period = vis_config.get('EPOCH_PERIOD', 1)
    
    # 解析要评价的 epochs
    if args.epochs is None or args.epochs == 'all':
        eval_epochs = list(range(epoch_start, epoch_end + 1, epoch_period))
    elif '-' in args.epochs:
        start, end = map(int, args.epochs.split('-'))
        eval_epochs = list(range(start, end + 1, epoch_period))
    else:
        eval_epochs = [int(e.strip()) for e in args.epochs.split(',')]
    
    logger.info("\n" + "="*70)
    logger.info("TimeVis 核心评价指标计算（简化版）")
    logger.info("="*70)
    logger.info(f"数据路径: {content_path}")
    logger.info(f"评价 epochs: {eval_epochs}")
    logger.info(f"N_NEIGHBORS: {args.n_neighbors}")
    logger.info(f"TEMPORAL_K: {args.temporal_k}")
    logger.info(f"输出文件: {args.output}.json")
    logger.info("="*70 + "\n")
    
    # 创建 data_provider
    import torch
    
    # 从配置中获取数据集信息
    dataset_name = config.get('DATASET', 'cifar10').lower()
    training_config = config.get('TRAINING', {})
    num_classes = training_config.get('num_class', 10)
    
    # 根据数据集确定输入通道数
    if dataset_name in ['mnist', 'fmnist']:
        input_channels = 1
    else:  # cifar10
        input_channels = 3
    
    # Import the wrapper class
    scripts_path = Path(__file__).parent
    sys.path.insert(0, str(scripts_path))
    from train_classification_generic import ResNet18Wrapper
    
    # Use the wrapper class that has prediction() and feature() methods
    dummy_model = ResNet18Wrapper(num_classes=num_classes, input_channels=input_channels)
    dummy_model = dummy_model.to(args.device)
    
    # 从配置中获取类别名称
    classes = config.get('CLASSES', [str(i) for i in range(num_classes)])
    
    data_provider = NormalDataProvider(
        content_path=str(content_path),
        model=dummy_model,
        epoch_start=epoch_start,
        epoch_end=epoch_end,
        epoch_period=epoch_period,
        device=args.device,
        classes=classes,
        epoch_name='Epoch',
        verbose=1
    )
    
    # 创建可视化模型
    from singleVis.SingleVisualizationModel import VisModel
    
    # 从配置中获取 encoder/decoder 维度
    vis_config = config.get('VISUALIZATION', {})
    encoder_dims = vis_config.get('ENCODER_DIMS', [512, 256, 256, 256, 256, 2])
    decoder_dims = vis_config.get('DECODER_DIMS', [2, 256, 256, 256, 256, 512])
    
    vis_model = VisModel(encoder_dims, decoder_dims)
    
    # 创建 projector
    projector = TimeVisProjector(
        vis_model=vis_model,
        content_path=str(content_path),
        vis_model_name='timevis',
        device=args.device
    )
    
    # 加载可视化模型
    model_path = model_dir / 'timevis.pth'
    if not model_path.exists():
        logger.error(f"可视化模型未找到: {model_path}")
        logger.error("请先训练 TimeVis！")
        sys.exit(1)
    
    projector.load(iteration=epoch_end)
    logger.info(f"✓ 已加载可视化模型: {model_path}\n")
    
    # 创建评价器
    evaluator = Evaluator(data_provider, projector, verbose=1)
    
    # 初始化结果字典
    results = {
        'nn_train': {},      # 空间邻域保持率（训练集）
        'nn_test': {},       # 空间邻域保持率（测试集）
        'b_train': {},       # 边界距离保持率（训练集）
        'b_test': {},        # 边界距离保持率（测试集）
        'ppr_train': {},     # 逆投影保持率（训练集）
        'ppr_test': {},      # 逆投影保持率（测试集）
        'temporal_train': {}, # 时间连续性保持率（训练集）
        'temporal_test': {}   # 时间连续性保持率（测试集）
    }
    
    # 计算评价指标
    logger.info("开始计算评价指标...")
    logger.info("-" * 70)
    
    for i, epoch in enumerate(eval_epochs):
        logger.info(f"\n评价 Epoch {epoch} ({i+1}/{len(eval_epochs)})...")
        epoch_key = str(epoch)
        
        try:
            # 1. 空间邻域保持率（NN preserving）
            nn_train = evaluator.eval_nn_train(epoch, args.n_neighbors)
            nn_test = evaluator.eval_nn_test(epoch, args.n_neighbors)
            results['nn_train'][epoch_key] = {str(args.n_neighbors): float(nn_train)}
            results['nn_test'][epoch_key] = {str(args.n_neighbors): float(nn_test)}
            logger.info(f"  ✓ NN preserving: train={nn_train:.2f}/{args.n_neighbors}, test={nn_test:.2f}/{args.n_neighbors}")
            
            # 2. 边界距离保持率（Boundary preservation）
            try:
                b_train = evaluator.eval_b_train(epoch, args.n_neighbors)
                b_test = evaluator.eval_b_test(epoch, args.n_neighbors)
                results['b_train'][epoch_key] = float(b_train)
                results['b_test'][epoch_key] = float(b_test)
                logger.info(f"  ✓ Boundary preservation: train={b_train:.4f}, test={b_test:.4f}")
            except Exception as e:
                logger.warning(f"  ⚠️  Boundary preservation 跳过: {e}")
                results['b_train'][epoch_key] = None
                results['b_test'][epoch_key] = None
            
            # 3. 逆投影保持率（Inverse projection / PPR）
            ppr_train, _ = evaluator.eval_inv_train(epoch)
            ppr_test, _ = evaluator.eval_inv_test(epoch)
            results['ppr_train'][epoch_key] = float(ppr_train)
            results['ppr_test'][epoch_key] = float(ppr_test)
            logger.info(f"  ✓ Inverse projection: train={ppr_train:.4f}, test={ppr_test:.4f}")
            
            # 4. 时间连续性保持率（Temporal continuity）
            # 注意：这个指标在最后一次性计算所有 epochs，不是逐个 epoch 计算
            results['temporal_train'][epoch_key] = None
            results['temporal_test'][epoch_key] = None
            
            logger.info(f"✓ Epoch {epoch} 评价完成")
            
        except Exception as e:
            logger.error(f"✗ Epoch {epoch} 评价失败: {e}")
            import traceback
            traceback.print_exc()
    
    # 计算时间连续性（在所有 epochs 评价完成后）
    if len(eval_epochs) > 1:
        logger.info("\n" + "-" * 70)
        logger.info("计算时间连续性保持率...")
        try:
            temporal_train_corr, temporal_train_std = evaluator.eval_temporal_train(args.temporal_k)
            temporal_test_corr, temporal_test_std = evaluator.eval_temporal_test(args.temporal_k)
            
            # 将结果填充到所有 epochs（因为这是一个全局指标）
            for epoch_key in results['temporal_train'].keys():
                results['temporal_train'][epoch_key] = {
                    'correlation': float(temporal_train_corr),
                    'std': float(temporal_train_std)
                }
                results['temporal_test'][epoch_key] = {
                    'correlation': float(temporal_test_corr),
                    'std': float(temporal_test_std)
                }
            
            logger.info(f"  ✓ Temporal continuity: train={temporal_train_corr:.4f}±{temporal_train_std:.4f}, "
                       f"test={temporal_test_corr:.4f}±{temporal_test_std:.4f}")
        except Exception as e:
            logger.warning(f"  ⚠️  Temporal continuity 计算失败: {e}")
            import traceback
            traceback.print_exc()
    
    # 保存结果
    output_file = model_dir / f'{args.output}.json'
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info("\n" + "="*70)
    logger.info("✓ 评价完成！")
    logger.info("="*70)
    logger.info(f"结果已保存到: {output_file}")
    
    # 显示摘要
    logger.info("\n指标摘要:")
    logger.info("-" * 70)
    for epoch in eval_epochs[:5]:  # 只显示前5个
        epoch_key = str(epoch)
        if epoch_key in results['nn_train']:
            nn_train = results['nn_train'][epoch_key][str(args.n_neighbors)]
            nn_test = results['nn_test'][epoch_key][str(args.n_neighbors)]
            ppr_train = results['ppr_train'].get(epoch_key, 'N/A')
            ppr_test = results['ppr_test'].get(epoch_key, 'N/A')
            
            logger.info(f"Epoch {epoch}:")
            logger.info(f"  NN: train={nn_train:.2f}/{args.n_neighbors}, test={nn_test:.2f}/{args.n_neighbors}")
            logger.info(f"  PPR: train={ppr_train:.4f}, test={ppr_test:.4f}")
    
    if len(eval_epochs) > 5:
        logger.info(f"  ... (共 {len(eval_epochs)} 个 epochs)")
    
    logger.info("\n" + "="*70)


if __name__ == '__main__':
    main()
