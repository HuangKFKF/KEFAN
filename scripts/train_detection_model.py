#!/usr/bin/env python3
"""
检测模型完整训练脚本 - 集成固定 UMAP 可视化
真实的目标检测模型训练，保存每个epoch的模型和特征
集成固定 UMAP 空间可视化（epoch 10 训练，其他投影）
"""

import sys
import os
import json
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from tqdm import tqdm
import logging
from datetime import datetime
import pickle

# 导入 torchvision 检测模型
import torchvision
from torchvision.models.detection import fasterrcnn_resnet50_fpn
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor

# 导入 UMAP
try:
    from umap import UMAP
    from scipy.spatial import ConvexHull
    import matplotlib.pyplot as plt
    from PIL import Image
    UMAP_AVAILABLE = True
except ImportError:
    UMAP_AVAILABLE = False
    logger.warning("UMAP or scipy not available, visualization will be skipped")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DetectionDataset(Dataset):
    """检测数据集"""
    
    def __init__(self, data_dir: str):
        """
        初始化数据集
        
        Args:
            data_dir: 数据目录 (Detection_data/)
        """
        self.data_dir = Path(data_dir)
        
        # 加载数据
        self.images = torch.load(self.data_dir / 'detection_dataset_images.pth')
        self.targets = torch.load(self.data_dir / 'detection_dataset_targets.pth')
        self.image_ids = torch.load(self.data_dir / 'detection_dataset_image_ids.pth')
        
        logger.info(f"Loaded dataset: {len(self.images)} images")
    
    def __len__(self):
        return len(self.images)
    
    def __getitem__(self, idx):
        image = self.images[idx]
        target = self.targets[idx]
        
        return image, target


def collate_fn(batch):
    """自定义 collate 函数"""
    return tuple(zip(*batch))


