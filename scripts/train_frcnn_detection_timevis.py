"""
Faster R-CNN 检测 + TimeVis 可视化前端

目标：
  1. 先正常连续训练 Faster R-CNN
  2. 每个 epoch 保存一个连续训练 checkpoint
  3. 用 GT 标注框 + RoI Align 提取实例级特征，保存为与现有检测版 TimeVis 完全兼容的：
       Model/Epoch_x/train_data.npy
       Model/Epoch_x/instance_labels.npy
       Model/Epoch_x/detection_scores.npy
       Model/Epoch_x/bounding_boxes.npy
       Model/Epoch_x/image_ids.npy
  4. 直接复用 train_yolo_detection_timevis.py 的 Phase 2 训练/渲染逻辑
"""

from __future__ import annotations

import argparse
import gc
import json
import logging
import shutil
import sys
from contextlib import redirect_stdout
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch
import yaml
from PIL import Image
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval
from torch.utils.data import DataLoader, Dataset
from torchvision.models.detection import fasterrcnn_resnet50_fpn
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torchvision.transforms.functional import to_tensor


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    from Vis.detection.feature_extractor import DetectionFeatureExtractor
except ModuleNotFoundError:
    try:
        from detection.feature_extractor import DetectionFeatureExtractor
    except ModuleNotFoundError:
        from feature_extractor import DetectionFeatureExtractor

try:
    from scripts.train_yolo_detection_timevis import YOLODetectionTimeVisTrainer
except ModuleNotFoundError:
    from train_yolo_detection_timevis import YOLODetectionTimeVisTrainer


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

DETECTION_STATUS_CORRECT = 0
DETECTION_STATUS_MISCLASSIFIED = 1
DETECTION_STATUS_LOW_IOU = 2
DETECTION_STATUS_MISSED = 3


def collate_fn(batch):
    return tuple(zip(*batch))


def _load_dataset_yaml(data_dir: Path) -> Dict:
    yaml_path = data_dir / "dataset.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"Missing dataset.yaml under {data_dir}")
    with open(yaml_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _normalize_class_names(names_field) -> List[str]:
    if isinstance(names_field, dict):
        return [str(names_field[k]) for k in sorted(names_field.keys(), key=lambda x: int(x))]
    if isinstance(names_field, (list, tuple)):
        return [str(x) for x in names_field]
    raise ValueError(f"Unsupported dataset.yaml names field: {type(names_field)!r}")


def _box_iou_np(box: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    if boxes.size == 0:
        return np.zeros((0,), dtype=np.float32)
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])
    inter = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    area1 = max(0.0, float(box[2] - box[0])) * max(0.0, float(box[3] - box[1]))
    area2 = np.maximum(0.0, boxes[:, 2] - boxes[:, 0]) * np.maximum(0.0, boxes[:, 3] - boxes[:, 1])
    union = area1 + area2 - inter
    return inter / np.clip(union, 1e-6, None)


def _shrink_boxes_xyxy(boxes: torch.Tensor, shrink: float) -> torch.Tensor:
    if shrink >= 0.999999:
        return boxes.clone()
    centers = (boxes[:, :2] + boxes[:, 2:]) * 0.5
    half_sizes = (boxes[:, 2:] - boxes[:, :2]) * 0.5 * shrink
    shrunk = torch.cat([centers - half_sizes, centers + half_sizes], dim=1)
    shrunk[:, 2] = torch.maximum(shrunk[:, 2], shrunk[:, 0] + 1e-3)
    shrunk[:, 3] = torch.maximum(shrunk[:, 3], shrunk[:, 1] + 1e-3)
    return shrunk


@dataclass
class SampleRecord:
    image_path: Path
    label_path: Path


