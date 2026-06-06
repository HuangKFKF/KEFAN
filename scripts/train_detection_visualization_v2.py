#!/usr/bin/env python3
"""
检测任务 TimeVis 可视化模型训练脚本 V2 - 固定 UMAP 空间 + 实例追踪

核心改进：
1. 固定 UMAP 空间：在 epoch 10 训练，其他 epochs 只投影
2. 实例追踪：只保留在 80%+ epochs 出现的稳定实例
3. 类别筛选：3-4 个代表性类别，每类 500 个实例
4. 轨迹可视化：连线显示实例演化
5. 凸包背景：用聚类凸包代替密度图
"""

import sys
import os
import json
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import numpy as np
import pickle
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class FixedUMAPDetectionVisualizer:
    """检测任务可视化器 - 固定 UMAP 空间"""
    
    def __init__(
        self,
        content_path: str,
        reference_epoch: int = 10,
        selected_classes: List[int] = None,
        samples_per_class: int = 500,
        stability_threshold: float = 0.8
    ):
        """
        初始化可视化器
        
        Args:
            content_path: 数据目录
            reference_epoch: 用于训练 UMAP 的参考 epoch（默认 10）
            selected_classes: 选择的类别 ID 列表（默认 [0, 2, 3, 7] = person, car, dog, cat）
            samples_per_class: 每个类别采样的实例数
            stability_threshold: 实例稳定性阈值（默认 0.8 = 80%）
        """
        self.content_path = Path(content_path)
        self.reference_epoch = reference_epoch
        self.selected_classes = selected_classes or [0, 2, 3, 7]  # person, car, dog, cat
        self.samples_per_class = samples_per_class
        self.stability_threshold = stability_threshold
        
        # 加载配置
        self.config = self._load_config()
        self.model_dir = self.content_path / 'Model'
        
        # 获取所有可用的 epochs
        self.available_epochs = self._get_available_epochs()
        
        # UMAP 模型（在 reference_epoch 训练，保存后复用）
        self.umap_model = None
        self.umap_model_path = self.model_dir / f'Epoch_{reference_epoch}' / 'umap_model.pkl'
        
        logger.info(f"FixedUMAPDetectionVisualizer initialized")
        logger.info(f"Content path: {self.content_path}")
        logger.info(f"Reference epoch: {reference_epoch}")
        logger.info(f"Selected classes: {self.selected_classes}")
        logger.info(f"Samples per class: {samples_per_class}")
        logger.info(f"Available epochs: {self.available_epochs}")
    
    def _load_config(self) -> Dict:
        """加载配置文件"""
        config_path = self.content_path / 'config.json'
        with open(config_path, 'r') as f:
            config = json.load(f)
        return config
    
    def _get_available_epochs(self) -> List[int]:
        """获取所有可用的 epoch"""
        epochs = []
        for epoch_dir in sorted(self.model_dir.glob('Epoch_*')):
            try:
                epoch_num = int(epoch_dir.name.split('_')[1])
                # 检查是否有特征文件
                if (epoch_dir / 'instance_features.npy').exists():
                    epochs.append(epoch_num)
            except (ValueError, IndexError):
                continue
        return sorted(epochs)
    
    def load_epoch_data(self, epoch: int) -> Dict:
        """
        加载指定 epoch 的数据
        
        Returns:
            {
                'features': np.ndarray,  # (N, D)
                'labels': np.ndarray,    # (N,)
                'boxes': np.ndarray,     # (N, 4)
                'scores': np.ndarray,    # (N,)
                'instance_ids': np.ndarray  # (N,) - 如果有的话
            }
        """
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        data = {}
        data['features'] = np.load(epoch_dir / 'instance_features.npy')
        data['labels'] = np.load(epoch_dir / 'instance_labels.npy')
        
        # 可选数据
        if (epoch_dir / 'detection_boxes.npy').exists():
            data['boxes'] = np.load(epoch_dir / 'detection_boxes.npy')
        if (epoch_dir / 'detection_scores.npy').exists():
            data['scores'] = np.load(epoch_dir / 'detection_scores.npy')
        if (epoch_dir / 'instance_ids.npy').exists():
            data['instance_ids'] = np.load(epoch_dir / 'instance_ids.npy')
        
        logger.info(f"Loaded epoch {epoch}: {data['features'].shape[0]} instances")
        return data
    
    def filter_stable_instances(self) -> Dict:
        """
        筛选稳定实例：在 80%+ epochs 都出现的实例
        
        Returns:
            {
                instance_id: {
                    'class_id': int,
                    'epochs': [epoch1, epoch2, ...],
                    'indices': {epoch: index_in_epoch_data}
                }
            }
        """
        logger.info("\nFiltering stable instances...")
        
        # 统计每个实例在哪些 epochs 出现
        instance_tracker = {}
        
        for epoch in self.available_epochs:
            data = self.load_epoch_data(epoch)
            
            # 如果没有 instance_ids，使用 (class_id, box_center) 作为伪 ID
            if 'instance_ids' in data:
                instance_ids = data['instance_ids']
            else:
                # 简化：使用索引作为实例 ID（假设同一 epoch 内索引唯一）
                instance_ids = np.arange(len(data['features']))
            
            for idx, (inst_id, class_id) in enumerate(zip(instance_ids, data['labels'])):
                # 只关注选定的类别
                if class_id not in self.selected_classes:
                    continue
                
                key = f"{class_id}_{inst_id}"
                if key not in instance_tracker:
                    instance_tracker[key] = {
                        'class_id': int(class_id),
                        'epochs': [],
                        'indices': {}
                    }
                
                instance_tracker[key]['epochs'].append(epoch)
                instance_tracker[key]['indices'][epoch] = idx
        
        # 筛选稳定实例
        min_epochs = int(len(self.available_epochs) * self.stability_threshold)
        stable_instances = {
            k: v for k, v in instance_tracker.items()
            if len(v['epochs']) >= min_epochs
        }
        
        logger.info(f"Total instances tracked: {len(instance_tracker)}")
        logger.info(f"Stable instances (>={min_epochs} epochs): {len(stable_instances)}")
        
        # 按类别统计
        class_counts = {}
        for inst_data in stable_instances.values():
            class_id = inst_data['class_id']
            class_counts[class_id] = class_counts.get(class_id, 0) + 1
        
        logger.info(f"Stable instances per class: {class_counts}")
        
        return stable_instances
    
    def sample_instances(self, stable_instances: Dict) -> Dict:
        """
        从稳定实例中采样：每个类别采样 N 个实例
        
        Returns:
            采样后的实例字典
        """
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
                logger.warning(f"No stable instances for class {class_id}")
                continue
            
            instances = instances_by_class[class_id]
            n_samples = min(self.samples_per_class, len(instances))
            
            # 随机采样
            np.random.seed(42)  # 固定种子保证可复现
            sampled = np.random.choice(len(instances), size=n_samples, replace=False)
            
            for idx in sampled:
                inst_id, inst_data = instances[idx]
                sampled_instances[inst_id] = inst_data
            
            logger.info(f"Class {class_id}: sampled {n_samples}/{len(instances)} instances")
        
        logger.info(f"Total sampled instances: {len(sampled_instances)}")
        return sampled_instances
    
    def train_fixed_umap(self, sampled_instances: Dict):
        """
        在 reference_epoch 训练固定的 UMAP 模型
        """
        logger.info(f"\nTraining fixed UMAP on epoch {self.reference_epoch}...")
        
        # 加载 reference epoch 的数据
        ref_data = self.load_epoch_data(self.reference_epoch)
        
        # 提取采样实例的特征
        features_list = []
        labels_list = []
        
        for inst_id, inst_data in sampled_instances.items():
            if self.reference_epoch in inst_data['indices']:
                idx = inst_data['indices'][self.reference_epoch]
                features_list.append(ref_data['features'][idx])
                labels_list.append(inst_data['class_id'])
        
        features = np.array(features_list)
        labels = np.array(labels_list)
        
        logger.info(f"Training UMAP on {len(features)} instances")
        
        # 训练 UMAP
        from umap import UMAP
        
        self.umap_model = UMAP(
            n_neighbors=15,
            min_dist=0.1,
            n_components=2,
            metric='euclidean',
            random_state=42
        )
        
        embeddings = self.umap_model.fit_transform(features)
        
        # 保存 UMAP 模型
        self.umap_model_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.umap_model_path, 'wb') as f:
            pickle.dump(self.umap_model, f)
        
        logger.info(f"✓ UMAP model trained and saved to {self.umap_model_path}")
        logger.info(f"  Embedding range: x=[{embeddings[:, 0].min():.2f}, {embeddings[:, 0].max():.2f}], "
                   f"y=[{embeddings[:, 1].min():.2f}, {embeddings[:, 1].max():.2f}]")
        
        return embeddings, labels
    
    def load_umap_model(self):
        """加载已训练的 UMAP 模型"""
        if self.umap_model is None:
            if self.umap_model_path.exists():
                logger.info(f"Loading UMAP model from {self.umap_model_path}")
                with open(self.umap_model_path, 'rb') as f:
                    self.umap_model = pickle.load(f)
            else:
                raise FileNotFoundError(f"UMAP model not found: {self.umap_model_path}")
    
    def project_epoch(self, epoch: int, sampled_instances: Dict) -> Tuple[np.ndarray, np.ndarray]:
        """
        将指定 epoch 的数据投影到固定 UMAP 空间
        
        Returns:
            embeddings: (N, 2)
            labels: (N,)
        """
        # 确保 UMAP 模型已加载
        self.load_umap_model()
        
        # 加载 epoch 数据
        epoch_data = self.load_epoch_data(epoch)
        
        # 提取采样实例的特征
        features_list = []
        labels_list = []
        
        for inst_id, inst_data in sampled_instances.items():
            if epoch in inst_data['indices']:
                idx = inst_data['indices'][epoch]
                features_list.append(epoch_data['features'][idx])
                labels_list.append(inst_data['class_id'])
        
        if len(features_list) == 0:
            logger.warning(f"No instances found for epoch {epoch}")
            return np.array([]), np.array([])
        
        features = np.array(features_list)
        labels = np.array(labels_list)
        
        # 投影到 UMAP 空间
        embeddings = self.umap_model.transform(features)
        
        logger.info(f"Projected epoch {epoch}: {len(embeddings)} instances")
        
        return embeddings, labels
    
    def save_epoch_visualization(
        self,
        epoch: int,
        embeddings: np.ndarray,
        labels: np.ndarray
    ):
        """保存 epoch 的可视化数据"""
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        # 保存嵌入
        np.save(epoch_dir / 'embedding.npy', embeddings)
        
        # 保存标签（覆盖原有的）
        np.save(epoch_dir / 'instance_labels.npy', labels)
        
        # 保存缩放参数
        if len(embeddings) > 0:
            x_min, x_max = embeddings[:, 0].min(), embeddings[:, 0].max()
            y_min, y_max = embeddings[:, 1].min(), embeddings[:, 1].max()
            scale = np.array([x_min, y_min, x_max, y_max])
            np.save(epoch_dir / 'scale.npy', scale)
        
        logger.info(f"✓ Saved visualization data for epoch {epoch}")
    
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
            from PIL import Image
            import matplotlib.pyplot as plt
            from scipy.spatial import ConvexHull
            
            if len(embeddings) == 0:
                logger.warning(f"No embeddings for epoch {epoch}, skipping background")
                return
            
            logger.info(f"Generating convex hull background for epoch {epoch}...")
            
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
            
            logger.info(f"✓ Convex hull background saved to {output_path}")
            
        except Exception as e:
            logger.error(f"Failed to generate convex hull background: {e}")
            import traceback
            traceback.print_exc()
    
    def run_full_pipeline(self):
        """运行完整的可视化流程"""
        logger.info("\n" + "="*70)
        logger.info("Fixed UMAP Detection Visualization Pipeline")
        logger.info("="*70 + "\n")
        
        # 1. 筛选稳定实例
        stable_instances = self.filter_stable_instances()
        
        if len(stable_instances) == 0:
            logger.error("No stable instances found!")
            return
        
        # 2. 采样实例
        sampled_instances = self.sample_instances(stable_instances)
        
        # 保存采样实例列表
        instances_path = self.model_dir / 'sampled_instances.json'
        with open(instances_path, 'w') as f:
            # 转换为可序列化格式
            serializable = {
                k: {
                    'class_id': v['class_id'],
                    'epochs': v['epochs'],
                    'indices': {str(epoch): idx for epoch, idx in v['indices'].items()}
                }
                for k, v in sampled_instances.items()
            }
            json.dump(serializable, f, indent=2)
        logger.info(f"✓ Saved sampled instances to {instances_path}")
        
        # 3. 训练固定 UMAP（如果还没训练）
        if not self.umap_model_path.exists():
            self.train_fixed_umap(sampled_instances)
        else:
            logger.info(f"UMAP model already exists: {self.umap_model_path}")
            self.load_umap_model()
        
        # 4. 为所有 epochs 生成投影
        for epoch in self.available_epochs:
            logger.info(f"\nProcessing epoch {epoch}...")
            
            embeddings, labels = self.project_epoch(epoch, sampled_instances)
            
            if len(embeddings) > 0:
                # 保存可视化数据
                self.save_epoch_visualization(epoch, embeddings, labels)
                
                # 生成凸包背景
                self.generate_convex_hull_background(epoch, embeddings, labels)
        
        logger.info("\n" + "="*70)
        logger.info("✓ Fixed UMAP visualization pipeline completed!")
        logger.info("="*70)


def main():
    parser = argparse.ArgumentParser(
        description='Fixed UMAP Detection Visualization'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory'
    )
    parser.add_argument(
        '--reference_epoch',
        type=int,
        default=10,
        help='Reference epoch for training UMAP (default: 10)'
    )
    parser.add_argument(
        '--classes',
        type=str,
        default='0,2,3,7',
        help='Selected class IDs (comma-separated, default: 0,2,3,7)'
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
        help='Instance stability threshold (default: 0.8)'
    )
    
    args = parser.parse_args()
    
    # 解析类别 ID
    selected_classes = [int(c.strip()) for c in args.classes.split(',')]
    
    # 创建可视化器
    visualizer = FixedUMAPDetectionVisualizer(
        content_path=args.content_path,
        reference_epoch=args.reference_epoch,
        selected_classes=selected_classes,
        samples_per_class=args.samples_per_class,
        stability_threshold=args.stability_threshold
    )
    
    # 运行完整流程
    try:
        visualizer.run_full_pipeline()
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
