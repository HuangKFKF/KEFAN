"""
Data caching utilities for DeepDebugger integration
"""
import numpy as np
import logging
from typing import Optional, Tuple
from cachetools import TTLCache, LRUCache
from datetime import datetime
import threading

logger = logging.getLogger(__name__)


class DataCache:
    """
    Cache manager for trajectory and uncertainty data.
    
    Uses TTL (Time-To-Live) cache with LRU eviction policy.
    """
    
    def __init__(
        self,
        max_size: int = 10,
        ttl_seconds: int = 1800  # 30 minutes
    ):
        """
        Initialize data cache.
        
        Args:
            max_size: Maximum number of items to cache
            ttl_seconds: Time-to-live for cached items in seconds
        """
        self.trajectory_cache = TTLCache(maxsize=max_size, ttl=ttl_seconds)
        self.uncertainty_cache = TTLCache(maxsize=max_size, ttl=ttl_seconds)
        self.lock = threading.RLock()
        
        self.stats = {
            'trajectory_hits': 0,
            'trajectory_misses': 0,
            'uncertainty_hits': 0,
            'uncertainty_misses': 0
        }
        
        logger.info(f"Initialized DataCache with max_size={max_size}, ttl={ttl_seconds}s")
    
    def get_trajectory(self, task_id: str, epochs: Tuple[int, ...]) -> Optional[np.ndarray]:
        """
        Get trajectory embeddings from cache.
        
        Args:
            task_id: Training task ID
            epochs: Tuple of epoch numbers
            
        Returns:
            np.ndarray or None if not in cache
        """
        key = f"{task_id}_{'_'.join(map(str, epochs))}"
        
        with self.lock:
            if key in self.trajectory_cache:
                self.stats['trajectory_hits'] += 1
                logger.debug(f"Cache HIT for trajectory: {key}")
                return self.trajectory_cache[key]
            else:
                self.stats['trajectory_misses'] += 1
                logger.debug(f"Cache MISS for trajectory: {key}")
                return None
    
    def set_trajectory(
        self,
        task_id: str,
        epochs: Tuple[int, ...],
        data: np.ndarray
    ):
        """
        Store trajectory embeddings in cache.
        
        Args:
            task_id: Training task ID
            epochs: Tuple of epoch numbers
            data: Trajectory embeddings array
        """
        key = f"{task_id}_{'_'.join(map(str, epochs))}"
        
        with self.lock:
            self.trajectory_cache[key] = data
            logger.debug(f"Cached trajectory: {key}, shape: {data.shape}")
    
    def get_uncertainty(self, task_id: str, epoch: int) -> Optional[np.ndarray]:
        """
        Get uncertainty data from cache.
        
        Args:
            task_id: Training task ID
            epoch: Epoch number
            
        Returns:
            np.ndarray or None if not in cache
        """
        key = f"{task_id}_{epoch}"
        
        with self.lock:
            if key in self.uncertainty_cache:
                self.stats['uncertainty_hits'] += 1
                logger.debug(f"Cache HIT for uncertainty: {key}")
                return self.uncertainty_cache[key]
            else:
                self.stats['uncertainty_misses'] += 1
                logger.debug(f"Cache MISS for uncertainty: {key}")
                return None
    
    def set_uncertainty(
        self,
        task_id: str,
        epoch: int,
        data: np.ndarray
    ):
        """
        Store uncertainty data in cache.
        
        Args:
            task_id: Training task ID
            epoch: Epoch number
            data: Uncertainty array
        """
        key = f"{task_id}_{epoch}"
        
        with self.lock:
            self.uncertainty_cache[key] = data
            logger.debug(f"Cached uncertainty: {key}, shape: {data.shape}")
    
    def clear(self):
        """Clear all caches."""
        with self.lock:
            self.trajectory_cache.clear()
            self.uncertainty_cache.clear()
            logger.info("Cleared all caches")
    
    def get_stats(self) -> dict:
        """
        Get cache statistics.
        
        Returns:
            dict: Cache statistics including hit/miss counts and rates
        """
        with self.lock:
            trajectory_total = self.stats['trajectory_hits'] + self.stats['trajectory_misses']
            uncertainty_total = self.stats['uncertainty_hits'] + self.stats['uncertainty_misses']
            
            trajectory_hit_rate = (
                self.stats['trajectory_hits'] / trajectory_total
                if trajectory_total > 0 else 0.0
            )
            uncertainty_hit_rate = (
                self.stats['uncertainty_hits'] / uncertainty_total
                if uncertainty_total > 0 else 0.0
            )
            
            return {
                'trajectory': {
                    'hits': self.stats['trajectory_hits'],
                    'misses': self.stats['trajectory_misses'],
                    'total': trajectory_total,
                    'hit_rate': trajectory_hit_rate,
                    'cache_size': len(self.trajectory_cache)
                },
                'uncertainty': {
                    'hits': self.stats['uncertainty_hits'],
                    'misses': self.stats['uncertainty_misses'],
                    'total': uncertainty_total,
                    'hit_rate': uncertainty_hit_rate,
                    'cache_size': len(self.uncertainty_cache)
                }
            }
    
    def reset_stats(self):
        """Reset cache statistics."""
        with self.lock:
            self.stats = {
                'trajectory_hits': 0,
                'trajectory_misses': 0,
                'uncertainty_hits': 0,
                'uncertainty_misses': 0
            }
            logger.info("Reset cache statistics")


# Global cache instance
_global_cache: Optional[DataCache] = None
_cache_lock = threading.Lock()


def get_cache() -> DataCache:
    """
    Get the global cache instance (singleton pattern).
    
    Returns:
        DataCache: Global cache instance
    """
    global _global_cache
    
    if _global_cache is None:
        with _cache_lock:
            if _global_cache is None:
                _global_cache = DataCache()
    
    return _global_cache


def clear_cache():
    """Clear the global cache."""
    cache = get_cache()
    cache.clear()


def get_cache_stats() -> dict:
    """
    Get statistics from the global cache.
    
    Returns:
        dict: Cache statistics
    """
    cache = get_cache()
    return cache.get_stats()
