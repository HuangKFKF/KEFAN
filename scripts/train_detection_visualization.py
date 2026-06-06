#!/usr/bin/env python3
"""
检测任务 TimeVis 可视化模型训练脚本 - 正确实现
第二阶段：基于已训练的检测模型特征，训练可视化投影模型

正确的 TimeVis 流程：
1. 构建空间复形（Spatial Complex）- KNN 图 + 模糊单纯复形
2. 提取边数据集 - (edge_to, edge_from, probs, attention)
3. 训练损失函数 - UMAP损失（核心）+ 重构损失 + 时序损失
"""

import sys
import os
import json
import argparse
from pathlib import Path
from typing import Dict, Optional
import numpy as np
import torch
from torch.utils.data import DataLoader, WeightedRandomSampler
import logging
import time

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(vis_path))

try:
    from singleVis.SingleVisualizationModel import VisModel
    from singleVis.losses import UmapLoss, ReconstructionLoss, TemporalLoss, DVILoss, DummyTemporalLoss
    from singleVis.edge_dataset import DVIDataHandler
    from singleVis.trainer import DVITrainer
    from singleVis.custom_weighted_random_sampler import CustomWeightedRandomSampler
    from pynndescent import NNDescent
    from umap.umap_ import fuzzy_simplicial_set, find_ab_params
    from sklearn.utils import check_random_state
    from singleVis.backend import get_graph_elements
    from singleVis.utils import find_neighbor_preserving_rate
