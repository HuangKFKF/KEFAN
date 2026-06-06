#!/usr/bin/env python3
"""
测试不同 k 值对空间邻域保持率的影响
快速评估脚本，只计算 NN preserving 指标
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


def test_k_value(evaluator, epoch, k):
    """测试单个 k 值"""
    nn_train = evaluator.eval_nn_train(epoch, k)
    nn_test = evaluator.eval_nn_test(epoch, k)
    return nn_train, nn_test


def main():
    parser = argparse.ArgumentParser(
        description='Test different k values for NN preservation'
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
        '--epochs',
        type=str,
        default='1,10,20,30,40,50',
        help='Epochs to evaluate (comma-separated)'
    )
    parser.add_argument(
        '--k_values',
        type=str,
        default='3,5,10,15,20',
        help='K values to test (comma-separated)'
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
    eval_epochs = [int(e.strip()) for e in args.epochs.split(',')]
    k_values = [int(k.strip()) for k in args.k_values.split(',')]
    
    logger.info("\n" + "="*70)
    logger.info("测试不同 K 值对 NN Preserving 的影响")
    logger.info("="*70)
    logger.info(f"数据路径: {content_path}")
    logger.info(f"评价 epochs: {eval_epochs}")
    logger.info(f"测试 K 值: {k_values}")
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
    
    # Use the wrapper class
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
        verbose=0  # 关闭详细输出
    )
    
    # 创建可视化模型
    from singleVis.SingleVisualizationModel import VisModel
    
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
        sys.exit(1)
    
    projector.load(iteration=epoch_end)
    logger.info(f"✓ 已加载可视化模型: {model_path}\n")
    
    # 创建评价器（关闭详细输出）
    evaluator = Evaluator(data_provider, projector, verbose=0)
    
    # 初始化结果字典
    results = {}
    
    # 测试每个 epoch 和每个 k 值
    logger.info("开始测试...")
    logger.info("-" * 70)
    
    for epoch in eval_epochs:
        logger.info(f"\nEpoch {epoch}:")
        results[epoch] = {}
        
        for k in k_values:
            nn_train, nn_test = test_k_value(evaluator, epoch, k)
            results[epoch][k] = {
                'train': float(nn_train),
                'test': float(nn_test),
                'train_ratio': float(nn_train / k),
                'test_ratio': float(nn_test / k)
            }
            
            logger.info(f"  k={k:2d}: train={nn_train:.2f}/{k} ({nn_train/k*100:.1f}%), "
                       f"test={nn_test:.2f}/{k} ({nn_test/k*100:.1f}%)")
    
    # 保存结果
    output_file = model_dir / 'k_value_comparison.json'
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info("\n" + "="*70)
    logger.info("✓ 测试完成！")
    logger.info("="*70)
    logger.info(f"结果已保存到: {output_file}")
    
    # 显示摘要：找出每个 epoch 的最佳 k 值
    logger.info("\n摘要：各 epoch 的最佳 k 值（按保持率）")
    logger.info("-" * 70)
    
    for epoch in eval_epochs:
        best_k = max(k_values, key=lambda k: results[epoch][k]['train_ratio'])
        best_ratio = results[epoch][best_k]['train_ratio']
        logger.info(f"Epoch {epoch}: k={best_k} (保持率 {best_ratio*100:.1f}%)")
    
    # 计算平均保持率
    logger.info("\n平均保持率（所有 epochs）")
    logger.info("-" * 70)
    
    for k in k_values:
        avg_train = np.mean([results[e][k]['train_ratio'] for e in eval_epochs])
        avg_test = np.mean([results[e][k]['test_ratio'] for e in eval_epochs])
        logger.info(f"k={k:2d}: train={avg_train*100:.1f}%, test={avg_test*100:.1f}%")
    
    logger.info("\n" + "="*70)


if __name__ == '__main__':
    main()
