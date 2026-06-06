"""
Recommendation service for DeepDebugger integration
"""
import numpy as np
import logging
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
import sys
import os
import uuid

# Add Vis module to path
VIS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../../Vis"))
if VIS_PATH not in sys.path:
    sys.path.insert(0, VIS_PATH)

from singleVis.trajectory_manager import Recommender
from singleVis.active_sampling import random_sampling, uncerainty_sampling

from app.services.data_generator import (
    generate_trajectory_embeddings,
    generate_uncertainties,
    get_available_epochs,
    get_train_num
)

logger = logging.getLogger(__name__)


@dataclass
class FeedbackHistory:
    """用户反馈历史"""
    accepted_indices: set = field(default_factory=set)
    rejected_indices: set = field(default_factory=set)
    feedback_timeline: List[Tuple[int, str, datetime]] = field(default_factory=list)
    
    def add_feedback(self, acc_idxs: np.ndarray, rej_idxs: np.ndarray):
        """添加反馈"""
        timestamp = datetime.utcnow()
        for idx in acc_idxs:
            self.accepted_indices.add(int(idx))
            self.feedback_timeline.append((int(idx), "accept", timestamp))
        for idx in rej_idxs:
            self.rejected_indices.add(int(idx))
            self.feedback_timeline.append((int(idx), "reject", timestamp))
    
    def get_all_queried(self) -> set:
        """获取所有已查询的样本"""
        return self.accepted_indices | self.rejected_indices
    
    def get_accepted_array(self) -> np.ndarray:
        """获取已接受样本的数组"""
        return np.array(list(self.accepted_indices), dtype=np.int32)
    
    def get_rejected_array(self) -> np.ndarray:
        """获取已拒绝样本的数组"""
        return np.array(list(self.rejected_indices), dtype=np.int32)


@dataclass
class RecommenderCache:
    """推荐器缓存"""
    recommender: Recommender
    created_at: datetime
    last_accessed: datetime
    access_count: int = 0
    
    def touch(self):
        """更新访问时间"""
        self.last_accessed = datetime.utcnow()
        self.access_count += 1


