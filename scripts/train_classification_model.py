#!/usr/bin/env python3
"""
CIFAR-10 分类模型训练脚本
训练 ResNet-18 模型，保存每个 epoch 的特征用于 TimeVis 可视化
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
import time

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CIFAR10Trainer:
    """CIFAR-10 分类模型训练器"""
    
    def __init__(
        self,
        output_dir: str,
        num_epochs: int = 30,
        batch_size: int = 128,
        learning_rate: float = 0.1,
        device: str = 'cuda'
    ):
        self.output_dir = Path(output_dir)
        self.num_epochs = num_epochs
        self.batch_size = batch_size
        self.learning_rate = learning_rate
        self.device = device
        
        # 创建输出目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.model_dir = self.output_dir / 'Model'
        self.model_dir.mkdir(exist_ok=True)
        
        # CIFAR-10 类别
        self.classes = [
            'airplane', 'automobile', 'bird', 'cat', 'deer',
            'dog', 'frog', 'horse', 'ship', 'truck'
        ]
        
        logger.info(f"CIFAR10Trainer initialized")
        logger.info(f"Output directory: {self.output_dir}")
        logger.info(f"Epochs: {num_epochs}, Batch size: {batch_size}, LR: {learning_rate}")
        logger.info(f"Device: {device}")
    
    def prepare_data(self):
        """准备 CIFAR-10 数据集"""
        logger.info("Preparing CIFAR-10 dataset...")
        
        # 数据增强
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
        
        # 下载数据集
        trainset = torchvision.datasets.CIFAR10(
            root='./data', train=True, download=True, transform=transform_train
        )
        testset = torchvision.datasets.CIFAR10(
            root='./data', train=False, download=True, transform=transform_test
        )
        
        self.trainloader = DataLoader(
            trainset, batch_size=self.batch_size, shuffle=True, num_workers=2
        )
        self.testloader = DataLoader(
            testset, batch_size=self.batch_size, shuffle=False, num_workers=2
        )
        
        # 保存完整数据集用于特征提取
        self.trainset_full = torchvision.datasets.CIFAR10(
            root='./data', train=True, download=False, transform=transform_test
        )
        self.testset_full = torchvision.datasets.CIFAR10(
            root='./data', train=False, download=False, transform=transform_test
        )
        
        logger.info(f"✓ Train samples: {len(trainset)}, Test samples: {len(testset)}")
    
    def create_model(self):
        """创建 ResNet-18 模型"""
        logger.info("Creating ResNet-18 model...")
        
        # 使用预训练的 ResNet-18
        self.model = resnet18(pretrained=False, num_classes=10)
        
        # 修改第一层以适应 CIFAR-10 (32x32)
        self.model.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
        self.model.maxpool = nn.Identity()
        
        self.model = self.model.to(self.device)
        
        # 定义损失函数和优化器
        self.criterion = nn.CrossEntropyLoss()
        self.optimizer = optim.SGD(
            self.model.parameters(),
            lr=self.learning_rate,
            momentum=0.9,
            weight_decay=5e-4
        )
        
        # 根据训练轮数选择学习率调度策略
        if self.num_epochs <= 30:
            # 30 epochs: 在 epoch 15, 22, 27 时衰减
            milestones = [15, 22, 27]
        elif self.num_epochs <= 50:
            # 50 epochs: 在 epoch 25, 37, 45 时衰减
            milestones = [25, 37, 45]
        elif self.num_epochs <= 100:
            # 100 epochs: 在 epoch 50, 75, 90 时衰减
            milestones = [50, 75, 90]
        else:
            # 更多 epochs: 在 50%, 75%, 90% 时衰减
            milestones = [
                int(self.num_epochs * 0.5),
                int(self.num_epochs * 0.75),
                int(self.num_epochs * 0.9)
            ]
        
        self.scheduler = optim.lr_scheduler.MultiStepLR(
            self.optimizer, milestones=milestones, gamma=0.1
        )
        
        logger.info("✓ Model created")
        logger.info(f"✓ LR schedule: milestones={milestones}, gamma=0.1")
    
    def train_epoch(self, epoch: int):
        """训练一个 epoch"""
        self.model.train()
        train_loss = 0
        correct = 0
        total = 0
        
        for batch_idx, (inputs, targets) in enumerate(self.trainloader):
            inputs, targets = inputs.to(self.device), targets.to(self.device)
            
            self.optimizer.zero_grad()
            outputs = self.model(inputs)
            loss = self.criterion(outputs, targets)
            loss.backward()
            self.optimizer.step()
            
            train_loss += loss.item()
            _, predicted = outputs.max(1)
            total += targets.size(0)
            correct += predicted.eq(targets).sum().item()
            
            if (batch_idx + 1) % 100 == 0:
                logger.info(
                    f"Epoch {epoch} [{batch_idx+1}/{len(self.trainloader)}] "
                    f"Loss: {train_loss/(batch_idx+1):.3f} | "
                    f"Acc: {100.*correct/total:.2f}%"
                )
        
        train_acc = 100. * correct / total
        return train_loss / len(self.trainloader), train_acc
    
    def test_epoch(self, epoch: int):
        """测试一个 epoch"""
        self.model.eval()
        test_loss = 0
        correct = 0
        total = 0
        
        with torch.no_grad():
            for inputs, targets in self.testloader:
                inputs, targets = inputs.to(self.device), targets.to(self.device)
                outputs = self.model(inputs)
                loss = self.criterion(outputs, targets)
                
                test_loss += loss.item()
                _, predicted = outputs.max(1)
                total += targets.size(0)
                correct += predicted.eq(targets).sum().item()
        
        test_acc = 100. * correct / total
        logger.info(
            f"Test - Loss: {test_loss/len(self.testloader):.3f} | "
            f"Acc: {test_acc:.2f}%"
        )
        return test_loss / len(self.testloader), test_acc
    
    def extract_features(self, epoch: int):
        """提取特征用于 TimeVis 可视化"""
        logger.info(f"Extracting features for epoch {epoch}...")
        
        # 创建特征提取器（去掉最后的分类层）
        feature_extractor = nn.Sequential(*list(self.model.children())[:-1])
        feature_extractor.eval()
        
        # 提取训练集特征
        train_features = []
        train_labels = []
        train_preds = []
        
        trainloader_full = DataLoader(
            self.trainset_full, batch_size=self.batch_size, shuffle=False, num_workers=2
        )
        
        with torch.no_grad():
            for inputs, labels in trainloader_full:
                inputs = inputs.to(self.device)
                
                # 提取特征
                features = feature_extractor(inputs)
                features = features.view(features.size(0), -1)  # Flatten
                
                # 获取预测
                outputs = self.model(inputs)
                _, preds = outputs.max(1)
                
                train_features.append(features.cpu().numpy())
                train_labels.append(labels.numpy())
                train_preds.append(preds.cpu().numpy())
        
        train_features = np.concatenate(train_features, axis=0)
        train_labels = np.concatenate(train_labels, axis=0)
        train_preds = np.concatenate(train_preds, axis=0)
        
        # 提取测试集特征
        test_features = []
        test_labels = []
        test_preds = []
        
        testloader_full = DataLoader(
            self.testset_full, batch_size=self.batch_size, shuffle=False, num_workers=2
        )
        
        with torch.no_grad():
            for inputs, labels in testloader_full:
                inputs = inputs.to(self.device)
                
                features = feature_extractor(inputs)
                features = features.view(features.size(0), -1)
                
                outputs = self.model(inputs)
                _, preds = outputs.max(1)
                
                test_features.append(features.cpu().numpy())
                test_labels.append(labels.numpy())
                test_preds.append(preds.cpu().numpy())
        
        test_features = np.concatenate(test_features, axis=0)
        test_labels = np.concatenate(test_labels, axis=0)
        test_preds = np.concatenate(test_preds, axis=0)
        
        logger.info(f"✓ Train features: {train_features.shape}, Test features: {test_features.shape}")
        
        return {
            'train_features': train_features,
            'train_labels': train_labels,
            'train_preds': train_preds,
            'test_features': test_features,
            'test_labels': test_labels,
            'test_preds': test_preds
        }
    
    def save_epoch_data(self, epoch: int, features_dict: dict):
        """保存 epoch 数据"""
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        epoch_dir.mkdir(exist_ok=True)
        
        # 保存模型
        torch.save(self.model.state_dict(), epoch_dir / 'subject_model.pth')
        
        # 保存特征
        np.save(epoch_dir / 'train_data.npy', features_dict['train_features'])
        np.save(epoch_dir / 'test_data.npy', features_dict['test_features'])
        
        # 保存标签
        np.save(epoch_dir / 'train_labels.npy', features_dict['train_labels'])
        np.save(epoch_dir / 'test_labels.npy', features_dict['test_labels'])
        
        # 保存预测
        np.save(epoch_dir / 'train_pred.npy', features_dict['train_preds'])
        np.save(epoch_dir / 'test_pred.npy', features_dict['test_preds'])
        
        logger.info(f"✓ Saved epoch {epoch} data to {epoch_dir}")
    
    def save_config(self):
        """保存配置文件"""
        config = {
            "DATASET": "CIFAR10",
            "CLASSES": self.classes,
            "EPOCH_START": 1,
            "EPOCH_END": self.num_epochs,
            "EPOCH_PERIOD": 1,
            "TRAINING": {
                "NET": "ResNet18",
                "train_num": 50000,
                "test_num": 10000
            },
            "VISUALIZATION": {
                "N_NEIGHBORS": 15,
                "S_N_EPOCHS": 5,
                "B_N_EPOCHS": 0,
                "MAX_EPOCH": 20,
                "PATIENT": 3,
                "LAMBDA1": 1.0,
                "LAMBDA2": 1.0,
                "ENCODER_DIMS": [512, 512, 256, 2],
                "DECODER_DIMS": [2, 256, 512, 512]
            }
        }
        
        config_path = self.output_dir / 'config.json'
        with open(config_path, 'w') as f:
            json.dump({"DVI": config}, f, indent=2)
        
        logger.info(f"✓ Saved config to {config_path}")
    
    def train_all_epochs(self):
        """训练所有 epochs"""
        logger.info("\n" + "="*70)
        logger.info("CIFAR-10 Classification Training")
        logger.info("="*70)
        logger.info(f"Epochs: 1 - {self.num_epochs}")
        logger.info("="*70 + "\n")
        
        for epoch in range(1, self.num_epochs + 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"Epoch {epoch}/{self.num_epochs}")
            logger.info(f"{'='*60}")
            
            # 训练
            t0 = time.time()
            train_loss, train_acc = self.train_epoch(epoch)
            t1 = time.time()
            
            # 测试
            test_loss, test_acc = self.test_epoch(epoch)
            t2 = time.time()
            
            # 更新学习率
            self.scheduler.step()
            
            # 提取特征
            features_dict = self.extract_features(epoch)
            t3 = time.time()
            
            # 保存数据
            self.save_epoch_data(epoch, features_dict)
            
            logger.info(f"Epoch {epoch} completed:")
            logger.info(f"  Train time: {t1-t0:.2f}s, Test time: {t2-t1:.2f}s, Extract time: {t3-t2:.2f}s")
            logger.info(f"  Train acc: {train_acc:.2f}%, Test acc: {test_acc:.2f}%")
        
        # 保存配置
        self.save_config()
        
        logger.info("\n" + "="*70)
        logger.info("✓ Training completed!")
        logger.info("="*70)
        logger.info(f"\nResults saved to: {self.output_dir}")


def main():
    parser = argparse.ArgumentParser(
        description='Train CIFAR-10 classification model'
    )
    parser.add_argument(
        '--output_dir',
        type=str,
        required=True,
        help='Output directory for training results'
    )
    parser.add_argument(
        '--num_epochs',
        type=int,
        default=30,
        help='Number of training epochs (default: 30)'
    )
    parser.add_argument(
        '--batch_size',
        type=int,
        default=128,
        help='Batch size (default: 128)'
    )
    parser.add_argument(
        '--learning_rate',
        type=float,
        default=0.1,
        help='Learning rate (default: 0.1)'
    )
    parser.add_argument(
        '--device',
        type=str,
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Device (cuda or cpu)'
    )
    
    args = parser.parse_args()
    
    # 创建训练器
    trainer = CIFAR10Trainer(
        output_dir=args.output_dir,
        num_epochs=args.num_epochs,
        batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        device=args.device
    )
    
    # 准备数据
    trainer.prepare_data()
    
    # 创建模型
    trainer.create_model()
    
    # 训练
    try:
        trainer.train_all_epochs()
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