except ImportError as e:
    logging.error(f"Failed to import TimeVis modules: {e}")
    logging.error("Please ensure Vis/ directory is properly set up")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DetectionVisualizationTrainer:
    """检测任务可视化模型训练器 - 正确的 TimeVis 实现"""
    
    def __init__(self, content_path: str, device: str = 'cuda'):
        """
        初始化训练器
        
        Args:
            content_path: 数据目录
            device: 计算设备
        """
        self.content_path = Path(content_path)
        self.device = device
        
        # 加载配置
        self.config = self._load_config()
        
        # 模型目录
        self.model_dir = self.content_path / 'Model'
        
        # 获取 epoch 范围
        self.start_epoch = self.config.get('EPOCH_START', 1)
        self.end_epoch = self.config.get('EPOCH_END', 10)
        
        # TimeVis 参数
        vis_config = self.config.get('VISUALIZATION', {})
        self.n_neighbors = vis_config.get('N_NEIGHBORS', 15)
        self.s_n_epochs = vis_config.get('S_N_EPOCHS', 5)
        self.b_n_epochs = 0  # 检测任务不需要边界
        self.max_epoch = vis_config.get('MAX_EPOCH', 20)
        self.patient = vis_config.get('PATIENT', 3)
        self.lambda1 = vis_config.get('LAMBDA1', 1.0)  # 重构损失权重
        self.lambda2 = vis_config.get('LAMBDA2', 1.0)  # 时序损失权重
        
        # 获取特征维度（从第一个 epoch）
        self.feature_dim = self._get_feature_dim()
        
        # Encoder/Decoder 维度
        self.encoder_dims = [self.feature_dim, 512, 512, 256, 2]
        self.decoder_dims = [2, 256, 512, 512, self.feature_dim]
        
        # 存储上一个 epoch 的模型（用于时序损失）
        self.prev_model = None
        
        logger.info(f"DetectionVisualizationTrainer initialized")
        logger.info(f"Content path: {self.content_path}")
        logger.info(f"Epochs: {self.start_epoch} - {self.end_epoch}")
        logger.info(f"Feature dim: {self.feature_dim}")
        logger.info(f"N_NEIGHBORS: {self.n_neighbors}, S_N_EPOCHS: {self.s_n_epochs}")
    
    def _load_config(self) -> Dict:
        """加载配置文件"""
        config_path = self.content_path / 'config.json'
        with open(config_path, 'r') as f:
            config = json.load(f)
        return config
    
    def _get_feature_dim(self) -> int:
        """获取特征维度"""
        features = self.load_epoch_features(self.start_epoch)
        return features.shape[1]
    
    def load_epoch_features(self, epoch: int) -> np.ndarray:
        """
        加载指定 epoch 的特征
        
        Args:
            epoch: Epoch 编号
        
        Returns:
            特征数组 (N, D)
        """
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        # 尝试加载 train_data.npy (优先) 或 instance_features.npy
        train_data_path = epoch_dir / 'train_data.npy'
        features_path = epoch_dir / 'instance_features.npy'
        
        if train_data_path.exists():
            features = np.load(train_data_path)
        elif features_path.exists():
            features = np.load(features_path)
        else:
            raise FileNotFoundError(f"No features found for epoch {epoch}")
        
        logger.info(f"Loaded features for epoch {epoch}: {features.shape}")
        return features
    
    def _construct_fuzzy_complex(self, train_data: np.ndarray):
        """
        构建模糊单纯复形（Fuzzy Simplicial Set）
        这是 UMAP 的核心：构建 KNN 图并转换为概率图
        
        Args:
            train_data: 训练数据 (N, D)
        
        Returns:
            complex: 模糊单纯复形（稀疏矩阵）
            sigmas: 局部尺度参数
            rhos: 局部距离参数
            knn_indices: KNN 索引
        """
        logger.info(f"Constructing fuzzy complex for {train_data.shape[0]} samples...")
        
        # 构建 KNN 图
        n_trees = min(64, 5 + int(round((train_data.shape[0]) ** 0.5 / 20.0)))
        n_iters = max(5, int(round(np.log2(train_data.shape[0]))))
        
        nnd = NNDescent(
            train_data,
            n_neighbors=self.n_neighbors,
            metric="euclidean",
            n_trees=n_trees,
            n_iters=n_iters,
            max_candidates=60,
            verbose=False
        )
        knn_indices, knn_dists = nnd.neighbor_graph
        
        # 构建模糊单纯复形
        random_state = check_random_state(None)
        complex, sigmas, rhos = fuzzy_simplicial_set(
            X=train_data,
            n_neighbors=self.n_neighbors,
            metric="euclidean",
            random_state=random_state,
            knn_indices=knn_indices,
            knn_dists=knn_dists
        )
        
        logger.info(f"✓ Fuzzy complex constructed")
        return complex, sigmas, rhos, knn_indices
    
    def _construct_edge_dataset(self, complex):
        """
        从模糊单纯复形中提取边数据集
        
        Args:
            complex: 模糊单纯复形
        
        Returns:
            edge_to: 边的目标节点
            edge_from: 边的源节点
            weight: 边的权重（概率）
        """
        _, edge_to, edge_from, weight, _ = get_graph_elements(complex, self.s_n_epochs)
        
        logger.info(f"✓ Edge dataset: {len(edge_to)} edges")
        return edge_to, edge_from, weight
    
    def train_projector_for_epoch(self, epoch: int):
        """
        为指定 epoch 训练投影模型（正确的 TimeVis 流程）
        
        Args:
            epoch: Epoch 编号
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"Training projector for Epoch {epoch}")
        logger.info(f"{'='*60}")
        
        # 1. 加载特征
        train_data = self.load_epoch_features(epoch)
        
        # 2. 构建空间复形（KNN 图 + 模糊单纯复形）
        t0 = time.time()
        complex, sigmas, rhos, knn_indices = self._construct_fuzzy_complex(train_data)
        t1 = time.time()
        logger.info(f"Complex construction time: {t1-t0:.2f}s")
        
        # 3. 提取边数据集
        edge_to, edge_from, probs = self._construct_edge_dataset(complex)
        
        # 归一化概率
        probs = probs / (probs.max() + 1e-3)
        eliminate_zeros = probs > 1e-3
        edge_to = edge_to[eliminate_zeros]
        edge_from = edge_from[eliminate_zeros]
        probs = probs[eliminate_zeros]
        
        # 4. 创建 attention（检测任务设为零）
        attention = np.zeros(train_data.shape)
        
        # 5. 创建边数据集
        dataset = DVIDataHandler(edge_to, edge_from, train_data, attention)
        
        # 6. 创建加权采样器
        n_samples = int(np.sum(self.s_n_epochs * probs) // 1)
        if len(edge_to) > pow(2, 24):
            sampler = CustomWeightedRandomSampler(probs, n_samples, replacement=True)
        else:
            sampler = WeightedRandomSampler(probs, n_samples, replacement=True)
        
        # 7. 创建数据加载器
        import platform
        if platform.system() == 'Windows':
            edge_loader = DataLoader(dataset, batch_size=2000, sampler=sampler, num_workers=0)
        else:
            edge_loader = DataLoader(dataset, batch_size=2000, sampler=sampler, num_workers=4, prefetch_factor=10)
        
        # 8. 创建模型
        model = VisModel(self.encoder_dims, self.decoder_dims).to(self.device)
        
        # 9. 创建优化器
        optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=1e-5)
        lr_scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=4, gamma=0.1)
        
        # 10. 创建损失函数
        negative_sample_rate = 5
        min_dist = 0.1
        _a, _b = find_ab_params(1.0, min_dist)
        
        umap_loss_fn = UmapLoss(negative_sample_rate, self.device, _a, _b, repulsion_strength=1.0)
        recon_loss_fn = ReconstructionLoss(beta=1.0)
        
        # 时序损失（第一个 epoch 使用 Dummy）
        if epoch == self.start_epoch or self.prev_model is None:
            temporal_loss_fn = DummyTemporalLoss(self.device)
            criterion = DVILoss(umap_loss_fn, recon_loss_fn, temporal_loss_fn, 
                              lambd1=self.lambda1, lambd2=0.0, device=self.device)
            logger.info("Using DummyTemporalLoss (first epoch)")
        else:
            # 计算邻域保持率（只计算共有样本）
            prev_data = self.load_epoch_features(epoch - 1)
            curr_data = train_data
            npr_array = find_neighbor_preserving_rate(prev_data, curr_data, self.n_neighbors)
            npr = float(np.mean(npr_array))  # 转为 Python float
            
            # 使用上一个 epoch 的模型参数
            w_prev = dict(self.prev_model.named_parameters())
            temporal_loss_fn = TemporalLoss(w_prev, self.device)
            criterion = DVILoss(umap_loss_fn, recon_loss_fn, temporal_loss_fn,
                              lambd1=self.lambda1, lambd2=self.lambda2*npr, device=self.device)
            logger.info(f"Using TemporalLoss with NPR={npr:.4f}")
        
        # 11. 创建训练器
        trainer = DVITrainer(model, criterion, optimizer, lr_scheduler, edge_loader, self.device)
        
        # 12. 训练
        t2 = time.time()
        trainer.train(self.patient, self.max_epoch)
        t3 = time.time()
        logger.info(f"Training time: {t3-t2:.2f}s")
        
        # 13. 生成嵌入
        logger.info("Generating embeddings...")
        model.eval()
        features_tensor = torch.FloatTensor(train_data).to(self.device)
        with torch.no_grad():
            embeddings = model.encoder(features_tensor).cpu().numpy()
        
        # 14. 保存结果
        self.save_visualization_results(epoch, embeddings, model)
        
        # 15. 保存上一个模型（用于下一个 epoch 的时序损失）
        self.prev_model = VisModel(self.encoder_dims, self.decoder_dims).to(self.device)
        self.prev_model.load_state_dict(model.state_dict())
        for param in self.prev_model.parameters():
            param.requires_grad = False
        
        logger.info(f"✓ Projector training completed for Epoch {epoch}")
    
    def save_visualization_results(
        self,
        epoch: int,
        embeddings: np.ndarray,
        model: torch.nn.Module
    ):
        """
        保存可视化结果
        
        Args:
            epoch: Epoch 编号
            embeddings: 2D 嵌入
            model: 训练好的模型
        """
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        # 保存嵌入
        np.save(epoch_dir / 'embedding.npy', embeddings)
        
        # 保存缩放参数
        x_min, x_max = embeddings[:, 0].min(), embeddings[:, 0].max()
        y_min, y_max = embeddings[:, 1].min(), embeddings[:, 1].max()
        scale = np.array([x_min, y_min, x_max, y_max])
        np.save(epoch_dir / 'scale.npy', scale)
        
        # 复制标签和分数（如果存在）
        labels_path = epoch_dir / 'instance_labels.npy'
        scores_path = epoch_dir / 'detection_scores.npy'
        if not labels_path.exists():
            # 如果没有标签文件，创建默认标签（全部为0）
            default_labels = np.zeros(len(embeddings), dtype=np.int32)
            np.save(labels_path, default_labels)
        if not scores_path.exists():
            # 如果没有分数文件，创建默认分数（全部为1.0）
            default_scores = np.ones(len(embeddings), dtype=np.float32)
            np.save(scores_path, default_scores)
        
        # 保存模型
        model_path = epoch_dir / 'proxy.pth'
        torch.save({
            'loss': 0.0,
            'state_dict': model.state_dict()
        }, model_path)
        
        # 生成背景图
        self._generate_background_image(epoch_dir, embeddings)
        
        logger.info(f"✓ Saved visualization results to {epoch_dir}")
    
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
            for point in embedding[::max(1, len(embedding)//1000)]:  # 采样以加速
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
    
    def train_all_epochs(self):
        """训练所有 epoch 的可视化模型"""
        logger.info("\n" + "="*70)
        logger.info("Detection Visualization Training (Correct TimeVis)")
        logger.info("="*70)
        logger.info(f"Epochs: {self.start_epoch} - {self.end_epoch}")
        logger.info("="*70 + "\n")
        
        for epoch in range(self.start_epoch, self.end_epoch + 1):
            try:
                self.train_projector_for_epoch(epoch)
            except FileNotFoundError as e:
                logger.warning(f"Skipping epoch {epoch}: {e}")
                continue
            except Exception as e:
                logger.error(f"Error training epoch {epoch}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        logger.info("\n" + "="*70)
        logger.info("✓ Visualization training completed!")
        logger.info("="*70)
        logger.info(f"\nResults saved to: {self.model_dir}")


def main():
    parser = argparse.ArgumentParser(
        description='Train detection visualization model (Correct TimeVis)'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory (training_dynamic_detection_xxx)'
    )
    parser.add_argument(
        '--device',
        type=str,
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Device (cuda or cpu)'
    )
    
    args = parser.parse_args()
    
    # 创建训练器
    trainer = DetectionVisualizationTrainer(
        content_path=args.content_path,
        device=args.device
    )
    
    # 运行训练
    try:
        trainer.train_all_epochs()
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