class RecommendationService:
    """推荐服务
    
    管理推荐算法的生命周期和状态。
    直接复用 Vis/singleVis/trajectory_manager.py 中的 Recommender 类。
    """
    
    def __init__(self, db_session=None):
        self.recommenders: Dict[str, RecommenderCache] = {}
        self.feedback_history: Dict[str, FeedbackHistory] = {}
        self.db_session = db_session
        logger.info("Initialized RecommendationService")
    
    def get_or_create_recommender(
        self,
        task_id: str,
        epoch: int,
        training_path: str,
        cls_num: int = 30,
        period: int = None,  # Changed to None for dynamic calculation
        task_type: str = "classification"
    ) -> Recommender:
        """
        获取或创建推荐器
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            training_path: 训练数据路径
            cls_num: 聚类数量
            period: 时间周期（如果为None，则自动计算）
            task_type: 任务类型 ("classification" 或 "detection")
            
        Returns:
            Recommender: 推荐器实例
        """
        key = f"{task_id}_{epoch}"
        
        # Check if recommender exists in cache
        if key in self.recommenders:
            cache = self.recommenders[key]
            cache.touch()
            logger.info(f"Using cached recommender for {key} (accessed {cache.access_count} times)")
            return cache.recommender
        
        logger.info(f"Creating new recommender for {key}, task_type={task_type}")
        
        # Get available epochs
        available_epochs = get_available_epochs(training_path)
        if not available_epochs:
            raise ValueError(f"No epochs found in {training_path}")
        
        # Filter epochs up to current epoch
        epochs = [e for e in available_epochs if e <= epoch]
        if not epochs:
            raise ValueError(f"No epochs found up to epoch {epoch}")

        # Calculate period if not provided
        if period is None:
            period = len(epochs)
        else:
            period = min(period, len(epochs))
        
        if len(epochs) < 2:
            raise ValueError("Not enough epochs to compute trajectory-based recommendations.")

        logger.info(f"Using epochs: {epochs}, period: {period}")
        
        # Generate trajectory embeddings
        trajectory_embeddings = generate_trajectory_embeddings(
            training_path=training_path,
            epochs=epochs,
            task_id=task_id,
            use_cache=True
        )
        
        # Generate uncertainties based on task type
        if task_type == "detection":
            from app.services.data_generator import generate_detection_uncertainties
            uncertainties = generate_detection_uncertainties(
                training_path=training_path,
                epoch=epoch,
                task_id=task_id,
                use_cache=True
            )
        else:
            uncertainties = generate_uncertainties(
                training_path=training_path,
                epoch=epoch,
                task_id=task_id,
                use_cache=True
            )
        
        # Get number of training samples
        train_num = get_train_num(training_path)
        
        logger.info(f"Creating recommender with: train_num={train_num}, cls_num={cls_num}, period={period}")
        logger.info(f"Trajectory shape: {trajectory_embeddings.shape}, Uncertainties shape: {uncertainties.shape}")
        
        # Create recommender
        recommender = Recommender(
            trajectory_embeddings=trajectory_embeddings,
            uncertainties=uncertainties,
            train_num=train_num,
            cls_num=cls_num,
            period=period
        )
        
        # Perform clustering
        recommender.clustered()
        logger.info(f"Recommender clustered successfully")
        
        # Cache the recommender
        now = datetime.utcnow()
        self.recommenders[key] = RecommenderCache(
            recommender=recommender,
            created_at=now,
            last_accessed=now,
            access_count=1
        )
        
        return recommender
    
    def suggest_samples(
        self,
        task_id: str,
        epoch: int,
        strategy: str,
        budget: int,
        acc_idxs: np.ndarray,
        rej_idxs: np.ndarray,
        training_path: str,
        task_type: str = "classification"
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        推荐样本
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            strategy: 推荐策略 ("interest_potential", "random", "uncertainty")
            budget: 推荐数量
            acc_idxs: 已接受的样本索引
            rej_idxs: 已拒绝的样本索引
            training_path: 训练数据路径
            task_type: 任务类型 ("classification" 或 "detection")
            
        Returns:
            Tuple[np.ndarray, np.ndarray]: (推荐样本索引, 推荐分数)
        """
        logger.info(f"Suggesting {budget} samples using strategy '{strategy}' for task {task_id}, epoch {epoch}, type={task_type}")
        if strategy == "interest_potential":
            try:
                recommender = self.get_or_create_recommender(task_id, epoch, training_path, task_type=task_type)

                if len(acc_idxs) == 0 and len(rej_idxs) == 0:
                    # ????????????
                    logger.info("Using initial recommendation (no feedback)")
                    indices, scores = recommender.sample_batch_init(
                        acc_idxs, rej_idxs, budget
                    )
                else:
                    # ?????????????????????
                    logger.info(f"Using feedback-based recommendation ({len(acc_idxs)} accepted, {len(rej_idxs)} rejected)")
                    indices, scores = recommender.sample_batch(
                        acc_idxs, rej_idxs, budget
                    )
            except Exception as e:
                logger.warning(f"Interest_potential fallback to uncertainty sampling: {e}")
                indices, scores = self._uncertainty_sampling(
                    task_id, epoch, budget, acc_idxs, rej_idxs, training_path, task_type
                )
        elif strategy == "random":
            indices, scores = self._random_sampling(
                task_id, epoch, budget, acc_idxs, rej_idxs, training_path, task_type
            )
        
        elif strategy == "uncertainty":
            indices, scores = self._uncertainty_sampling(
                task_id, epoch, budget, acc_idxs, rej_idxs, training_path, task_type
            )
        
        else:
            raise ValueError(f"Unknown strategy: {strategy}")
        
        logger.info(f"Recommended {len(indices)} samples with scores: min={scores.min():.4f}, max={scores.max():.4f}, mean={scores.mean():.4f}")
        
        return indices, scores
    
    def record_feedback(
        self,
        task_id: str,
        epoch: int,
        acc_idxs: np.ndarray,
        rej_idxs: np.ndarray,
        session_id: Optional[str] = None,
        save_to_db: bool = False
    ):
        """
        记录用户反馈（带重复检查）
        
        优化：
        1. 检查重复反馈（同一样本不能同时接受和拒绝）
        2. 检查已存在的反馈（避免重复记录）
        3. 记录警告日志
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            acc_idxs: 已接受的样本索引
            rej_idxs: 已拒绝的样本索引
            session_id: 会话 ID（可选）
            save_to_db: 是否保存到数据库
        """
        key = f"{task_id}_{epoch}"
        
        if key not in self.feedback_history:
            self.feedback_history[key] = FeedbackHistory()
        
        history = self.feedback_history[key]
        
        # 检查重复反馈（同一样本不能同时接受和拒绝）
        acc_set = set(acc_idxs.tolist())
        rej_set = set(rej_idxs.tolist())
        duplicates = acc_set & rej_set
        
        if duplicates:
            logger.warning(f"Found {len(duplicates)} samples with conflicting feedback (both accept and reject): {list(duplicates)[:5]}...")
            # 移除冲突的样本（优先保留接受）
            rej_set -= duplicates
            rej_idxs = np.array(list(rej_set), dtype=np.int32)
        
        # 检查已存在的反馈
        already_accepted = acc_set & history.accepted_indices
        already_rejected = rej_set & history.rejected_indices
        
        if already_accepted:
            logger.info(f"Skipping {len(already_accepted)} already accepted samples")
            acc_set -= already_accepted
            acc_idxs = np.array(list(acc_set), dtype=np.int32)
        
        if already_rejected:
            logger.info(f"Skipping {len(already_rejected)} already rejected samples")
            rej_set -= already_rejected
            rej_idxs = np.array(list(rej_set), dtype=np.int32)
        
        # 检查状态变更（从接受变为拒绝，或反之）
        acc_to_rej = acc_set & history.rejected_indices
        rej_to_acc = rej_set & history.accepted_indices
        
        if acc_to_rej:
            logger.warning(f"Changing {len(acc_to_rej)} samples from rejected to accepted")
            # 从拒绝列表中移除
            history.rejected_indices -= acc_to_rej
        
        if rej_to_acc:
            logger.warning(f"Changing {len(rej_to_acc)} samples from accepted to rejected")
            # 从接受列表中移除
            history.accepted_indices -= rej_to_acc
        
        # 记录新的反馈
        if len(acc_idxs) > 0 or len(rej_idxs) > 0:
            history.add_feedback(acc_idxs, rej_idxs)
            logger.info(f"Recorded feedback for {key}: {len(acc_idxs)} accepted, {len(rej_idxs)} rejected")
        else:
            logger.info(f"No new feedback to record for {key}")
        
        # Save to database if requested and db_session is available
        if save_to_db and self.db_session is not None and (len(acc_idxs) > 0 or len(rej_idxs) > 0):
            self._save_feedback_to_db(
                task_id, epoch, acc_idxs, rej_idxs, session_id
            )
    
    def _save_feedback_to_db(
        self,
        task_id: str,
        epoch: int,
        acc_idxs: np.ndarray,
        rej_idxs: np.ndarray,
        session_id: Optional[str] = None
    ):
        """
        保存反馈到数据库
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            acc_idxs: 已接受的样本索引
            rej_idxs: 已拒绝的样本索引
            session_id: 会话 ID（可选）
        """
        try:
            from app.models.recommendation import FeedbackRecord
            
            # Create feedback records
            records = []
            
            for idx in acc_idxs:
                record = FeedbackRecord(
                    task_id=task_id,
                    epoch=epoch,
                    sample_index=int(idx),
                    feedback_type="accept",
                    session_id=session_id
                )
                records.append(record)
            
            for idx in rej_idxs:
                record = FeedbackRecord(
                    task_id=task_id,
                    epoch=epoch,
                    sample_index=int(idx),
                    feedback_type="reject",
                    session_id=session_id
                )
                records.append(record)
            
            # Add to database
            self.db_session.add_all(records)
            self.db_session.commit()
            
            logger.info(f"Saved {len(records)} feedback records to database")
            
        except Exception as e:
            logger.error(f"Failed to save feedback to database: {e}")
            if self.db_session:
                self.db_session.rollback()
    
    def save_recommendation_session(
        self,
        task_id: str,
        epoch: int,
        strategy: str,
        budget: int,
        suggested_indices: np.ndarray,
        scores: np.ndarray,
        session_id: Optional[str] = None
    ) -> str:
        """
        保存推荐会话到数据库
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            strategy: 推荐策略
            budget: 推荐数量
            suggested_indices: 推荐的样本索引
            scores: 推荐分数
            session_id: 会话 ID（可选，如果不提供则自动生成）
            
        Returns:
            str: 会话 ID
        """
        if session_id is None:
            session_id = str(uuid.uuid4())
        
        if self.db_session is None:
            logger.warning("No database session available, skipping save")
            return session_id
        
        try:
            from app.models.recommendation import RecommendationSession
            
            session = RecommendationSession(
                session_id=session_id,
                task_id=task_id,
                epoch=epoch,
                strategy=strategy,
                budget=budget,
                suggested_indices=suggested_indices.tolist(),
                scores=scores.tolist()
            )
            
            self.db_session.add(session)
            self.db_session.commit()
            
            logger.info(f"Saved recommendation session {session_id} to database")
            
        except Exception as e:
            logger.error(f"Failed to save recommendation session: {e}")
            if self.db_session:
                self.db_session.rollback()
        
        return session_id
    
    def get_feedback_history(
        self,
        task_id: str,
        epoch: int
    ) -> Optional[FeedbackHistory]:
        """
        获取反馈历史
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            
        Returns:
            FeedbackHistory or None
        """
        key = f"{task_id}_{epoch}"
        return self.feedback_history.get(key)
    
    def _load_uncertainty(
        self,
        training_path: str,
        epoch: int,
        task_id: str,
        task_type: str = "classification"
    ) -> np.ndarray:
        """
        加载 uncertainty 数据
        
        Args:
            training_path: 训练数据路径
            epoch: epoch 编号
            task_id: 任务 ID（用于缓存）
            task_type: 任务类型 ("classification" 或 "detection")
            
        Returns:
            np.ndarray: Uncertainty 数据
        """
        logger.info(f"Loading uncertainty data for epoch {epoch}, task_type={task_type}")
        
        # Try to load from file first
        uncertainty_path = os.path.join(
            training_path,
            "Model",
            f"Epoch_{epoch}",
            "uncertainties.npy"
        )
        
        if os.path.exists(uncertainty_path):
            uncertainty = np.load(uncertainty_path)
            logger.info(f"Loaded uncertainty from file: {uncertainty_path}")
        else:
            # Generate if not exists based on task type
            logger.info(f"Uncertainty file not found, generating...")
            if task_type == "detection":
                from app.services.data_generator import generate_detection_uncertainties
                uncertainty = generate_detection_uncertainties(
                    training_path,
                    epoch,
                    task_id=task_id,
                    use_cache=True
                )
            else:
                uncertainty = generate_uncertainties(
                    training_path,
                    epoch,
                    task_id=task_id,
                    use_cache=True
                )
        
        return uncertainty
    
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
            # The Recommender class will use the period parameter to look at the last N epochs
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
    
    def _random_sampling(
        self,
        task_id: str,
        epoch: int,
        budget: int,
        acc_idxs: np.ndarray,
        rej_idxs: np.ndarray,
        training_path: str,
        task_type: str = "classification"
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        随机采样（优化版本）
        
        优化策略:
        1. 使用缓存的样本数量，避免加载 uncertainty 数据
        2. 使用 numpy 的高效随机采样
        3. 避免不必要的数组操作
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            budget: 推荐数量
            acc_idxs: 已接受的样本索引
            rej_idxs: 已拒绝的样本索引
            training_path: 训练数据路径
            task_type: 任务类型 ("classification" 或 "detection")
            
        Returns:
            Tuple[np.ndarray, np.ndarray]: (推荐样本索引, 推荐分数)
        """
        logger.info(f"Random sampling {budget} samples (optimized), task_type={task_type}")
        
        # Get total number of samples (use cached data if available)
        key = f"{task_id}_{epoch}"
        if key in self.recommenders:
            # Use cached recommender's data
            n_samples = len(self.recommenders[key].recommender.uncertainty)
        else:
            # Load uncertainty only to get sample count
            uncertainty = self._load_uncertainty(training_path, epoch, task_id, task_type)
            n_samples = len(uncertainty)
        
        # Get already queried samples (optimized)
        if len(acc_idxs) == 0 and len(rej_idxs) == 0:
            queried = np.array([], dtype=np.int32)
        else:
            queried = np.concatenate([acc_idxs, rej_idxs])
        
        # Calculate available samples count
        n_available = n_samples - len(queried)
        
        if n_available < budget:
            logger.warning(f"Not enough available samples ({n_available} < {budget}), returning all available")
            budget = n_available
        
        if budget <= 0:
            return np.array([], dtype=np.int32), np.array([], dtype=np.float32)
        
        # Optimized random sampling
        if len(queried) == 0:
            # No queried samples, direct random choice
            selected_indices = np.random.choice(n_samples, size=budget, replace=False)
        else:
            # Use setdiff1d for efficient filtering
            all_indices = np.arange(n_samples, dtype=np.int32)
            available = np.setdiff1d(all_indices, queried)
            selected_indices = np.random.choice(available, size=budget, replace=False)
        
        # Uniform scores for random sampling
        scores = np.ones(len(selected_indices), dtype=np.float32)
        
        return selected_indices, scores
    
    def _uncertainty_sampling(
        self,
        task_id: str,
        epoch: int,
        budget: int,
        acc_idxs: np.ndarray,
        rej_idxs: np.ndarray,
        training_path: str,
        task_type: str = "classification"
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        基于不确定性的采样
        
        Args:
            task_id: 训练任务 ID
            epoch: 当前 epoch
            budget: 推荐数量
            acc_idxs: 已接受的样本索引
            rej_idxs: 已拒绝的样本索引
            training_path: 训练数据路径
            task_type: 任务类型 ("classification" 或 "detection")
            
        Returns:
            Tuple[np.ndarray, np.ndarray]: (推荐样本索引, 推荐分数)
        """
        logger.info(f"Uncertainty sampling {budget} samples, task_type={task_type}")
        
        # Load uncertainty
        uncertainty = self._load_uncertainty(training_path, epoch, task_id, task_type)
        
        # Get already queried samples
        queried = np.concatenate([acc_idxs, rej_idxs]) if len(acc_idxs) > 0 or len(rej_idxs) > 0 else np.array([])
        
        # Get available samples
        all_indices = np.arange(len(uncertainty))
        available = np.setdiff1d(all_indices, queried)
        
        # Sort by uncertainty (descending)
        available_uncertainties = uncertainty[available]
        sorted_indices = np.argsort(available_uncertainties)[::-1]
        
        # Select top budget samples
        if len(sorted_indices) < budget:
            logger.warning(f"Not enough available samples ({len(sorted_indices)} < {budget}), returning all available")
            budget = len(sorted_indices)
        
        selected_local_indices = sorted_indices[:budget]
        selected_indices = available[selected_local_indices]
        scores = uncertainty[selected_indices]
        
        return selected_indices, scores
    
    def clear_cache(self):
        """清除所有缓存"""
        self.recommenders.clear()
        self.feedback_history.clear()
        logger.info("Cleared all recommender caches and feedback history")
    
    def get_stats(self) -> dict:
        """
        获取服务统计信息
        
        Returns:
            dict: 统计信息
        """
        return {
            'recommenders_cached': len(self.recommenders),
            'feedback_sessions': len(self.feedback_history),
            'total_feedback_count': sum(
                len(fh.get_all_queried())
                for fh in self.feedback_history.values()
            )
        }


# Global service instance
_global_service: Optional[RecommendationService] = None


def get_recommendation_service() -> RecommendationService:
    """
    获取全局推荐服务实例（单例模式）
    
    Returns:
        RecommendationService: 全局服务实例
    """
    global _global_service
    
    if _global_service is None:
        _global_service = RecommendationService()
    
    return _global_service
