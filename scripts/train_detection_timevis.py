#!/usr/bin/env python3
"""
检测任务 TimeVis 训练脚本
端到端训练流程：特征提取 → TimeVis 投影 → 保存结果
"""

import sys
import os
import json
import argparse
from pathlib import Path
from typing import Dict
import numpy as np
import torch
from tqdm import tqdm
import logging

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

from detection.feature_extractor import DetectionFeatureExtractor
from detection.data_loader import create_detection_dataloader
from detection.timevis_adapter import TimeVisDetectionAdapter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DetectionTimeVisTrainer:
    """检测任务 TimeVis 训练器"""
    
    def __init__(
        self,
        content_path: str,
        device: str = 'cuda' if torch.cuda.is_available() else 'cpu'
    ):
        """
        初始化训练器
        
        Args:
            content_path: 数据目录 (training_dynamic_detection)
            device: 计算设备
        """
        self.content_path = Path(content_path)
        self.device = device
        
        # 加载配置
        self.config = self._load_config()
        
        # 创建输出目录
        self.model_dir = self.content_path / 'Model'
        self.model_dir.mkdir(exist_ok=True)
        
        # 初始化组件
        self.feature_extractor = None
        self.adapter = None
        
        logger.info(f"DetectionTimeVisTrainer initialized")
        logger.info(f"Content path: {self.content_path}")
        logger.info(f"Device: {self.device}")
    
    def _load_config(self) -> Dict:
        """加载配置文件"""
        config_path = self.content_path / 'config.json'
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        logger.info(f"Loaded config from {config_path}")
        return config
    
    def initialize_components(self):
        """初始化特征提取器和适配器"""
        logger.info("Initializing components...")
        
        # 初始化特征提取器
        detection_config = self.config.get('DETECTION', {})
        self.feature_extractor = DetectionFeatureExtractor(
            model_path=None,  # 使用预训练模型
            device=self.device,
            score_threshold=detection_config.get('SCORE_THRESHOLD', 0.5),
            nms_threshold=detection_config.get('NMS_THRESHOLD', 0.5),
            max_detections=detection_config.get('MAX_DETECTIONS_PER_IMAGE', 100)
        )
        
        # 初始化 TimeVis 适配器
        self.adapter = TimeVisDetectionAdapter(self.config)
        
        logger.info("✓ Components initialized")
    
    def extract_features_for_epoch(
        self,
        epoch: int,
        use_ground_truth: bool = False
    ) -> Dict:
        """
        提取指定 epoch 的特征
        
        Args:
            epoch: Epoch 编号
            use_ground_truth: 是否使用 ground truth (False 表示使用模型检测)
        
        Returns:
            特征字典
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"Extracting features for Epoch {epoch}")
        logger.info(f"{'='*60}")
        
        # 创建数据加载器
        data_dir = self.content_path / 'Detection_data'
        dataloader = create_detection_dataloader(
            data_dir=str(data_dir),
            batch_size=self.config['TRAINING']['loader_tr_args']['batch_size'],
            num_workers=0,  # 使用 0 避免多进程问题
            shuffle=False
        )
        
        # 提取所有图像的特征
        all_features = []
        all_boxes = []
        all_labels = []
        all_scores = []
        all_image_ids = []
        
        logger.info(f"Processing {len(dataloader)} batches...")
        
        for batch_idx, (images, targets) in enumerate(tqdm(dataloader, desc="Extracting features")):
            # 提取特征
            results = self.feature_extractor.extract_instance_features(
                images=images,
                targets=targets if use_ground_truth else None,
                return_detections=not use_ground_truth
            )
            
            # 收集结果
            if len(results['features']) > 0:
                all_features.append(results['features'])
                all_boxes.append(results['boxes'])
                all_labels.append(results['labels'])
                all_scores.append(results['scores'])
                all_image_ids.append(results['image_ids'])
        
        # 合并所有结果
        if len(all_features) == 0:
            logger.warning("No features extracted!")
            return {
                'features': np.empty((0, 512)),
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
        logger.info(f"  - Features shape: {features_dict['features'].shape}")
        logger.info(f"  - Boxes shape: {features_dict['boxes'].shape}")
        
        return features_dict
    
    def project_features(
        self,
        features_dict: Dict,
        epoch: int
    ) -> Dict:
        """
        投影特征到 2D 空间
        
        Args:
            features_dict: 特征字典
            epoch: Epoch 编号
        
        Returns:
            投影结果
        """
        logger.info(f"\nProjecting features to 2D...")
        
        # 准备元数据
        metadata = {
            'boxes': features_dict['boxes'],
            'labels': features_dict['labels'],
            'scores': features_dict['scores'],
            'image_ids': features_dict['image_ids']
        }
        
        # 投影
        result = self.adapter.project_instances(
            instance_features=features_dict['features'],
            metadata=metadata
        )
        
        logger.info(f"✓ Projection completed")
        logger.info(f"  - Embedding 2D shape: {result['embedding_2d'].shape}")
        
        return result
    
    def save_epoch_results(
        self,
        epoch: int,
        features_dict: Dict,
        projection_result: Dict
    ):
        """
        保存 epoch 结果
        
        Args:
            epoch: Epoch 编号
            features_dict: 特征字典
            projection_result: 投影结果
        """
        logger.info(f"\nSaving results for Epoch {epoch}...")
        
        # 创建 epoch 目录
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        epoch_dir.mkdir(exist_ok=True)
        
        # 保存实例特征
        np.save(epoch_dir / 'instance_features.npy', features_dict['features'])
        
        # 保存边界框
        np.save(epoch_dir / 'bounding_boxes.npy', features_dict['boxes'])
        
        # 保存标签
        np.save(epoch_dir / 'instance_labels.npy', features_dict['labels'])
        
        # 保存置信度
        np.save(epoch_dir / 'detection_scores.npy', features_dict['scores'])
        
        # 保存图像 ID
        np.save(epoch_dir / 'image_ids.npy', features_dict['image_ids'])
        
        # 保存 2D 嵌入
        np.save(epoch_dir / 'embedding.npy', projection_result['embedding_2d'])
        
        # 保存缩放参数 (用于前端显示)
        embedding = projection_result['embedding_2d']
        x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
        y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
        scale = np.array([x_min, y_min, x_max, y_max])
        np.save(epoch_dir / 'scale.npy', scale)
        
        # 生成背景图 (决策边界)
        self._generate_background_image(epoch_dir, projection_result['embedding_2d'])
        
        # 保存索引文件
        index = {
            'epoch': epoch,
            'num_instances': len(features_dict['features']),
            'num_images': len(np.unique(features_dict['image_ids'])),
            'feature_dim': 512,
            'embedding_dim': 2
        }
        with open(epoch_dir / 'index.json', 'w') as f:
            json.dump(index, f, indent=2)
        
        logger.info(f"✓ Results saved to {epoch_dir}")
    
    def _generate_background_image(
        self,
        epoch_dir: Path,
        embedding: np.ndarray,
        resolution: int = 300
    ):
        """
        生成决策边界背景图
        
        Args:
            epoch_dir: Epoch 目录
            embedding: 2D 嵌入
            resolution: 图像分辨率
        """
        try:
            from PIL import Image
            
            # 创建简单的密度图作为背景
            x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
            y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
            
            # 扩展边界
            x_range = x_max - x_min
            y_range = y_max - y_min
            x_min -= x_range * 0.1
            x_max += x_range * 0.1
            y_min -= y_range * 0.1
            y_max += y_range * 0.1
            
            # 创建网格
            xx, yy = np.meshgrid(
                np.linspace(x_min, x_max, resolution),
                np.linspace(y_min, y_max, resolution)
            )
            
            # 计算密度 (简单的高斯核密度估计)
            density = np.zeros((resolution, resolution))
            for point in embedding:
                dist = np.sqrt((xx - point[0])**2 + (yy - point[1])**2)
                density += np.exp(-dist**2 / 0.5)
            
            # 归一化到 [0, 255]
            density = (density - density.min()) / (density.max() - density.min() + 1e-8)
            density = (density * 255).astype(np.uint8)
            
            # 保存为图像
            img = Image.fromarray(density, mode='L')
            img.save(epoch_dir / 'bgimg.png')
            
            logger.info(f"✓ Background image generated")
            
        except Exception as e:
            logger.warning(f"Failed to generate background image: {e}")
    
    def train(
        self,
        start_epoch: int = 1,
        end_epoch: int = 10,
        use_ground_truth: bool = True
    ):
        """
        运行完整的训练流程
        
        Args:
            start_epoch: 起始 epoch
            end_epoch: 结束 epoch
            use_ground_truth: 是否使用 ground truth
        """
        logger.info("\n" + "="*60)
        logger.info("Detection TimeVis Training")
        logger.info("="*60)
        logger.info(f"Epochs: {start_epoch} - {end_epoch}")
        logger.info(f"Use ground truth: {use_ground_truth}")
        logger.info("="*60)
        
        # 初始化组件
        self.initialize_components()
        
        # 训练每个 epoch
        for epoch in range(start_epoch, end_epoch + 1):
            logger.info(f"\n{'#'*60}")
            logger.info(f"# Epoch {epoch}/{end_epoch}")
            logger.info(f"{'#'*60}")
            
            # 1. 提取特征
            features_dict = self.extract_features_for_epoch(
                epoch=epoch,
                use_ground_truth=use_ground_truth
            )
            
            if len(features_dict['features']) == 0:
                logger.warning(f"No features for epoch {epoch}, skipping...")
                continue
            
            # 2. 投影到 2D
            projection_result = self.project_features(features_dict, epoch)
            
            # 3. 保存结果
            self.save_epoch_results(epoch, features_dict, projection_result)
        
        logger.info("\n" + "="*60)
        logger.info("✓ Training completed!")
        logger.info("="*60)
        logger.info(f"\nResults saved to: {self.model_dir}")
        logger.info("\nNext steps:")
        logger.info("1. Start the web server")
        logger.info("2. View visualization results in the browser")


def main():
    parser = argparse.ArgumentParser(
        description='Train Detection TimeVis'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory (training_dynamic_detection)'
    )
    parser.add_argument(
        '--start_epoch',
        type=int,
        default=1,
        help='Start epoch'
    )
    parser.add_argument(
        '--end_epoch',
        type=int,
        default=10,
        help='End epoch'
    )
    parser.add_argument(
        '--use_ground_truth',
        action='store_true',
        help='Use ground truth annotations instead of model detections'
    )
    parser.add_argument(
        '--device',
        type=str,
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Device (cuda or cpu)'
    )
    
    args = parser.parse_args()
    
    # 创建训练器
    trainer = DetectionTimeVisTrainer(
        content_path=args.content_path,
        device=args.device
    )
    
    # 运行训练
    try:
        trainer.train(
            start_epoch=args.start_epoch,
            end_epoch=args.end_epoch,
            use_ground_truth=args.use_ground_truth
        )
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
