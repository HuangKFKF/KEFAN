#!/usr/bin/env python3
"""
CIFAR-10 分类任务 TimeVis 可视化模型训练脚本（完整版）
使用时空复形（Spatio-Temporal Complex）：空间边 + 时间边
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
    from singleVis.losses import UmapLoss, ReconstructionLoss, SingleVisLoss
    from singleVis.edge_dataset import DataHandler
    from singleVis.trainer import SingleVisTrainer
    from singleVis.custom_weighted_random_sampler import CustomWeightedRandomSampler
    from singleVis.data import NormalDataProvider
    from singleVis.spatial_edge_constructor import kcSpatialEdgeConstructor
    from singleVis.temporal_edge_constructor import GlobalTemporalEdgeConstructor
    from umap.umap_ import find_ab_params
except ImportError as e:
    logging.error(f"Failed to import TimeVis modules: {e}")
    logging.error("Please ensure Vis/ directory is properly set up")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TimeVisTrainer:
    """完整 TimeVis 训练器 - 使用时空复形（空间边 + 时间边）"""
    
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
        self.s_n_epochs = vis_config.get('S_N_EPOCHS', 10)  # 空间边采样
        self.b_n_epochs = vis_config.get('B_N_EPOCHS', 0)   # 边界边采样
        self.t_n_epochs = vis_config.get('T_N_EPOCHS', 100) # 时间边采样
        self.max_epoch = vis_config.get('MAX_EPOCH', 20)
        self.patient = vis_config.get('PATIENT', 3)
        
        # 空间复形参数
        self.init_num = vis_config.get('INIT_NUM', 300)
        self.alpha = vis_config.get('ALPHA', 0)
        self.beta = vis_config.get('BETA', 0.1)
        self.max_hausdorff = vis_config.get('MAX_HAUSDORFF', None)
        
        # Encoder/Decoder 维度
        self.encoder_dims = vis_config.get('ENCODER_DIMS', [512, 256, 256, 256, 256, 2])
        self.decoder_dims = vis_config.get('DECODER_DIMS', [2, 256, 256, 256, 256, 512])
        
        logger.info(f"TimeVisTrainer initialized")
        logger.info(f"Content path: {self.content_path}")
        logger.info(f"Epochs: {self.start_epoch} - {self.end_epoch}")
        logger.info(f"N_NEIGHBORS: {self.n_neighbors}")
        logger.info(f"S_N_EPOCHS: {self.s_n_epochs}, T_N_EPOCHS: {self.t_n_epochs}")
    
    def _load_config(self) -> Dict:
        """加载配置文件"""
        config_path = self.content_path / 'config.json'
        with open(config_path, 'r') as f:
            config = json.load(f)
        # 优先使用 VISUALIZATION 配置，如果没有则使用 DVI 配置
        if 'VISUALIZATION' in config:
            return config
        return config.get('DVI', config)
    
    def train_full_timevis(self):
        """
        训练完整的 TimeVis 模型（所有 epochs 联合训练）
        
        流程：
        1. 构建空间复形（所有 epochs）
        2. 构建时间复形（跨 epochs）
        3. 合并空间边和时间边
        4. 训练投影模型
        5. 生成所有 epochs 的嵌入
        """
        logger.info("\n" + "="*70)
        logger.info("Full TimeVis Training (Spatio-Temporal Complex)")
        logger.info("="*70)
        logger.info(f"Epochs: {self.start_epoch} - {self.end_epoch}")
        logger.info(f"Spatial edges: S_N_EPOCHS={self.s_n_epochs}")
        logger.info(f"Temporal edges: T_N_EPOCHS={self.t_n_epochs}")
        logger.info("="*70 + "\n")
        
        # ========== 阶段 1：构建空间复形（所有 epochs） ==========
        logger.info("Phase 1: Constructing spatial complex for all epochs...")
        t0 = time.time()
        
        # 创建一个简单的模型用于 data_provider（只用于加载数据，不用于训练）
        from torchvision.models import resnet18
        import torch.nn as nn
        
        # 从配置中获取数据集信息
        dataset_name = self.config.get('DATASET', 'cifar10').lower()
        training_config = self.config.get('TRAINING', {})
        num_classes = training_config.get('num_class', 10)
        
        # 根据数据集确定输入通道数
        if dataset_name in ['mnist', 'fmnist']:
            input_channels = 1
        else:  # cifar10
            input_channels = 3
        
        # Import the wrapper class
        import sys
        from pathlib import Path
        scripts_path = Path(__file__).parent
        sys.path.insert(0, str(scripts_path))
        from train_classification_generic import ResNet18Wrapper
        
        # Use the wrapper class that has prediction() and feature() methods
        dummy_model = ResNet18Wrapper(num_classes=num_classes, input_channels=input_channels)
        dummy_model = dummy_model.to(self.device)
        
        # 从配置中获取类别名称
        classes = self.config.get('CLASSES', [str(i) for i in range(num_classes)])
        
        # 创建 data_provider
        data_provider = NormalDataProvider(
            content_path=str(self.content_path),
            model=dummy_model,
            epoch_start=self.start_epoch,
            epoch_end=self.end_epoch,
            epoch_period=self.epoch_period,
            device=self.device,
            classes=classes,
            epoch_name='Epoch',
            verbose=1
        )
        
        # 获取训练样本数量，自动调整 init_num
        train_num = data_provider.train_num
        actual_init_num = min(self.init_num, train_num)
        
        if actual_init_num < self.init_num:
            logger.warning(f"⚠️  INIT_NUM ({self.init_num}) > train_num ({train_num})")
            logger.warning(f"   Adjusted INIT_NUM to {actual_init_num}")
        
        logger.info(f"  Train samples per epoch: {train_num}")
        logger.info(f"  INIT_NUM: {actual_init_num}")
        
        # 使用 kcSpatialEdgeConstructor 构建空间复形
        spatial_cons = kcSpatialEdgeConstructor(
            data_provider=data_provider,
            init_num=actual_init_num,
            s_n_epochs=self.s_n_epochs,
            b_n_epochs=self.b_n_epochs,
            n_neighbors=self.n_neighbors,
            MAX_HAUSDORFF=self.max_hausdorff,
            ALPHA=self.alpha,
            BETA=self.beta
        )
        
        s_edge_to, s_edge_from, s_probs, feature_vectors, \
        time_step_nums, time_step_idxs_list, knn_indices, sigmas, rhos, attention = \
            spatial_cons.construct()
        
        t1 = time.time()
        logger.info(f"✓ Spatial complex constructed in {t1-t0:.2f}s")
        logger.info(f"  Spatial edges: {len(s_edge_to)}")
        logger.info(f"  Time steps: {len(time_step_nums)}")
        logger.info(f"  Total samples: {len(feature_vectors)}")
        logger.info(f"  Feature dim: {feature_vectors.shape[1]}")
        
        # ========== 阶段 2：构建时间复形（跨 epochs） ==========
        logger.info("\nPhase 2: Constructing temporal complex across epochs...")
        t2 = time.time()
        
        temporal_cons = GlobalTemporalEdgeConstructor(
            X=feature_vectors,
            time_step_nums=time_step_nums,
            sigmas=sigmas,
            rhos=rhos,
            n_neighbors=self.n_neighbors,
            n_epochs=self.t_n_epochs
        )
        
        t_edge_to, t_edge_from, t_probs = temporal_cons.construct()
        
        t3 = time.time()
        logger.info(f"✓ Temporal complex constructed in {t3-t2:.2f}s")
        logger.info(f"  Temporal edges: {len(t_edge_to)}")
        
        # ========== 阶段 3：合并空间边和时间边 ==========
        logger.info("\nPhase 3: Merging spatial and temporal edges...")
        
        edge_to = np.concatenate((s_edge_to, t_edge_to), axis=0)
        edge_from = np.concatenate((s_edge_from, t_edge_from), axis=0)
        probs = np.concatenate((s_probs, t_probs), axis=0)
        
        logger.info(f"✓ Edges merged")
        logger.info(f"  Total edges: {len(edge_to)}")
        logger.info(f"  Spatial edges: {len(s_edge_to)} ({len(s_edge_to)/len(edge_to)*100:.1f}%)")
        logger.info(f"  Temporal edges: {len(t_edge_to)} ({len(t_edge_to)/len(edge_to)*100:.1f}%)")
        
        # 归一化和过滤
        probs = probs / (probs.max() + 1e-3)
        eliminate_zeros = probs > 1e-3
        edge_to = edge_to[eliminate_zeros]
        edge_from = edge_from[eliminate_zeros]
        probs = probs[eliminate_zeros]
        
        logger.info(f"  After filtering: {len(edge_to)} edges")
        
        # ========== 阶段 4：训练投影模型 ==========
        logger.info("\nPhase 4: Training projection model...")
        t4 = time.time()
        
        # 创建边数据集
        dataset = DataHandler(edge_to, edge_from, feature_vectors, attention)
        
        # 创建加权采样器
        n_samples = int(np.sum(self.s_n_epochs * probs) // 1)
        if len(edge_to) > pow(2, 24):
            sampler = CustomWeightedRandomSampler(probs, n_samples, replacement=True)
        else:
            sampler = WeightedRandomSampler(probs, n_samples, replacement=True)
        
        logger.info(f"  Edge dataset: {len(edge_to)} edges")
        logger.info(f"  Sampler: {n_samples} samples per epoch")
        
        # 创建数据加载器
        import platform
        if platform.system() == 'Windows':
            edge_loader = DataLoader(dataset, batch_size=2000, sampler=sampler, num_workers=0)
        else:
            edge_loader = DataLoader(dataset, batch_size=2000, sampler=sampler, num_workers=8, prefetch_factor=10)
        
        # 创建模型
        model = VisModel(self.encoder_dims, self.decoder_dims).to(self.device)
        
        # 创建优化器
        optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=1e-5)
        lr_scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=4, gamma=0.1)
        
        # 创建损失函数
        negative_sample_rate = 5
        min_dist = 0.1
        _a, _b = find_ab_params(1.0, min_dist)
        
        umap_loss_fn = UmapLoss(negative_sample_rate, self.device, _a, _b, repulsion_strength=1.0)
        recon_loss_fn = ReconstructionLoss(beta=1.0)
        criterion = SingleVisLoss(umap_loss_fn, recon_loss_fn, lambd=1.0)
        
        # 创建训练器
        trainer = SingleVisTrainer(model, criterion, optimizer, lr_scheduler, edge_loader, self.device)
        
        # 训练
        logger.info(f"  Training for max {self.max_epoch} epochs (patience={self.patient})...")
        trainer.train(self.patient, self.max_epoch)
        
        t5 = time.time()
        logger.info(f"✓ Model trained in {t5-t4:.2f}s")
        
        # ========== 阶段 5：生成所有 epochs 的嵌入 ==========
        logger.info("\nPhase 5: Generating embeddings for all epochs...")
        t6 = time.time()
        
        model.eval()
        
        # 为每个 epoch 生成嵌入并保存
        # 注意：这里要对所有训练样本进行投影，而不是只投影采样的样本
        for i, epoch in enumerate(range(self.start_epoch, self.end_epoch + 1, self.epoch_period)):
            # 加载这个 epoch 的所有训练数据（50000 个样本）
            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            train_data_path = epoch_dir / 'train_data.npy'
            
            if not train_data_path.exists():
                logger.warning(f"  ⚠️  train_data.npy not found for epoch {epoch}")
                continue
            
            # 加载所有训练数据
            all_train_data = np.load(train_data_path)
            
            # 使用训练好的模型对所有样本进行投影
            batch_size = 1000
            embeddings_list = []
            
            for j in range(0, len(all_train_data), batch_size):
                batch_data = all_train_data[j:j+batch_size]
                batch_tensor = torch.FloatTensor(batch_data).to(self.device)
                
                with torch.no_grad():
                    batch_embeddings = model.encoder(batch_tensor).cpu().numpy()
                
                embeddings_list.append(batch_embeddings)
            
            # 合并所有批次的嵌入
            embeddings = np.concatenate(embeddings_list, axis=0)
            
            # 保存结果（所有样本的嵌入）
            self.save_visualization_results(epoch, embeddings, model, all_train_data)
            
            if (i + 1) % 10 == 0:
                logger.info(f"  Processed {i+1}/{len(range(self.start_epoch, self.end_epoch + 1, self.epoch_period))} epochs")
        
        t7 = time.time()
        logger.info(f"✓ All embeddings generated in {t7-t6:.2f}s")
        
        # 总结
        logger.info("\n" + "="*70)
        logger.info("✓ Full TimeVis Training Completed!")
        logger.info("="*70)
        logger.info(f"Total time: {t7-t0:.2f}s")
        logger.info(f"  Spatial complex: {t1-t0:.2f}s")
        logger.info(f"  Temporal complex: {t3-t2:.2f}s")
        logger.info(f"  Model training: {t5-t4:.2f}s")
        logger.info(f"  Embedding generation: {t7-t6:.2f}s")
        logger.info(f"\nResults saved to: {self.model_dir}")
    
    def save_visualization_results(
        self,
        epoch: int,
        embeddings: np.ndarray,
        model: torch.nn.Module,
        features: np.ndarray
    ):
        """
        保存可视化结果
        
        Args:
            epoch: Epoch 编号
            embeddings: 2D 嵌入（所有训练样本）
            model: 训练好的模型
            features: 原始特征（所有训练样本）
        """
        epoch_dir = self.model_dir / f'Epoch_{epoch}'
        
        # 保存嵌入（所有样本）
        np.save(epoch_dir / 'embedding.npy', embeddings)
        
        # 保存缩放参数
        x_min, x_max = embeddings[:, 0].min(), embeddings[:, 0].max()
        y_min, y_max = embeddings[:, 1].min(), embeddings[:, 1].max()
        scale = np.array([x_min, y_min, x_max, y_max])
        np.save(epoch_dir / 'scale.npy', scale)
        
        # 保存模型（只保存一次，所有 epochs 共享）
        if epoch == self.start_epoch:
            model_path = self.model_dir / 'timevis.pth'
            torch.save({
                'loss': 0.0,
                'state_dict': model.state_dict()
            }, model_path)
            logger.info(f"  ✓ Model saved to {model_path}")
        
        # 生成背景图（决策边界）
        self._generate_background_image(epoch_dir, embeddings, model, epoch, features)
    
    def _generate_background_image(
        self,
        epoch_dir: Path,
        embedding: np.ndarray,
        vis_model: torch.nn.Module,
        epoch: int,
        features: np.ndarray,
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
            features: 原始特征
            resolution: 图像分辨率
        """
        try:
            import matplotlib.pyplot as plt
            from torchvision.models import resnet18
            import torch.nn as nn
            
            logger.info(f"  Generating background for epoch {epoch}...")
            
            # 从配置中获取数据集信息
            dataset_name = self.config.get('DATASET', 'cifar10').lower()
            training_config = self.config.get('TRAINING', {})
            num_classes = training_config.get('num_class', 10)
            
            # 根据数据集确定输入通道数
            if dataset_name in ['mnist', 'fmnist']:
                input_channels = 1
            else:  # cifar10
                input_channels = 3
            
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
                logger.warning(f"  Classification model not found: {model_path}")
                self._generate_simple_background(epoch_dir, embedding, resolution)
                return
            
            try:
                # Import the wrapper class
                import sys
                from pathlib import Path
                scripts_path = Path(__file__).parent
                sys.path.insert(0, str(scripts_path))
                from train_classification_generic import ResNet18Wrapper
                
                # Use the wrapper class
                classifier = ResNet18Wrapper(num_classes=num_classes, input_channels=input_channels)
                classifier.load_state_dict(torch.load(model_path, map_location='cpu'))
                classifier.to(self.device)
                classifier.eval()
            except Exception as e:
                logger.warning(f"  Failed to load classification model: {e}")
                self._generate_simple_background(epoch_dir, embedding, resolution)
                return
            
            # 4. 使用 Decoder 进行逆投影：2D → 高维特征
            vis_model.eval()
            grid_2d_tensor = torch.FloatTensor(grid_2d).to(self.device)
            
            with torch.no_grad():
                # Decoder: 2D → 512D (ResNet-18 特征维度)
                grid_features = vis_model.decoder(grid_2d_tensor).cpu().numpy()
            
            # 5. 使用分类模型预测类别（使用 prediction 方法）
            batch_size = 1000
            predictions = []
            all_probs = []
            
            # 将分类模型设置为评估模式
            classifier.eval()
            
            with torch.no_grad():
                for i in range(0, len(grid_features), batch_size):
                    batch_features = torch.FloatTensor(grid_features[i:i+batch_size]).to(self.device)
                    
                    try:
                        # Use the prediction() method from the wrapper
                        logits = classifier.prediction(batch_features)
                        probs = torch.softmax(logits, dim=1)
                        pred = torch.argmax(logits, dim=1).cpu().numpy()
                        predictions.append(pred)
                        all_probs.append(probs.cpu().numpy())
                        
                    except Exception as e:
                        logger.warning(f"  Prediction failed: {e}, using random classes")
                        # 回退：使用随机类别
                        pred = np.random.randint(0, num_classes, size=len(batch_features))
                        predictions.append(pred)
            
            predictions = np.concatenate(predictions)
            all_probs = np.concatenate(all_probs, axis=0).astype(np.float32) + 1e-8
            predictions = predictions.reshape(resolution, resolution)
            
            # 检查预测分布 - 如果所有预测都是同一个类别，说明有问题
            unique_predictions = np.unique(predictions)
            if len(unique_predictions) == 1:
                logger.warning(f"  All predictions are class {unique_predictions[0]}, using simple background")
                self._generate_simple_background(epoch_dir, embedding, resolution)
                return
            
            logger.info(f"  Predicted classes: {unique_predictions.tolist()}")
            
            # 6. 生成彩色背景图
            # 使用 tab10 colormap（支持最多 10 个类别）
            cmap = plt.cm.get_cmap('tab10', num_classes)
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
            
        except Exception as e:
            logger.warning(f"  Failed to generate background: {e}")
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
            
        except Exception as e:
            logger.warning(f"  Failed to generate simple background: {e}")


def main():
    parser = argparse.ArgumentParser(
        description='Train classification visualization model (Full TimeVis)'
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
    
    args = parser.parse_args()
    
    # 创建训练器
    trainer = TimeVisTrainer(
        content_path=args.content_path,
        device=args.device
    )
    
    # 运行训练
    try:
        trainer.train_full_timevis()
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
