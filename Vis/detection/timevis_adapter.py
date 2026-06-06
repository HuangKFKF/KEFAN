"""
TimeVis Detection Adapter
将检测任务的实例特征适配到 TimeVis 算法
"""

import sys
import os
from pathlib import Path
import numpy as np
import torch
from typing import Dict, List, Optional
import logging

# 添加 Vis 模块路径
vis_path = Path(__file__).parent.parent
sys.path.insert(0, str(vis_path))

logger = logging.getLogger(__name__)


class TimeVisDetectionAdapter:
    """
    TimeVis 算法的检测任务适配器
    处理可变数量实例的批处理
    """
    
    def __init__(self, config: Dict):
        """
        初始化适配器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.vis_config = config.get('VISUALIZATION', {})
        
        # 初始化 TimeVis 投影器
        self.projector = None
        self._init_projector()
        
        logger.info("TimeVisDetectionAdapter initialized")
    
    def _init_projector(self):
        """初始化 TimeVis 投影器"""
        try:
            from singleVis.SingleVisualizationModel import VisModel
            from singleVis.projector import TimeVisProjector
            
            # 获取编解码器维度
            encoder_dims = self.vis_config.get('ENCODER_DIMS', [512, 256, 256, 256, 256, 2])
            decoder_dims = self.vis_config.get('DECODER_DIMS', [2, 256, 256, 256, 256, 512])
            
            # 创建可视化模型
            self.vis_model = VisModel(
                encoder_dims=encoder_dims,
                decoder_dims=decoder_dims
            )
            
            logger.info(f"Created VisModel with encoder_dims={encoder_dims}, decoder_dims={decoder_dims}")
            
        except ImportError as e:
            logger.warning(f"Could not import TimeVis modules: {e}")
            logger.warning("Will use simple projection instead")
            self.vis_model = None
    
    def project_instances(
        self,
        instance_features: np.ndarray,  # (N, 512)
        metadata: Dict  # 包含 boxes, labels, scores, image_ids
    ) -> Dict:
        """
        将实例特征投影到 2D 空间
        
        Args:
            instance_features: (N, 512) 实例特征
            metadata: {
                'boxes': (N, 4),
                'labels': (N,),
                'scores': (N,),
                'image_ids': (N,)
            }
        
        Returns:
            {
                'embedding_2d': (N, 2),
                'bounding_boxes': (N, 4),
                'labels': (N,),
                'scores': (N,),
                'image_ids': (N,)
            }
        """
        # 转换为 torch tensor
        features_tensor = torch.from_numpy(instance_features).float()
        
        # 使用 TimeVis 投影
        if self.vis_model is not None:
            embedding_2d = self._timevis_project(features_tensor)
        else:
            # 简单的 PCA 投影作为后备
            embedding_2d = self._simple_project(features_tensor)
        
        # 组合元数据
        result = {
            'embedding_2d': embedding_2d,
            'bounding_boxes': metadata.get('boxes', np.empty((0, 4))),
            'labels': metadata.get('labels', np.empty((0,))),
            'scores': metadata.get('scores', np.empty((0,))),
            'image_ids': metadata.get('image_ids', np.empty((0,)))
        }
        
        return result
    
    def _timevis_project(self, features: torch.Tensor) -> np.ndarray:
        """
        使用 TimeVis 模型投影
        
        Args:
            features: (N, 512) 特征张量
        
        Returns:
            (N, 2) 2D 嵌入
        """
        with torch.no_grad():
            # TimeVis 需要成对的输入 (edge_to, edge_from)
            # 对于检测任务，我们使用相同的特征
            embedding = self.vis_model.encoder(features)
        
        return embedding.numpy()
    
    def _simple_project(self, features: torch.Tensor) -> np.ndarray:
        """
        简单的 PCA 投影 (后备方案)
        
        Args:
            features: (N, 512) 特征张量
        
        Returns:
            (N, 2) 2D 嵌入
        """
        from sklearn.decomposition import PCA
        
        features_np = features.numpy()
        
        # 使用 PCA 降维到 2D
        pca = PCA(n_components=2)
        embedding_2d = pca.fit_transform(features_np)
        
        logger.info(f"Used PCA projection, explained variance: {pca.explained_variance_ratio_}")
        
        return embedding_2d
    
    def train_projector(
        self,
        train_features: np.ndarray,
        epochs: int = 20,
        batch_size: int = 256,
        device: str = 'cuda' if torch.cuda.is_available() else 'cpu'
    ) -> Dict:
        """
        训练 TimeVis 投影器
        
        Args:
            train_features: (N, 512) 训练特征
            epochs: 训练轮数
            batch_size: 批大小
            device: 计算设备
        
        Returns:
            训练历史
        """
        if self.vis_model is None:
            logger.warning("VisModel not available, skipping training")
            return {}
        
        # 转换为 tensor
        features_tensor = torch.from_numpy(train_features).float().to(device)
        self.vis_model = self.vis_model.to(device)
        
        # 创建优化器
        optimizer = torch.optim.Adam(
            self.vis_model.parameters(),
            lr=self.vis_config.get('LEARNING_RATE', 0.001)
        )
        
        # 训练循环
        history = {'loss': []}
        
        for epoch in range(epochs):
            epoch_loss = 0.0
            num_batches = 0
            
            # 随机打乱
            indices = torch.randperm(len(features_tensor))
            
            for i in range(0, len(features_tensor), batch_size):
                batch_indices = indices[i:i+batch_size]
                batch_features = features_tensor[batch_indices]
                
                # 前向传播
                # TimeVis 需要成对的输入
                outputs = self.vis_model(batch_features, batch_features)
                
                # 计算损失
                embedding_to, embedding_from = outputs['umap']
                recon_to, recon_from = outputs['recon']
                
                # 重构损失
                recon_loss = torch.nn.functional.mse_loss(recon_to, batch_features)
                recon_loss += torch.nn.functional.mse_loss(recon_from, batch_features)
                
                # 总损失
                loss = recon_loss
                
                # 反向传播
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                
                epoch_loss += loss.item()
                num_batches += 1
            
            avg_loss = epoch_loss / num_batches
            history['loss'].append(avg_loss)
            
            if (epoch + 1) % 5 == 0:
                logger.info(f"Epoch {epoch+1}/{epochs}, Loss: {avg_loss:.4f}")
        
        logger.info("Training completed")
        return history
    
    def save_model(self, save_path: str):
        """
        保存模型
        
        Args:
            save_path: 保存路径
        """
        if self.vis_model is None:
            logger.warning("No model to save")
            return
        
        torch.save({
            'model_state_dict': self.vis_model.state_dict(),
            'config': self.config
        }, save_path)
        
        logger.info(f"Model saved to {save_path}")
    
    def load_model(self, load_path: str):
        """
        加载模型
        
        Args:
            load_path: 加载路径
        """
        if self.vis_model is None:
            logger.warning("VisModel not initialized")
            return
        
        checkpoint = torch.load(load_path)
        self.vis_model.load_state_dict(checkpoint['model_state_dict'])
        
        logger.info(f"Model loaded from {load_path}")


def test_adapter():
    """测试适配器"""
    print("Testing TimeVisDetectionAdapter...")
    
    # 创建配置
    config = {
        'VISUALIZATION': {
            'ENCODER_DIMS': [512, 256, 256, 256, 256, 2],
            'DECODER_DIMS': [2, 256, 256, 256, 256, 512],
            'LEARNING_RATE': 0.001
        }
    }
    
    # 创建适配器
    adapter = TimeVisDetectionAdapter(config)
    
    # 创建测试数据
    num_instances = 100
    instance_features = np.random.randn(num_instances, 512).astype(np.float32)
    
    metadata = {
        'boxes': np.random.rand(num_instances, 4) * 100,
        'labels': np.random.randint(0, 10, num_instances),
        'scores': np.random.rand(num_instances),
        'image_ids': np.random.randint(0, 20, num_instances)
    }
    
    # 投影
    result = adapter.project_instances(instance_features, metadata)
    
    print(f"Embedding 2D shape: {result['embedding_2d'].shape}")
    print(f"Bounding boxes shape: {result['bounding_boxes'].shape}")
    print(f"Labels shape: {result['labels'].shape}")
    print(f"Scores shape: {result['scores'].shape}")
    print(f"Image IDs shape: {result['image_ids'].shape}")
    
    # 测试训练
    print("\nTesting training...")
    history = adapter.train_projector(
        train_features=instance_features,
        epochs=5,
        batch_size=32,
        device='cpu'
    )
    
    if history:
        print(f"Training loss: {history['loss']}")
    
    print("✓ Test passed!")


if __name__ == '__main__':
    test_adapter()
