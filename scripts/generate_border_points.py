#!/usr/bin/env python3
"""
为已训练的模型生成边界点数据
用于计算边界保持率 (Boundary Preservation)

重要：border_centers.npy 保存的是 512 维特征（通过 feature() 提取），
不是原始图像！这与 TimeVis 原始实现一致。
"""

import sys
import os
import json
import argparse
from pathlib import Path
import logging
import numpy as np
import torch
import torch.nn as nn

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

try:
    from singleVis.utils import get_border_points
except ImportError as e:
    logging.error(f"Failed to import modules: {e}")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_model(model_path, num_classes, input_channels, device):
    """加载训练好的分类模型"""
    scripts_path = Path(__file__).parent
    sys.path.insert(0, str(scripts_path))
    from train_classification_generic import ResNet18Wrapper
    
    model = ResNet18Wrapper(num_classes=num_classes, input_channels=input_channels)
    model.load_state_dict(torch.load(model_path, map_location=device))
    model = model.to(device)
    model.eval()
    return model


def load_data(content_path):
    """
    加载原始训练数据（图像）和标签

    注意：边界点生成需要原始图像数据，不是特征！
    Epoch_*/train_data.npy 保存的是 512 维特征，不能用于边界点生成。
    必须从 Training_data/train_data.npy 加载原始图像数据。
    """
    training_data_dir = content_path / "Training_data"
    train_data_path = training_data_dir / "train_data.npy"
    train_label_path = training_data_dir / "train_label.npy"

    if train_data_path.exists() and train_label_path.exists():
        logger.info(f"    从 Training_data 目录加载原始图像数据")
        train_data = np.load(train_data_path)
        train_labels = np.load(train_label_path)

        if len(train_data.shape) == 4:  # (N, C, H, W)
            logger.info(f"    ✓ 数据形状正确: {train_data.shape}")
            return train_data, train_labels
        else:
            logger.warning(f"    ⚠️  数据形状异常: {train_data.shape}，可能是特征而非图像")

    # 尝试 .pth 标签格式
    train_label_pth = training_data_dir / "training_dataset_label.pth"
    if train_data_path.exists() and train_label_pth.exists():
        logger.info(f"    从 Training_data 目录加载（.pth 标签）")
        train_data = np.load(train_data_path)
        train_labels = torch.load(train_label_pth).numpy()

        if len(train_data.shape) == 4:
            logger.info(f"    ✓ 数据形状正确: {train_data.shape}")
            return train_data, train_labels

    raise FileNotFoundError(
        f"\n{'='*70}\n"
        f"错误：找不到原始训练数据（图像）\n"
        f"{'='*70}\n"
        f"边界点生成需要原始图像数据，不是特征！\n\n"
        f"查找位置：\n"
        f"  - {training_data_dir}/train_data.npy\n"
        f"  - {training_data_dir}/train_label.npy\n\n"
        f"解决方案：\n"
        f"  运行以下命令生成原始训练数据：\n\n"
        f"  python scripts/save_raw_training_data.py \\\n"
        f"      --dataset fmnist \\\n"
        f"      --output_dir {content_path}\n\n"
        f"{'='*70}\n"
    )


def batch_feature_extract(model, data_tensor, device, batch_size=512):
    """
    分批提取特征（512 维），避免显存溢出

    Args:
        model: 带有 feature() 方法的模型
        data_tensor: torch.Tensor (N, C, H, W)
        device: 计算设备
        batch_size: 批大小

    Returns:
        features: numpy.ndarray (N, 512)
    """
    features = []
    model.eval()
    with torch.no_grad():
        for i in range(0, len(data_tensor), batch_size):
            batch = data_tensor[i:i+batch_size].to(device)
            feat = model.feature(batch)
            features.append(feat.cpu().numpy())
            del batch, feat
            torch.cuda.empty_cache()
    return np.concatenate(features, axis=0)


