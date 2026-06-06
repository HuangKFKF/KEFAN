#!/usr/bin/env python3
"""
CIFAR-10 分类任务 TimeVis 可视化模型训练脚本
基于原始 proxy.py，使用正确的时空复形构建流程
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
    from trustVis.skeleton_generator import CenterSkeletonGenerator
    from singleVis.spatial_skeleton_edge_constructor import ProxyBasedSpatialEdgeConstructor
    from singleVis.data import NormalDataProvider
except ImportError as e:
    logging.error(f"Failed to import TimeVis modules: {e}")
    logging.error("Please ensure Vis/ directory is properly set up")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ClassificationVisualizationTrainer:
    """分类任务可视化模型训练器 - 基于原始 proxy.py"""
    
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
        self.end_epoch = self.config.get('EPOCH_END', 30)
        self.epoch_period = self.config.get('EPOCH_PERIOD', 1)
        
        # TimeVis 参数
        vis_config = self.config.get('VISUALIZATION', {})
        self.n_neighbors = vis_config.get('N_NEIGHBORS', 15)
        self.s_n_epochs = vis_config.get('S_N_EPOCHS', 10)  # 默认 10（更好的质量）
        self.b_n_epochs = vis_config.get('B_N_EPOCHS', 0)
        self.max_epoch = vis_config.get('MAX_EPOCH', 20)
        self.patient = vis_config.get('PATIENT', 3)
        self.lambda1 = vis_config.get('LAMBDA1', 1.0)
        self.lambda2 = vis_config.get('LAMBDA2', 1.0)
        
        # Encoder/Decoder 维度
        self.encoder_dims = vis_config.get('ENCODER_DIMS', [512, 512, 256, 2])
        self.decoder_dims = vis_config.get('DECODER_DIMS', [2, 256, 512, 512])
        
        # 存储上一个 epoch 的模型（用于时序损失）
        self.prev_model = None
        
        logger.info(f"ClassificationVisualizationTrainer initialized")
        logger.info(f"Content path: {self.content_path}")
        logger.info(f"Epochs: {self.start_epoch} - {self.end_epoch}")
        logger.info(f"N_NEIGHBORS: {self.n_neighbors}, S_N_EPOCHS: {self.s_n_epochs}")
    
    def _load_config(self) -> Dict:
        """加载配置文件"""
        config_path = self.content_path / 'config.json'
        with open(config_path, 'r') as f:
            config = json.load(f)
        return config.get('DVI', config)
    
    def load_epoch_features(self, epoch: int) -> np.ndarray:
        """
        加载指定 epoch 的特征
        
        Args:
            epoch: Epoch 编号
        
        Returns:
            特征数组 (N, D)
        """
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        # 加载 train_data.npy
        train_data_path = epoch_dir / 'train_data.npy'
        if not train_data_path.exists():
            raise FileNotFoundError(f"No features found for epoch {epoch}")
        
        features = np.load(train_data_path)
        logger.info(f"Loaded features for epoch {epoch}: {features.shape}")
        return features
    
    def _construct_spatial_complex_with_proxy(
        self,
        epoch: int,
        train_data: np.ndarray
    ):
        """
        使用 Proxy 方法构建空间复形（参考原始 proxy.py）
        
        Args:
            epoch: Epoch 编号
            train_data: 训练数据 (N, D)
        
        Returns:
            edge_to, edge_from, probs, feature_vectors, attention
        """
        logger.info(f"Constructing spatial complex with proxy for epoch {epoch}...")
        
        # 创建 data_provider（用于 ProxyBasedSpatialEdgeConstructor）
        class SimpleDataProvider:
            def __init__(self, content_path, epoch_start, epoch_end, device):
                self.content_path = content_path
                self.model_path = content_path / 'Model'
                self.epoch_start = epoch_start
                self.epoch_end = epoch_end
                self.DEVICE = device
                
                # 加载模型结构（用于 prediction_function）
                import sys
                model_module_path = str(content_path / 'Model')
                if model_module_path not in sys.path:
                    sys.path.insert(0, model_module_path)
                try:
                    import model as subject_model
                    self.model = subject_model.resnet18()
                    logger.info("✓ Loaded ResNet-18 model structure")
                except Exception as e:
                    logger.warning(f"Failed to load model structure: {e}")
                    self.model = None
            
            def train_representation(self, epoch):
                epoch_dir = self.model_path / f'Epoch_{epoch}'
                return np.load(epoch_dir / 'train_data.npy')
            
            def train_labels(self, epoch):
                epoch_dir = self.model_path / f'Epoch_{epoch}'
                labels_path = epoch_dir / 'train_labels.npy'
                if labels_path.exists():
                    return np.load(labels_path)
                return None
            
            def prediction_function(self, epoch):
                """加载指定 epoch 的模型用于预测（用于计算注意力权重）"""
                if self.model is None:
                    logger.warning("Model structure not available for prediction_function")
                    return None
                    
                model_path = self.model_path / f'Epoch_{epoch}' / 'subject_model.pth'
                if not model_path.exists():
                    logger.warning(f"Model weights not found: {model_path}")
                    return None
                    
                try:
                    self.model.load_state_dict(torch.load(model_path, map_location='cpu'))
                    self.model.to(self.DEVICE)
                    self.model.eval()
                    logger.info(f"✓ Loaded model weights for epoch {epoch}")
                    return self.model
                except Exception as e:
                    logger.warning(f"Failed to load model weights: {e}")
                    return None
        
        data_provider = SimpleDataProvider(self.content_path, self.start_epoch, self.end_epoch, self.device)
        
        # 生成 skeleton（使用 CenterSkeletonGenerator）
        t0 = time.time()
        skeleton_generator = CenterSkeletonGenerator(data_provider, epoch, 1)
        high_bom, _ = skeleton_generator.center_skeleton_genertaion()
        t1 = time.time()
        logger.info(f"✓ Proxy generation time: {t1-t0:.2f}s")
        
        # 构建空间复形（使用 ProxyBasedSpatialEdgeConstructor）
        # 注意：这里需要一个 net 参数，但我们不需要实际的网络，传 None
        spatial_cons = ProxyBasedSpatialEdgeConstructor(
            data_provider, epoch, self.s_n_epochs, self.b_n_epochs, 
            self.n_neighbors, None, high_bom
        )
        edge_to, edge_from, probs, feature_vectors, attention = spatial_cons.construct()
        t2 = time.time()
        logger.info(f"✓ Complex construction time: {t2-t1:.2f}s")
        
        return edge_to, edge_from, probs, feature_vectors, attention
    
    def train_projector_for_epoch(self, epoch: int):
        """
        为指定 epoch 训练投影模型（参考原始 proxy.py）
        
        Args:
            epoch: Epoch 编号
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"Training projector for Epoch {epoch}")
        logger.info(f"{'='*60}")
        
        # 1. 加载特征
        train_data = self.load_epoch_features(epoch)
        
        # 2. 构建空间复形（使用 Proxy 方法）
        try:
            edge_to, edge_from, probs, feature_vectors, attention = \
                self._construct_spatial_complex_with_proxy(epoch, train_data)
        except Exception as e:
            logger.warning(f"Proxy method failed: {e}, falling back to simple method")
            # 如果 Proxy 方法失败，使用简单方法
            edge_to, edge_from, probs = self._construct_spatial_complex_simple(train_data)
            feature_vectors = train_data
            attention = np.zeros(train_data.shape)
        
        # 3. 过滤低概率边
        probs = probs / (probs.max() + 1e-3)
        eliminate_zeros = probs > 1e-3
        edge_to = edge_to[eliminate_zeros]
        edge_from = edge_from[eliminate_zeros]
        probs = probs[eliminate_zeros]
        
        logger.info(f"✓ Edge dataset: {len(edge_to)} edges")
        
        # 4. 创建边数据集
        dataset = DVIDataHandler(edge_to, edge_from, feature_vectors, attention)
        
        # 5. 创建加权采样器
        n_samples = int(np.sum(self.s_n_epochs * probs) // 1)
        if len(edge_to) > pow(2, 24):
            sampler = CustomWeightedRandomSampler(probs, n_samples, replacement=True)
        else:
            sampler = WeightedRandomSampler(probs, n_samples, replacement=True)
        
        # 6. 创建数据加载器
        import platform
        if platform.system() == 'Windows':
            edge_loader = DataLoader(dataset, batch_size=2000, sampler=sampler, num_workers=0)
        else:
            edge_loader = DataLoader(dataset, batch_size=2000, sampler=sampler, num_workers=8, prefetch_factor=10)
        
        # 7. 创建模型
        model = VisModel(self.encoder_dims, self.decoder_dims).to(self.device)
        
        # 8. 创建优化器
        optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=1e-5)
        lr_scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=4, gamma=0.1)
        
        # 9. 创建损失函数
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
            # 计算邻域保持率
            prev_data = self.load_epoch_features(epoch - self.epoch_period)
            curr_data = train_data
            npr_array = find_neighbor_preserving_rate(prev_data, curr_data, self.n_neighbors)
            npr = float(np.mean(npr_array))
            
            # 使用上一个 epoch 的模型参数
            w_prev = dict(self.prev_model.named_parameters())
            temporal_loss_fn = TemporalLoss(w_prev, self.device)
            criterion = DVILoss(umap_loss_fn, recon_loss_fn, temporal_loss_fn,
                              lambd1=self.lambda1, lambd2=self.lambda2*npr, device=self.device)
            logger.info(f"Using TemporalLoss with NPR={npr:.4f}")
        
        # 10. 创建训练器
        trainer = DVITrainer(model, criterion, optimizer, lr_scheduler, edge_loader, self.device)
        
        # 11. 训练
        t0 = time.time()
        trainer.train(self.patient, self.max_epoch)
        t1 = time.time()
        logger.info(f"Training time: {t1-t0:.2f}s")
        
        # 12. 生成嵌入
        logger.info("Generating embeddings...")
        model.eval()
        features_tensor = torch.FloatTensor(train_data).to(self.device)
        with torch.no_grad():
            embeddings = model.encoder(features_tensor).cpu().numpy()
        
        # 13. 保存结果
        self.save_visualization_results(epoch, embeddings, model)
        
        # 14. 保存上一个模型（用于下一个 epoch 的时序损失）
        self.prev_model = VisModel(self.encoder_dims, self.decoder_dims).to(self.device)
        self.prev_model.load_state_dict(model.state_dict())
        for param in self.prev_model.parameters():
            param.requires_grad = False
        
        logger.info(f"✓ Projector training completed for Epoch {epoch}")
    
    def _construct_spatial_complex_simple(self, train_data: np.ndarray):
        """
        简单方法构建空间复形（备用方案）
        
        Args:
            train_data: 训练数据 (N, D)
        
        Returns:
            edge_to, edge_from, probs
        """
        logger.info(f"Constructing spatial complex (simple method)...")
        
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
        
        # 提取边
        _, edge_to, edge_from, weight, _ = get_graph_elements(complex, self.s_n_epochs)
        
        logger.info(f"✓ Spatial complex constructed (simple method)")
        return edge_to, edge_from, weight
    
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
        
        # 保存模型
        model_path = epoch_dir / 'proxy.pth'
        torch.save({
            'loss': 0.0,
            'state_dict': model.state_dict()
        }, model_path)
        
        # 生成背景图（决策边界）
        self._generate_background_image(epoch_dir, embeddings, model, epoch)
        
        logger.info(f"✓ Saved visualization results to {epoch_dir}")
    
    def _generate_background_image(
        self,
        epoch_dir: Path,
        embedding: np.ndarray,
        vis_model: torch.nn.Module,
        epoch: int,
        resolution: int = 200
    ):
        """
        生成决策边界背景图
        使用 Decoder（逆投影器）+ 分类模型生成
        
        Args:
            epoch_dir: Epoch 目录
            embedding: 2D 嵌入
            vis_model: 可视化模型（包含 encoder 和 decoder）
            epoch: Epoch 编号
            resolution: 图像分辨率
        """
        try:
            import matplotlib.pyplot as plt
            from matplotlib.colors import ListedColormap
            
            logger.info(f"Generating decision boundary background (resolution={resolution})...")
            
            # 1. 计算 2D 空间的边界
            x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
            y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
            
            # 扩展边界 10%
            x_range = x_max - x_min
            y_range = y_max - y_min
            x_min -= x_range * 0.1
            x_max += x_range * 0.1
            y_min -= y_range * 0.1
            y_max += y_range * 0.1
            
            # 2. 创建 2D 网格
            xx, yy = np.meshgrid(
                np.linspace(x_min, x_max, resolution),
                np.linspace(y_min, y_max, resolution)
            )
            grid_2d = np.c_[xx.ravel(), yy.ravel()]  # (resolution^2, 2)
            
            # 3. 加载分类模型
            model_path = epoch_dir / 'subject_model.pth'
            if not model_path.exists():
                logger.warning(f"Classification model not found: {model_path}")
                self._generate_simple_background(epoch_dir, embedding, resolution)
                return
            
            # 直接使用 torchvision 的 ResNet-18（不需要导入 model.py）
            from torchvision.models import resnet18
            
            try:
                classifier = resnet18(pretrained=False, num_classes=10)
                # 修改第一层以适应 CIFAR-10
                classifier.conv1 = nn.Conv2d(3, 64, kernel_size=3, stride=1, padding=1, bias=False)
                classifier.maxpool = nn.Identity()
                
                classifier.load_state_dict(torch.load(model_path, map_location='cpu'))
                classifier.to(self.device)
                classifier.eval()
                logger.info("✓ Loaded classification model")
            except Exception as e:
                logger.warning(f"Failed to load classification model: {e}")
                import traceback
                traceback.print_exc()
                self._generate_simple_background(epoch_dir, embedding, resolution)
                return
            
            # 4. 使用 Decoder 进行逆投影：2D → 高维特征
            vis_model.eval()
            grid_2d_tensor = torch.FloatTensor(grid_2d).to(self.device)
            
            with torch.no_grad():
                # Decoder: 2D → 512D (ResNet-18 特征维度)
                grid_features = vis_model.decoder(grid_2d_tensor).cpu().numpy()
            
            logger.info(f"✓ Inverse projection: {grid_2d.shape} → {grid_features.shape}")
            logger.info(f"  Decoder output range: [{grid_features.min():.3f}, {grid_features.max():.3f}]")
            logger.info(f"  Decoder output mean: {grid_features.mean():.3f}, std: {grid_features.std():.3f}")
            
            # 5. 使用分类模型的 fc 层预测类别
            # 注意：Decoder 输出的 512D 特征已经是 ResNet-18 倒数第二层的特征空间
            # 可以直接用 fc 层进行分类
            batch_size = 1000
            predictions = []
            all_probs = []
            
            with torch.no_grad():
                for i in range(0, len(grid_features), batch_size):
                    batch_features = torch.FloatTensor(grid_features[i:i+batch_size]).to(self.device)
                    
                    try:
                        # 直接使用分类头（fc 层）：512D → 10D
                        if hasattr(classifier, 'fc'):
                            logits = classifier.fc(batch_features)
                        else:
                            raise AttributeError("Classifier does not have 'fc' attribute")
                        
                        probs = torch.softmax(logits, dim=1)
                        pred = torch.argmax(logits, dim=1).cpu().numpy()
                        predictions.append(pred)
                        all_probs.append(probs.cpu().numpy())
                        
                    except Exception as e:
                        logger.warning(f"Batch prediction failed: {e}")
                        import traceback
                        traceback.print_exc()
                        # 回退：使用随机类别
                        pred = np.random.randint(0, 10, size=len(batch_features))
                        predictions.append(pred)
            
            predictions = np.concatenate(predictions)
            all_probs = np.concatenate(all_probs, axis=0).astype(np.float32) + 1e-8
            predictions = predictions.reshape(resolution, resolution)
            
            # 调试信息：检查预测的类别分布
            unique_classes, counts = np.unique(predictions, return_counts=True)
            logger.info(f"✓ Predicted classes for {resolution}x{resolution} grid")
            logger.info(f"  Class distribution: {dict(zip(unique_classes.tolist(), counts.tolist()))}")
            
            if len(unique_classes) == 1:
                logger.warning(f"  ⚠️  All pixels predicted as class {unique_classes[0]}!")
                logger.warning(f"  This may indicate decoder output is not in correct feature space")
            
            # 6. 生成带白色边界的背景图，和原版 TimeVis 一致
            cmap = plt.cm.get_cmap('tab10', 10)
            sort_preds = np.sort(all_probs, axis=1)
            diff = (sort_preds[:, -1] - sort_preds[:, -2]) / (sort_preds[:, -1] - sort_preds[:, 0] + 1e-8)
            border = np.zeros(len(diff), dtype=np.uint8) + 0.05
            border[diff < 0.15] = 1
            diff[border == 1] = 0.0
            diff = diff / (diff.max() + 1e-8)
            diff = diff * 0.9

            mesh_classes = np.argmax(all_probs, axis=1)
            mesh_max_class = max(int(mesh_classes.max()), 1)
            color = cmap(mesh_classes / mesh_max_class)[:, :3]
            diff = diff.reshape(-1, 1)
            color = diff * 0.5 * color + (1.0 - diff) * np.ones(color.shape, dtype=np.float32)
            background = np.clip(color.reshape(resolution, resolution, 3) * 255.0, 0, 255).astype(np.uint8)
            
            # 7. 保存为 PNG
            from PIL import Image
            img = Image.fromarray(background, mode='RGB')
            img.save(epoch_dir / 'bgimg.png')
            
            logger.info(f"✓ Decision boundary background saved")
            logger.info(f"  White boundary ratio: {float(np.mean(border == 1)):.3f}")
            
        except Exception as e:
            logger.warning(f"Failed to generate decision boundary background: {e}")
            import traceback
            traceback.print_exc()
            # 回退到简单背景
            self._generate_simple_background(epoch_dir, embedding, resolution)
    
    def _generate_simple_background(
        self,
        epoch_dir: Path,
        embedding: np.ndarray,
        resolution: int = 200
    ):
        """
        生成简单的密度图背景（回退方案）
        
        Args:
            epoch_dir: Epoch 目录
            embedding: 2D 嵌入
            resolution: 图像分辨率
        """
        try:
            from PIL import Image
            
            logger.info("Generating simple density background...")
            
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
            
            # 计算密度
            density = np.zeros((resolution, resolution))
            for point in embedding[::max(1, len(embedding)//1000)]:
                dist = np.sqrt((xx - point[0])**2 + (yy - point[1])**2)
                density += np.exp(-dist**2 / 0.5)
            
            # 归一化到 [0, 255]
            density = (density - density.min()) / (density.max() - density.min() + 1e-8)
            density = (density * 255).astype(np.uint8)
            
            # 保存为图像
            img = Image.fromarray(density, mode='L')
            img.save(epoch_dir / 'bgimg.png')
            
            logger.info(f"✓ Simple density background generated")
            
        except Exception as e:
            logger.warning(f"Failed to generate simple background: {e}")
    
    def train_all_epochs(self, resume_from: Optional[int] = None):
        """
        训练所有 epoch 的可视化模型
        
        Args:
            resume_from: 从指定 epoch 开始训练（用于断点续训）
        """
        logger.info("\n" + "="*70)
        logger.info("Classification Visualization Training (TimeVis)")
        logger.info("="*70)
        logger.info(f"Epochs: {self.start_epoch} - {self.end_epoch}")
        if resume_from:
            logger.info(f"Resume from: {resume_from}")
        logger.info("="*70 + "\n")
        
        # 确定起始 epoch
        start = resume_from if resume_from else self.start_epoch
        
        for epoch in range(start, self.end_epoch + 1, self.epoch_period):
            # 检查是否已经训练过
            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            if (epoch_dir / 'embedding.npy').exists() and (epoch_dir / 'proxy.pth').exists():
                logger.info(f"Epoch {epoch} already trained, skipping...")
                
                # 加载已有模型作为 prev_model（用于时序损失）
                if epoch > self.start_epoch:
                    try:
                        self.prev_model = VisModel(self.encoder_dims, self.decoder_dims).to(self.device)
                        checkpoint = torch.load(epoch_dir / 'proxy.pth', map_location=self.device)
                        self.prev_model.load_state_dict(checkpoint['state_dict'])
                        for param in self.prev_model.parameters():
                            param.requires_grad = False
                        logger.info(f"✓ Loaded prev_model from epoch {epoch}")
                    except Exception as e:
                        logger.warning(f"Failed to load prev_model: {e}")
                
                continue
            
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
        description='Train classification visualization model (TimeVis)'
    )
    parser.add_argument(
        '--content_path',
        type=str,
        required=True,
        help='Data directory (training_classification_xxx)'
    )
    parser.add_argument(
        '--device',
        type=str,
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Device (cuda or cpu)'
    )
    parser.add_argument(
        '--resume_from',
        type=int,
        default=None,
        help='Resume training from specified epoch (for interrupted training)'
    )
    
    args = parser.parse_args()
    
    # 创建训练器
    trainer = ClassificationVisualizationTrainer(
        content_path=args.content_path,
        device=args.device
    )
    
    # 运行训练
    try:
        trainer.train_all_epochs(resume_from=args.resume_from)
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
