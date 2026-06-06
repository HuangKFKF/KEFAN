#!/usr/bin/env python3
"""
从已有的分类模型权重提取特征
用于 TimeVis 可视化训练
"""

import sys
import os
import argparse
import json
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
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


class FeatureExtractor:
    """从已有模型提取特征"""
    
    def __init__(
        self,
        model_dir: str,
        start_epoch: int = 1,
        end_epoch: int = 100,
        batch_size: int = 128,
        device: str = 'cuda'
    ):
        self.model_dir = Path(model_dir)
        self.start_epoch = start_epoch
        self.end_epoch = end_epoch
        self.batch_size = batch_size
        self.device = device
        
        logger.info(f"FeatureExtractor initialized")
        logger.info(f"Model directory: {self.model_dir}")
        logger.info(f"Epochs: {start_epoch} - {end_epoch}")
        logger.info(f"Device: {device}")
    
    def prepare_data(self):
        """准备 CIFAR-10 数据集"""
        logger.info("Preparing CIFAR-10 dataset...")
        
        transform = transforms.Compose([
            transforms.ToTensor(),
            transforms.Normalize((0.4914, 0.4822, 0.4465), (0.2023, 0.1994, 0.2010)),
        ])
        
        self.trainset = torchvision.datasets.CIFAR10(
            root='./data', train=True, download=True, transform=transform
        )
        self.testset = torchvision.datasets.CIFAR10(
            root='./data', train=False, download=True, transform=transform
        )
        
        self.trainloader = DataLoader(
            self.trainset, batch_size=self.batch_size, shuffle=False, num_workers=2
        )
        self.testloader = DataLoader(
            self.testset, batch_size=self.batch_size, shuffle=False, num_workers=2
        )
        
        logger.info(f"✓ Train samples: {len(self.trainset)}, Test samples: {len(self.testset)}")
    
    def create_model(self):
        """创建 ResNet-18 模型"""
        self.model = resnet18(pretrained=False, num_classes=10)
        self.model.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
        self.model.maxpool = nn.Identity()
        self.model = self.model.to(self.device)
        
        # 创建特征提取器（去掉最后的分类层）
        self.feature_extractor = nn.Sequential(*list(self.model.children())[:-1])
        self.feature_extractor.eval()
    
    def extract_features_for_epoch(self, epoch: int):
        """提取指定 epoch 的特征"""
        logger.info(f"\nProcessing Epoch {epoch}...")
        
        # 加载模型权重
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        model_path = epoch_dir / 'subject_model.pth'
        
        if not model_path.exists():
            logger.warning(f"  ⚠️  Model not found: {model_path}")
            return False
        
        try:
            self.model.load_state_dict(torch.load(model_path, map_location=self.device))
            self.model.eval()
            logger.info(f"  ✓ Loaded model from {model_path}")
        except Exception as e:
            logger.error(f"  ❌ Failed to load model: {e}")
            return False
        
        # 提取训练集特征
        train_features = []
        train_labels = []
        train_preds = []
        
        with torch.no_grad():
            for inputs, labels in self.trainloader:
                inputs = inputs.to(self.device)
                
                # 提取特征
                features = self.feature_extractor(inputs)
                features = features.view(features.size(0), -1)
                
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
        
        with torch.no_grad():
            for inputs, labels in self.testloader:
                inputs = inputs.to(self.device)
                
                features = self.feature_extractor(inputs)
                features = features.view(features.size(0), -1)
                
                outputs = self.model(inputs)
                _, preds = outputs.max(1)
                
                test_features.append(features.cpu().numpy())
                test_labels.append(labels.numpy())
                test_preds.append(preds.cpu().numpy())
        
        test_features = np.concatenate(test_features, axis=0)
        test_labels = np.concatenate(test_labels, axis=0)
        test_preds = np.concatenate(test_preds, axis=0)
        
        # 计算准确率
        train_acc = (train_preds == train_labels).mean() * 100
        test_acc = (test_preds == test_labels).mean() * 100
        
        logger.info(f"  ✓ Features extracted: train {train_features.shape}, test {test_features.shape}")
        logger.info(f"  ✓ Accuracy: train {train_acc:.2f}%, test {test_acc:.2f}%")
        
        # 保存特征
        np.save(epoch_dir / 'train_data.npy', train_features)
        np.save(epoch_dir / 'test_data.npy', test_features)
        np.save(epoch_dir / 'train_labels.npy', train_labels)
        np.save(epoch_dir / 'test_labels.npy', test_labels)
        np.save(epoch_dir / 'train_pred.npy', train_preds)
        np.save(epoch_dir / 'test_pred.npy', test_preds)
        
        logger.info(f"  ✓ Saved features to {epoch_dir}")
        
        return True
    
    def extract_all_epochs(self):
        """提取所有 epochs 的特征"""
        logger.info("\n" + "="*70)
        logger.info("Extracting features from existing models")
        logger.info("="*70)
        logger.info(f"Epochs: {self.start_epoch} - {self.end_epoch}")
        logger.info("="*70 + "\n")
        
        success_count = 0
        fail_count = 0
        
        for epoch in range(self.start_epoch, self.end_epoch + 1):
            if self.extract_features_for_epoch(epoch):
                success_count += 1
            else:
                fail_count += 1
        
        logger.info("\n" + "="*70)
        logger.info("✓ Feature extraction completed!")
        logger.info("="*70)
        logger.info(f"Success: {success_count} epochs")
        logger.info(f"Failed: {fail_count} epochs")
        logger.info("="*70)
        
        return success_count > 0
    
    def update_config(self):
        """更新配置文件"""
        config_path = self.model_dir.parent / 'config.json'
        
        if config_path.exists():
            with open(config_path, 'r') as f:
                config = json.load(f)
        else:
            config = {}
        
        # 更新 epoch 范围
        if 'DVI' not in config:
            config['DVI'] = {}
        
        config['DVI']['EPOCH_START'] = self.start_epoch
        config['DVI']['EPOCH_END'] = self.end_epoch
        config['DVI']['EPOCH_PERIOD'] = 1
        
        # 添加 VISUALIZATION 配置（如果没有）
        if 'VISUALIZATION' not in config:
            config['VISUALIZATION'] = {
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
        
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=2)
        
        logger.info(f"\n✓ Updated config: {config_path}")


