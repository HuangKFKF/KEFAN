#!/usr/bin/env python3
"""
快速计算核心评价指标（nn, ppr, acc）
"""

import sys
import os
import json
import argparse
from pathlib import Path
import logging
import time

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

try:
    from singleVis.data import NormalDataProvider
    from singleVis.projector import TimeVisProjector
    from singleVis.eval.evaluate import (
        evaluate_proj_nn_perseverance_knn,
        evaluate_inv_accu,
        evaluate_vis_error
    )
    import numpy as np
    import torch
except ImportError as e:
    logging.error(f"Failed to import modules: {e}")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def calculate_core_metrics(data_provider, projector, epoch, n_neighbors):
    """
    计算核心评价指标
    
    Returns:
        dict: 包含 train_acc, test_acc, nn_train, nn_test, ppr_train, ppr_test
    """
    metrics = {}
    
    # 1. 训练集准确率
    train_data = data_provider.train_representation(epoch)
    train_labels = data_provider.train_labels(epoch)
    train_pred = data_provider.get_pred(epoch, train_data).argmax(1)
    metrics['train_acc'] = float(np.sum(train_labels == train_pred) / len(train_labels))
    
    # 2. 测试集准确率
    test_data = data_provider.test_representation(epoch)
    test_labels = data_provider.test_labels(epoch)
    test_pred = data_provider.get_pred(epoch, test_data).argmax(1)
    metrics['test_acc'] = float(np.sum(test_labels == test_pred) / len(test_labels))
    
    # 3. 训练集邻域保持性
    train_embedding = projector.batch_project(epoch, train_data)
    metrics['nn_train'] = float(evaluate_proj_nn_perseverance_knn(
        train_data.reshape(len(train_data), -1),
        train_embedding,
        n_neighbors=n_neighbors
    ))
    
    # 4. 测试集邻域保持性
    test_embedding = projector.batch_project(epoch, test_data)
    fitting_data = np.concatenate((train_data, test_data), axis=0)
    fitting_embedding = np.concatenate((train_embedding, test_embedding), axis=0)
    metrics['nn_test'] = float(evaluate_proj_nn_perseverance_knn(
        fitting_data.reshape(len(fitting_data), -1),
        fitting_embedding,
        n_neighbors=n_neighbors
    ))
    
    # 5. 训练集预测保持率（PPR）
    inv_train_data = projector.batch_inverse(epoch, train_embedding)
    inv_train_pred = data_provider.get_pred(epoch, inv_train_data).argmax(1)
    metrics['ppr_train'] = float(evaluate_inv_accu(train_pred, inv_train_pred))
    metrics['vis_error_train'] = int(evaluate_vis_error(train_pred, inv_train_pred))
    
    # 6. 测试集预测保持率（PPR）
    inv_test_data = projector.batch_inverse(epoch, test_embedding)
    inv_test_pred = data_provider.get_pred(epoch, inv_test_data).argmax(1)
    metrics['ppr_test'] = float(evaluate_inv_accu(test_pred, inv_test_pred))
    metrics['vis_error_test'] = int(evaluate_vis_error(test_pred, inv_test_pred))
    
    return metrics


def main():
    parser = argparse.ArgumentParser(
        description='Calculate core evaluation metrics (fast version)'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory'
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
        help='Number of neighbors (default: 15)'
    )
    parser.add_argument(
        '--epochs',
        type=str,
        default='1,10,20,30,40,50,60,70,80,90,100',
        help='Epochs to evaluate (comma-separated or "all")'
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
    
    if 'VISUALIZATION' in config:
        vis_config = config['VISUALIZATION']
    else:
        vis_config = config.get('DVI', config)
    
    epoch_start = vis_config.get('EPOCH_START', 1)
    epoch_end = vis_config.get('EPOCH_END', 30)
    epoch_period = vis_config.get('EPOCH_PERIOD', 1)
    
    # 解析 epochs
    if args.epochs == 'all':
        eval_epochs = list(range(epoch_start, epoch_end + 1, epoch_period))
    else:
        eval_epochs = [int(e.strip()) for e in args.epochs.split(',')]
    
    logger.info("\n" + "="*70)
    logger.info("Core Metrics Calculation (Fast Version)")
    logger.info("="*70)
    logger.info(f"Content path: {content_path}")
    logger.info(f"Epochs: {eval_epochs}")
    logger.info(f"N_NEIGHBORS: {args.n_neighbors}")
    logger.info("="*70 + "\n")
    
    # 创建 data_provider
    from torchvision.models import resnet18
    import torch.nn as nn
    
    # 从配置中获取数据集信息
    dataset_name = config.get('DATASET', 'cifar10').lower()
    training_config = config.get('TRAINING', {})
    num_classes = training_config.get('num_class', 10)
    
    # 根据数据集确定输入通道数
    if dataset_name in ['mnist', 'fmnist']:
        input_channels = 1
    else:  # cifar10
        input_channels = 3
    
    dummy_model = resnet18(pretrained=False, num_classes=num_classes)
    dummy_model.conv1 = nn.Conv2d(input_channels, 64, kernel_size=3, stride=1, padding=1, bias=False)
    dummy_model.maxpool = nn.Identity()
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
        verbose=0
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
    
    # 加载模型
    model_path = model_dir / 'timevis.pth'
    if not model_path.exists():
        logger.error(f"Model not found: {model_path}")
        sys.exit(1)
    
    projector.load(iteration=epoch_end)
    logger.info(f"✓ Loaded model\n")
    
    # 计算指标
    results = {}
    start_time = time.time()
    
    for i, epoch in enumerate(eval_epochs):
        logger.info(f"Evaluating Epoch {epoch} ({i+1}/{len(eval_epochs)})...")
        
        try:
            metrics = calculate_core_metrics(data_provider, projector, epoch, args.n_neighbors)
            
            epoch_key = str(epoch)
            for key, value in metrics.items():
                if key not in results:
                    results[key] = {}
                if key in ['nn_train', 'nn_test']:
                    if epoch_key not in results[key]:
                        results[key][epoch_key] = {}
                    results[key][epoch_key][str(args.n_neighbors)] = value
                else:
                    results[key][epoch_key] = value
            
            logger.info(f"  Train Acc: {metrics['train_acc']:.4f}, Test Acc: {metrics['test_acc']:.4f}")
            logger.info(f"  PPR Train: {metrics['ppr_train']:.4f}, PPR Test: {metrics['ppr_test']:.4f}")
            logger.info(f"  NN Train: {metrics['nn_train']:.2f}/{args.n_neighbors}, NN Test: {metrics['nn_test']:.2f}/{args.n_neighbors}")
            
        except Exception as e:
            logger.error(f"✗ Failed: {e}")
            import traceback
            traceback.print_exc()
    
    # 保存结果
    output_file = model_dir / f'{args.output}.json'
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    elapsed = (time.time() - start_time) / 60
    
    logger.info("\n" + "="*70)
    logger.info("✓ Evaluation Completed!")
    logger.info("="*70)
    logger.info(f"Time: {elapsed:.1f} minutes")
    logger.info(f"Results: {output_file}")
    logger.info("="*70 + "\n")


if __name__ == '__main__':
    main()