class YoloTxtDetectionDataset(Dataset):
    IMG_EXTS = (".jpg", ".jpeg", ".png", ".bmp")

    def __init__(self, images_dir: Path, labels_dir: Path):
        self.images_dir = images_dir
        self.labels_dir = labels_dir
        self.samples = self._discover_samples()
        if not self.samples:
            raise FileNotFoundError(f"No images found under {images_dir}")

    def _discover_samples(self) -> List[SampleRecord]:
        image_paths = sorted(
            [p for p in self.images_dir.iterdir() if p.suffix.lower() in self.IMG_EXTS]
        )
        samples = []
        for image_path in image_paths:
            samples.append(
                SampleRecord(
                    image_path=image_path,
                    label_path=self.labels_dir / f"{image_path.stem}.txt",
                )
            )
        return samples

    def __len__(self) -> int:
        return len(self.samples)

    def _load_target(self, index: int, width: int, height: int) -> Dict[str, torch.Tensor]:
        sample = self.samples[index]
        boxes: List[List[float]] = []
        labels: List[int] = []
        if sample.label_path.exists():
            with open(sample.label_path, "r", encoding="utf-8") as f:
                for raw_line in f:
                    parts = raw_line.strip().split()
                    if len(parts) != 5:
                        continue
                    cls_id, xc, yc, bw, bh = parts
                    cls_id = int(float(cls_id))
                    xc = float(xc) * width
                    yc = float(yc) * height
                    bw = float(bw) * width
                    bh = float(bh) * height
                    x1 = max(0.0, xc - bw / 2.0)
                    y1 = max(0.0, yc - bh / 2.0)
                    x2 = min(float(width), xc + bw / 2.0)
                    y2 = min(float(height), yc + bh / 2.0)
                    if x2 <= x1 or y2 <= y1:
                        continue
                    boxes.append([x1, y1, x2, y2])
                    labels.append(cls_id + 1)  # torchvision Faster R-CNN uses background=0

        return {
            "boxes": torch.as_tensor(boxes, dtype=torch.float32).reshape(-1, 4),
            "labels": torch.as_tensor(labels, dtype=torch.int64),
        }

    def __getitem__(self, index: int):
        sample = self.samples[index]
        image = Image.open(sample.image_path).convert("RGB")
        width, height = image.size
        image_tensor = to_tensor(image)
        target = self._load_target(index, width, height)
        return image_tensor, target, index

    def build_instance_index(self) -> List[Dict]:
        instances: List[Dict] = []
        for idx, sample in enumerate(self.samples):
            image = Image.open(sample.image_path)
            width, height = image.size
            target = self._load_target(idx, width, height)
            boxes = target["boxes"].numpy()
            labels = target["labels"].numpy()
            for j in range(len(labels)):
                instances.append(
                    {
                        "instance_id": f"{sample.image_path.stem}_{j}",
                        "image_id": idx,
                        "image_name": sample.image_path.name,
                        "class_id": int(labels[j] - 1),
                        "box_xyxy": boxes[j].tolist(),
                    }
                )
        return instances


