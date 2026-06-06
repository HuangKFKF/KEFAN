"""
Anomaly detection service for DeepDebugger integration
"""
import numpy as np
import logging
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
import sys
import os

# Add Vis module to path
VIS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../../Vis"))
if VIS_PATH not in sys.path:
    sys.path.insert(0, VIS_PATH)

from singleVis.trajectory_manager import (
    TrajectoryManager,
    TBSampling,
    FeedbackSampling
)

from app.services.data_generator import (
    generate_trajectory_embeddings,
    get_available_epochs
)

logger = logging.getLogger(__name__)


@dataclass
class ManagerCache:
    """Trajectory manager 缓存"""
    manager: TrajectoryManager
    created_at: datetime
    last_accessed: datetime
    access_count: int = 0
    
    def touch(self):
        """更新访问时间"""
        self.last_accessed = datetime.utcnow()
        self.access_count += 1


class AnomalyDetectionService:
    """异常检测服务
    
    管理异常检测算法的生命周期和状态。
    直接复用 Vis/singleVis/trajectory_manager.py 中的类。
    """
    
    def __init__(self):
        self.trajectory_managers: Dict[str, ManagerCache] = {}
        logger.info("Initialized AnomalyDetectionService")
    
    def get_or_create_manager(
        self,
        task_id: str,
        epoch: int,
        training_path: str,
        strategy: str,
        task_type: str = "classification",
        cls_num: int = 30,
        period: int = 80,
        metric: str = "a"
    ) -> TrajectoryManager:
        """
        获取或创建 trajectory manager
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            training_path: 训练数据路径
            strategy: 采样策略 ("tb_sampling" | "feedback")
            task_type: 任务类型 ("classification" 或 "detection")
            cls_num: 聚类数量
            period: 时间窗口大小
            metric: 度量方式 ("v" for velocity, "a" for acceleration)
            
        Returns:
            TrajectoryManager: Manager 实例
        """
        key = f"{task_id}_{epoch}_{strategy}"
        
        # Check if manager exists in cache
        if key in self.trajectory_managers:
            cache = self.trajectory_managers[key]
            cache.touch()
            logger.info(f"Reusing cached trajectory manager for {key}")
            return cache.manager
        
        logger.info(f"Creating new trajectory manager for {key}")
        
        # Load trajectory data
        embeddings_2d = self._load_trajectories(training_path, epoch, task_id)
        
        # Check minimum epochs requirement
        available_epochs = embeddings_2d.shape[1]
        
        # IMPORTANT: We need at least 3 epochs for acceleration calculation
        # velocity needs 2 epochs, acceleration needs 3 epochs
        if available_epochs < 3:
            raise ValueError(
                f"Need at least 3 epochs for trajectory analysis, but only {available_epochs} available. "
                f"Please train more epochs before using DeepDebugger features."
            )
        
        # Adjust period if needed
        period = min(period, available_epochs)
        period = max(3, period)
        
        logger.info(f"Using period={period} for {available_epochs} available epochs")
        
        # Create manager based on strategy
        if strategy == "tb_sampling":
            manager = TBSampling(
                embeddings_2d=embeddings_2d,
                cls_num=cls_num,
                period=period,
                metric=metric
            )
        elif strategy == "feedback":
            manager = FeedbackSampling(
                embeddings_2d=embeddings_2d,
                cls_num=cls_num,
                period=period,
                metric=metric
            )
        else:
            raise ValueError(f"Unknown strategy: {strategy}. Must be 'tb_sampling' or 'feedback'")
        
        # Perform clustering
        manager.clustered()
        logger.info(f"Trajectory manager clustered successfully")
        
        # Cache the manager
        now = datetime.utcnow()
        self.trajectory_managers[key] = ManagerCache(
            manager=manager,
            created_at=now,
            last_accessed=now,
            access_count=1
        )
        
        return manager
    
    def detect_anomalies(
        self,
        task_id: str,
        epoch: int,
        strategy: str,
        budget: int,
        acc_idxs: np.ndarray,
        rej_idxs: np.ndarray,
        training_path: str,
        task_type: str = "classification"
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        检测异常样本
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            strategy: 采样策略 ("tb_sampling" | "feedback")
            budget: 推荐数量
            acc_idxs: 已接受的样本索引
            rej_idxs: 已拒绝的样本索引
            training_path: 训练数据路径
            task_type: 任务类型 ("classification" 或 "detection")
            
        Returns:
            Tuple[np.ndarray, np.ndarray, np.ndarray]: (异常样本索引, 干净样本索引, 异常分数)
        """
        logger.info(f"Detecting {budget} anomalies using strategy '{strategy}' for task {task_id}, epoch {epoch}, type={task_type}")
        
        # Get or create manager
        manager = self.get_or_create_manager(
            task_id, epoch, training_path, strategy, task_type
        )
        
        try:
            # Sample anomaly samples
            anomaly_indices, scores = manager.sample_batch(
                acc_idxs, rej_idxs, budget, return_scores=True
            )
            
            # Sample clean samples for comparison
            clean_indices = manager.sample_normal(budget)
            
            logger.info(f"Detected {len(anomaly_indices)} anomalies and {len(clean_indices)} clean samples")
            logger.info(f"Anomaly scores: min={scores.min():.4f}, max={scores.max():.4f}, mean={scores.mean():.4f}")
            
            return anomaly_indices, clean_indices, scores
            
        except Exception as e:
            logger.error(f"Error during anomaly detection: {e}")
            logger.warning("Falling back to random sampling")
            
            # Fallback to random sampling if there's an error
            all_indices = np.arange(manager.train_num)
            queried = np.concatenate([acc_idxs, rej_idxs]) if len(acc_idxs) > 0 or len(rej_idxs) > 0 else np.array([])
            available = np.setdiff1d(all_indices, queried)
            
            if len(available) < budget * 2:
                budget = len(available) // 2
                logger.warning(f"Reduced budget to {budget} due to limited available samples")
            
            anomaly_indices = np.random.choice(available, size=budget, replace=False)
            remaining = np.setdiff1d(available, anomaly_indices)
            clean_indices = np.random.choice(remaining, size=budget, replace=False)
            scores = np.ones(len(anomaly_indices))
            
            return anomaly_indices, clean_indices, scores
    
    def _load_trajectories(
        self,
        training_path: str,
        epoch: int,
        task_id: str
    ) -> np.ndarray:
        """
        加载 trajectory 数据
        
        Args:
            training_path: 训练数据路径
            epoch: 当前 epoch
            task_id: 任务 ID（用于缓存）
            
        Returns:
            np.ndarray: Trajectory embeddings, shape (n_samples, n_epochs, 2)
        """
        logger.info(f"Loading trajectory data up to epoch {epoch}")
        
        # Get available epochs up to current epoch
        available_epochs = get_available_epochs(training_path)
        epochs = [e for e in available_epochs if e <= epoch]
        
        if not epochs:
            raise ValueError(f"No epochs available up to epoch {epoch}")
        
        # Try to load from file first
        trajectory_path = os.path.join(training_path, "trajectory_embeddings.npy")
        
        if os.path.exists(trajectory_path):
            trajectories = np.load(trajectory_path)
            logger.info(f"Loaded trajectories from file: {trajectory_path}, shape: {trajectories.shape}")
            
            # IMPORTANT: Don't slice! We need all available epochs for velocity/acceleration calculation
            # The TrajectoryManager class will use the period parameter to look at the last N epochs
            # If we slice to only 1 epoch, velocity and acceleration become empty arrays
            logger.info(f"Using all {trajectories.shape[1]} epochs for trajectory analysis")
        else:
            # Generate if not exists
            logger.info(f"Trajectory file not found, generating...")
            trajectories = generate_trajectory_embeddings(
                training_path,
                epochs,
                task_id=task_id,
                use_cache=True
            )
        
        return trajectories
    
    def clear_cache(self):
        """清除所有缓存"""
        self.trajectory_managers.clear()
        logger.info("Cleared all trajectory manager caches")
    
    def get_stats(self) -> dict:
        """
        获取服务统计信息
        
        Returns:
            dict: 统计信息
        """
        return {
            'managers_cached': len(self.trajectory_managers),
            'cache_details': {
                key: {
                    'created_at': cache.created_at.isoformat(),
                    'last_accessed': cache.last_accessed.isoformat(),
                    'access_count': cache.access_count
                }
                for key, cache in self.trajectory_managers.items()
            }
        }


# Global service instance
_global_service: Optional[AnomalyDetectionService] = None


def get_anomaly_detection_service() -> AnomalyDetectionService:
    """
    获取全局异常检测服务实例（单例模式）
    
    Returns:
        AnomalyDetectionService: 全局服务实例
    """
    global _global_service
    
    if _global_service is None:
        _global_service = AnomalyDetectionService()
    
    return _global_service