class DetectionModelTrainer:
    """检测模型训练器 - 集成固定 UMAP 可视化"""
    
    def __init__(
        self,
        content_path: str,
        num_classes: int,
        device: str = 'cuda' if torch.cuda.is_available() else 'cpu',
        learning_rate: float = 0.001,
        momentum: float = 0.9,
        weight_decay: float = 0.0001,
        # 可视化参数
        enable_visualization: bool = True,
        reference_epoch: int = 10,
        selected_classes: List[int] = None,
        samples_per_class: int = 500,
        stability_threshold: float = 0.8,
        save_interval: int = 5  # 每 5 个 epoch 保存一次
    ):
        """
        初始化训练器
        
        Args:
            content_path: 数据目录
            num_classes: 类别数量
            device: 计算设备
            learning_rate: 学习率
            momentum: 动量
            weight_decay: 权重衰减
            enable_visualization: 是否启用可视化
            reference_epoch: 用于训练 UMAP 的参考 epoch（默认 10）
            selected_classes: 选择的类别 ID 列表（默认 [0, 2, 3, 7] = person, car, dog, cat）
            samples_per_class: 每个类别采样的实例数
            stability_threshold: 实例稳定性阈值（默认 0.8 = 80%）
            save_interval: 保存间隔（默认每 5 个 epoch）
        """
        self.content_path = Path(content_path)
        self.num_classes = num_classes
        self.device = device
        
        # 可视化参数
        self.enable_visualization = enable_visualization and UMAP_AVAILABLE
        self.reference_epoch = reference_epoch
        self.selected_classes = selected_classes or [0, 2, 3, 7]  # person, car, dog, cat
        self.samples_per_class = samples_per_class
        self.stability_threshold = stability_threshold
        self.save_interval = save_interval
        
        # UMAP 模型和实例追踪
        self.umap_model = None
        self.instance_tracker = {}  # {instance_id: {class_id, epochs, features, boxes}}
        self.sampled_instances = None
        
        # 加载配置
        self.config = self._load_config()
        
        # 创建输出目录
        self.model_dir = self.content_path / 'Model'
        self.model_dir.mkdir(exist_ok=True)
        
        # 创建数据加载器
        self.train_loader = self._create_dataloader()
        
        # 创建模型
        self.model = self._create_model()
        
        # 创建优化器
        self.optimizer = optim.SGD(
            self.model.parameters(),
            lr=learning_rate,
            momentum=momentum,
            weight_decay=weight_decay
        )
        
        # 学习率调度器
        self.scheduler = optim.lr_scheduler.StepLR(
            self.optimizer,
            step_size=30,
            gamma=0.1
        )
        
        logger.info(f"DetectionModelTrainer initialized")
        logger.info(f"Device: {self.device}")
        logger.info(f"Num classes: {self.num_classes}")
        logger.info(f"Visualization: {self.enable_visualization}")
        if self.enable_visualization:
            logger.info(f"  Reference epoch: {self.reference_epoch}")
            logger.info(f"  Selected classes: {self.selected_classes}")
            logger.info(f"  Samples per class: {self.samples_per_class}")
            logger.info(f"  Save interval: every {self.save_interval} epochs")
    
    def _load_config(self) -> Dict:
        """加载配置文件"""
        config_path = self.content_path / 'config.json'
        with open(config_path, 'r') as f:
            config = json.load(f)
        return config
    
    def _create_dataloader(self) -> DataLoader:
        """创建数据加载器"""
        data_dir = self.content_path / 'Detection_data'
        dataset = DetectionDataset(str(data_dir))
        
        batch_size = self.config['TRAINING']['loader_tr_args']['batch_size']
        num_workers = self.config['TRAINING']['loader_tr_args'].get('num_workers', 4)
        
        dataloader = DataLoader(
            dataset,
            batch_size=batch_size,
            shuffle=True,
            num_workers=0,  # AutoDL 环境建议使用 0
            collate_fn=collate_fn,
            pin_memory=True if self.device == 'cuda' else False
        )
        
        logger.info(f"Created dataloader: {len(dataset)} samples, batch_size={batch_size}")
        return dataloader
    
    def _create_model(self) -> nn.Module:
        """创建检测模型"""
        # 加载预训练的 Faster R-CNN
        model = fasterrcnn_resnet50_fpn(pretrained=True)
        
        # 替换分类头
        in_features = model.roi_heads.box_predictor.cls_score.in_features
        model.roi_heads.box_predictor = FastRCNNPredictor(in_features, self.num_classes)
        
        model.to(self.device)
        
        logger.info(f"Created Faster R-CNN model with {self.num_classes} classes")
        return model
    
    def train_epoch(self, epoch: int) -> Dict[str, float]:
        """
        训练一个 epoch
        
        Args:
            epoch: Epoch 编号
        
        Returns:
            训练指标字典
        """
        self.model.train()
        
        total_loss = 0.0
        loss_classifier = 0.0
        loss_box_reg = 0.0
        loss_objectness = 0.0
        loss_rpn_box_reg = 0.0
        num_batches = 0
        
        pbar = tqdm(self.train_loader, desc=f"Epoch {epoch}")
        
        for images, targets in pbar:
            # 移动到设备
            images = [img.to(self.device) for img in images]
            targets = [{k: v.to(self.device) for k, v in t.items()} for t in targets]
            
            # 前向传播
            loss_dict = self.model(images, targets)
            
            # 计算总损失
            losses = sum(loss for loss in loss_dict.values())
            
            # 反向传播
            self.optimizer.zero_grad()
            losses.backward()
            self.optimizer.step()
            
            # 记录损失
            total_loss += losses.item()
            loss_classifier += loss_dict.get('loss_classifier', torch.tensor(0.0)).item()
            loss_box_reg += loss_dict.get('loss_box_reg', torch.tensor(0.0)).item()
            loss_objectness += loss_dict.get('loss_objectness', torch.tensor(0.0)).item()
            loss_rpn_box_reg += loss_dict.get('loss_rpn_box_reg', torch.tensor(0.0)).item()
            num_batches += 1
            
            # 更新进度条
            pbar.set_postfix({
                'loss': f"{losses.item():.4f}",
                'cls': f"{loss_dict.get('loss_classifier', torch.tensor(0.0)).item():.4f}",
                'box': f"{loss_dict.get('loss_box_reg', torch.tensor(0.0)).item():.4f}"
            })
        
        # 更新学习率
        self.scheduler.step()
        
        # 计算平均损失
        metrics = {
            'total_loss': total_loss / num_batches,
            'loss_classifier': loss_classifier / num_batches,
            'loss_box_reg': loss_box_reg / num_batches,
            'loss_objectness': loss_objectness / num_batches,
            'loss_rpn_box_reg': loss_rpn_box_reg / num_batches,
            'learning_rate': self.optimizer.param_groups[0]['lr']
        }
        
        return metrics
    
    def extract_features(self, epoch: int) -> Dict:
        """
        提取当前模型的特征
        
        Args:
            epoch: Epoch 编号
        
        Returns:
            特征字典
        """
        self.model.eval()
        
        all_features = []
        all_boxes = []
        all_labels = []
        all_scores = []
        all_image_ids = []
        
        logger.info(f"Extracting features for Epoch {epoch}...")
        
        with torch.no_grad():
            for batch_idx, (images, targets) in enumerate(tqdm(self.train_loader, desc="Extracting features")):
                images = [img.to(self.device) for img in images]
                
                # 获取检测结果
                detections = self.model(images)
                
                # 提取 RoI 特征
                for img_idx, (image, detection, target) in enumerate(zip(images, detections, targets)):
                    boxes = detection['boxes'].cpu()
                    labels = detection['labels'].cpu()
                    scores = detection['scores'].cpu()
                    
                    # 过滤低置信度检测
                    keep = scores > 0.5
                    boxes = boxes[keep]
                    labels = labels[keep]
                    scores = scores[keep]
                    
                    if len(boxes) == 0:
                        continue
                    
                    # 提取 RoI 特征 (使用 box_roi_pool)
                    image_tensor = image.unsqueeze(0)
                    boxes_tensor = boxes.unsqueeze(0).to(self.device)
                    
                    # 获取 backbone 特征
                    features = self.model.backbone(image_tensor)
                    
                    # RoI pooling
                    box_features = self.model.roi_heads.box_roi_pool(
                        features,
                        [boxes_tensor[0]],
                        [image_tensor.shape[-2:]]
                    )
                    
                    # 通过 box_head 获取特征向量
                    box_features = self.model.roi_heads.box_head(box_features)
                    
                    # 转换为 numpy
                    box_features = box_features.cpu().numpy()
                    
                    # 收集结果
                    all_features.append(box_features)
                    all_boxes.append(boxes.numpy())
                    all_labels.append(labels.numpy())
                    all_scores.append(scores.numpy())
                    
                    # 图像 ID
                    image_id = target['image_id'].item()
                    all_image_ids.append(np.full(len(boxes), image_id))
        
        # 合并所有结果
        if len(all_features) == 0:
            logger.warning("No features extracted!")
            return {
                'features': np.empty((0, 1024)),
                'boxes': np.empty((0, 4)),
                'labels': np.empty((0,)),
                'scores': np.empty((0,)),
                'image_ids': np.empty((0,))
            }
        
        features_dict = {
            'features': np.concatenate(all_features, axis=0),
            'boxes': np.concatenate(all_boxes, axis=0),
            'labels': np.concatenate(all_labels, axis=0),
            'scores': np.concatenate(all_scores, axis=0),
            'image_ids': np.concatenate(all_image_ids, axis=0)
        }
        
        logger.info(f"✓ Extracted {len(features_dict['features'])} instances")
        
        return features_dict
    
    def save_epoch(self, epoch: int, metrics: Dict, features_dict: Dict):
        """
        保存 epoch 结果
        
        Args:
            epoch: Epoch 编号
            metrics: 训练指标
            features_dict: 特征字典
        """
        # 只在保存间隔时保存
        if epoch % self.save_interval != 0 and epoch != 1:
            logger.info(f"Skipping save for epoch {epoch} (not at save interval)")
            return
        
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        epoch_dir.mkdir(exist_ok=True)
        
        # 保存模型
        model_path = epoch_dir / 'subject_model.pth'
        torch.save({
            'epoch': epoch,
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'metrics': metrics
        }, model_path)
        
        # 保存特征
        np.save(epoch_dir / 'instance_features.npy', features_dict['features'])
        np.save(epoch_dir / 'bounding_boxes.npy', features_dict['boxes'])
        np.save(epoch_dir / 'instance_labels.npy', features_dict['labels'])
        np.save(epoch_dir / 'detection_scores.npy', features_dict['scores'])
        np.save(epoch_dir / 'image_ids.npy', features_dict['image_ids'])
        
        # 保存训练数据 (用于 TimeVis)
        train_data = features_dict['features']
        np.save(epoch_dir / 'train_data.npy', train_data)
        
        # 保存索引文件
        index = {
            'epoch': epoch,
            'num_instances': len(features_dict['features']),
            'num_images': len(np.unique(features_dict['image_ids'])),
            'feature_dim': features_dict['features'].shape[1],
            'metrics': metrics
        }
        with open(epoch_dir / 'index.json', 'w') as f:
            json.dump(index, f, indent=2)
        
        logger.info(f"✓ Saved Epoch {epoch} to {epoch_dir}")
    
    def track_instances(self, epoch: int, features_dict: Dict):
        """
        追踪实例跨 epoch 的出现情况
        
        Args:
            epoch: Epoch 编号
            features_dict: 特征字典
        """
        if not self.enable_visualization:
            return
        
        # 为每个检测框创建实例 ID（简化版：使用 image_id + box_index）
        for idx in range(len(features_dict['features'])):
            class_id = int(features_dict['labels'][idx])
            
            # 只追踪选定的类别
            if class_id not in self.selected_classes:
                continue
            
            image_id = int(features_dict['image_ids'][idx])
            
            # 创建实例 ID（简化：image_id + class_id + idx）
            instance_id = f"{image_id}_{class_id}_{idx}"
            
            if instance_id not in self.instance_tracker:
                self.instance_tracker[instance_id] = {
                    'class_id': class_id,
                    'epochs': [],
                    'features': {},
                    'boxes': {},
                    'scores': {}
                }
            
            # 记录该实例在当前 epoch 的信息
            self.instance_tracker[instance_id]['epochs'].append(epoch)
            self.instance_tracker[instance_id]['features'][epoch] = features_dict['features'][idx]
            self.instance_tracker[instance_id]['boxes'][epoch] = features_dict['boxes'][idx]
            self.instance_tracker[instance_id]['scores'][epoch] = features_dict['scores'][idx]
        
        logger.info(f"Tracked {len(self.instance_tracker)} instances so far")
    
    def filter_stable_instances(self, total_epochs: int) -> Dict:
        """
        筛选稳定实例：在 80%+ epochs 都出现的实例
        
        Args:
            total_epochs: 总 epoch 数
        
        Returns:
            稳定实例字典
        """
        if not self.enable_visualization:
            return {}
        
        min_epochs = int(total_epochs * self.stability_threshold)
        stable_instances = {
            k: v for k, v in self.instance_tracker.items()
            if len(v['epochs']) >= min_epochs
        }
        
        logger.info(f"\nFiltering stable instances:")
        logger.info(f"  Total tracked: {len(self.instance_tracker)}")
        logger.info(f"  Min epochs required: {min_epochs}/{total_epochs}")
        logger.info(f"  Stable instances: {len(stable_instances)}")
        
        # 按类别统计
        class_counts = {}
        for inst_data in stable_instances.values():
            class_id = inst_data['class_id']
            class_counts[class_id] = class_counts.get(class_id, 0) + 1
        
        logger.info(f"  Per class: {class_counts}")
        
        return stable_instances
    
    def sample_instances(self, stable_instances: Dict) -> Dict:
        """
        从稳定实例中采样：每个类别采样 N 个实例
        
        Args:
            stable_instances: 稳定实例字典
        
        Returns:
            采样后的实例字典
        """
        if not self.enable_visualization:
            return {}
        
        logger.info(f"\nSampling {self.samples_per_class} instances per class...")
        
        # 按类别分组
        instances_by_class = {}
        for inst_id, inst_data in stable_instances.items():
            class_id = inst_data['class_id']
            if class_id not in instances_by_class:
                instances_by_class[class_id] = []
            instances_by_class[class_id].append((inst_id, inst_data))
        
        # 采样
        sampled_instances = {}
        for class_id in self.selected_classes:
            if class_id not in instances_by_class:
                logger.warning(f"  No stable instances for class {class_id}")
                continue
            
            instances = instances_by_class[class_id]
            n_samples = min(self.samples_per_class, len(instances))
            
            # 随机采样
            np.random.seed(42)  # 固定种子保证可复现
            sampled = np.random.choice(len(instances), size=n_samples, replace=False)
            
            for idx in sampled:
                inst_id, inst_data = instances[idx]
                sampled_instances[inst_id] = inst_data
            
            logger.info(f"  Class {class_id}: sampled {n_samples}/{len(instances)} instances")
        
        logger.info(f"  Total sampled: {len(sampled_instances)}")
        return sampled_instances
    
    def train_fixed_umap(self, sampled_instances: Dict):
        """
        在 reference_epoch 训练固定的 UMAP 模型
        
        Args:
            sampled_instances: 采样的实例字典
        """
        if not self.enable_visualization:
            return
        
        logger.info(f"\nTraining fixed UMAP on epoch {self.reference_epoch}...")
        
        # 提取 reference epoch 的特征
        features_list = []
        labels_list = []
        
        for inst_id, inst_data in sampled_instances.items():
            if self.reference_epoch in inst_data['features']:
                features_list.append(inst_data['features'][self.reference_epoch])
                labels_list.append(inst_data['class_id'])
        
        if len(features_list) == 0:
            logger.warning("No features found for reference epoch!")
            return
        
        features = np.array(features_list)
        labels = np.array(labels_list)
        
        logger.info(f"  Training on {len(features)} instances")
        
        # 训练 UMAP
        self.umap_model = UMAP(
            n_neighbors=15,
            min_dist=0.1,
            n_components=2,
            metric='euclidean',
            random_state=42
        )
        
        embeddings = self.umap_model.fit_transform(features)
        
        # 保存 UMAP 模型
        umap_model_path = self.model_dir / f'Epoch_{self.reference_epoch}' / 'umap_model.pkl'
        umap_model_path.parent.mkdir(parents=True, exist_ok=True)
        with open(umap_model_path, 'wb') as f:
            pickle.dump(self.umap_model, f)
        
        logger.info(f"✓ UMAP model trained and saved to {umap_model_path}")
        logger.info(f"  Embedding range: x=[{embeddings[:, 0].min():.2f}, {embeddings[:, 0].max():.2f}], "
                   f"y=[{embeddings[:, 1].min():.2f}, {embeddings[:, 1].max():.2f}]")
    
    def project_and_visualize_epoch(self, epoch: int, sampled_instances: Dict):
        """
        将指定 epoch 投影到固定 UMAP 空间并生成可视化
        
        Args:
            epoch: Epoch 编号
            sampled_instances: 采样的实例字典
        """
        if not self.enable_visualization or self.umap_model is None:
            return
        
        # 提取该 epoch 的特征
        features_list = []
        labels_list = []
        instance_ids = []
        
        for inst_id, inst_data in sampled_instances.items():
            if epoch in inst_data['features']:
                features_list.append(inst_data['features'][epoch])
                labels_list.append(inst_data['class_id'])
                instance_ids.append(inst_id)
        
        if len(features_list) == 0:
            logger.warning(f"No instances found for epoch {epoch}")
            return
        
        features = np.array(features_list)
        labels = np.array(labels_list)
        
        # 投影到 UMAP 空间
        if epoch == self.reference_epoch:
            # Reference epoch 使用训练时的嵌入
            embeddings = self.umap_model.fit_transform(features)
        else:
            # 其他 epochs 只投影
            embeddings = self.umap_model.transform(features)
        
        # 保存可视化数据
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        epoch_dir.mkdir(parents=True, exist_ok=True)
        
        np.save(epoch_dir / 'embedding.npy', embeddings)
        np.save(epoch_dir / 'vis_labels.npy', labels)
        
        # 保存缩放参数
        if len(embeddings) > 0:
            x_min, x_max = embeddings[:, 0].min(), embeddings[:, 0].max()
            y_min, y_max = embeddings[:, 1].min(), embeddings[:, 1].max()
            scale = np.array([x_min, y_min, x_max, y_max])
            np.save(epoch_dir / 'scale.npy', scale)
        
        # 生成凸包背景
        self.generate_convex_hull_background(epoch, embeddings, labels)
        
        logger.info(f"✓ Projected and visualized epoch {epoch}: {len(embeddings)} instances")
    
    def generate_convex_hull_background(
        self,
        epoch: int,
        embeddings: np.ndarray,
        labels: np.ndarray,
        resolution: int = 400
    ):
        """
        生成聚类凸包背景
        
        Args:
            epoch: Epoch 编号
            embeddings: 2D 嵌入 (N, 2)
            labels: 类别标签 (N,)
            resolution: 图像分辨率
        """
        try:
            if len(embeddings) == 0:
                return
            
            # 计算边界
            x_min, x_max = embeddings[:, 0].min(), embeddings[:, 0].max()
            y_min, y_max = embeddings[:, 1].min(), embeddings[:, 1].max()
            
            # 扩展 10%
            x_range = x_max - x_min
            y_range = y_max - y_min
            x_min -= x_range * 0.1
            x_max += x_range * 0.1
            y_min -= y_range * 0.1
            y_max += y_range * 0.1
            
            # 创建图像
            fig, ax = plt.subplots(figsize=(10, 10), dpi=resolution//10)
            ax.set_xlim(x_min, x_max)
            ax.set_ylim(y_min, y_max)
            ax.set_aspect('equal')
            ax.axis('off')
            
            # 为每个类别绘制凸包
            cmap = plt.cm.get_cmap('tab10', 10)
            
            for class_id in self.selected_classes:
                mask = labels == class_id
                if mask.sum() < 3:  # 凸包至少需要 3 个点
                    continue
                
                class_points = embeddings[mask]
                
                try:
                    hull = ConvexHull(class_points)
                    hull_points = class_points[hull.vertices]
                    
                    # 绘制填充的凸包
                    color = cmap(class_id)
                    ax.fill(hull_points[:, 0], hull_points[:, 1],
                           color=color, alpha=0.3, edgecolor=color, linewidth=2)
                    
                except Exception as e:
                    logger.warning(f"Failed to compute convex hull for class {class_id}: {e}")
            
            # 保存为图像
            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            output_path = epoch_dir / 'bgimg.png'
            
            plt.savefig(output_path, bbox_inches='tight', pad_inches=0, dpi=resolution//10)
            plt.close()
            
        except Exception as e:
            logger.warning(f"Failed to generate convex hull background: {e}")
    
    def train(self, start_epoch: int = 1, end_epoch: int = 50):
        """
        运行完整训练流程（集成固定 UMAP 可视化）
        
        Args:
            start_epoch: 起始 epoch
            end_epoch: 结束 epoch
        """
        logger.info("\n" + "="*70)
        logger.info("Detection Model Training with Fixed UMAP Visualization")
        logger.info("="*70)
        logger.info(f"Epochs: {start_epoch} - {end_epoch}")
        logger.info(f"Save interval: every {self.save_interval} epochs")
        logger.info(f"Device: {self.device}")
        logger.info(f"Dataset: {len(self.train_loader.dataset)} images")
        if self.enable_visualization:
            logger.info(f"Visualization: Enabled")
            logger.info(f"  Reference epoch: {self.reference_epoch}")
            logger.info(f"  Selected classes: {self.selected_classes}")
        logger.info("="*70 + "\n")
        
        # 记录训练历史
        training_history = []
        
        # Phase 1: 训练所有 epochs 并追踪实例
        logger.info("\n" + "#"*70)
        logger.info("# Phase 1: Training and Instance Tracking")
        logger.info("#"*70 + "\n")
        
        for epoch in range(start_epoch, end_epoch + 1):
            logger.info(f"\n{'='*70}")
            logger.info(f"Epoch {epoch}/{end_epoch}")
            logger.info(f"{'='*70}\n")
            
            # 训练
            metrics = self.train_epoch(epoch)
            
            # 记录指标
            logger.info(f"\nEpoch {epoch} Metrics:")
            for key, value in metrics.items():
                logger.info(f"  {key}: {value:.6f}")
            
            # 提取特征
            features_dict = self.extract_features(epoch)
            
            # 追踪实例（用于可视化）
            if self.enable_visualization:
                self.track_instances(epoch, features_dict)
            
            # 保存结果（按间隔）
            if epoch % self.save_interval == 0 or epoch == 1:
                self.save_epoch(epoch, metrics, features_dict)
            
            # 记录历史
            training_history.append({
                'epoch': epoch,
                'metrics': metrics,
                'num_instances': len(features_dict['features'])
            })
        
        # Phase 2: 可视化处理
        if self.enable_visualization:
            logger.info("\n" + "#"*70)
            logger.info("# Phase 2: Fixed UMAP Visualization")
            logger.info("#"*70 + "\n")
            
            # 筛选稳定实例
            stable_instances = self.filter_stable_instances(end_epoch - start_epoch + 1)
            
            if len(stable_instances) == 0:
                logger.warning("No stable instances found, skipping visualization")
            else:
                # 采样实例
                self.sampled_instances = self.sample_instances(stable_instances)
                
                # 保存采样实例列表
                instances_path = self.model_dir / 'sampled_instances.json'
                serializable = {
                    k: {
                        'class_id': v['class_id'],
                        'epochs': v['epochs']
                    }
                    for k, v in self.sampled_instances.items()
                }
                with open(instances_path, 'w') as f:
                    json.dump(serializable, f, indent=2)
                logger.info(f"✓ Saved sampled instances to {instances_path}")
                
                # 训练固定 UMAP
                self.train_fixed_umap(self.sampled_instances)
                
                # 为所有保存的 epochs 生成可视化
                saved_epochs = [e for e in range(start_epoch, end_epoch + 1) 
                               if e % self.save_interval == 0 or e == 1]
                
                logger.info(f"\nGenerating visualizations for {len(saved_epochs)} epochs...")
                for epoch in saved_epochs:
                    self.project_and_visualize_epoch(epoch, self.sampled_instances)
        
        # 保存训练历史
        history_path = self.model_dir / 'training_history.json'
        with open(history_path, 'w') as f:
            json.dump(training_history, f, indent=2)
        
        logger.info("\n" + "="*70)
        logger.info("✓ Training completed!")
        logger.info("="*70)
        logger.info(f"\nResults saved to: {self.model_dir}")
        logger.info(f"Training history: {history_path}")
        if self.enable_visualization and self.sampled_instances:
            logger.info(f"Visualizations: {len(self.sampled_instances)} instances tracked")
            logger.info(f"UMAP model: {self.model_dir / f'Epoch_{self.reference_epoch}' / 'umap_model.pkl'}")


def main():
    parser = argparse.ArgumentParser(
        description='Train detection model with fixed UMAP visualization'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory (training_dynamic_detection_xxx)'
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
        default=50,
        help='End epoch (default: 50)'
    )
    parser.add_argument(
        '--save_interval',
        type=int,
        default=5,
        help='Save interval in epochs (default: 5)'
    )
    parser.add_argument(
        '--learning_rate',
        type=float,
        default=0.001,
        help='Learning rate (default: 0.001)'
    )
    parser.add_argument(
        '--device',
        type=str,
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Device (cuda or cpu)'
    )
    parser.add_argument(
        '--no_visualization',
        action='store_true',
        help='Disable visualization'
    )
    parser.add_argument(
        '--reference_epoch',
        type=int,
        default=10,
        help='Reference epoch for UMAP training (default: 10)'
    )
    parser.add_argument(
        '--classes',
        type=str,
        default='0,2,3,7',
        help='Selected class IDs (comma-separated, default: 0,2,3,7 = person,car,dog,cat)'
    )
    parser.add_argument(
        '--samples_per_class',
        type=int,
        default=500,
        help='Number of instances per class (default: 500)'
    )
    parser.add_argument(
        '--stability_threshold',
        type=float,
        default=0.8,
        help='Instance stability threshold (default: 0.8 = 80%%)'
    )
    
    args = parser.parse_args()
    
    # 解析类别 ID
    selected_classes = [int(c.strip()) for c in args.classes.split(',')]
    
    # 加载配置获取类别数
    config_path = Path(args.content_path) / 'config.json'
    with open(config_path, 'r') as f:
        config = json.load(f)
    num_classes = config['NUM_CLASSES']
    
    # 创建训练器
    trainer = DetectionModelTrainer(
        content_path=args.content_path,
        num_classes=num_classes,
        device=args.device,
        learning_rate=args.learning_rate,
        enable_visualization=not args.no_visualization,
        reference_epoch=args.reference_epoch,
        selected_classes=selected_classes,
        samples_per_class=args.samples_per_class,
        stability_threshold=args.stability_threshold,
        save_interval=args.save_interval
    )
    
    # 运行训练
    try:
        trainer.train(
            start_epoch=args.start_epoch,
            end_epoch=args.end_epoch
        )
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