class FasterRCNNDetectionTimeVisTrainer:
    def __init__(
        self,
        data_dir: str,
        epochs: int = 40,
        device: str = "cuda",
        batch_size: int = 2,
        lr: float = 0.001,
        weight_decay: float = 5e-4,
        momentum: float = 0.9,
        lr_step_size: int = 15,
        lr_gamma: float = 0.2,
        eval_every: int = 1,
        freeze_backbone_epochs: int = 5,
        score_threshold: float = 0.25,
        frcnn_pretrained: bool = False,
        resume_frcnn_training: bool = False,
        reuse_frcnn_checkpoints: bool = False,
        render_only: bool = False,
        no_background: bool = False,
        diagnose_projections: bool = False,
        roi_shrink: float = 1.0,
        undetected_origin: bool = False,
        experiment_tag: str = "",
        force_reextract: bool = False,
        vis_n_neighbors: Optional[int] = None,
        vis_s_n_epochs: Optional[int] = None,
        vis_t_n_epochs: Optional[int] = None,
        vis_max_epoch: Optional[int] = None,
        vis_patient: Optional[int] = None,
        vis_resolution: Optional[int] = None,
        semantic_lambda: Optional[float] = None,
        semantic_edge_label_boost: Optional[float] = None,
        semantic_edge_status_boost: Optional[float] = None,
        bg_white_margin_threshold: Optional[float] = None,
        bg_white_color_scale: Optional[float] = None,
        bg_white_diff_scale: Optional[float] = None,
        balanced_render_max_per_class: Optional[int] = None,
    ):
        self.data_dir = Path(data_dir)
        self.epochs = int(epochs)
        self.device = device
        self.batch_size = int(batch_size)
        self.lr = float(lr)
        self.weight_decay = float(weight_decay)
        self.momentum = float(momentum)
        self.lr_step_size = int(lr_step_size)
        self.lr_gamma = float(lr_gamma)
        self.eval_every = max(1, int(eval_every))
        self.freeze_backbone_epochs = max(0, int(freeze_backbone_epochs))
        self.score_threshold = float(score_threshold)
        self.frcnn_pretrained = bool(frcnn_pretrained)
        self.resume_frcnn_training = bool(resume_frcnn_training)
        self.reuse_frcnn_checkpoints = bool(reuse_frcnn_checkpoints)
        self.render_only = bool(render_only)
        self.no_background = bool(no_background)
        self.diagnose_projections = bool(diagnose_projections)
        self.roi_shrink = float(roi_shrink)
        self.undetected_origin = bool(undetected_origin)
        self.experiment_tag = experiment_tag
        self.force_reextract = bool(force_reextract)
        self.vis_n_neighbors = None if vis_n_neighbors is None else int(vis_n_neighbors)
        self.vis_s_n_epochs = None if vis_s_n_epochs is None else int(vis_s_n_epochs)
        self.vis_t_n_epochs = None if vis_t_n_epochs is None else int(vis_t_n_epochs)
        self.vis_max_epoch = None if vis_max_epoch is None else int(vis_max_epoch)
        self.vis_patient = None if vis_patient is None else int(vis_patient)
        self.vis_resolution = None if vis_resolution is None else int(vis_resolution)
        self.semantic_lambda = None if semantic_lambda is None else float(semantic_lambda)
        self.semantic_edge_label_boost = None if semantic_edge_label_boost is None else float(semantic_edge_label_boost)
        self.semantic_edge_status_boost = None if semantic_edge_status_boost is None else float(semantic_edge_status_boost)
        self.bg_white_margin_threshold = None if bg_white_margin_threshold is None else float(bg_white_margin_threshold)
        self.bg_white_color_scale = None if bg_white_color_scale is None else float(bg_white_color_scale)
        self.bg_white_diff_scale = None if bg_white_diff_scale is None else float(bg_white_diff_scale)
        self.balanced_render_max_per_class = None if balanced_render_max_per_class is None else int(balanced_render_max_per_class)

        dataset_cfg = _load_dataset_yaml(self.data_dir)
        self.classes = _normalize_class_names(dataset_cfg["names"])
        self.num_classes = len(self.classes)
        self.num_model_classes = self.num_classes + 1

        self.train_dataset = YoloTxtDetectionDataset(
            self.data_dir / "images" / "train",
            self.data_dir / "labels" / "train",
        )
        self.val_dataset = YoloTxtDetectionDataset(
            self.data_dir / "images" / "val",
            self.data_dir / "labels" / "val",
        )
        self.train_loader = DataLoader(
            self.train_dataset,
            batch_size=self.batch_size,
            shuffle=True,
            collate_fn=collate_fn,
            num_workers=0,
        )
        self.val_loader = DataLoader(
            self.val_dataset,
            batch_size=self.batch_size,
            shuffle=False,
            collate_fn=collate_fn,
            num_workers=0,
        )
        self.val_coco_gt = self._build_coco_ground_truth(self.val_dataset)

        self.timevis = YOLODetectionTimeVisTrainer(
            data_dir=str(self.data_dir),
            epochs=self.epochs,
            device=self.device,
            batch_size=self.batch_size,
            lr=self.lr,
            score_threshold=self.score_threshold,
            yolo_pretrained=False,
            reuse_yolo_checkpoints=False,
            render_only=self.render_only,
            no_background=self.no_background,
            diagnose_projections=self.diagnose_projections,
            feature_source="frcnn_roi_head",
            roi_shrink=self.roi_shrink,
            undetected_origin=self.undetected_origin,
            experiment_tag=self.experiment_tag,
            force_reextract=self.force_reextract,
        )
        self.model_dir = self.timevis.model_dir
        self.frcnn_runs_dir = self.model_dir / "frcnn_runs" / "continuous_train"
        self.epoch_checkpoint_dir = self.frcnn_runs_dir / "epoch_checkpoints"
        self.epoch_checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.weights_dir = self.frcnn_runs_dir / "weights"
        self.weights_dir.mkdir(parents=True, exist_ok=True)
        self.training_history_path = self.frcnn_runs_dir / "training_history.json"

        self._prepare_timevis_config()
        self._save_instance_index()

    def _prepare_timevis_config(self):
        self.timevis.config["DATASET"] = self.data_dir.name
        self.timevis.config["CLASSES"] = self.classes
        self.timevis.config["NUM_CLASSES"] = self.num_classes
        self.timevis.config["EPOCH_START"] = 1
        self.timevis.config["EPOCH_END"] = self.epochs
        self.timevis.config["DETECTION"]["MODEL"] = "fasterrcnn_resnet50_fpn"
        self.timevis.config["DETECTION"]["SCORE_THRESHOLD"] = self.score_threshold
        self.timevis.config["DETECTION"]["SELECTED_CLASSES"] = list(range(self.num_classes))
        vis_cfg = self.timevis.config.setdefault("VISUALIZATION", {})
        if self.vis_n_neighbors is not None:
            vis_cfg["N_NEIGHBORS"] = self.vis_n_neighbors
            self.timevis.n_neighbors = self.vis_n_neighbors
        if self.vis_s_n_epochs is not None:
            vis_cfg["S_N_EPOCHS"] = self.vis_s_n_epochs
            self.timevis.s_n_epochs = self.vis_s_n_epochs
        if self.vis_t_n_epochs is not None:
            vis_cfg["T_N_EPOCHS"] = self.vis_t_n_epochs
            self.timevis.t_n_epochs = self.vis_t_n_epochs
        if self.vis_max_epoch is not None:
            vis_cfg["MAX_EPOCH"] = self.vis_max_epoch
            self.timevis.max_vis_epoch = self.vis_max_epoch
        if self.vis_patient is not None:
            vis_cfg["PATIENT"] = self.vis_patient
            self.timevis.patient = self.vis_patient
        if self.vis_resolution is not None:
            vis_cfg["RESOLUTION"] = self.vis_resolution
            self.timevis.resolution = self.vis_resolution
        if self.semantic_lambda is not None:
            vis_cfg["SEMANTIC_LAMBDA"] = self.semantic_lambda
        if self.semantic_edge_label_boost is not None:
            vis_cfg["SEMANTIC_EDGE_LABEL_BOOST"] = self.semantic_edge_label_boost
        if self.semantic_edge_status_boost is not None:
            vis_cfg["SEMANTIC_EDGE_STATUS_BOOST"] = self.semantic_edge_status_boost
        if self.bg_white_margin_threshold is not None:
            vis_cfg["BG_WHITE_MARGIN_THRESHOLD"] = self.bg_white_margin_threshold
        if self.bg_white_color_scale is not None:
            vis_cfg["BG_WHITE_COLOR_SCALE"] = self.bg_white_color_scale
        if self.bg_white_diff_scale is not None:
            vis_cfg["BG_WHITE_DIFF_SCALE"] = self.bg_white_diff_scale
        if self.balanced_render_max_per_class is not None:
            vis_cfg["BALANCED_RENDER_MAX_PER_CLASS"] = self.balanced_render_max_per_class
        self.timevis.classes = self.classes
        self.timevis.num_classes = self.num_classes
        # Faster R-CNN 的 box_head 原生输出通常为 1024 维；
        # 后续在第一个 epoch 提特征后会再按真实维度自动覆盖。
        self.timevis.feature_dim = int(self.timevis.config["DETECTION"].get("FEATURE_DIM", 1024))
        self.timevis._update_config_feature_dim(self.timevis.feature_dim)

    def _save_instance_index(self):
        with open(self.model_dir / "instance_index.json", "w", encoding="utf-8") as f:
            json.dump(self.train_dataset.build_instance_index(), f, indent=2)

    def _set_backbone_trainable(self, model, trainable: bool):
        for param in model.backbone.parameters():
            param.requires_grad = trainable

    def _build_model(self):
        model = fasterrcnn_resnet50_fpn(pretrained=self.frcnn_pretrained)
        in_features = model.roi_heads.box_predictor.cls_score.in_features
        model.roi_heads.box_predictor = FastRCNNPredictor(in_features, self.num_model_classes)
        model.to(self.device)
        return model

    def _build_coco_ground_truth(self, dataset: YoloTxtDetectionDataset) -> COCO:
        coco = COCO()
        images = []
        annotations = []
        ann_id = 1

        for image_id, sample in enumerate(dataset.samples):
            with Image.open(sample.image_path) as image:
                width, height = image.size
            images.append(
                {
                    "id": image_id,
                    "file_name": sample.image_path.name,
                    "width": width,
                    "height": height,
                }
            )

            target = dataset._load_target(image_id, width, height)
            boxes = target["boxes"].numpy()
            labels = target["labels"].numpy()
            for box, label in zip(boxes, labels):
                x1, y1, x2, y2 = [float(v) for v in box]
                w = max(0.0, x2 - x1)
                h = max(0.0, y2 - y1)
                annotations.append(
                    {
                        "id": ann_id,
                        "image_id": image_id,
                        "category_id": int(label),
                        "bbox": [x1, y1, w, h],
                        "area": w * h,
                        "iscrowd": 0,
                    }
                )
                ann_id += 1

        coco.dataset = {
            "images": images,
            "annotations": annotations,
            "categories": [
                {"id": class_id + 1, "name": class_name}
                for class_id, class_name in enumerate(self.classes)
            ],
        }
        coco.createIndex()
        return coco

    def _save_epoch_checkpoint(self, model, optimizer, scheduler, epoch: int) -> Path:
        ckpt_path = self.epoch_checkpoint_dir / f"epoch_{epoch:03d}.pt"
        payload = {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "classes": self.classes,
            "num_classes": self.num_classes,
        }
        torch.save(payload, ckpt_path)
        torch.save(payload, self.weights_dir / "last.pt")
        return ckpt_path

    def _find_epoch_checkpoint(self, epoch: int) -> Optional[Path]:
        direct = self.epoch_checkpoint_dir / f"epoch_{epoch:03d}.pt"
        return direct if direct.exists() else None

    def _find_latest_epoch_checkpoint(self) -> Optional[Path]:
        checkpoints = sorted(self.epoch_checkpoint_dir.glob("epoch_*.pt"))
        return checkpoints[-1] if checkpoints else None

    def _load_existing_history(self) -> List[Dict]:
        if not self.training_history_path.exists():
            return []
        with open(self.training_history_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        if isinstance(payload, list):
            return payload
        return []

    def _resume_training_state(self, model, optimizer, scheduler) -> Tuple[int, List[Dict]]:
        latest_ckpt = self._find_latest_epoch_checkpoint()
        if latest_ckpt is None:
            raise FileNotFoundError(
                f"No Faster R-CNN checkpoint found under {self.epoch_checkpoint_dir}, cannot resume training."
            )

        state = torch.load(latest_ckpt, map_location=self.device)
        model.load_state_dict(state["model_state_dict"])
        optimizer.load_state_dict(state["optimizer_state_dict"])
        scheduler.load_state_dict(state["scheduler_state_dict"])
        model.to(self.device)

        latest_epoch = int(state.get("epoch", 0))
        logger.info("Resumed Faster R-CNN training from %s (epoch %d)", latest_ckpt.name, latest_epoch)

        # If the last run stopped after checkpointing but before (or during) feature extraction,
        # make the latest epoch's GT-anchored features consistent before moving on.
        self._extract_gt_features_for_epoch(model, latest_epoch, latest_ckpt)

        history = [entry for entry in self._load_existing_history() if int(entry.get("epoch", 0)) <= latest_epoch]
        return latest_epoch + 1, history

    def _evaluate_on_val(self, model) -> Dict[str, float]:
        model.eval()
        detections = []

        with torch.no_grad():
            for images, _, indices in self.val_loader:
                images = [img.to(self.device) for img in images]
                outputs = model(images)
                for output, image_id in zip(outputs, indices):
                    boxes = output["boxes"].detach().cpu().numpy()
                    labels = output["labels"].detach().cpu().numpy()
                    scores = output["scores"].detach().cpu().numpy()
                    keep = scores >= self.score_threshold
                    boxes = boxes[keep]
                    labels = labels[keep]
                    scores = scores[keep]
                    for box, label, score in zip(boxes, labels, scores):
                        x1, y1, x2, y2 = [float(v) for v in box]
                        detections.append(
                            {
                                "image_id": int(image_id),
                                "category_id": int(label),
                                "bbox": [x1, y1, max(0.0, x2 - x1), max(0.0, y2 - y1)],
                                "score": float(score),
                            }
                        )

        if not detections:
            return {
                "map50_95": 0.0,
                "map50": 0.0,
                "ar100": 0.0,
            }

        with redirect_stdout(StringIO()):
            coco_dt = self.val_coco_gt.loadRes(detections)
            coco_eval = COCOeval(self.val_coco_gt, coco_dt, "bbox")
            coco_eval.params.imgIds = [img["id"] for img in self.val_coco_gt.dataset["images"]]
            coco_eval.params.catIds = [cat["id"] for cat in self.val_coco_gt.dataset["categories"]]
            coco_eval.evaluate()
            coco_eval.accumulate()
            coco_eval.summarize()

        return {
            "map50_95": float(coco_eval.stats[0]),
            "map50": float(coco_eval.stats[1]),
            "ar100": float(coco_eval.stats[8]),
        }

    def _train_continuously(self):
        logger.info("\n" + "=" * 60)
        logger.info("Phase 1: Faster R-CNN continuous training")
        logger.info("=" * 60)
        logger.info(f"Classes: {self.classes}")
        logger.info(f"Pretrained backbone: {self.frcnn_pretrained}")
        logger.info(f"Resume training: {self.resume_frcnn_training}")
        logger.info(f"Freeze backbone epochs: {self.freeze_backbone_epochs}")
        logger.info(f"Epoch checkpoints: {self.epoch_checkpoint_dir}")

        model = self._build_model()
        params = [p for p in model.parameters() if p.requires_grad]
        optimizer = torch.optim.SGD(
            params,
            lr=self.lr,
            momentum=self.momentum,
            weight_decay=self.weight_decay,
        )
        scheduler = torch.optim.lr_scheduler.StepLR(
            optimizer,
            step_size=self.lr_step_size,
            gamma=self.lr_gamma,
        )

        history: List[Dict] = []
        start_epoch = 1
        if self.resume_frcnn_training:
            start_epoch, history = self._resume_training_state(model, optimizer, scheduler)
            if start_epoch > self.epochs:
                logger.info(
                    "Latest checkpoint already reached epoch %d, no additional training needed for target epoch %d.",
                    start_epoch - 1,
                    self.epochs,
                )
                with open(self.training_history_path, "w", encoding="utf-8") as f:
                    json.dump(history, f, indent=2)
                return

        previous_backbone_trainable = None
        for epoch in range(start_epoch, self.epochs + 1):
            backbone_trainable = epoch > self.freeze_backbone_epochs
            if backbone_trainable != previous_backbone_trainable:
                self._set_backbone_trainable(model, backbone_trainable)
                logger.info(
                    "Backbone %s at epoch %d",
                    "unfrozen" if backbone_trainable else "frozen",
                    epoch,
                )
                previous_backbone_trainable = backbone_trainable
            model.train()
            total_loss = 0.0
            total_batches = 0
            for images, targets, _ in self.train_loader:
                images = [img.to(self.device) for img in images]
                targets = [
                    {k: v.to(self.device) for k, v in target.items()}
                    for target in targets
                ]

                loss_dict = model(images, targets)
                losses = sum(loss for loss in loss_dict.values())

                optimizer.zero_grad()
                losses.backward()
                optimizer.step()

                total_loss += float(losses.item())
                total_batches += 1

            scheduler.step()
            avg_loss = total_loss / max(total_batches, 1)
            ckpt_path = self._save_epoch_checkpoint(model, optimizer, scheduler, epoch)
            current_lr = float(optimizer.param_groups[0]["lr"])
            history_entry = {
                "epoch": epoch,
                "train_loss": avg_loss,
                "lr": current_lr,
                "checkpoint": str(ckpt_path),
            }
            log_message = (
                f"Epoch {epoch}/{self.epochs} - train_loss={avg_loss:.6f} "
                f"- lr={current_lr:.6g}"
            )

            if epoch % self.eval_every == 0:
                val_metrics = self._evaluate_on_val(model)
                history_entry.update(
                    {
                        "val_map50": val_metrics["map50"],
                        "val_map50_95": val_metrics["map50_95"],
                        "val_ar100": val_metrics["ar100"],
                    }
                )
                log_message += (
                    f" - mAP50={val_metrics['map50']:.4f}"
                    f" - mAP50-95={val_metrics['map50_95']:.4f}"
                    f" - AR@100={val_metrics['ar100']:.4f}"
                )

            log_message += f" - saved {ckpt_path.name}"
            logger.info(log_message)
            history.append(history_entry)

            self._extract_gt_features_for_epoch(model, epoch, ckpt_path)
            if self.device.startswith("cuda") and torch.cuda.is_available():
                torch.cuda.empty_cache()
            gc.collect()

        with open(self.training_history_path, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)

    def _match_gt_predictions(self, model, image: torch.Tensor, gt_boxes: np.ndarray, gt_labels_1based: np.ndarray):
        with torch.no_grad():
            pred = model([image.to(self.device)])[0]
        pred_boxes = pred["boxes"].detach().cpu().numpy()
        pred_labels = pred["labels"].detach().cpu().numpy()
        pred_scores = pred["scores"].detach().cpu().numpy()

        scores = np.zeros((len(gt_boxes),), dtype=np.float32)
        status = np.full((len(gt_boxes),), DETECTION_STATUS_MISSED, dtype=np.int64)
        pred_labels_out = np.full((len(gt_boxes),), -1, dtype=np.int64)
        matched_ious = np.zeros((len(gt_boxes),), dtype=np.float32)

        keep_pred = pred_scores >= float(self.score_threshold)
        pred_boxes = pred_boxes[keep_pred]
        pred_labels = pred_labels[keep_pred]
        pred_scores = pred_scores[keep_pred]

        if len(pred_boxes) == 0:
            return scores, status, pred_labels_out, matched_ious

        for i, (box, label) in enumerate(zip(gt_boxes, gt_labels_1based)):
            all_ious = _box_iou_np(box, pred_boxes)
            if len(all_ious) == 0:
                continue

            best_idx = int(np.argmax(all_ious))
            best_iou = float(all_ious[best_idx])
            best_pred_label = int(pred_labels[best_idx])
            pred_labels_out[i] = best_pred_label - 1
            matched_ious[i] = best_iou

            same_cls = pred_labels == label
            if np.any(same_cls):
                same_ious = _box_iou_np(box, pred_boxes[same_cls])
                same_keep = same_ious >= 0.5
                if np.any(same_keep):
                    scores[i] = float(pred_scores[same_cls][same_keep].max())
                    status[i] = DETECTION_STATUS_CORRECT
                    continue

            if best_iou >= 0.5 and best_pred_label != int(label):
                status[i] = DETECTION_STATUS_MISCLASSIFIED
            elif best_iou > 0.1:
                status[i] = DETECTION_STATUS_LOW_IOU
            else:
                status[i] = DETECTION_STATUS_MISSED

        return scores, status, pred_labels_out, matched_ious

    def _extract_gt_features_for_epoch(self, model, epoch: int, checkpoint_path: Path):
        epoch_dir = self.model_dir / f"Epoch_{epoch}"
        epoch_dir.mkdir(parents=True, exist_ok=True)

        meta = self.timevis._read_detection_meta(epoch_dir)
        if (
            (not self.force_reextract)
            and (epoch_dir / "train_data.npy").exists()
            and self.timevis._epoch_matches_current_feature_setup(meta)
        ):
            logger.info(f"  Epoch {epoch}: GT-anchored features already exist, skipping extraction")
            return

        extractor = DetectionFeatureExtractor(
            model=model,
            num_classes=self.num_model_classes,
            device=self.device,
            score_threshold=self.score_threshold,
        )

        was_training = model.training
        model.eval()
        all_features: List[np.ndarray] = []
        all_boxes: List[np.ndarray] = []
        all_labels: List[np.ndarray] = []
        all_scores: List[np.ndarray] = []
        all_image_ids: List[np.ndarray] = []
        all_status: List[np.ndarray] = []
        all_pred_labels: List[np.ndarray] = []
        all_matched_ious: List[np.ndarray] = []

        logger.info(
            f"  Extracting GT-anchored Faster R-CNN features for Epoch {epoch} "
            f"(source=frcnn_roi_head, roi_shrink={self.roi_shrink})..."
        )

        for dataset_index in range(len(self.train_dataset)):
            image, target, _ = self.train_dataset[dataset_index]
            if len(target["boxes"]) == 0:
                continue

            original_boxes = target["boxes"].clone()
            feature_target = {
                "boxes": _shrink_boxes_xyxy(original_boxes, self.roi_shrink),
                "labels": target["labels"].clone(),
            }

            feat_dict = extractor.extract_instance_features(
                [image],
                [feature_target],
                return_detections=False,
            )
            if len(feat_dict["features"]) == 0:
                continue

            gt_boxes_np = original_boxes.numpy().astype(np.float32)
            gt_labels_1based = target["labels"].numpy().astype(np.int64)
            scores_np, status_np, pred_labels_np, matched_ious_np = self._match_gt_predictions(
                model, image, gt_boxes_np, gt_labels_1based
            )

            all_features.append(feat_dict["features"].astype(np.float32))
            all_boxes.append(gt_boxes_np)
            all_labels.append((feat_dict["labels"].astype(np.int64) - 1))
            all_scores.append(scores_np)
            all_image_ids.append(np.full((len(gt_boxes_np),), dataset_index, dtype=np.int64))
            all_status.append(status_np)
            all_pred_labels.append(pred_labels_np)
            all_matched_ious.append(matched_ious_np)

        if was_training:
            model.train()

        if not all_features:
            raise RuntimeError(f"Epoch {epoch} produced zero Faster R-CNN GT features")

        features = np.concatenate(all_features, axis=0)
        boxes = np.concatenate(all_boxes, axis=0)
        labels = np.concatenate(all_labels, axis=0)
        scores = np.concatenate(all_scores, axis=0)
        image_ids = np.concatenate(all_image_ids, axis=0)
        status = np.concatenate(all_status, axis=0)
        pred_labels = np.concatenate(all_pred_labels, axis=0)
        matched_ious = np.concatenate(all_matched_ious, axis=0)

        self.timevis.feature_dim = int(features.shape[1])
        if self.timevis.feature_dim != self.timevis.config["DETECTION"].get("FEATURE_DIM", self.timevis.feature_dim):
            self.timevis._update_config_feature_dim(int(features.shape[1]))

        np.save(epoch_dir / "train_data.npy", features.astype(np.float32))
        np.save(epoch_dir / "instance_labels.npy", labels.astype(np.int64))
        np.save(epoch_dir / "detection_scores.npy", scores.astype(np.float32))
        np.save(epoch_dir / "detection_status.npy", status.astype(np.int64))
        np.save(epoch_dir / "matched_pred_labels.npy", pred_labels.astype(np.int64))
        np.save(epoch_dir / "matched_ious.npy", matched_ious.astype(np.float32))
        np.save(epoch_dir / "bounding_boxes.npy", boxes.astype(np.float32))
        np.save(epoch_dir / "image_ids.npy", image_ids.astype(np.int64))

        shutil.copy2(checkpoint_path, epoch_dir / "subject_model.pt")
        shutil.copy2(checkpoint_path, epoch_dir / "subject_model.pth")

        with open(epoch_dir / "detection_meta.json", "w", encoding="utf-8") as f:
            json.dump(
                {
                    "epoch": epoch,
                    "num_instances": int(len(features)),
                    "feature_dim": int(features.shape[1]),
                    "classes": self.classes,
                    "frcnn_checkpoint": str(checkpoint_path),
                    "anchoring_mode": "gt_static_frcnn_roi_head",
                    "instance_index_file": str(self.model_dir / "instance_index.json"),
                    "feature_source": "frcnn_roi_head",
                    "roi_shrink": float(self.roi_shrink),
                    "training_mode": "continuous_frcnn_train_then_extract",
                    "detection_status_version": 1,
                },
                f,
                indent=2,
            )
        logger.info(f"  Saved {len(features)} GT-anchored instances to {epoch_dir}")

    def _reuse_existing_checkpoints_and_extract(self):
        logger.info(f"Reusing existing Faster R-CNN checkpoints from {self.epoch_checkpoint_dir}")
        model = self._build_model()
        for epoch in range(1, self.epochs + 1):
            ckpt = self._find_epoch_checkpoint(epoch)
            if ckpt is None:
                raise FileNotFoundError(f"Missing Faster R-CNN epoch checkpoint: {self.epoch_checkpoint_dir / f'epoch_{epoch:03d}.pt'}")
            state = torch.load(ckpt, map_location=self.device)
            model.load_state_dict(state["model_state_dict"])
            model.to(self.device)
            self._extract_gt_features_for_epoch(model, epoch, ckpt)

    def run(self, skip_phase1: bool = False):
        if not skip_phase1:
            if self.reuse_frcnn_checkpoints:
                self._reuse_existing_checkpoints_and_extract()
            else:
                self._train_continuously()

        logger.info("\n" + "=" * 60)
        logger.info("Phase 2: Reusing existing TimeVis downstream pipeline")
        logger.info("=" * 60)
        self.timevis.phase2_timevis()


def main():
    parser = argparse.ArgumentParser(description="Train Faster R-CNN detection TimeVis pipeline")
    parser.add_argument("--data-dir", required=True, help="Dataset root containing images/, labels/, dataset.yaml")
    parser.add_argument("--epochs", type=int, default=40, help="Continuous Faster R-CNN training epochs")
    parser.add_argument("--batch-size", type=int, default=2, help="Training batch size")
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--lr", type=float, default=0.001)
    parser.add_argument("--weight-decay", type=float, default=5e-4)
    parser.add_argument("--momentum", type=float, default=0.9)
    parser.add_argument("--lr-step-size", type=int, default=15)
    parser.add_argument("--lr-gamma", type=float, default=0.2)
    parser.add_argument("--eval-every", type=int, default=1, help="Run validation mAP every N epochs")
    parser.add_argument("--freeze-backbone-epochs", type=int, default=5, help="Freeze Faster R-CNN backbone for the first N epochs")
    parser.add_argument("--score-threshold", type=float, default=0.25)
    parser.add_argument("--frcnn-pretrained", action="store_true", help="Initialize Faster R-CNN with COCO pretrained weights")
    parser.add_argument("--resume-frcnn-training", action="store_true", help="Resume Faster R-CNN training from the latest saved epoch checkpoint")
    parser.add_argument("--reuse-frcnn-checkpoints", action="store_true", help="Skip Faster R-CNN training and reuse saved epoch checkpoints")
    parser.add_argument("--skip-phase1", action="store_true", help="Skip Faster R-CNN phase1 and directly run existing TimeVis downstream")
    parser.add_argument("--render-only", action="store_true", help="Directly reuse existing embedding.npy to render previews")
    parser.add_argument("--no-background", action="store_true")
    parser.add_argument("--diagnose-projections", action="store_true")
    parser.add_argument("--roi-shrink", type=float, default=1.0)
    parser.add_argument("--undetected-origin", action="store_true")
    parser.add_argument("--experiment-tag", type=str, default="")
    parser.add_argument("--force-reextract", action="store_true")
    parser.add_argument("--vis-n-neighbors", type=int, default=None, help="Override TimeVis N_NEIGHBORS for detection visualization")
    parser.add_argument("--vis-s-n-epochs", type=int, default=None, help="Override TimeVis S_N_EPOCHS for detection visualization")
    parser.add_argument("--vis-t-n-epochs", type=int, default=None, help="Override TimeVis T_N_EPOCHS for detection visualization")
    parser.add_argument("--vis-max-epoch", type=int, default=None, help="Override TimeVis MAX_EPOCH for detection visualization training")
    parser.add_argument("--vis-patient", type=int, default=None, help="Override TimeVis PATIENT for detection visualization early stopping")
    parser.add_argument("--vis-resolution", type=int, default=None, help="Override background rendering resolution")
    parser.add_argument("--semantic-lambda", type=float, default=None, help="Override detection semantic consistency loss weight")
    parser.add_argument("--semantic-edge-label-boost", type=float, default=None, help="Override same-label edge boost in detection topology")
    parser.add_argument("--semantic-edge-status-boost", type=float, default=None, help="Override same-status edge boost in detection topology")
    parser.add_argument("--bg-white-margin-threshold", type=float, default=None, help="Override white-boundary threshold for detection rendering")
    parser.add_argument("--bg-white-color-scale", type=float, default=None, help="Override background color intensity under white-boundary blending")
    parser.add_argument("--bg-white-diff-scale", type=float, default=None, help="Override relative-diff scaling for white-boundary blending")
    parser.add_argument("--balanced-render-max-per-class", type=int, default=None, help="Override max samples per class for balanced preview rendering")
    args = parser.parse_args()

    trainer = FasterRCNNDetectionTimeVisTrainer(
        data_dir=args.data_dir,
        epochs=args.epochs,
        device=args.device,
        batch_size=args.batch_size,
        lr=args.lr,
        weight_decay=args.weight_decay,
        momentum=args.momentum,
        lr_step_size=args.lr_step_size,
        lr_gamma=args.lr_gamma,
        eval_every=args.eval_every,
        freeze_backbone_epochs=args.freeze_backbone_epochs,
        score_threshold=args.score_threshold,
        frcnn_pretrained=args.frcnn_pretrained,
        resume_frcnn_training=args.resume_frcnn_training,
        reuse_frcnn_checkpoints=args.reuse_frcnn_checkpoints,
        render_only=args.render_only,
        no_background=args.no_background,
        diagnose_projections=args.diagnose_projections,
        roi_shrink=args.roi_shrink,
        undetected_origin=args.undetected_origin,
        experiment_tag=args.experiment_tag,
        force_reextract=args.force_reextract,
        vis_n_neighbors=args.vis_n_neighbors,
        vis_s_n_epochs=args.vis_s_n_epochs,
        vis_t_n_epochs=args.vis_t_n_epochs,
        vis_max_epoch=args.vis_max_epoch,
        vis_patient=args.vis_patient,
        vis_resolution=args.vis_resolution,
        semantic_lambda=args.semantic_lambda,
        semantic_edge_label_boost=args.semantic_edge_label_boost,
        semantic_edge_status_boost=args.semantic_edge_status_boost,
        bg_white_margin_threshold=args.bg_white_margin_threshold,
        bg_white_color_scale=args.bg_white_color_scale,
        bg_white_diff_scale=args.bg_white_diff_scale,
        balanced_render_max_per_class=args.balanced_render_max_per_class,
    )

    try:
        trainer.run(skip_phase1=args.skip_phase1 or args.render_only)
    except Exception as e:
        logger.error(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
