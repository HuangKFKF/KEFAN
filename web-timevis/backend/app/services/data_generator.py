"""
Data generation utilities for DeepDebugger integration
"""
import numpy as np
import os
import logging
from typing import List, Tuple, Optional
import json
import torch
import torch.nn.functional as F
from app.services.data_cache import get_cache

logger = logging.getLogger(__name__)


def generate_uncertainties(
    training_path: str,
    epoch: int,
    model_class=None,
    device: str = "cpu",
    output_path: str = None,
    use_npy_data: bool = True,
    task_id: str = None,
    use_cache: bool = True
) -> np.ndarray:
    """
    Generate uncertainty data from model predictions.
    
    Uncertainty is calculated as: 1 - max(softmax(predictions))
    
    Args:
        training_path: Path to training data directory (e.g., 'training_dynamic')
        epoch: Epoch number to load model from
        model_class: Optional model class to instantiate. If None, will try to load from Model/model.py
        device: Device to run inference on ('cpu' or 'cuda')
        output_path: Optional path to save the uncertainties
        use_npy_data: If True, use train_data.npy instead of loading raw data
        task_id: Optional task ID for caching
        use_cache: Whether to use cache (default: True)
        
    Returns:
        np.ndarray: Uncertainties with shape (n_samples,)
        
    Example:
        >>> uncertainties = generate_uncertainties('training_dynamic', epoch=3)
        >>> print(uncertainties.shape)  # (50000,)
        >>> print(uncertainties.min(), uncertainties.max())  # (0.0, 1.0)
    """
    # Try to get from cache first
    if use_cache and task_id:
        cache = get_cache()
        cached_data = cache.get_uncertainty(task_id, epoch)
        if cached_data is not None:
            logger.info(f"Loaded uncertainties from cache for task {task_id}, epoch {epoch}")
            return cached_data
    
    logger.info(f"Generating uncertainties for epoch {epoch}")
    
    epoch_dir = os.path.join(training_path, "Model", f"Epoch_{epoch}")
    train_pred_path = os.path.join(epoch_dir, "train_pred.npy")
    test_pred_path = os.path.join(epoch_dir, "test_pred.npy")

    # Prefer pre-computed logits if they are available. This keeps active learning
    # working even when the original model definition is not bundled with a dataset.
    if os.path.exists(train_pred_path):
        train_logits = np.load(train_pred_path)
        test_logits = np.load(test_pred_path) if os.path.exists(test_pred_path) else None

        # Active learning works on training samples only. Keep uncertainties aligned
        # with train_num to avoid shape mismatches in the recommender.
        predictions = train_logits
        if test_logits is not None:
            try:
                train_num = get_train_num(training_path)
            except Exception:
                train_num = None
            if train_num is not None and train_logits.shape[0] == train_num:
                logger.info("Ignoring test_pred.npy for uncertainty (train samples only).")
            else:
                logger.info("Ignoring test_pred.npy for uncertainty to match training samples.")

        logger.info(f"Loaded precomputed logits for epoch {epoch}, shape: {predictions.shape}")
        if predictions.ndim == 1:
            predictions = np.expand_dims(predictions, axis=1)
        probs = F.softmax(torch.from_numpy(predictions).float(), dim=1)
        max_probs, _ = torch.max(probs, dim=1)
        uncertainties = 1.0 - max_probs.numpy()
        logger.info(
            f"Uncertainties - min: {uncertainties.min():.4f}, "
            f"max: {uncertainties.max():.4f}, mean: {uncertainties.mean():.4f}"
        )

        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            np.save(output_path, uncertainties)
            logger.info(f"Saved uncertainties to {output_path}")

        if use_cache and task_id:
            cache = get_cache()
            cache.set_uncertainty(task_id, epoch, uncertainties)
            logger.info(f"Cached uncertainties for task {task_id}, epoch {epoch}")

        return uncertainties

    # Load model
    model_path = os.path.join(training_path, "Model", f"Epoch_{epoch}", "subject_model.pth")
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model file not found: {model_path}")
    
    # Try to load model
    if model_class is None:
        # Try to import model from Model/model.py
        try:
            import sys
            model_dir = os.path.join(training_path, "Model")
            if model_dir not in sys.path:
                sys.path.insert(0, model_dir)
            from model import resnet18
            model = resnet18()
            logger.info("Loaded model from Model/model.py")
        except Exception as e:
            logger.warning(f"Could not load model class: {e}")
            raise RuntimeError(
                "Could not load model. Please provide model_class parameter or "
                "ensure Model/model.py exists with the model definition."
            )
    else:
        model = model_class()
    
    # Load model weights
    model.load_state_dict(torch.load(model_path, map_location=device), strict=False)
    model = model.to(device)
    model.eval()
    
    logger.info("Model loaded successfully")
    
    # Load training data
    if use_npy_data:
        # Use pre-computed features from train_data.npy
        train_data_path = os.path.join(training_path, "Model", f"Epoch_{epoch}", "train_data.npy")
        if not os.path.exists(train_data_path):
            raise FileNotFoundError(f"Training data not found: {train_data_path}")
        
        train_features = np.load(train_data_path)
        n_samples = len(train_features)
        logger.info(f"Loaded {n_samples} training samples from train_data.npy, shape: {train_features.shape}")
        
        # Reshape if needed (e.g., from (N, C, 1, 1) to (N, C))
        if train_features.ndim > 2:
            original_shape = train_features.shape
            train_features = train_features.reshape(train_features.shape[0], -1)
            logger.info(f"Reshaped features from {original_shape} to {train_features.shape}")
        
        # Convert to tensor
        training_data = torch.from_numpy(train_features).float()
    else:
        # Load raw training data
        training_data_path = os.path.join(training_path, "Training_data", "training_dataset_data.pth")
        if not os.path.exists(training_data_path):
            raise FileNotFoundError(f"Training data not found: {training_data_path}")
        
        try:
            training_data = torch.load(training_data_path, map_location=device)
        except Exception as e:
            logger.error(f"Failed to load training data: {e}")
            raise
        
        n_samples = len(training_data)
        logger.info(f"Loaded {n_samples} training samples from .pth file")
    
    # Run inference in batches
    batch_size = 1000
    all_predictions = []
    
    with torch.no_grad():
        for i in range(0, n_samples, batch_size):
            batch = training_data[i:i+batch_size].to(device)
            
            # Get predictions (logits)
            if use_npy_data:
                # If using features, we need to pass through the classifier
                if hasattr(model, 'fc'):
                    outputs = model.fc(batch)
                elif hasattr(model, 'classifier'):
                    outputs = model.classifier(batch)
                else:
                    # Assume the model can handle features directly
                    outputs = model(batch)
            else:
                # If using raw data, use prediction method or forward
                if hasattr(model, 'prediction'):
                    outputs = model.prediction(batch)
                else:
                    outputs = model(batch)
            
            all_predictions.append(outputs.cpu())
            
            if (i // batch_size) % 10 == 0:
                logger.debug(f"Processed {i}/{n_samples} samples")
    
    # Concatenate all predictions
    predictions = torch.cat(all_predictions, dim=0)
    logger.info(f"Predictions shape: {predictions.shape}")
    
    # Calculate probabilities using softmax
    probs = F.softmax(predictions, dim=1)
    
    # Calculate uncertainty: 1 - max(prob)
    max_probs, _ = torch.max(probs, dim=1)
    uncertainties = 1.0 - max_probs.numpy()
    
    logger.info(f"Uncertainties - min: {uncertainties.min():.4f}, max: {uncertainties.max():.4f}, mean: {uncertainties.mean():.4f}")
    
    # Save if output path is provided
    if output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        np.save(output_path, uncertainties)
        logger.info(f"Saved uncertainties to {output_path}")
    
    # Cache the result
    if use_cache and task_id:
        cache = get_cache()
        cache.set_uncertainty(task_id, epoch, uncertainties)
        logger.info(f"Cached uncertainties for task {task_id}, epoch {epoch}")
    
    return uncertainties


def load_uncertainties(training_path: str, epoch: int = None) -> np.ndarray:
    """
    Load pre-generated uncertainties.
    
    Args:
        training_path: Path to training data directory
        epoch: Optional epoch number. If None, loads from root directory
        
    Returns:
        np.ndarray: Uncertainties with shape (n_samples,)
    """
    if epoch is not None:
        uncertainty_path = os.path.join(
            training_path, 
            "Model", 
            f"Epoch_{epoch}", 
            "uncertainties.npy"
        )
    else:
        uncertainty_path = os.path.join(training_path, "uncertainties.npy")
    
    if not os.path.exists(uncertainty_path):
        raise FileNotFoundError(
            f"Uncertainties not found: {uncertainty_path}. "
            "Please generate them first using generate_uncertainties()"
        )
    
    uncertainties = np.load(uncertainty_path)
    logger.info(f"Loaded uncertainties: shape {uncertainties.shape}")
    return uncertainties


def generate_trajectory_embeddings(
    training_path: str,
    epochs: List[int],
    output_path: str = None,
    task_id: str = None,
    use_cache: bool = True
) -> np.ndarray:
    """
    Generate trajectory embeddings by loading 2D embeddings from all epochs.
    
    Args:
        training_path: Path to training data directory (e.g., 'training_dynamic')
        epochs: List of epoch numbers to load (e.g., [1, 2, 3])
        output_path: Optional path to save the trajectory embeddings
        task_id: Optional task ID for caching
        use_cache: Whether to use cache (default: True)
        
    Returns:
        np.ndarray: Trajectory embeddings with shape (n_samples, n_epochs, 2)
        
    Example:
        >>> trajectories = generate_trajectory_embeddings(
        ...     'training_dynamic',
        ...     [1, 2, 3]
        ... )
        >>> print(trajectories.shape)  # (50000, 3, 2)
    """
    # Try to get from cache first
    if use_cache and task_id:
        cache = get_cache()
        cached_data = cache.get_trajectory(task_id, tuple(epochs))
        if cached_data is not None:
            logger.info(f"Loaded trajectory embeddings from cache for task {task_id}")
            return cached_data
    
    logger.info(f"Generating trajectory embeddings for epochs {epochs}")
    
    # Load first epoch to get number of samples
    first_epoch_path = os.path.join(
        training_path, 
        "Model", 
        f"Epoch_{epochs[0]}", 
        "embedding.npy"
    )
    
    if not os.path.exists(first_epoch_path):
        raise FileNotFoundError(f"Embedding file not found: {first_epoch_path}")
    
    first_embedding = np.load(first_epoch_path)
    n_samples = first_embedding.shape[0]
    n_epochs = len(epochs)
    
    logger.info(f"Found {n_samples} samples, loading {n_epochs} epochs")
    
    # Initialize trajectory array
    trajectories = np.zeros((n_samples, n_epochs, 2), dtype=np.float32)
    
    # Load embeddings for each epoch
    for i, epoch in enumerate(epochs):
        embedding_path = os.path.join(
            training_path,
            "Model",
            f"Epoch_{epoch}",
            "embedding.npy"
        )
        
        if not os.path.exists(embedding_path):
            logger.warning(f"Embedding file not found for epoch {epoch}: {embedding_path}")
            continue
        
        embeddings = np.load(embedding_path)
        
        # Only take training samples (first n_samples)
        trajectories[:, i, :] = embeddings[:n_samples]
        
        logger.debug(f"Loaded epoch {epoch}: shape {embeddings.shape}")
    
    # Save if output path is provided
    if output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        np.save(output_path, trajectories)
        logger.info(f"Saved trajectory embeddings to {output_path}")
    
    # Cache the result
    if use_cache and task_id:
        cache = get_cache()
        cache.set_trajectory(task_id, tuple(epochs), trajectories)
        logger.info(f"Cached trajectory embeddings for task {task_id}")
    
    logger.info(f"Generated trajectory embeddings: shape {trajectories.shape}")
    return trajectories


def get_train_num(training_path: str) -> int:
    """
    Get the number of training samples from config.
    
    Args:
        training_path: Path to training data directory
        
    Returns:
        int: Number of training samples
    """
    config_path = os.path.join(training_path, "config.json")
    
    if not os.path.exists(config_path):
        # Try to infer from first epoch embedding
        first_epoch_path = os.path.join(
            training_path,
            "Model",
            "Epoch_1",
            "embedding.npy"
        )
        if os.path.exists(first_epoch_path):
            embedding = np.load(first_epoch_path)
            return embedding.shape[0]
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    # Try different config structures
    if "TRAINING" in config and "train_num" in config["TRAINING"]:
        return config["TRAINING"]["train_num"]
    elif "TimeVis" in config and "TRAINING" in config["TimeVis"]:
        return config["TimeVis"]["TRAINING"]["train_num"]
    elif "DVI" in config and "TRAINING" in config["DVI"]:
        return config["DVI"]["TRAINING"]["train_num"]
    
    # Default fallback
    logger.warning("Could not find train_num in config, using default 50000")
    return 50000


def load_trajectory_embeddings(training_path: str) -> np.ndarray:
    """
    Load pre-generated trajectory embeddings.
    
    Args:
        training_path: Path to training data directory
        
    Returns:
        np.ndarray: Trajectory embeddings with shape (n_samples, n_epochs, 2)
    """
    trajectory_path = os.path.join(training_path, "trajectory_embeddings.npy")
    
    if not os.path.exists(trajectory_path):
        raise FileNotFoundError(
            f"Trajectory embeddings not found: {trajectory_path}. "
            "Please generate them first using generate_trajectory_embeddings()"
        )
    
    trajectories = np.load(trajectory_path)
    logger.info(f"Loaded trajectory embeddings: shape {trajectories.shape}")
    return trajectories


def get_available_epochs(training_path: str) -> List[int]:
    """
    Get list of available epochs in the training directory.
    
    Args:
        training_path: Path to training data directory
        
    Returns:
        List[int]: List of available epoch numbers
    """
    model_path = os.path.join(training_path, "Model")
    
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model directory not found: {model_path}")
    
    epochs = []
    for item in os.listdir(model_path):
        if item.startswith("Epoch_"):
            try:
                epoch_num = int(item.split("_")[1])
                # Check if embedding file exists
                embedding_path = os.path.join(model_path, item, "embedding.npy")
                if os.path.exists(embedding_path):
                    epochs.append(epoch_num)
            except (ValueError, IndexError):
                continue
    
    epochs.sort()
    logger.info(f"Found {len(epochs)} available epochs: {epochs}")
    return epochs



def generate_detection_uncertainties(
    training_path: str,
    epoch: int,
    task_id: str = None,
    use_cache: bool = True
) -> np.ndarray:
    """
    Generate uncertainty data for detection tasks.
    
    For detection tasks, uncertainty is calculated as: 1 - detection_score
    
    Args:
        training_path: Path to training data directory (e.g., 'training_dynamic_detection_real')
        epoch: Epoch number to load data from
        task_id: Optional task ID for caching
        use_cache: Whether to use cache (default: True)
        
    Returns:
        np.ndarray: Uncertainties with shape (n_instances,)
        
    Example:
        >>> uncertainties = generate_detection_uncertainties('training_dynamic_detection_real', epoch=1)
        >>> print(uncertainties.shape)  # (267,)
        >>> print(uncertainties.min(), uncertainties.max())  # (0.0, 1.0)
    """
    # Try to get from cache first
    if use_cache and task_id:
        cache = get_cache()
        cached_data = cache.get_uncertainty(task_id, epoch)
        if cached_data is not None:
            logger.info(f"Loaded detection uncertainties from cache for task {task_id}, epoch {epoch}")
            return cached_data
    
    logger.info(f"Generating detection uncertainties for epoch {epoch}")
    
    # Load detection scores
    model_path = os.path.join(training_path, "Model", f"Epoch_{epoch}")
    scores_path = os.path.join(model_path, "detection_scores.npy")
    
    if not os.path.exists(scores_path):
        raise FileNotFoundError(f"Detection scores not found: {scores_path}")
    
    scores = np.load(scores_path)
    logger.info(f"Loaded {len(scores)} detection scores")
    
    # Calculate uncertainty: 1 - detection_score
    uncertainties = 1.0 - scores
    
    logger.info(f"Detection uncertainties - min: {uncertainties.min():.4f}, max: {uncertainties.max():.4f}, mean: {uncertainties.mean():.4f}")
    
    # Cache the result
    if use_cache and task_id:
        cache = get_cache()
        cache.set_uncertainty(task_id, epoch, uncertainties)
        logger.info(f"Cached detection uncertainties for task {task_id}, epoch {epoch}")
    
    return uncertainties
