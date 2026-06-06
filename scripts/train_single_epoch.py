#!/usr/bin/env python3
"""
训练单个 epoch 的分类模型
用于断点续训场景
"""

import sys
import os
import argparse
import json
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
import torchvision
import torchvision.transforms as transforms
from torchvision.models import resnet18
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def train_single_epoch(output_dir, target_epoch, device='cuda'):
    """
    训练单个 epoch
    
    Args:
        output_dir: 输出目录
        target_epoch: 目标 epoch 编号
        device: 计算设备
    """
    output_dir = Path(output_dir)
    model_dir = output_dir / 'Model'
    
    # 检查目标 epoch 是否已存在
    target_epoch_dir = model_dir / f'Epoch_{target_epoch}'
    if target_epoch_dir.exists():
        logger.warning(f"Epoch {target_epoch} already exists, skipping...")
        return
    
    # 加载配置
    config_path = output_dir / 'config.json'
    with open(config_path, 'r') as f:
        config = json.load(f)
    config = config.get('DVI', config)
    
    # 准备数据
    logger.info("Preparing CIFAR-10 dataset...")
    transform_train = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize((0.4914, 0.4822, 0.4465), (0.2023, 0.1994, 0.2010)),
    ])
    
    transform_test = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize((0.4914, 0.4822, 0.4465), (0.2023, 0.1994, 0.2010)),
    ])
    
    trainset = torchvision.datasets.CIFAR10(
        root='./data', train=True, download=True, transform=transform_train
    )
    testset = torchvision.datasets.CIFAR10(
        root='./data', train=False, download=True, transform=transform_test
    )
    
    trainloader = DataLoader(trainset, batch_size=128, shuffle=True, num_workers=2)
    testloader = DataLoader(testset, batch_size=128, shuffle=False, num_workers=2)
    
    trainset_full = torchvision.datasets.CIFAR10(
        root='./data', train=True, download=False, transform=transform_test
    )
    testset_full = torchvision.datasets.CIFAR10(
        root='./data', train=False, download=False, transform=transform_test
    )
    
    # 创建模型
    logger.info("Creating ResNet-18 model...")
    model = resnet18(pretrained=False, num_classes=10)
    model.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
    model.maxpool = nn.Identity()
    model = model.to(device)
    
    # 加载上一个 epoch 的模型权重
    prev_epoch = target_epoch - 1
    prev_model_path = model_dir / f'Epoch_{prev_epoch}' / 'subject_model.pth'
    
    if not prev_model_path.exists():
        logger.error(f"Previous epoch model not found: {prev_model_path}")
        logger.error(f"Cannot train epoch {target_epoch} without epoch {prev_epoch}")
        sys.exit(1)
    
    logger.info(f"Loading model from epoch {prev_epoch}...")
    model.load_state_dict(torch.load(prev_model_path, map_location=device))
    
    # 创建优化器和学习率调度器
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.SGD(model.parameters(), lr=0.1, momentum=0.9, weight_decay=5e-4)
    
    # 根据 target_epoch 设置学习率
    num_epochs = config.get('EPOCH_END', 100)
    if num_epochs <= 30:
        milestones = [15, 22, 27]
    elif num_epochs <= 50:
        milestones = [25, 37, 45]
    elif num_epochs <= 100:
        milestones = [50, 75, 90]
    else:
        milestones = [
            int(num_epochs * 0.5),
            int(num_epochs * 0.75),
            int(num_epochs * 0.9)
        ]
    
    # 计算当前学习率
    current_lr = 0.1
    for milestone in milestones:
        if target_epoch > milestone:
            current_lr *= 0.1
    
    for param_group in optimizer.param_groups:
        param_group['lr'] = current_lr
    
    logger.info(f"Learning rate for epoch {target_epoch}: {current_lr}")
    
    # 训练
    logger.info(f"\n{'='*60}")
    logger.info(f"Training Epoch {target_epoch}/{num_epochs}")
    logger.info(f"{'='*60}")
    
    model.train()
    train_loss = 0
    correct = 0
    total = 0
    
    for batch_idx, (inputs, targets) in enumerate(trainloader):
        inputs, targets = inputs.to(device), targets.to(device)
        
        optimizer.zero_grad()
        outputs = model(inputs)
        loss = criterion(outputs, targets)
        loss.backward()
        optimizer.step()
        
        train_loss += loss.item()
        _, predicted = outputs.max(1)
        total += targets.size(0)
        correct += predicted.eq(targets).sum().item()
        
        if (batch_idx + 1) % 100 == 0:
            logger.info(
                f"Epoch {target_epoch} [{batch_idx+1}/{len(trainloader)}] "
                f"Loss: {train_loss/(batch_idx+1):.3f} | "
                f"Acc: {100.*correct/total:.2f}%"
            )
    
    train_acc = 100. * correct / total
    logger.info(f"Train - Loss: {train_loss/len(trainloader):.3f} | Acc: {train_acc:.2f}%")
    
    # 测试
    model.eval()
    test_loss = 0
    correct = 0
    total = 0
    
    with torch.no_grad():
        for inputs, targets in testloader:
            inputs, targets = inputs.to(device), targets.to(device)
            outputs = model(inputs)
            loss = criterion(outputs, targets)
            
            test_loss += loss.item()
            _, predicted = outputs.max(1)
            total += targets.size(0)
            correct += predicted.eq(targets).sum().item()
    
    test_acc = 100. * correct / total
    logger.info(f"Test - Loss: {test_loss/len(testloader):.3f} | Acc: {test_acc:.2f}%")
    
    # 提取特征
    logger.info(f"Extracting features for epoch {target_epoch}...")
    feature_extractor = nn.Sequential(*list(model.children())[:-1])
    feature_extractor.eval()
    
    # 训练集特征
    train_features = []
    train_labels = []
    train_preds = []
    
    trainloader_full = DataLoader(trainset_full, batch_size=128, shuffle=False, num_workers=2)
    
    with torch.no_grad():
        for inputs, labels in trainloader_full:
            inputs = inputs.to(device)
            features = feature_extractor(inputs)
            features = features.view(features.size(0), -1)
            outputs = model(inputs)
            _, preds = outputs.max(1)
            
            train_features.append(features.cpu().numpy())
            train_labels.append(labels.numpy())
            train_preds.append(preds.cpu().numpy())
    
    train_features = np.concatenate(train_features, axis=0)
    train_labels = np.concatenate(train_labels, axis=0)
    train_preds = np.concatenate(train_preds, axis=0)
    
    # 测试集特征
    test_features = []
    test_labels = []
    test_preds = []
    
    testloader_full = DataLoader(testset_full, batch_size=128, shuffle=False, num_workers=2)
    
    with torch.no_grad():
        for inputs, labels in testloader_full:
            inputs = inputs.to(device)
            features = feature_extractor(inputs)
            features = features.view(features.size(0), -1)
            outputs = model(inputs)
            _, preds = outputs.max(1)
            
            test_features.append(features.cpu().numpy())
            test_labels.append(labels.numpy())
            test_preds.append(preds.cpu().numpy())
    
    test_features = np.concatenate(test_features, axis=0)
    test_labels = np.concatenate(test_labels, axis=0)
    test_preds = np.concatenate(test_preds, axis=0)
    
    logger.info(f"✓ Train features: {train_features.shape}, Test features: {test_features.shape}")
    
    # 保存
    target_epoch_dir.mkdir(exist_ok=True)
    
    torch.save(model.state_dict(), target_epoch_dir / 'subject_model.pth')
    np.save(target_epoch_dir / 'train_data.npy', train_features)
    np.save(target_epoch_dir / 'test_data.npy', test_features)
    np.save(target_epoch_dir / 'train_labels.npy', train_labels)
    np.save(target_epoch_dir / 'test_labels.npy', test_labels)
    np.save(target_epoch_dir / 'train_pred.npy', train_preds)
    np.save(target_epoch_dir / 'test_pred.npy', test_preds)
    
    logger.info(f"✓ Saved epoch {target_epoch} data to {target_epoch_dir}")
    logger.info(f"\n{'='*60}")
    logger.info(f"✓ Epoch {target_epoch} training completed!")
    logger.info(f"{'='*60}")


def main():
    parser = argparse.ArgumentParser(description='Train a single epoch')
    parser.add_argument('--output_dir', type=str, required=True, help='Output directory')
    parser.add_argument('--epoch', type=int, required=True, help='Target epoch number')
    parser.add_argument('--device', type=str, default='cuda', help='Device (cuda or cpu)')
    
    args = parser.parse_args()
    
    try:
        train_single_epoch(args.output_dir, args.epoch, args.device)
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