def main():
    parser = argparse.ArgumentParser(
        description='Extract features from existing classification models'
    )
    parser.add_argument(
        '--model_dir',
        type=str,
        required=True,
        help='Model directory (e.g., /root/autodl-tmp/training_classification/Model)'
    )
    parser.add_argument(
        '--start_epoch',
        type=int,
        default=1,
        help='Start epoch (default: 1)'
    )
    parser.add_argument(
        '--end_epoch',
        type=int,
        default=100,
        help='End epoch (default: 100)'
    )
    parser.add_argument(
        '--batch_size',
        type=int,
        default=128,
        help='Batch size (default: 128)'
    )
    parser.add_argument(
        '--device',
        type=str,
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Device (cuda or cpu)'
    )
    
    args = parser.parse_args()
    
    # 创建特征提取器
    extractor = FeatureExtractor(
        model_dir=args.model_dir,
        start_epoch=args.start_epoch,
        end_epoch=args.end_epoch,
        batch_size=args.batch_size,
        device=args.device
    )
    
    # 准备数据
    extractor.prepare_data()
    
    # 创建模型
    extractor.create_model()
    
    # 提取特征
    try:
        if extractor.extract_all_epochs():
            extractor.update_config()
            logger.info("\n✓ All done! You can now run TimeVis training.")
        else:
            logger.error("\n❌ No features extracted. Please check your model directory.")
            sys.exit(1)
    except Exception as e:
        logger.error(f"Feature extraction failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
