"""
Visualization data endpoints
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, List, Optional, Tuple
import logging
import json
import numpy as np
import torch
import base64
from io import BytesIO
from pathlib import Path
from app.core.paths import PROJECT_ROOT

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/{task_id}/embedding")
async def get_embedding_data(task_id: str, epoch: int = None):
    """Get embedding data for visualization"""
    try:
        # Simulate embedding data (replace with actual data loading)
        np.random.seed(42)  # For reproducible demo data
        
        n_points = 1000
        embedding_2d = np.random.randn(n_points, 2) * 2
        
        # Add some structure to make it look more realistic
        centers = np.array([[0, 0], [3, 3], [-3, 3], [0, -3]])
        labels = np.random.choice(len(centers), n_points)
        
        for i, center in enumerate(centers):
            mask = labels == i
            embedding_2d[mask] += center + np.random.randn(np.sum(mask), 2) * 0.5
        
        # Convert to list for JSON serialization
        data = {
            "task_id": task_id,
            "epoch": epoch or 1,
            "embedding": embedding_2d.tolist(),
            "labels": labels.tolist(),
            "metadata": {
                "n_points": n_points,
                "n_classes": len(centers),
                "algorithm": "TimeVis"
            }
        }
        
        return data
        
    except Exception as e:
        logger.error(f"Failed to get embedding data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{task_id}/animation")
async def get_animation_data(task_id: str):
    """Get animation data for time-travelling visualization"""
    try:
        # Simulate animation data across epochs
        epochs = [1, 2, 3]
        animation_data = []
        
        np.random.seed(42)
        n_points = 1000
        
        for epoch in epochs:
            # Simulate evolution of embedding over time
            base_embedding = np.random.randn(n_points, 2) * 2
            
            # Add epoch-specific transformation
            angle = epoch * 0.1
            rotation_matrix = np.array([
                [np.cos(angle), -np.sin(angle)],
                [np.sin(angle), np.cos(angle)]
            ])
            
            embedding = base_embedding @ rotation_matrix
            
            animation_data.append({
                "epoch": epoch,
                "embedding": embedding.tolist(),
                "timestamp": f"2024-01-01T{epoch:02d}:00:00Z"
            })
        
        return {
            "task_id": task_id,
            "animation_frames": animation_data,
            "metadata": {
                "total_epochs": len(epochs),
                "n_points": n_points
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get animation data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{task_id}/metrics")
async def get_training_metrics(task_id: str):
    """Get training metrics and statistics"""
    try:
        # Simulate training metrics
        epochs = list(range(1, 11))
        
        # Generate realistic-looking loss curves
        train_loss = [1.0 - 0.08 * i + 0.01 * np.random.randn() for i in epochs]
        val_loss = [1.0 - 0.06 * i + 0.02 * np.random.randn() for i in epochs]
        
        # Generate accuracy curves
        train_acc = [0.3 + 0.06 * i + 0.01 * np.random.randn() for i in epochs]
        val_acc = [0.3 + 0.05 * i + 0.02 * np.random.randn() for i in epochs]
        
        return {
            "task_id": task_id,
            "metrics": {
                "epochs": epochs,
                "train_loss": train_loss,
                "val_loss": val_loss,
                "train_accuracy": train_acc,
                "val_accuracy": val_acc
            },
            "summary": {
                "best_epoch": epochs[np.argmin(val_loss)],
                "best_val_loss": min(val_loss),
                "final_train_acc": train_acc[-1],
                "final_val_acc": val_acc[-1]
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get training metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{task_id}/config")
async def get_visualization_config(task_id: str):
    """Get visualization configuration"""
    try:
        return {
            "task_id": task_id,
            "config": {
                "plot_size": [800, 600],
                "point_size": 3,
                "color_scheme": "viridis",
                "animation_speed": 1000,  # ms per frame
                "show_trajectory": True,
                "show_labels": True,
                "background_color": "#ffffff"
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get visualization config: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def _resolve_dataset_path(task_id: str):
    """
    Resolve a task_id / dataset name to (viz_path, total_epochs).
    Search order:
      1. In-memory active tasks
      2. Local registry (import-local)
      3. Project root directory scan
    Returns (viz_path: str, total_epochs: int) or raises HTTPException.
    """
    from app.services.training_service import training_service
    from app.core.config import settings
    import json as _json
    project_root = PROJECT_ROOT

    # 1. Active tasks
    task_status = training_service.get_task_status(task_id)
    if task_status:
        if task_status.get("status") != "completed":
            raise HTTPException(
                status_code=400,
                detail=f"Training task is not completed. Current status: {task_status.get('status')}"
            )
        return task_status.get("training_path"), task_status.get("total_epochs", 3)

    # 2. Local registry
    registry_dir = Path(settings.UPLOAD_DIR) / "local_registry"
    registry_file = registry_dir / f"{task_id}.json"
    if registry_file.exists():
        with open(registry_file, 'r') as f:
            entry = _json.load(f)
        viz_path = entry["path"]
        available = entry.get("available_epochs", [])
        total_epochs = max(available) if available else entry.get("epoch_end", 1)
        logger.info(f"Found '{task_id}' in local registry: {viz_path}")
        return viz_path, total_epochs

    # 2b. Archive-friendly fallback
    task_path = Path(task_id)
    if task_path.suffix.lower() in {".zip", ".tar", ".gz", ".tgz"}:
        stem_path = project_root / task_path.stem
        if stem_path.exists() and (stem_path / "config.json").exists():
            with open(stem_path / "config.json", 'r') as f:
                config = _json.load(f)
            if "VISUALIZATION" in config:
                total_epochs = config.get("EPOCH_END", config["VISUALIZATION"].get("EPOCH_END", 3))
            elif "TimeVis" in config:
                total_epochs = config["TimeVis"].get("EPOCH_END", 3)
            else:
                total_epochs = config.get("EPOCH_END", 3)
            logger.info(f"Resolved archive '{task_id}' to dataset folder: {stem_path}")
            return str(stem_path), total_epochs

    # 3. Project root scan
    dataset_path = project_root / task_id
    logger.info(f"Project root: {project_root}, checking: {dataset_path}")

    if dataset_path.exists() and (dataset_path / "config.json").exists():
        with open(dataset_path / "config.json", 'r') as f:
            config = _json.load(f)
        # Support both flat and nested config formats
        if "VISUALIZATION" in config:
            total_epochs = config.get("EPOCH_END", config["VISUALIZATION"].get("EPOCH_END", 3))
        elif "TimeVis" in config:
            total_epochs = config["TimeVis"].get("EPOCH_END", 3)
        else:
            total_epochs = config.get("EPOCH_END", 3)
        return str(dataset_path), total_epochs

    # Fallback: training_dynamic
    fallback = project_root / "training_dynamic"
    if fallback.exists():
        logger.warning(f"Dataset '{task_id}' not found, falling back to training_dynamic")
        return str(fallback), 3

    raise HTTPException(status_code=404, detail=f"Dataset '{task_id}' not found")


def _build_data_url_from_pil_image(image) -> str:
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def _load_raw_dataset_sprite(viz_path: str, index: int) -> str:
    """
    Load a sample image from the original dataset when no pre-rendered sprite exists.
    Currently supports MNIST-style datasets stored locally under PROJECT_ROOT/data.
    """
    config_file = Path(viz_path) / "config.json"
    if not config_file.exists():
        raise HTTPException(status_code=404, detail="config.json not found for dataset")

    with open(config_file, "r") as f:
        config = json.load(f)

    dataset_name = str(config.get("DATASET") or config.get("TimeVis", {}).get("DATASET") or "").lower()
    if "TimeVis" in config:
        training_cfg = config["TimeVis"].get("TRAINING", {})
    else:
        training_cfg = config.get("TRAINING", {})

    train_num = int(training_cfg.get("train_num", 0) or 0)
    test_num = int(training_cfg.get("test_num", 0) or 0)

    if train_num > 0 and index >= train_num:
        split = "test"
        sample_idx = index - train_num
    else:
        split = "train"
        sample_idx = index

    def _load_mnist_like(dataset_cls, dataset_root_name: str | None = None):
        from PIL import Image

        candidate_roots = []
        if dataset_root_name:
          candidate_roots.extend([
              PROJECT_ROOT / "data",
              PROJECT_ROOT / "datasets",
              Path.home() / ".torch" / "datasets",
          ])

        last_error = None
        for root in candidate_roots:
            try:
                dataset = dataset_cls(root=str(root), train=(split == "train"), download=False)
                if sample_idx < 0 or sample_idx >= len(dataset):
                    raise HTTPException(
                        status_code=404,
                        detail=f"Sample index {index} out of range for split '{split}'"
                    )
                image = dataset.data[sample_idx]
                if hasattr(image, "numpy"):
                    image = image.numpy()
                pil_image = Image.fromarray(image, mode="L").convert("RGB")
                return _build_data_url_from_pil_image(pil_image)
            except Exception as exc:
                last_error = exc

        raise HTTPException(
            status_code=404,
            detail=(
                f"Could not load raw images for dataset '{dataset_name}'. "
                f"Place the torchvision MNIST/FashionMNIST data under PROJECT_ROOT/data "
                f"or PROJECT_ROOT/datasets. Last error: {last_error}"
            )
        )

    if dataset_name in {"mnist"}:
        from torchvision.datasets import MNIST
        return _load_mnist_like(MNIST, "mnist")
    if dataset_name in {"fmnist", "fashionmnist", "fashion-mnist"}:
        from torchvision.datasets import FashionMNIST
        # Prefer the dataset files already bundled with the project so we do not
        # depend on an external torchvision cache.
        train_path = Path(viz_path) / "Training_data" / "training_dataset_data.pth"
        test_path = Path(viz_path) / "Testing_data" / "testing_dataset_data.pth"
        if train_path.exists() and test_path.exists():
            from PIL import Image
            train_data = torch.load(train_path, map_location="cpu")
            test_data = torch.load(test_path, map_location="cpu")
            source = train_data if split == "train" else test_data
            if sample_idx < 0 or sample_idx >= len(source):
                raise HTTPException(
                    status_code=404,
                    detail=f"Sample index {index} out of range for split '{split}'"
                )
            image = source[sample_idx]
            if hasattr(image, "numpy"):
                image = image.numpy()
            if image.ndim == 3 and image.shape[0] == 1:
                image = image[0]
            if image.dtype != np.uint8:
                image = np.clip(image, 0, 1)
                image = (image * 255).astype(np.uint8)
            pil_image = Image.fromarray(image, mode="L").convert("RGB")
            return _build_data_url_from_pil_image(pil_image)

        return _load_mnist_like(FashionMNIST, "fmnist")

    raise HTTPException(
        status_code=404,
        detail=f"No raw-image fallback available for dataset '{dataset_name}'"
    )


def _epoch_has_projection(epoch_dir: Path, task_type: str = "classification") -> bool:
    if (epoch_dir / "embedding.npy").exists():
        return True
    if task_type == "detection" and (epoch_dir / "train_data.npy").exists():
        return True
    return False


@router.get("/{task_id}/available-epochs")
async def get_available_epochs(task_id: str):
    """Return the list of epochs that have projection-ready files."""
    viz_path, _ = _resolve_dataset_path(task_id)
    task_type = "classification"
    config_path = Path(viz_path) / "config.json"
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            task_type = cfg.get("TASK_TYPE", "classification")
        except Exception:
            pass
    model_dir = Path(viz_path) / "Model"
    epochs = []
    if model_dir.exists():
        for ep_dir in sorted(model_dir.iterdir()):
            if ep_dir.is_dir() and ep_dir.name.startswith("Epoch_"):
                if _epoch_has_projection(ep_dir, task_type):
                    try:
                        epochs.append(int(ep_dir.name.split("_")[1]))
                    except ValueError:
                        pass
    return {"task_id": task_id, "available_epochs": sorted(epochs)}


@router.get("/{task_id}/epoch/{epoch}")
async def get_epoch_visualization_data(task_id: str, epoch: int):
    """Get complete visualization data for a specific epoch
    
    task_id can be:
    - A training task ID (UUID)
    - A registered local dataset name (via /api/v1/datasets/import-local)
    - A dataset folder name in the project root (e.g., 'training_dynamic')
    """
    from app.services.training_service import training_service
    from pathlib import Path
    import base64
    
    try:
        viz_path, total_epochs = _resolve_dataset_path(task_id)

        # Determine task type from config
        config_file = Path(viz_path) / "config.json"
        task_type = "classification"  # default
        if config_file.exists():
            with open(config_file, 'r') as f:
                config = json.load(f)
                task_type = config.get("TASK_TYPE", "classification")
        
        # Load only the requested epoch to avoid heavy full-epoch loading.
        if task_type == "detection":
            results = training_service._load_detection_results(viz_path, total_epochs, selected_epoch=epoch)
        else:
            results = training_service._load_training_results_manual(viz_path, total_epochs, selected_epoch=epoch)
        
        # Find the epoch index
        if epoch not in results["epochs"]:
            raise HTTPException(
                status_code=404,
                detail=f"Epoch {epoch} not found. Available epochs: {results['epochs']}"
            )
        
        epoch_idx = results["epochs"].index(epoch)
        
        # Prepare response data
        response_data = {
            "task_id": task_id,
            "epoch": epoch,
            "task_type": task_type,  # Add task type
            "total_epochs": total_epochs,
            "embedding_2d": results["embeddings"][epoch_idx] if epoch_idx < len(results["embeddings"]) else [],
            "background_image": results["background_images"][epoch_idx] if epoch_idx < len(results["background_images"]) else "",
            "grid": results["scales"][epoch_idx] if epoch_idx < len(results["scales"]) else [],
            "labels": results["labels"][epoch_idx] if epoch_idx < len(results["labels"]) else [],
            "label_colors": results["label_colors"][epoch_idx] if epoch_idx < len(results["label_colors"]) else [],
        }
        
        # Add task-specific fields
        if task_type == "detection":
            # Detection-specific fields
            response_data.update({
                "bounding_boxes": results.get("bounding_boxes", [[]])[epoch_idx] if epoch_idx < len(results.get("bounding_boxes", [])) else [],
                "detection_scores": results.get("detection_scores", [[]])[epoch_idx] if epoch_idx < len(results.get("detection_scores", [])) else [],
                "image_ids": results.get("image_ids", [[]])[epoch_idx] if epoch_idx < len(results.get("image_ids", [])) else [],
                "matched_ious": results.get("matched_ious", [[]])[epoch_idx] if epoch_idx < len(results.get("matched_ious", [])) else [],
                "matched_pred_labels": results.get("matched_pred_labels", [[]])[epoch_idx] if epoch_idx < len(results.get("matched_pred_labels", [])) else [],
                "detection_status": results.get("detection_status", [[]])[epoch_idx] if epoch_idx < len(results.get("detection_status", [])) else [],
                "background_flip_y": results.get("background_flip_y", [True])[epoch_idx] if epoch_idx < len(results.get("background_flip_y", [])) else True,
                "background_source": results.get("background_source", [""])[epoch_idx] if epoch_idx < len(results.get("background_source", [])) else "",
                "num_instances": len(results["embeddings"][epoch_idx]) if epoch_idx < len(results["embeddings"]) else 0
            })
        else:
            # Classification-specific fields
            response_data.update({
                "predictions": results.get("predictions", [[]])[epoch_idx] if epoch_idx < len(results.get("predictions", [])) else [],
                "model_path": results.get("model_paths", [""])[epoch_idx] if epoch_idx < len(results.get("model_paths", [])) else ""
            })
        
        # Add accuracy information from config
        eval_path = Path(viz_path) / "Model" / "evaluation_timevis.json"
        if eval_path.exists():
            with open(eval_path, 'r') as f:
                eval_data = json.load(f)
                response_data["train_accuracy"] = eval_data.get("train_acc", {}).get(str(epoch), 0.0)
                response_data["test_accuracy"] = eval_data.get("test_acc", {}).get(str(epoch), 0.0)
        else:
            response_data["train_accuracy"] = 0.0
            response_data["test_accuracy"] = 0.0
        
        # Add class names from config (support both flat and nested config formats)
        config_file = Path(viz_path) / "config.json"
        if config_file.exists():
            with open(config_file, 'r') as f:
                config = json.load(f)
            # Flat format (training_fmnist): top-level CLASSES, TRAINING
            # Nested format (training_dynamic): TimeVis.CLASSES, TimeVis.TRAINING
            if "CLASSES" in config:
                response_data["classes"] = config.get("CLASSES", [])
                training_cfg = config.get("TRAINING", {})
            elif "TimeVis" in config:
                tv = config["TimeVis"]
                response_data["classes"] = tv.get("CLASSES", [])
                training_cfg = tv.get("TRAINING", {})
            else:
                response_data["classes"] = []
                training_cfg = {}
            response_data["train_num"] = training_cfg.get("train_num", 0)
            response_data["test_num"] = training_cfg.get("test_num", 0)
        
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get epoch visualization data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{task_id}/sprite/{index}")
async def get_sprite_image(task_id: str, index: int):
    """Get sprite image for a specific data point"""
    from app.core.database import SessionLocal
    from app.models.training_task import TrainingTask
    from app.services.training_service import training_service
    from pathlib import Path
    import base64
    
    try:
        # First try to get from active tasks (in-memory)
        task_status = training_service.get_task_status(task_id)
        
        if task_status:
            viz_path = task_status.get("training_path")
        else:
            # Try database
            db = SessionLocal()
            try:
                task = db.query(TrainingTask).filter(TrainingTask.task_id == task_id).first()
                
                if not task:
                    # If not in database, try using the task_id as a local dataset folder first.
                    project_root = PROJECT_ROOT
                    dataset_path = project_root / task_id
                    if dataset_path.exists() and (dataset_path / "config.json").exists():
                        viz_path = str(dataset_path)
                    else:
                        # Fall back to the default training_dynamic folder for legacy tasks.
                        viz_path = str(project_root / "training_dynamic")
                        if not Path(viz_path).exists():
                            raise HTTPException(status_code=404, detail="Training task not found and default training_dynamic not found")
                else:
                    viz_path = task.visualization_path or task.result_path
            finally:
                db.close()
        
        if not viz_path:
            raise HTTPException(status_code=404, detail="Visualization path not found")
        
        # Convert WSL path to Windows path if needed
        if viz_path.startswith('/mnt/'):
            # Convert /mnt/d/... to D:/...
            drive_letter = viz_path[5].upper()  # Get drive letter from /mnt/X/
            viz_path = f"{drive_letter}:/{viz_path[7:]}"
            viz_path = viz_path.replace("/", "\\")
            logger.info(f"Converted WSL path to Windows path: {viz_path}")
        
        # Construct sprite image path
        sprite_path = Path(viz_path) / "sprites" / f"{index}.png"
        
        if not sprite_path.exists():
            return {"imgUrl": _load_raw_dataset_sprite(viz_path, index)}
        
        # Read and encode image
        with open(sprite_path, 'rb') as img_f:
            img_stream = img_f.read()
            img_base64 = base64.b64encode(img_stream).decode()
        
        return {"imgUrl": 'data:image/png;base64,' + img_base64}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get sprite image: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))



@router.get("/{task_id}/image/{image_id}")
async def get_detection_image(
    task_id: str,
    image_id: int,
    epoch: Optional[int] = Query(default=None),
    instance_index: Optional[int] = Query(default=None),
    draw_boxes: bool = Query(default=True)
):
    """Get detection image; optionally draw predicted boxes for a specific epoch."""
    import base64
    from PIL import Image, ImageDraw

    def _resolve_image_path(viz_root: Path, img_id: int) -> Path:
        model_index_file = viz_root / "Model" / "instance_index.json"
        image_name = None
        if model_index_file.exists():
            try:
                with open(model_index_file, "r", encoding="utf-8") as f:
                    instance_index_data = json.load(f)
                for item in instance_index_data:
                    if int(item.get("image_id", -1)) == int(img_id):
                        image_name = item.get("image_name")
                        if image_name:
                            break
            except Exception as e:
                logger.warning(f"Failed to read instance_index.json: {e}")

        candidates: List[Path] = []
        if image_name:
            candidates.extend([
                viz_root / "images" / image_name,
                viz_root / "images" / "train" / image_name,
                viz_root / "images" / "val" / image_name,
            ])
        candidates.extend([
            viz_root / "images" / f"{img_id}.jpg",
            viz_root / "images" / f"{img_id}.jpeg",
            viz_root / "images" / f"{img_id}.png",
        ])

        for p in candidates:
            if p.exists():
                return p

        images_root = viz_root / "images"
        if images_root.exists():
            for ext in ("*.jpg", "*.jpeg", "*.png"):
                for p in images_root.rglob(ext):
                    if p.stem == str(img_id):
                        return p
        raise HTTPException(status_code=404, detail=f"Image {img_id} not found")

    try:
        viz_path, _ = _resolve_dataset_path(task_id)
        viz_root = Path(viz_path)
        image_path = _resolve_image_path(viz_root, image_id)

        img = Image.open(image_path).convert("RGB")
        width, height = img.size
        overlay_count = 0

        if draw_boxes and epoch is not None:
            epoch_dir = viz_root / "Model" / f"Epoch_{epoch}"
            boxes_path = epoch_dir / "bounding_boxes.npy"
            image_ids_path = epoch_dir / "image_ids.npy"
            scores_path = epoch_dir / "detection_scores.npy"
            labels_path = epoch_dir / "instance_labels.npy"
            pred_labels_path = epoch_dir / "matched_pred_labels.npy"

            if boxes_path.exists() and image_ids_path.exists():
                boxes = np.load(boxes_path)
                image_ids = np.load(image_ids_path)
                scores = np.load(scores_path) if scores_path.exists() else np.zeros(len(image_ids), dtype=np.float32)
                labels = np.load(labels_path) if labels_path.exists() else np.zeros(len(image_ids), dtype=np.int64)
                pred_labels = np.load(pred_labels_path) if pred_labels_path.exists() else labels

                classes: List[str] = []
                cfg_path = viz_root / "config.json"
                if cfg_path.exists():
                    try:
                        with open(cfg_path, "r", encoding="utf-8") as f:
                            cfg = json.load(f)
                        classes = cfg.get("CLASSES", []) or []
                    except Exception:
                        classes = []

                draw = ImageDraw.Draw(img)
                selected_idx = int(instance_index) if instance_index is not None else None
                for idx in np.where(image_ids == image_id)[0]:
                    x1, y1, x2, y2 = [float(v) for v in boxes[idx]]
                    is_selected = selected_idx is not None and int(idx) == selected_idx
                    color = (235, 64, 52) if is_selected else (52, 152, 219)
                    width_px = 4 if is_selected else 2
                    draw.rectangle([x1, y1, x2, y2], outline=color, width=width_px)

                    pred_id = int(pred_labels[idx]) if idx < len(pred_labels) else int(labels[idx])
                    score = float(scores[idx]) if idx < len(scores) else 0.0
                    if classes and 0 <= pred_id < len(classes):
                        label_text = f"{classes[pred_id]} {score:.2f}"
                    else:
                        label_text = f"{pred_id} {score:.2f}"
                    text_y = max(0.0, y1 - 12.0)
                    draw.text((x1, text_y), label_text, fill=color)
                    overlay_count += 1

        buffer = BytesIO()
        img_format = "jpeg" if image_path.suffix.lower() in [".jpg", ".jpeg"] else "png"
        save_fmt = "JPEG" if img_format == "jpeg" else "PNG"
        img.save(buffer, format=save_fmt)
        img_base64 = base64.b64encode(buffer.getvalue()).decode()

        return {
            "image_url": f"data:image/{img_format};base64,{img_base64}",
            "width": width,
            "height": height,
            "format": img_format,
            "overlay_boxes": overlay_count
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get detection image: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{task_id}/core-metrics")
async def get_core_metrics(task_id: str, epoch: Optional[int] = Query(default=None)):
    """Return normalized epoch metrics for the metric panel."""
    from app.services.training_service import training_service

    def _first_numeric(value: Any) -> Optional[float]:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, dict):
            for k in sorted(value.keys(), key=lambda x: str(x)):
                maybe = _first_numeric(value[k])
                if maybe is not None:
                    return maybe
        return None

    def _pick_epoch_value(metric_dict: Any, target_epoch: Optional[int]) -> Optional[float]:
        if metric_dict is None:
            return None
        if isinstance(metric_dict, (int, float)):
            return float(metric_dict)
        if not isinstance(metric_dict, dict) or len(metric_dict) == 0:
            return None

        if target_epoch is not None:
            key = str(target_epoch)
            if key in metric_dict:
                return _first_numeric(metric_dict[key])

        epoch_like = []
        for k in metric_dict.keys():
            try:
                epoch_like.append((int(k), k))
            except Exception:
                continue
        if epoch_like:
            _, latest_key = sorted(epoch_like, key=lambda x: x[0])[-1]
            return _first_numeric(metric_dict[latest_key])
        return _first_numeric(metric_dict)

    def _compute_prf(y_true: np.ndarray, y_pred: np.ndarray) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float]]:
        if y_true.size == 0 or y_pred.size == 0 or y_true.shape[0] != y_pred.shape[0]:
            return None, None, None, None

        accuracy = float(np.mean(y_true == y_pred))
        classes = np.unique(np.concatenate([y_true, y_pred]))
        if classes.size == 0:
            return accuracy, None, None, None

        p_list: List[float] = []
        r_list: List[float] = []
        f1_list: List[float] = []
        for cls in classes:
            tp = np.sum((y_pred == cls) & (y_true == cls))
            fp = np.sum((y_pred == cls) & (y_true != cls))
            fn = np.sum((y_pred != cls) & (y_true == cls))

            p = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
            r = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
            f1 = float(2 * p * r / (p + r)) if (p + r) > 0 else 0.0

            p_list.append(p)
            r_list.append(r)
            f1_list.append(f1)

        return accuracy, float(np.mean(p_list)), float(np.mean(r_list)), float(np.mean(f1_list))

    def _compute_map_like(ious: np.ndarray) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        if ious.size == 0:
            return None, None, None
        valid = ious[np.isfinite(ious)]
        if valid.size == 0:
            return None, None, None
        map50 = float(np.mean(valid >= 0.5))
        thresholds = np.arange(0.5, 1.0, 0.05)
        map5095 = float(np.mean([np.mean(valid >= t) for t in thresholds]))
        mean_iou = float(np.mean(valid))
        return map50, map5095, mean_iou

    viz_path, total_epochs = _resolve_dataset_path(task_id)
    viz_root = Path(viz_path)
    model_dir = viz_root / "Model"

    task_type = "classification"
    config_path = viz_root / "config.json"
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            task_type = cfg.get("TASK_TYPE", "classification")
        except Exception:
            pass

    raw_bundles: Dict[str, Any] = {}
    for fname in [
        "classification_baseline_metrics.json",
        "detection_baseline_metrics.json",
        "detection_metrics.json",
        "core_metrics_full.json",
        "core_metrics_with_boundary.json",
        "core_metrics.json",
        "proxy_eval.json",
        "evaluation_timevis.json",
        "subject_model_eval.json",
        "results.json",
    ]:
        fpath = model_dir / fname
        if fpath.exists():
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    raw_bundles[fname] = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read {fpath}: {e}")

    merged: Dict[str, Any] = {}
    for _, payload in raw_bundles.items():
        if isinstance(payload, dict):
            merged.update(payload)

    metric_epoch = epoch
    if metric_epoch is None:
        model_dir_epochs = []
        if model_dir.exists():
            for ep_dir in model_dir.iterdir():
                if ep_dir.is_dir() and ep_dir.name.startswith("Epoch_") and _epoch_has_projection(ep_dir, task_type):
                    try:
                        model_dir_epochs.append(int(ep_dir.name.split("_")[1]))
                    except Exception:
                        pass
        if model_dir_epochs:
            metric_epoch = sorted(model_dir_epochs)[-1]
        elif total_epochs:
            metric_epoch = int(total_epochs)

    train_acc = _pick_epoch_value(merged.get("train_acc"), metric_epoch)
    test_acc = _pick_epoch_value(merged.get("test_acc"), metric_epoch)
    if train_acc is None:
        train_acc = _pick_epoch_value(merged.get("ppr_train"), metric_epoch)
    if test_acc is None:
        test_acc = _pick_epoch_value(merged.get("ppr_test"), metric_epoch)

    train_loss = (
        _pick_epoch_value(merged.get("train_loss"), metric_epoch)
        or _pick_epoch_value(merged.get("loss_train"), metric_epoch)
        or _pick_epoch_value(merged.get("loss"), metric_epoch)
    )
    test_loss = (
        _pick_epoch_value(merged.get("test_loss"), metric_epoch)
        or _pick_epoch_value(merged.get("loss_test"), metric_epoch)
    )

    precision = _pick_epoch_value(merged.get("precision"), metric_epoch)
    recall = _pick_epoch_value(merged.get("recall"), metric_epoch)
    f1 = _pick_epoch_value(merged.get("f1"), metric_epoch)
    map50 = (
        _pick_epoch_value(merged.get("mAP50"), metric_epoch)
        or _pick_epoch_value(merged.get("map50"), metric_epoch)
    )
    map50_95 = (
        _pick_epoch_value(merged.get("mAP50-95"), metric_epoch)
        or _pick_epoch_value(merged.get("map50_95"), metric_epoch)
        or _pick_epoch_value(merged.get("map"), metric_epoch)
    )
    mean_iou = _pick_epoch_value(merged.get("mean_iou"), metric_epoch)

    baseline_payload = raw_bundles.get("classification_baseline_metrics.json")
    if isinstance(baseline_payload, dict):
        per_epoch = baseline_payload.get("per_epoch", {})
        if isinstance(per_epoch, dict):
            ep_key = str(metric_epoch) if metric_epoch is not None else None
            epoch_blob = per_epoch.get(ep_key) if ep_key is not None else None
            if isinstance(epoch_blob, dict):
                train_blob = epoch_blob.get("train", {})
                test_blob = epoch_blob.get("test", {})
                if isinstance(train_blob, dict):
                    train_acc = _first_numeric(train_blob.get("accuracy")) if train_blob.get("accuracy") is not None else train_acc
                    train_loss = _first_numeric(train_blob.get("loss")) if train_blob.get("loss") is not None else train_loss
                if isinstance(test_blob, dict):
                    test_acc = _first_numeric(test_blob.get("accuracy")) if test_blob.get("accuracy") is not None else test_acc
                    test_loss = _first_numeric(test_blob.get("loss")) if test_blob.get("loss") is not None else test_loss
                    precision = _first_numeric(test_blob.get("precision_macro")) if test_blob.get("precision_macro") is not None else precision
                    recall = _first_numeric(test_blob.get("recall_macro")) if test_blob.get("recall_macro") is not None else recall
                    f1 = _first_numeric(test_blob.get("f1_macro")) if test_blob.get("f1_macro") is not None else f1

    if metric_epoch is not None:
        if task_type == "detection":
            try:
                epoch_dir = model_dir / f"Epoch_{metric_epoch}"
                gt_path = epoch_dir / "instance_labels.npy"
                pred_path = epoch_dir / "matched_pred_labels.npy"
                iou_path = epoch_dir / "matched_ious.npy"

                if gt_path.exists():
                    y_true = np.load(gt_path)
                    y_pred = np.load(pred_path) if pred_path.exists() else y_true
                    ious = np.load(iou_path) if iou_path.exists() else np.ones_like(y_true, dtype=np.float32)
                    valid_len = min(len(y_true), len(y_pred), len(ious))
                    y_true = y_true[:valid_len]
                    y_pred = y_pred[:valid_len]
                    ious = ious[:valid_len]

                    matched = y_pred >= 0
                    correct = matched & (y_pred == y_true) & (ious >= 0.5)
                    matched_count = int(np.sum(matched))
                    correct_count = int(np.sum(correct))
                    gt_count = int(len(y_true))

                    p_det = float(correct_count / matched_count) if matched_count > 0 else 0.0
                    r_det = float(correct_count / gt_count) if gt_count > 0 else 0.0
                    f1_det = float(2 * p_det * r_det / (p_det + r_det)) if (p_det + r_det) > 0 else 0.0
                    acc_det = float(np.mean(correct)) if gt_count > 0 else None

                    if test_acc is None and acc_det is not None:
                        test_acc = acc_det
                    if precision is None:
                        precision = p_det
                    if recall is None:
                        recall = r_det
                    if f1 is None:
                        f1 = f1_det

                    if map50 is None:
                        map50 = float(np.mean(correct)) if gt_count > 0 else None
                    if map50_95 is None and gt_count > 0:
                        thresholds = np.arange(0.5, 1.0, 0.05)
                        map50_95 = float(np.mean([
                            np.mean(matched & (y_pred == y_true) & (ious >= t))
                            for t in thresholds
                        ]))

                if iou_path.exists():
                    m50, m5095, miou = _compute_map_like(np.load(iou_path))
                    if map50 is None:
                        map50 = m50
                    if map50_95 is None:
                        map50_95 = m5095
                    if mean_iou is None:
                        mean_iou = miou
            except Exception as e:
                logger.warning(f"Failed to compute detection metrics for {task_id} epoch {metric_epoch}: {e}")
        elif precision is None or recall is None or f1 is None or test_acc is None:
            try:
                results = training_service._load_training_results_manual(viz_path, total_epochs, selected_epoch=metric_epoch)
                if results.get("epochs"):
                    idx = results["epochs"].index(metric_epoch)
                    labels = np.array(results.get("labels", [[]])[idx])
                    preds = np.array(results.get("predictions", [[]])[idx])
                    acc_all, p_all, r_all, f1_all = _compute_prf(labels, preds)
                    if test_acc is None and acc_all is not None:
                        test_acc = acc_all
                    if precision is None:
                        precision = p_all
                    if recall is None:
                        recall = r_all
                    if f1 is None:
                        f1 = f1_all
            except Exception as e:
                logger.warning(f"Failed to compute PRF for {task_id} epoch {metric_epoch}: {e}")

    normalized_metrics = {
        "epoch": metric_epoch,
        "accuracy": test_acc if test_acc is not None else train_acc,
        "train_accuracy": train_acc,
        "test_accuracy": test_acc,
        "loss": test_loss if test_loss is not None else train_loss,
        "train_loss": train_loss,
        "test_loss": test_loss,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "map50": map50,
        "map50_95": map50_95,
        "mean_iou": mean_iou,
    }

    return {
        "task_id": task_id,
        "epoch": metric_epoch,
        "task_type": task_type,
        "metrics": normalized_metrics,
        "raw_metrics": raw_bundles
    }
