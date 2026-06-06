#!/usr/bin/env python3
"""
通用分类模型训练脚本
支持: CIFAR-10, MNIST, Fashion-MNIST
"""

import sys
import os
import argparse
from pathlib import Path
import logging
import time
import json

import torch
import torch.nn as nn
import torch.optim as optim
import torchvision
import torchvision.transforms as transforms
from torch.utils.data import DataLoader
import numpy as np

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ResNet18Wrapper(nn.Module):
    """
    Wrapper for ResNet18 that adds prediction() and feature() methods
    required by TimeVis visualization
    """
    def __init__(self, num_classes=10, input_channels=3):
        super(ResNet18Wrapper, self).__init__()
        from torchvision.models import resnet18
        
        # Create base ResNet18
        self.resnet = resnet18(pretrained=False, num_classes=num_classes)
        
        # Modify first layer for different input channels
        if input_channels == 1:
            self.resnet.conv1 = nn.Conv2d(1, 64, kernel_size=3, stride=1, padding=1, bias=False)
        else:
            self.resnet.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
        
        self.resnet.maxpool = nn.Identity()
        
        # Store feature dimension (512 for ResNet18)
        self.feature_dim = 512
        self.num_classes = num_classes
    
    def feature(self, x):
        """
        Extract features (512D) from input images
        Used by TimeVis for feature extraction
        
        Args:
            x: Input tensor (batch_size, channels, height, width)
        Returns:
            features: Feature tensor (batch_size, 512)
        """
        # Forward through all layers except fc
        x = self.resnet.conv1(x)
        x = self.resnet.bn1(x)
        x = self.resnet.relu(x)
        x = self.resnet.maxpool(x)
        
        x = self.resnet.layer1(x)
        x = self.resnet.layer2(x)
        x = self.resnet.layer3(x)
        x = self.resnet.layer4(x)
        
        x = self.resnet.avgpool(x)
        x = torch.flatten(x, 1)
        
        return x
    
    def prediction(self, x):
        """
        Get prediction logits from features
        Used by TimeVis for background generation
        
        Args:
            x: Feature tensor (batch_size, 512)
        Returns:
            logits: Prediction logits (batch_size, num_classes)
        """
        return self.resnet.fc(x)
    
    def forward(self, x):
        """
        Standard forward pass: image -> logits
        
        Args:
            x: Input tensor (batch_size, channels, height, width)
        Returns:
            logits: Prediction logits (batch_size, num_classes)
        """
        features = self.feature(x)
        logits = self.prediction(features)
        return logits
    
    def load_state_dict(self, state_dict, strict=True):
        """Override to handle loading"""
        return self.resnet.load_state_dict(state_dict, strict=strict)
    
    def state_dict(self):
        """Override to handle saving"""
        return self.resnet.state_dict()