def generate_border_points_for_epoch(model, train_data, train_labels, device,
                                     num_border_points=1000, batch_size=1000):
    """
    为单个 epoch 生成边界点，并提取 512 维特征

    流程（与 TimeVis 原始 _estimate_boundary 一致）：
      1. 分批获取模型预测（softmax 置信度）
      2. 调用 get_border_points 生成原始图像边界点
      3. 通过 model.feature() 提取 512 维特征
      4. 返回 (border_centers_512d, ori_border_points_img)

    Returns:
        border_centers: numpy.ndarray (N, 512)  ← 保存为 border_centers.npy
        ori_border_centers: numpy.ndarray (N, C, H, W)  ← 保存为 ori_border_centers.npy
    """

    # 1. 分批获取模型预测
    logger.info(f"    分批获取模型预测（batch_size={batch_size}）...")
    all_confs = []
    all_predictions = []

    model.eval()
    with torch.no_grad():
        for i in range(0, len(train_data), batch_size):
            batch_data = train_data[i:i+batch_size]
            batch_tensor = torch.from_numpy(batch_data).float().to(device)

            logits = model(batch_tensor)
            confs = torch.softmax(logits, dim=1).cpu().numpy()
            predictions = logits.argmax(dim=1).cpu().numpy()

            all_confs.append(confs)
            all_predictions.append(predictions)

            del batch_tensor, logits
            torch.cuda.empty_cache()

    confs = np.concatenate(all_confs, axis=0)
    predictions = np.concatenate(all_predictions, axis=0)
    logger.info(f"    ✓ 预测完成，开始生成边界点...")

    # 2. 生成边界点（原始图像空间）
    train_data_tensor = torch.from_numpy(train_data).float()

    try:
        border_points, _, _ = get_border_points(
            model=model,
            input_x=train_data_tensor.to(device),
            confs=confs,
            predictions=predictions,
            device=device,
            num_adv_eg=num_border_points,
            l_bound=0.6,
            lambd=0.2,
            verbose=1
        )

        # border_points 是 tensor，移到 GPU 提取特征
        border_points = border_points.to(device)
        logger.info(f"    ✓ 边界点生成完成，形状: {border_points.shape}")

        # 3. 通过 feature() 提取 512 维特征（与 TimeVis 原始实现一致）
        logger.info(f"    提取 512 维特征...")
        border_centers = batch_feature_extract(model, border_points, device, batch_size=batch_size)
        logger.info(f"    ✓ 特征提取完成，形状: {border_centers.shape}")

        # 保存原始图像（可选，用于调试）
        ori_border_centers = border_points.cpu().numpy()

        del train_data_tensor, border_points
        torch.cuda.empty_cache()

        return border_centers, ori_border_centers

    except Exception as e:
        logger.error(f"Failed to generate border points: {e}")
        import traceback
        traceback.print_exc()
        torch.cuda.empty_cache()
        return None, None


