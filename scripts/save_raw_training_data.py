#!/usr/bin/env python3
"""
保存原始训练/测试数据（图像）用于边界点生成和评价指标计算

保存内容：
  Training_data/
    train_data.npy              ← 原始图像 (N, C, H, W)，用于边界点生成
    train_label.npy             ← 训练标签 numpy
    training_dataset_label.pth  ← 训练标签 tensor（兼容 TimeVis）
    training_dataset_data.pth   ← 原始图像 tensor（兼容 TimeVis _meta_data）

  Testing_data/
    testing_dataset_label.pth   ← 测试标签 tensor（兼容 TimeVis）
    testing_dataset_data.pth    ← 测试图像 tensor（兼容 TimeVis eval_temporal_test）
"""

import sys
import os
import argparse
from pathlib import Path
import logging
import numpy as np
import torch
import torchvision
import torchvision.transforms as transforms

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def save_raw_data(dataset='fmnist', output_dir='./training_fmnist'):
    """
    保存原始训练和测试数据（图像）

    Args:
        dataset: 数据集名称 ('mnist', 'fmnist', 'cifar10')
        output_dir: 输出目录（即 content_path）
    """
    output_dir = Path(output_dir)
    training_data_dir = output_dir / 'Training_data'
    testing_data_dir = output_dir / 'Testing_data'
    training_data_dir.mkdir(parents=True, exist_ok=True)
    testing_data_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"保存 {dataset} 原始数据...")

    # 数据集配置
    if dataset == 'mnist':
        dataset_class = torchvision.datasets.MNIST
        mean = [0.1307]
        std = [0.3081]
    elif dataset == 'fmnist':
        dataset_class = torchvision.datasets.FashionMNIST
        mean = [0.2860]
        std = [0.3530]
    elif dataset == 'cifar10':
        dataset_class = torchvision.datasets.CIFAR10
        mean = [0.4914, 0.4822, 0.4465]
        std = [0.2023, 0.1994, 0.2010]
    else:
        raise ValueError(f"Unsupported dataset: {dataset}")

    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(mean, std)
    ])

    # ── 训练集 ──────────────────────────────────────────────────────────────
    logger.info(f"\n[1/2] 处理训练集...")
    trainset = dataset_class(root='./data', train=True, download=True, transform=transform)
    logger.info(f"  样本数: {len(trainset)}")

    train_data_list = []
    train_label_list = []
    for i in range(len(trainset)):
        img, label = trainset[i]
        train_data_list.append(img.numpy())
        train_label_list.append(label)
        if (i + 1) % 10000 == 0:
            logger.info(f"  已处理 {i+1}/{len(trainset)}")

    train_data_np = np.array(train_data_list)       # (N, C, H, W)
    train_labels_np = np.array(train_label_list)    # (N,)
    train_data_tensor = torch.from_numpy(train_data_np)
    train_labels_tensor = torch.from_numpy(train_labels_np)

    logger.info(f"  训练数据形状: {train_data_np.shape}")

    # 保存 numpy 格式（用于边界点生成）
    np.save(training_data_dir / 'train_data.npy', train_data_np)
    np.save(training_data_dir / 'train_label.npy', train_labels_np)

    # 保存 .pth 格式（兼容 TimeVis）
    torch.save(train_labels_tensor, training_data_dir / 'training_dataset_label.pth')
    torch.save(train_data_tensor, training_data_dir / 'training_dataset_data.pth')

    logger.info(f"  ✓ 已保存训练数据:")
    logger.info(f"    - Training_data/train_data.npy")
    logger.info(f"    - Training_data/train_label.npy")
    logger.info(f"    - Training_data/training_dataset_label.pth")
    logger.info(f"    - Training_data/training_dataset_data.pth")

    # ── 测试集 ──────────────────────────────────────────────────────────────
    logger.info(f"\n[2/2] 处理测试集...")
    testset = dataset_class(root='./data', train=False, download=True, transform=transform)
    logger.info(f"  样本数: {len(testset)}")

    test_data_list = []
    test_label_list = []
    for i in range(len(testset)):
        img, label = testset[i]
        test_data_list.append(img.numpy())
        test_label_list.append(label)

    test_data_np = np.array(test_data_list)
    test_labels_np = np.array(test_label_list)
    test_data_tensor = torch.from_numpy(test_data_np)
    test_labels_tensor = torch.from_numpy(test_labels_np)

    logger.info(f"  测试数据形状: {test_data_np.shape}")

    # 保存 .pth 格式（兼容 TimeVis eval_temporal_test）
    torch.save(test_labels_tensor, testing_data_dir / 'testing_dataset_label.pth')
    torch.save(test_data_tensor, testing_data_dir / 'testing_dataset_data.pth')

    logger.info(f"  ✓ 已保存测试数据:")
    logger.info(f"    - Testing_data/testing_dataset_label.pth")
    logger.info(f"    - Testing_data/testing_dataset_data.pth")

    logger.info(f"\n✓ 全部完成！")


def main():
    parser = argparse.ArgumentParser(
        description='Save raw training/testing data for border point generation and evaluation'
    )
    parser.add_argument('--dataset', type=str, required=True,
                        choices=['mnist', 'fmnist', 'cifar10'],
                        help='Dataset name')
    parser.add_argument('--output_dir', type=str, required=True,
                        help='Output directory (e.g., /home/user1/Vis/training_fmnist)')

    args = parser.parse_args()
    save_raw_data(args.dataset, args.output_dir)


if __name__ == '__main__':
    main()
