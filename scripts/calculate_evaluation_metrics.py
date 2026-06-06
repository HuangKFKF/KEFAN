#!/usr/bin/env python3
"""
计算 TimeVis 可视化的评价指标
"""

import sys
import os
import json
import argparse
from pathlib import Path
import logging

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
        description='Calculate evaluation metrics for TimeVis'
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
        default='evaluation',
        help='Output file name (default: evaluation.json)'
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
        # 范围格式：1-30
        start, end = map(int, args.epochs.split('-'))
        eval_epochs = list(range(start, end + 1, epoch_period))
    else:
        # 逗号分隔格式：1,10,20,30
        eval_epochs = [int(e.strip()) for e in args.epochs.split(',')]
    
    logger.info("\n" + "="*70)
    logger.info("TimeVis Evaluation Metrics Calculation")
    logger.info("="*70)
    logger.info(f"Content path: {content_path}")
    logger.info(f"Epochs to evaluate: {eval_epochs}")
    logger.info(f"N_NEIGHBORS: {args.n_neighbors}")
    logger.info(f"TEMPORAL_K: {args.temporal_k}")
    logger.info(f"Output file: {args.output}.json")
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
        logger.error(f"Visualization model not found: {model_path}")
        logger.error("Please train TimeVis first!")
        sys.exit(1)
    
    projector.load(iteration=epoch_end)
    logger.info(f"✓ Loaded visualization model from {model_path}\n")
    
    # 创建评价器
    evaluator = Evaluator(data_provider, projector, verbose=1)
    
    # 计算评价指标
    logger.info("Calculating evaluation metrics...")
    logger.info("-" * 70)
    
    for i, epoch in enumerate(eval_epochs):
        logger.info(f"\nEvaluating Epoch {epoch} ({i+1}/{len(eval_epochs)})...")
        
        try:
            evaluator.save_epoch_eval(
                n_epoch=epoch,
                n_neighbors=args.n_neighbors,
                temporal_k=args.temporal_k,
                file_name=args.output
            )
            logger.info(f"✓ Epoch {epoch} evaluation saved")
            
        except Exception as e:
            logger.error(f"✗ Failed to evaluate epoch {epoch}: {e}")
            import traceback
            traceback.print_exc()
    
    logger.info("\n" + "="*70)
    logger.info("✓ Evaluation Completed!")
    logger.info("="*70)
    
    # 读取并显示结果摘要
    eval_file = model_dir / f'{args.output}.json'
    if eval_file.exists():
        with open(eval_file, 'r') as f:
            evaluation = json.load(f)
        
        logger.info(f"\nResults saved to: {eval_file}")
        logger.info("\nMetrics Summary:")
        logger.info("-" * 70)
        
        # 显示每个 epoch 的核心指标
        for epoch in eval_epochs[:5]:  # 只显示前 5 个
            epoch_key = str(epoch)
            if epoch_key in evaluation.get('train_acc', {}):
                train_acc = evaluation['train_acc'][epoch_key]
                test_acc = evaluation['test_acc'][epoch_key]
                ppr_train = evaluation['ppr_train'].get(epoch_key, 'N/A')
                ppr_test = evaluation['ppr_test'].get(epoch_key, 'N/A')
                nn_train = evaluation['nn_train'].get(epoch_key, {}).get(str(args.n_neighbors), 'N/A')
                nn_test = evaluation['nn_test'].get(epoch_key, {}).get(str(args.n_neighbors), 'N/A')
                
                logger.info(f"Epoch {epoch}:")
                logger.info(f"  Train Acc: {train_acc:.4f}, Test Acc: {test_acc:.4f}")
                logger.info(f"  PPR Train: {ppr_train:.4f}, PPR Test: {ppr_test:.4f}")
                logger.info(f"  NN Train: {nn_train:.2f}/{args.n_neighbors}, NN Test: {nn_test:.2f}/{args.n_neighbors}")
        
        if len(eval_epochs) > 5:
            logger.info(f"  ... (total {len(eval_epochs)} epochs)")
        
        logger.info("\n" + "="*70)


if __name__ == '__main__':
    main()