def main():
    parser = argparse.ArgumentParser(
        description='Generate border points for trained models'
    )
    parser.add_argument('--content_path', type=str, required=True,
                        help='Data directory (training_classification_xxx)')
    parser.add_argument('--device', type=str, default='cuda',
                        help='Device (cuda or cpu)')
    parser.add_argument('--epochs', type=str, default=None,
                        help='Epochs to process (e.g., "1,10,20,30" or "1-30" or "all")')
    parser.add_argument('--num_border_points', type=int, default=1000,
                        help='Number of border points to generate per epoch (default: 1000)')
    parser.add_argument('--batch_size', type=int, default=1000,
                        help='Batch size for model inference (default: 1000, reduce if CUDA OOM)')

    args = parser.parse_args()

    content_path = Path(args.content_path)
    model_dir = content_path / 'Model'

    # 加载配置
    config_path = content_path / 'config.json'
    with open(config_path, 'r') as f:
        config = json.load(f)

    dataset_name = config.get('DATASET', 'cifar10').lower()
    training_config = config.get('TRAINING', {})
    num_classes = training_config.get('num_class', 10)

    if dataset_name in ['mnist', 'fmnist']:
        input_channels = 1
    else:
        input_channels = 3

    if 'VISUALIZATION' in config:
        vis_config = config['VISUALIZATION']
    else:
        vis_config = config.get('DVI', config)

    epoch_start = vis_config.get('EPOCH_START', 1)
    epoch_end = vis_config.get('EPOCH_END', 30)
    epoch_period = vis_config.get('EPOCH_PERIOD', 1)

    if args.epochs is None or args.epochs == 'all':
        process_epochs = list(range(epoch_start, epoch_end + 1, epoch_period))
    elif '-' in args.epochs:
        start, end = map(int, args.epochs.split('-'))
        process_epochs = list(range(start, end + 1, epoch_period))
    else:
        process_epochs = [int(e.strip()) for e in args.epochs.split(',')]

    logger.info("\n" + "="*70)
    logger.info("生成边界点数据（特征版）")
    logger.info("="*70)
    logger.info(f"数据路径: {content_path}")
    logger.info(f"数据集: {dataset_name}")
    logger.info(f"类别数: {num_classes}")
    logger.info(f"处理 epochs: {process_epochs}")
    logger.info(f"每个 epoch 生成边界点数: {args.num_border_points}")
    logger.info(f"说明: border_centers.npy 保存 512 维特征（用于评价指标）")
    logger.info("="*70 + "\n")

    # 加载训练数据（所有 epoch 共用）
    logger.info("加载原始训练数据...")
    train_data, train_labels = load_data(content_path)

    # 处理每个 epoch
    for i, epoch in enumerate(process_epochs):
        logger.info(f"\n[{i+1}/{len(process_epochs)}] 处理 Epoch {epoch}...")

        epoch_dir = model_dir / f"Epoch_{epoch}"
        if not epoch_dir.exists():
            logger.warning(f"  ⚠️  Epoch {epoch} 目录不存在，跳过")
            continue

        # 检查是否已存在
        border_file = epoch_dir / "border_centers.npy"
        if border_file.exists():
            existing = np.load(border_file)
            if existing.ndim == 2 and existing.shape[1] == 512:
                logger.info(f"  ✓ 边界点文件已存在（512维特征），跳过")
                continue
            else:
                logger.info(f"  ⚠️  已有文件维度为 {existing.shape}，重新生成（需要512维特征）")

        try:
            model_path = epoch_dir / "subject_model.pth"
            if not model_path.exists():
                logger.warning(f"  ⚠️  模型文件不存在: {model_path}")
                continue

            logger.info(f"  加载模型: {model_path}")
            model = load_model(model_path, num_classes, input_channels, args.device)

            # 生成边界点并提取特征
            logger.info(f"  生成 {args.num_border_points} 个边界点（含特征提取）...")
            border_centers, ori_border_centers = generate_border_points_for_epoch(
                model=model,
                train_data=train_data,
                train_labels=train_labels,
                device=args.device,
                num_border_points=args.num_border_points,
                batch_size=args.batch_size
            )

            if border_centers is not None:
                # 保存 512 维特征（用于评价指标）
                np.save(border_file, border_centers)
                logger.info(f"  ✓ 已保存 border_centers.npy: {border_centers.shape}  ← 512维特征")

                # 保存原始图像（可选）
                ori_file = epoch_dir / "ori_border_centers.npy"
                np.save(ori_file, ori_border_centers)
                logger.info(f"  ✓ 已保存 ori_border_centers.npy: {ori_border_centers.shape}  ← 原始图像")

                # 同样生成 test_border_centers.npy（再生成一批）
                test_border_file = epoch_dir / "test_border_centers.npy"
                if not test_border_file.exists():
                    logger.info(f"  生成 test_border_centers.npy...")
                    test_border_centers, test_ori = generate_border_points_for_epoch(
                        model=model,
                        train_data=train_data,
                        train_labels=train_labels,
                        device=args.device,
                        num_border_points=args.num_border_points,
                        batch_size=args.batch_size
                    )
                    if test_border_centers is not None:
                        np.save(test_border_file, test_border_centers)
                        np.save(epoch_dir / "test_ori_border_centers.npy", test_ori)
                        logger.info(f"  ✓ 已保存 test_border_centers.npy: {test_border_centers.shape}")
            else:
                logger.error(f"  ✗ 边界点生成失败")

            # 释放模型显存
            del model
            torch.cuda.empty_cache()

        except Exception as e:
            logger.error(f"  ✗ Epoch {epoch} 处理失败: {e}")
            import traceback
            traceback.print_exc()

    logger.info("\n" + "="*70)
    logger.info("✓ 边界点生成完成！")
    logger.info("="*70)
    logger.info("\n现在可以运行评价指标计算，边界保持率将被包含在内。")
    logger.info("="*70)


if __name__ == '__main__':
    main()