class GenericTrainer:
    """通用分类模型训练器"""
    
    def __init__(self, dataset='cifar10', output_dir='./training', num_epochs=100,
                 batch_size=128, learning_rate=0.1, device='cuda'):
        """
        初始化训练器
        
        Args:
            dataset: 数据集名称 ('cifar10', 'mnist', 'fmnist')
            output_dir: 输出目录
            num_epochs: 训练轮数
            batch_size: 批次大小
            learning_rate: 学习率
            device: 计算设备
        """
        self.dataset = dataset.lower()
        self.output_dir = Path(output_dir)
        self.num_epochs = num_epochs
        self.batch_size = batch_size
        self.learning_rate = learning_rate
        self.device = device
        
        # 数据集配置
        self.dataset_config = self._get_dataset_config()
        self.classes = self.dataset_config['classes']
        self.num_classes = len(self.classes)
        self.input_channels = self.dataset_config['channels']
        
        # 创建输出目录
        self.model_dir = self.output_dir / 'Model'
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"GenericTrainer initialized")
        logger.info(f"Dataset: {self.dataset}")
        logger.info(f"Output directory: {self.output_dir}")
        logger.info(f"Epochs: {num_epochs}, Batch size: {batch_size}, LR: {learning_rate}")
        logger.info(f"Classes: {self.num_classes}")
    
    def _get_dataset_config(self):
        """获取数据集配置"""
        configs = {
            'cifar10': {
                'name': 'CIFAR-10',
                'classes': ['airplane', 'automobile', 'bird', 'cat', 'deer',
                           'dog', 'frog', 'horse', 'ship', 'truck'],
                'channels': 3,
                'size': 32,
                'mean': [0.4914, 0.4822, 0.4465],
                'std': [0.2023, 0.1994, 0.2010],
                'train_num': 50000,
                'test_num': 10000
            },
            'mnist': {
                'name': 'MNIST',
                'classes': ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9'],
                'channels': 1,
                'size': 28,
                'mean': [0.1307],
                'std': [0.3081],
                'train_num': 60000,
                'test_num': 10000
            },
            'fmnist': {
                'name': 'Fashion-MNIST',
                'classes': ['T-shirt/top', 'Trouser', 'Pullover', 'Dress', 'Coat',
                           'Sandal', 'Shirt', 'Sneaker', 'Bag', 'Ankle boot'],
                'channels': 1,
                'size': 28,
                'mean': [0.2860],
                'std': [0.3530],
                'train_num': 60000,
                'test_num': 10000
            }
        }
        
        if self.dataset not in configs:
            raise ValueError(f"Unsupported dataset: {self.dataset}. Choose from {list(configs.keys())}")
        
        return configs[self.dataset]
    
    def _get_transforms(self):
        """获取数据增强变换"""
        if self.dataset == 'cifar10':
            transform_train = transforms.Compose([
                transforms.RandomCrop(32, padding=4),
                transforms.RandomHorizontalFlip(),
                transforms.ToTensor(),
                transforms.Normalize(self.dataset_config['mean'], self.dataset_config['std'])
            ])
            transform_test = transforms.Compose([
                transforms.ToTensor(),
                transforms.Normalize(self.dataset_config['mean'], self.dataset_config['std'])
            ])
        else:  # MNIST or Fashion-MNIST
            transform_train = transforms.Compose([
                transforms.RandomCrop(28, padding=4),
                transforms.ToTensor(),
                transforms.Normalize(self.dataset_config['mean'], self.dataset_config['std'])
            ])
            transform_test = transforms.Compose([
                transforms.ToTensor(),
                transforms.Normalize(self.dataset_config['mean'], self.dataset_config['std'])
            ])
        
        return transform_train, transform_test
    
    def load_data(self):
        """加载数据集"""
        logger.info(f"Loading {self.dataset_config['name']} dataset...")
        
        transform_train, transform_test = self._get_transforms()
        
        # 选择数据集
        if self.dataset == 'cifar10':
            dataset_class = torchvision.datasets.CIFAR10
        elif self.dataset == 'mnist':
            dataset_class = torchvision.datasets.MNIST
        elif self.dataset == 'fmnist':
            dataset_class = torchvision.datasets.FashionMNIST
        
        # 下载数据集
        trainset = dataset_class(
            root='./data', train=True, download=True, transform=transform_train
        )
        testset = dataset_class(
            root='./data', train=False, download=True, transform=transform_test
        )
        
        # 创建数据加载器
        self.trainloader = DataLoader(
            trainset, batch_size=self.batch_size, shuffle=True, num_workers=2
        )
        self.testloader = DataLoader(
            testset, batch_size=1000, shuffle=False, num_workers=2
        )
        
        # 保存完整数据集用于特征提取
        self.trainset_full = dataset_class(
            root='./data', train=True, download=False, transform=transform_test
        )
        self.testset_full = dataset_class(
            root='./data', train=False, download=False, transform=transform_test
        )
        
        logger.info(f"✓ Dataset loaded")
        logger.info(f"  Train samples: {len(trainset)}")
        logger.info(f"  Test samples: {len(testset)}")
    
    def create_model(self):
        """创建模型"""
        logger.info("Creating ResNet18 model with TimeVis wrapper...")
        
        # Use wrapper class that has prediction() and feature() methods
        self.model = ResNet18Wrapper(
            num_classes=self.num_classes,
            input_channels=self.input_channels
        )
        self.model = self.model.to(self.device)
        
        logger.info(f"✓ Model created and moved to {self.device}")
        logger.info(f"✓ Model has prediction() and feature() methods for TimeVis")
    
    def setup_training(self):
        """设置训练参数"""
        self.criterion = nn.CrossEntropyLoss()
        self.optimizer = optim.SGD(
            self.model.parameters(),
            lr=self.learning_rate,
            momentum=0.9,
            weight_decay=5e-4
        )
        
        # 学习率调度器
        if self.dataset == 'cifar10':
            milestones = [int(self.num_epochs * 0.5), int(self.num_epochs * 0.75)]
        elif self.dataset == 'mnist':
            milestones = [int(self.num_epochs * 0.75)]
        else:  # fmnist
            milestones = [int(self.num_epochs * 0.6), int(self.num_epochs * 0.8)]
        
        self.scheduler = optim.lr_scheduler.MultiStepLR(
            self.optimizer, milestones=milestones, gamma=0.1
        )
        
        logger.info(f"✓ Training setup complete")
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
        
        acc = 100. * correct / total
        avg_loss = train_loss / len(self.trainloader)
        
        return avg_loss, acc
    
    def test(self, epoch: int):
        """测试模型"""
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
        
        acc = 100. * correct / total
        avg_loss = test_loss / len(self.testloader)
        
        return avg_loss, acc
    
    def extract_features(self, epoch: int):
        """提取特征并保存"""
        self.model.eval()
        
        # Use the feature() method from the wrapper
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        epoch_dir.mkdir(exist_ok=True)
        
        # 提取训练集特征
        train_features = []
        train_labels = []
        train_preds = []
        
        with torch.no_grad():
            for i in range(0, len(self.trainset_full), self.batch_size):
                batch_data = []
                batch_labels = []
                
                for j in range(i, min(i + self.batch_size, len(self.trainset_full))):
                    img, label = self.trainset_full[j]
                    batch_data.append(img)
                    batch_labels.append(label)
                
                batch_data = torch.stack(batch_data).to(self.device)
                batch_labels = torch.tensor(batch_labels)
                
                # Extract features using the feature() method
                features = self.model.feature(batch_data)
                
                # Get predictions (full forward pass)
                outputs = self.model(batch_data)
                
                train_features.append(features.cpu().numpy())
                train_labels.append(batch_labels.numpy())
                train_preds.append(outputs.cpu().numpy())
        
        train_features = np.concatenate(train_features, axis=0)
        train_labels = np.concatenate(train_labels, axis=0)
        train_preds = np.concatenate(train_preds, axis=0)
        
        # 提取测试集特征
        test_features = []
        test_labels = []
        test_preds = []
        
        with torch.no_grad():
            for i in range(0, len(self.testset_full), self.batch_size):
                batch_data = []
                batch_labels = []
                
                for j in range(i, min(i + self.batch_size, len(self.testset_full))):
                    img, label = self.testset_full[j]
                    batch_data.append(img)
                    batch_labels.append(label)
                
                batch_data = torch.stack(batch_data).to(self.device)
                batch_labels = torch.tensor(batch_labels)
                
                # Extract features using the feature() method
                features = self.model.feature(batch_data)
                
                # Get predictions (full forward pass)
                outputs = self.model(batch_data)
                
                test_features.append(features.cpu().numpy())
                test_labels.append(batch_labels.numpy())
                test_preds.append(outputs.cpu().numpy())
        
        test_features = np.concatenate(test_features, axis=0)
        test_labels = np.concatenate(test_labels, axis=0)
        test_preds = np.concatenate(test_preds, axis=0)
        
        # 保存
        np.save(epoch_dir / 'train_data.npy', train_features)
        np.save(epoch_dir / 'train_labels.npy', train_labels)
        np.save(epoch_dir / 'train_pred.npy', train_preds)
        np.save(epoch_dir / 'test_data.npy', test_features)
        np.save(epoch_dir / 'test_labels.npy', test_labels)
        np.save(epoch_dir / 'test_pred.npy', test_preds)
        
        # 在第一个 epoch 时，创建全局标签文件（用于 evaluator）
        if epoch == 1:
            training_data_dir = self.output_dir / 'Training_data'
            testing_data_dir = self.output_dir / 'Testing_data'
            training_data_dir.mkdir(exist_ok=True)
            testing_data_dir.mkdir(exist_ok=True)
            
            # 保存为 .pth 格式（torch tensor）
            torch.save(torch.from_numpy(train_labels), training_data_dir / 'training_dataset_label.pth')
            torch.save(torch.from_numpy(test_labels), testing_data_dir / 'testing_dataset_label.pth')
    
    def save_model(self, epoch: int):
        """保存模型"""
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        # Save as model.pth (standard name)
        model_path = epoch_dir / 'model.pth'
        torch.save(self.model.state_dict(), model_path)
        
        # Also save as subject_model.pth (TimeVis expects this name)
        subject_model_path = epoch_dir / 'subject_model.pth'
        torch.save(self.model.state_dict(), subject_model_path)
    
    def save_config(self):
        """保存配置文件"""
        # 根据数据集调整 TimeVis 参数
        if self.dataset == 'mnist':
            # MNIST: 简单数据集，需要更多训练轮次
            vis_config = {
                "N_NEIGHBORS": 15,
                "S_N_EPOCHS": 15,      # 空间边采样轮次（增加）
                "B_N_EPOCHS": 0,       # 边界边采样轮次
                "T_N_EPOCHS": 150,     # 时间边采样轮次（增加）
                "MAX_EPOCH": 30,       # 最大训练轮次（增加）
                "PATIENT": 5,          # 早停耐心值（增加）
                "INIT_NUM": 300,
                "ALPHA": 0,
                "BETA": 0.1,
                "MAX_HAUSDORFF": None,
                "ENCODER_DIMS": [512, 256, 256, 256, 256, 2],
                "DECODER_DIMS": [2, 256, 256, 256, 256, 512]
            }
        elif self.dataset == 'fmnist':
            # Fashion-MNIST: 中等复杂度，需要更多训练
            vis_config = {
                "N_NEIGHBORS": 15,
                "S_N_EPOCHS": 20,      # 空间边采样轮次（增加）
                "B_N_EPOCHS": 0,
                "T_N_EPOCHS": 200,     # 时间边采样轮次（增加）
                "MAX_EPOCH": 40,       # 最大训练轮次（增加）
                "PATIENT": 5,          # 早停耐心值（增加）
                "INIT_NUM": 300,
                "ALPHA": 0,
                "BETA": 0.1,
                "MAX_HAUSDORFF": None,
                "ENCODER_DIMS": [512, 256, 256, 256, 256, 2],
                "DECODER_DIMS": [2, 256, 256, 256, 256, 512]
            }
        else:  # cifar10
            # CIFAR-10: 复杂数据集，使用默认参数
            vis_config = {
                "N_NEIGHBORS": 15,
                "S_N_EPOCHS": 10,
                "B_N_EPOCHS": 0,
                "T_N_EPOCHS": 100,
                "MAX_EPOCH": 20,
                "PATIENT": 3,
                "INIT_NUM": 300,
                "ALPHA": 0,
                "BETA": 0.1,
                "MAX_HAUSDORFF": None,
                "ENCODER_DIMS": [512, 256, 256, 256, 256, 2],
                "DECODER_DIMS": [2, 256, 256, 256, 256, 512]
            }
        
        config = {
            "DATASET": self.dataset,
            "CLASSES": self.classes,
            "EPOCH_START": 1,
            "EPOCH_END": self.num_epochs,
            "EPOCH_PERIOD": 1,
            "GPU": 0,
            "TRAINING": {
                "NET": "resnet18",
                "num_class": self.num_classes,
                "train_num": self.dataset_config['train_num'],
                "test_num": self.dataset_config['test_num']
            },
            "VISUALIZATION": vis_config
        }
        
        config_path = self.output_dir / 'config.json'
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=4)
        
        logger.info(f"✓ Config saved to {config_path}")
        logger.info(f"✓ TimeVis parameters optimized for {self.dataset}")
    
    def train(self):
        """完整训练流程"""
        logger.info("\n" + "="*70)
        logger.info(f"Training {self.dataset_config['name']} Classification Model")
        logger.info("="*70)
        logger.info(f"Epochs: {self.num_epochs}")
        logger.info(f"Batch size: {self.batch_size}")
        logger.info(f"Learning rate: {self.learning_rate}")
        logger.info("="*70 + "\n")
        
        # 加载数据
        self.load_data()
        
        # 创建模型
        self.create_model()
        
        # 设置训练参数
        self.setup_training()
        
        # 保存配置
        self.save_config()
        
        # 训练
        logger.info("Starting training...")
        start_time = time.time()
        
        for epoch in range(1, self.num_epochs + 1):
            logger.info(f"\nEpoch {epoch}/{self.num_epochs}")
            logger.info("-" * 70)
            
            # 训练
            t0 = time.time()
            train_loss, train_acc = self.train_epoch(epoch)
            t1 = time.time()
            
            # 测试
            test_loss, test_acc = self.test(epoch)
            t2 = time.time()
            
            # 更新学习率
            self.scheduler.step()
            
            # 日志
            logger.info(f"Train Loss: {train_loss:.4f}, Train Acc: {train_acc:.2f}% ({t1-t0:.1f}s)")
            logger.info(f"Test Loss: {test_loss:.4f}, Test Acc: {test_acc:.2f}% ({t2-t1:.1f}s)")
            logger.info(f"LR: {self.optimizer.param_groups[0]['lr']:.6f}")
            
            # 提取特征
            logger.info("Extracting features...")
            t3 = time.time()
            self.extract_features(epoch)
            t4 = time.time()
            logger.info(f"✓ Features extracted ({t4-t3:.1f}s)")
            
            # 保存模型
            self.save_model(epoch)
            logger.info(f"✓ Model saved")
        
        end_time = time.time()
        total_time = end_time - start_time
        
        logger.info("\n" + "="*70)
        logger.info("✓ Training Completed!")
        logger.info("="*70)
        logger.info(f"Total time: {total_time/60:.2f} minutes")
        logger.info(f"Average time per epoch: {total_time/self.num_epochs:.1f} seconds")
        logger.info(f"Output directory: {self.output_dir}")
        logger.info("="*70 + "\n")


def main():
    parser = argparse.ArgumentParser(description='Train classification model')
    parser.add_argument('--dataset', type=str, default='cifar10',
                       choices=['cifar10', 'mnist', 'fmnist'],
                       help='Dataset name')
    parser.add_argument('--epochs', type=int, default=100,
                       help='Number of training epochs')
    parser.add_argument('--batch_size', type=int, default=128,
                       help='Batch size')
    parser.add_argument('--lr', type=float, default=0.1,
                       help='Learning rate')
    parser.add_argument('--output_dir', type=str, default='./training',
                       help='Output directory')
    parser.add_argument('--device', type=str, default='cuda',
                       help='Device (cuda or cpu)')
    
    args = parser.parse_args()
    
    # 创建训练器
    trainer = GenericTrainer(
        dataset=args.dataset,
        output_dir=args.output_dir,
        num_epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        device=args.device
    )
    
    # 训练
    trainer.train()


if __name__ == '__main__':
    main()
