#!/usr/bin/env python3
"""
YOLOv8n 检测任务 TimeVis 可视化训练脚本
流程：
  1. 用 YOLOv8n 训练 N 个 epoch，每个 epoch 结束后提取 RoI 特征
  2. 保存每个 epoch 的 train_data.npy（实例特征矩阵）
  3. 用与分类任务完全相同的 TimeVis 流程（空间边+时间边）训练投影模型
  4. 生成每个 epoch 的 embedding.npy / bgimg.png / scale.npy

用法：
  python scripts/train_yolo_detection_timevis.py \
      --data-dir ./data/coco_3class \
      --epochs 100 \
      --device cuda

依赖：
  pip install ultralytics umap-learn scipy matplotlib pillow tqdm
"""

import sys
import os
import json
import argparse
import time
import gc
import platform
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import numpy as np


def _sanitize_cuda_alloc_conf():
    """
    Older PyTorch builds do not recognize expandable_segments.
    Strip only the unsupported key and keep other allocator options.
    """
    conf = os.environ.get("PYTORCH_CUDA_ALLOC_CONF")
    if not conf or "expandable_segments" not in conf:
        return

    parts = [item.strip() for item in conf.split(",") if item.strip()]
    filtered = [item for item in parts if not item.startswith("expandable_segments:")]

    if len(filtered) != len(parts):
        if filtered:
            os.environ["PYTORCH_CUDA_ALLOC_CONF"] = ",".join(filtered)
        else:
            os.environ.pop("PYTORCH_CUDA_ALLOC_CONF", None)
        print(
            "[train_yolo_detection_timevis] Removed unsupported "
            "PYTORCH_CUDA_ALLOC_CONF option: expandable_segments",
            file=sys.stderr,
        )


_sanitize_cuda_alloc_conf()

import torch
import torch.nn as nn
import torch.nn.functional as F
import logging
from PIL import Image

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

DETECTION_STATUS_CORRECT = 0
DETECTION_STATUS_MISCLASSIFIED = 1
DETECTION_STATUS_LOW_IOU = 2
DETECTION_STATUS_MISSED = 3

# ── TimeVis 模块路径 ──────────────────────────────────────────────────────────
VIS_PATH = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(VIS_PATH))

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
    TIMEVIS_AVAILABLE = True
except ImportError as e:
    logger.error(f"TimeVis 模块导入失败: {e}")
    logger.error("请确认 Vis/ 目录已正确配置")
    TIMEVIS_AVAILABLE = False

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    logger.error("ultralytics 未安装，请运行: pip install ultralytics")
    YOLO_AVAILABLE = False

from torch.utils.data import DataLoader, WeightedRandomSampler


# ─────────────────────────────────────────────────────────────────────────────
# 1. 用于 NormalDataProvider 的轻量代理模型
#    分类版用 ResNet18，检测版只需要一个能接受 (N, feature_dim) 并返回 logits 的模型
# ─────────────────────────────────────────────────────────────────────────────
class DetectionProxyModel(nn.Module):
    """
    代理模型：接受 RoI 特征向量，输出类别 logits。
    用于 NormalDataProvider 的 prediction() 和 feature() 接口。
    feature() 直接返回输入（特征已经是高维向量）。
    prediction() 通过一个线性层输出 logits。
    """
    def __init__(self, feature_dim: int, num_classes: int):
        super().__init__()
        self.feature_dim = feature_dim
        self.num_classes = num_classes
        self.fc = nn.Linear(feature_dim, num_classes)

    def forward(self, x):
        # x: (N, feature_dim) 或 (N, feature_dim, 1, 1)
        if x.dim() == 4:
            x = x.view(x.size(0), -1)
        return self.fc(x)

    def feature(self, x):
        """返回高维特征（即输入本身，已经是 RoI 特征）"""
        if x.dim() == 4:
            x = x.view(x.size(0), -1)
        return x

    def prediction(self, x):
        """返回 logits"""
        return self.forward(x)


class DetectionSemanticDataHandler(DataHandler):
    """
    Detection-aware edge dataset.

    Besides edge feature pairs and attention, it also returns the source epoch,
    GT semantic label, and detection status for the two endpoints so the loss
    can impose semantic consistency on reconstructed features.
    """

    def __init__(self, edge_to, edge_from, feature_vector, attention,
                 sample_epochs, sample_labels, sample_status, transform=None):
        super().__init__(edge_to, edge_from, feature_vector, attention, transform=transform)
        self.sample_epochs = np.asarray(sample_epochs, dtype=np.int64)
        self.sample_labels = np.asarray(sample_labels, dtype=np.int64)
        self.sample_status = np.asarray(sample_status, dtype=np.int64)

    def __getitem__(self, item):
        edge_to, edge_from, a_to, a_from = super().__getitem__(item)

        edge_to_idx = self.edge_to[item]
        edge_from_idx = self.edge_from[item]

        epoch_to = self.sample_epochs[edge_to_idx]
        epoch_from = self.sample_epochs[edge_from_idx]
        label_to = self.sample_labels[edge_to_idx]
        label_from = self.sample_labels[edge_from_idx]
        status_to = self.sample_status[edge_to_idx]
        status_from = self.sample_status[edge_from_idx]

        return (
            edge_to, edge_from, a_to, a_from,
            epoch_to, epoch_from,
            label_to, label_from,
            status_to, status_from,
        )


class DetectionSemanticSingleVisLoss(nn.Module):
    """
    Base TimeVis loss + detection semantic consistency.

    The semantic term uses the real Faster R-CNN cls_score head from each epoch
    checkpoint. For every endpoint in an edge batch, the decoder output is fed
    into the corresponding epoch classifier and encouraged to predict the GT
    class. Detection status is used as a soft weighting signal.
    """

    def __init__(self, umap_loss, recon_loss, lambd,
                 semantic_classifier_getter,
                 num_classes: int,
                 semantic_lambd: float = 0.0,
                 semantic_status_weights: Optional[Dict[int, float]] = None,
                 device: str = "cpu"):
        super().__init__()
        self.umap_loss = umap_loss
        self.recon_loss = recon_loss
        self.lambd = float(lambd)
        self.semantic_classifier_getter = semantic_classifier_getter
        self.num_classes = int(num_classes)
        self.semantic_lambd = float(semantic_lambd)
        self.device = torch.device(device)
        self.semantic_status_weights = semantic_status_weights or {
            DETECTION_STATUS_CORRECT: 1.0,
            DETECTION_STATUS_MISCLASSIFIED: 0.85,
            DETECTION_STATUS_LOW_IOU: 0.60,
            DETECTION_STATUS_MISSED: 0.35,
        }

    def _foreground_logits(self, logits: torch.Tensor) -> torch.Tensor:
        if logits.shape[1] >= self.num_classes + 1:
            return logits[:, 1:self.num_classes + 1]
        return logits[:, :self.num_classes]

    def _build_status_weight(self, status: torch.Tensor) -> torch.Tensor:
        weight = torch.ones_like(status, dtype=torch.float32, device=self.device)
        for key, value in self.semantic_status_weights.items():
            weight = torch.where(
                status == int(key),
                torch.full_like(weight, float(value)),
                weight,
            )
        return weight

    def _semantic_term(self, recon: torch.Tensor, epoch_ids: torch.Tensor,
                       labels: torch.Tensor, status: torch.Tensor) -> torch.Tensor:
        if self.semantic_lambd <= 0.0:
            return torch.zeros((), device=self.device)

        total_loss = torch.zeros((), device=self.device)
        total_weight = torch.zeros((), device=self.device)

        for epoch in torch.unique(epoch_ids).detach().cpu().tolist():
            epoch = int(epoch)
            classifier = self.semantic_classifier_getter(epoch)
            if classifier is None:
                continue

            mask = epoch_ids == epoch
            if not torch.any(mask):
                continue

            recon_subset = recon[mask]
            labels_subset = labels[mask]
            status_subset = status[mask]

            logits = classifier(recon_subset)
            fg_logits = self._foreground_logits(logits)
            ce = F.cross_entropy(fg_logits, labels_subset, reduction='none')
            weight = self._build_status_weight(status_subset)

            total_loss = total_loss + torch.sum(ce * weight)
            total_weight = total_weight + torch.sum(weight)

        if float(total_weight.detach().cpu().item()) <= 0.0:
            return torch.zeros((), device=self.device)

        return total_loss / torch.clamp(total_weight, min=1e-6)

    def forward(self, edge_to, edge_from, a_to, a_from, outputs,
                epoch_to, epoch_from, label_to, label_from, status_to, status_from):
        embedding_to, embedding_from = outputs["umap"]
        recon_to, recon_from = outputs["recon"]

        recon_l = self.recon_loss(edge_to, edge_from, recon_to, recon_from, a_to, a_from)
        umap_l = self.umap_loss(embedding_to, embedding_from)
        semantic_to = self._semantic_term(recon_to, epoch_to, label_to, status_to)
        semantic_from = self._semantic_term(recon_from, epoch_from, label_from, status_from)
        semantic_l = 0.5 * (semantic_to + semantic_from)

        loss = umap_l + self.lambd * recon_l + self.semantic_lambd * semantic_l
        return umap_l, recon_l, self.semantic_lambd * semantic_l, loss


class DetectionSemanticSingleVisTrainer(SingleVisTrainer):
    def train_step(self):
        self.model.to(device=self.DEVICE)
        self.model.train()
        all_loss = []
        umap_losses = []
        recon_losses = []
        semantic_losses = []

        t = tqdm(self.edge_loader, leave=True, total=len(self.edge_loader))

        for data in t:
            (edge_to, edge_from, a_to, a_from,
             epoch_to, epoch_from,
             label_to, label_from,
             status_to, status_from) = data

            edge_to = edge_to.to(device=self.DEVICE, dtype=torch.float32)
            edge_from = edge_from.to(device=self.DEVICE, dtype=torch.float32)
            a_to = a_to.to(device=self.DEVICE, dtype=torch.float32)
            a_from = a_from.to(device=self.DEVICE, dtype=torch.float32)
            epoch_to = epoch_to.to(device=self.DEVICE, dtype=torch.int64)
            epoch_from = epoch_from.to(device=self.DEVICE, dtype=torch.int64)
            label_to = label_to.to(device=self.DEVICE, dtype=torch.int64)
            label_from = label_from.to(device=self.DEVICE, dtype=torch.int64)
            status_to = status_to.to(device=self.DEVICE, dtype=torch.int64)
            status_from = status_from.to(device=self.DEVICE, dtype=torch.int64)

            outputs = self.model(edge_to, edge_from)
            umap_l, recon_l, semantic_l, loss = self.criterion(
                edge_to, edge_from, a_to, a_from, outputs,
                epoch_to, epoch_from, label_to, label_from, status_to, status_from,
            )

            all_loss.append(loss.item())
            umap_losses.append(umap_l.item())
            recon_losses.append(recon_l.item())
            semantic_losses.append(semantic_l.item())

            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()

        self._loss = sum(all_loss) / len(all_loss)
        self.model.eval()
        print(
            'umap:{:.4f}\trecon_l:{:.4f}\tsemantic_l:{:.4f}\tloss:{:.4f}'.format(
                sum(umap_losses) / len(umap_losses),
                sum(recon_losses) / len(recon_losses),
                sum(semantic_losses) / len(semantic_losses),
                sum(all_loss) / len(all_loss),
            )
        )
        return self.loss


# ─────────────────────────────────────────────────────────────────────────────
# 2. YOLOv8 特征提取器
#    在每个 epoch 结束后，用当前模型对训练集做推理，提取检测框的 RoI 特征
# ─────────────────────────────────────────────────────────────────────────────
class YOLOFeatureExtractor:
    """从 YOLOv8 模型提取每个检测实例的特征向量"""

    def __init__(self, model, device: str, score_threshold: float = 0.25,
                 target_classes: List[int] = None):
        self.model = model
        self.device = device
        self.score_threshold = score_threshold
        self.target_classes = target_classes  # None = 所有类别
        self._hooks = []
        self._feature_cache = {}

    def _register_hooks(self):
        """在 YOLOv8 backbone 最后一层注册 forward hook 提取特征图"""
        self._feature_cache.clear()
        # YOLOv8 的 backbone 最后一个 C2f 模块
        # model.model[-1] 是 Detect head，model.model[-2] 是最后一个 C2f
        try:
            target_layer = self.model.model.model[-2]
        except Exception:
            target_layer = list(self.model.model.model.children())[-2]

        def hook_fn(module, input, output):
            # output: (B, C, H, W)
            self._feature_cache['feat'] = output.detach()

        h = target_layer.register_forward_hook(hook_fn)
        self._hooks.append(h)

    def _remove_hooks(self):
        for h in self._hooks:
            h.remove()
        self._hooks.clear()

    def extract(self, image_dir: Path, max_instances: int = 5000,
                conf_threshold: float = None) -> Dict:
        """
        对 image_dir 中的所有图像做推理，提取每个检测框的特征。

        特征提取方式：
          - 用 backbone 最后一层特征图做 RoI Align（7×7 → GAP → 向量）
          - 特征维度 = backbone 最后一层通道数（YOLOv8n ≈ 256）

        Returns:
            {
              'features':  (N, D) ndarray,
              'labels':    (N,)   int ndarray,
              'scores':    (N,)   float ndarray,
              'boxes':     (N, 4) float ndarray,
              'image_ids': (N,)   int ndarray,
            }
        """
        from torchvision.ops import roi_align as tv_roi_align

        img_paths = sorted(list(image_dir.glob('**/*.jpg')) +
                           list(image_dir.glob('**/*.png')))
        if not img_paths:
            logger.warning(f"在 {image_dir} 中未找到图像")
            return self._empty_result()

        self._register_hooks()
        conf = self.score_threshold if conf_threshold is None else conf_threshold

        all_features, all_labels, all_scores, all_boxes, all_image_ids = [], [], [], [], []
        img_id = 0

        for img_path in img_paths:
            try:
                # YOLOv8 推理（返回检测结果 + 触发 hook）
                results = self.model(str(img_path), verbose=False,
                                     conf=conf, device=self.device)
                result = results[0]

                if 'feat' not in self._feature_cache:
                    img_id += 1
                    continue

                feat_map = self._feature_cache['feat']  # (1, C, H, W)
                C = feat_map.shape[1]
                feat_h, feat_w = feat_map.shape[2], feat_map.shape[3]

                boxes_xyxy = result.boxes.xyxy.cpu()   # (M, 4) 像素坐标
                cls_ids    = result.boxes.cls.cpu().long()
                confs      = result.boxes.conf.cpu()

                if len(boxes_xyxy) == 0:
                    img_id += 1
                    continue

                # 过滤目标类别
                if self.target_classes is not None:
                    keep = torch.tensor([c.item() in self.target_classes for c in cls_ids])
                    if keep.sum() == 0:
                        img_id += 1
                        continue
                    boxes_xyxy = boxes_xyxy[keep]
                    cls_ids    = cls_ids[keep]
                    confs      = confs[keep]

                # 原图尺寸
                orig_h, orig_w = result.orig_shape  # (H, W)

                # 将像素坐标归一化到特征图尺寸
                scale_x = feat_w / orig_w
                scale_y = feat_h / orig_h
                boxes_feat = boxes_xyxy.clone().float()
                boxes_feat[:, [0, 2]] *= scale_x
                boxes_feat[:, [1, 3]] *= scale_y

                # RoI Align: (M, C, 7, 7) → GAP → (M, C)
                # 需要给每个 box 加 batch index（全是 0）
                batch_idx = torch.zeros(len(boxes_feat), 1)
                rois = torch.cat([batch_idx, boxes_feat], dim=1)  # (M, 5)

                roi_feats = tv_roi_align(
                    feat_map.cpu().float(),
                    rois,
                    output_size=(7, 7),
                    spatial_scale=1.0,
                    aligned=True
                )  # (M, C, 7, 7)

                # Global Average Pooling → (M, C)
                instance_feats = roi_feats.mean(dim=[2, 3]).numpy()

                all_features.append(instance_feats)
                all_labels.append(cls_ids.numpy())
                all_scores.append(confs.numpy())
                all_boxes.append(boxes_xyxy.numpy())
                all_image_ids.append(np.full(len(boxes_xyxy), img_id, dtype=np.int32))

                if sum(len(f) for f in all_features) >= max_instances:
                    break

            except Exception as e:
                logger.warning(f"处理图像 {img_path.name} 失败: {e}")

            img_id += 1

        self._remove_hooks()

        if not all_features:
            return self._empty_result()

        return {
            'features':  np.concatenate(all_features, axis=0),
            'labels':    np.concatenate(all_labels, axis=0),
            'scores':    np.concatenate(all_scores, axis=0),
            'boxes':     np.concatenate(all_boxes, axis=0),
            'image_ids': np.concatenate(all_image_ids, axis=0),
        }

    @staticmethod
    def _empty_result():
        return {
            'features':  np.empty((0, 256), dtype=np.float32),
            'labels':    np.empty((0,), dtype=np.int64),
            'scores':    np.empty((0,), dtype=np.float32),
            'boxes':     np.empty((0, 4), dtype=np.float32),
            'image_ids': np.empty((0,), dtype=np.int32),
        }


class GTAnchoredFeatureExtractor:
    """Extract aligned instance features using fixed GT boxes across epochs."""

    def __init__(self, model, device: str, input_size: int = 512,
                 feature_layer_idx: int = 18, roi_size: Tuple[int, int] = (7, 7),
                 feature_source: str = 'neck_p4', roi_shrink: float = 1.0,
                 score_threshold: float = 0.25):
        self.model = model
        self.device = device
        self.input_size = input_size
        self.feature_layer_idx = feature_layer_idx
        self.roi_size = roi_size
        self.feature_source = feature_source
        self.roi_shrink = roi_shrink
        self.score_threshold = score_threshold
        self._hooks = []
        self._feature_cache = {}

    def _register_hooks(self):
        self._feature_cache.clear()
        if self.feature_source == 'neck_p4':
            try:
                target_layer = self.model.model.model[self.feature_layer_idx]
            except Exception:
                target_layer = list(self.model.model.model.children())[self.feature_layer_idx]

            def hook_fn(module, inputs, output):
                self._feature_cache["feat"] = output.detach()

            self._hooks.append(target_layer.register_forward_hook(hook_fn))
            return

        detect_module = self.model.model.model[-1]
        cls_branches = getattr(detect_module, 'cv3', None)
        if cls_branches is None:
            raise RuntimeError("Could not find YOLO classification branches on Detect head.")

        self._feature_cache["cls_feats"] = {}

        for scale_idx, branch in enumerate(cls_branches):
            hook_layer = None
            if hasattr(branch, '__getitem__'):
                for candidate_idx in range(len(branch) - 1, -1, -1):
                    candidate = branch[candidate_idx]
                    if isinstance(candidate, nn.Conv2d):
                        continue
                    hook_layer = candidate
                    break
            if hook_layer is None:
                hook_layer = branch

            def make_hook(idx):
                def hook_fn(module, inputs, output):
                    self._feature_cache["cls_feats"][idx] = output.detach()
                return hook_fn

            self._hooks.append(hook_layer.register_forward_hook(make_hook(scale_idx)))

    def _remove_hooks(self):
        for hook in self._hooks:
            hook.remove()
        self._hooks.clear()

    def _letterbox(self, img_path: Path) -> Tuple[torch.Tensor, float, float, float, int, int]:
        image = Image.open(img_path).convert("RGB")
        orig_w, orig_h = image.size
        scale = min(self.input_size / orig_w, self.input_size / orig_h)
        resized_w = max(1, int(round(orig_w * scale)))
        resized_h = max(1, int(round(orig_h * scale)))
        pad_x = (self.input_size - resized_w) / 2.0
        pad_y = (self.input_size - resized_h) / 2.0

        resized = image.resize((resized_w, resized_h), Image.BILINEAR)
        canvas = Image.new("RGB", (self.input_size, self.input_size), (114, 114, 114))
        canvas.paste(resized, (int(round(pad_x)), int(round(pad_y))))
        arr = np.asarray(canvas, dtype=np.float32) / 255.0
        tensor = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)
        return tensor, scale, pad_x, pad_y, orig_w, orig_h

    @staticmethod
    def _map_box_to_letterbox(box_xyxy: np.ndarray, scale: float, pad_x: float, pad_y: float) -> np.ndarray:
        x1, y1, x2, y2 = box_xyxy.astype(np.float32)
        mapped = np.array([
            x1 * scale + pad_x,
            y1 * scale + pad_y,
            x2 * scale + pad_x,
            y2 * scale + pad_y,
        ], dtype=np.float32)
        return mapped

    @staticmethod
    def _shrink_box(box_xyxy: np.ndarray, factor: float) -> np.ndarray:
        if factor >= 0.999:
            return box_xyxy.astype(np.float32)
        x1, y1, x2, y2 = box_xyxy.astype(np.float32)
        cx = 0.5 * (x1 + x2)
        cy = 0.5 * (y1 + y2)
        half_w = max((x2 - x1) * factor * 0.5, 1e-3)
        half_h = max((y2 - y1) * factor * 0.5, 1e-3)
        return np.array([cx - half_w, cy - half_h, cx + half_w, cy + half_h], dtype=np.float32)

    def _select_scale_index(self, mapped_box_input: np.ndarray) -> int:
        side = max(mapped_box_input[2] - mapped_box_input[0], mapped_box_input[3] - mapped_box_input[1])
        if side <= self.input_size / 8.0:
            return 0
        if side <= self.input_size / 3.2:
            return 1
        return 2

    def _resolve_cls_scale_index(self, mapped_box_input: np.ndarray) -> int:
        if self.feature_source == 'cls_head_p3':
            return 0
        if self.feature_source == 'cls_head_p4':
            return 1
        if self.feature_source == 'cls_head_p5':
            return 2
        return self._select_scale_index(mapped_box_input)

    @staticmethod
    def _box_iou_np(box: np.ndarray, boxes: np.ndarray) -> np.ndarray:
        """Compute IoU between one box and an array of boxes."""
        if boxes.size == 0:
            return np.empty((0,), dtype=np.float32)
        x1 = np.maximum(box[0], boxes[:, 0])
        y1 = np.maximum(box[1], boxes[:, 1])
        x2 = np.minimum(box[2], boxes[:, 2])
        y2 = np.minimum(box[3], boxes[:, 3])
        inter_w = np.maximum(0.0, x2 - x1)
        inter_h = np.maximum(0.0, y2 - y1)
        inter = inter_w * inter_h
        area_box = np.maximum(0.0, box[2] - box[0]) * np.maximum(0.0, box[3] - box[1])
        area_boxes = np.maximum(0.0, boxes[:, 2] - boxes[:, 0]) * np.maximum(0.0, boxes[:, 3] - boxes[:, 1])
        union = np.maximum(area_box + area_boxes - inter, 1e-8)
        return (inter / union).astype(np.float32)

    def extract_from_instances(self, instances: List[Dict]) -> Dict:
        from torchvision.ops import roi_align as tv_roi_align

        if not instances:
            return {
                "features": np.empty((0, 256), dtype=np.float32),
                "labels": np.empty((0,), dtype=np.int64),
                "scores": np.empty((0,), dtype=np.float32),
                "boxes": np.empty((0, 4), dtype=np.float32),
                "image_ids": np.empty((0,), dtype=np.int32),
            }

        image_to_instances: Dict[str, List[Tuple[int, Dict]]] = {}
        for row_idx, instance in enumerate(instances):
            image_to_instances.setdefault(instance["image_path"], []).append((row_idx, instance))

        features = None
        labels = np.zeros((len(instances),), dtype=np.int64)
        scores = np.zeros((len(instances),), dtype=np.float32)
        boxes = np.zeros((len(instances), 4), dtype=np.float32)
        image_ids = np.zeros((len(instances),), dtype=np.int32)

        self._register_hooks()
        try:
            for image_idx, (image_path, grouped_instances) in enumerate(sorted(image_to_instances.items())):
                tensor, scale, pad_x, pad_y, _, _ = self._letterbox(Path(image_path))
                tensor = tensor.to(self.device)

                with torch.no_grad():
                    _ = self.model.model(tensor)

                pred_result = self.model(
                    image_path,
                    verbose=False,
                    conf=self.score_threshold,
                    device=self.device,
                )[0]
                pred_boxes = pred_result.boxes.xyxy.detach().cpu().numpy() if len(pred_result.boxes) else np.empty((0, 4), dtype=np.float32)
                pred_cls = pred_result.boxes.cls.detach().cpu().numpy().astype(np.int64) if len(pred_result.boxes) else np.empty((0,), dtype=np.int64)
                pred_conf = pred_result.boxes.conf.detach().cpu().numpy().astype(np.float32) if len(pred_result.boxes) else np.empty((0,), dtype=np.float32)

                if self.feature_source == 'neck_p4':
                    feat_map = self._feature_cache.get("feat")
                    if feat_map is None:
                        raise RuntimeError(f"Feature hook did not capture data for {image_path}")

                    feat_map = feat_map.float().cpu()
                    feat_h, feat_w = feat_map.shape[-2:]
                    rois = []
                    ordered_rows = []

                    for row_idx, instance in grouped_instances:
                        shrunk_box = self._shrink_box(
                            np.asarray(instance["box_xyxy"], dtype=np.float32),
                            self.roi_shrink,
                        )
                        mapped_box = self._map_box_to_letterbox(
                            shrunk_box,
                            scale,
                            pad_x,
                            pad_y,
                        )
                        mapped_box[[0, 2]] *= feat_w / float(self.input_size)
                        mapped_box[[1, 3]] *= feat_h / float(self.input_size)
                        mapped_box[2] = max(mapped_box[2], mapped_box[0] + 1e-3)
                        mapped_box[3] = max(mapped_box[3], mapped_box[1] + 1e-3)
                        rois.append(np.concatenate(([0.0], mapped_box), axis=0))
                        ordered_rows.append((row_idx, instance))

                    roi_tensor = torch.tensor(np.stack(rois, axis=0), dtype=torch.float32)
                    roi_feats = tv_roi_align(
                        feat_map,
                        roi_tensor,
                        output_size=self.roi_size,
                        spatial_scale=1.0,
                        aligned=True,
                    )
                    pooled = roi_feats.mean(dim=[2, 3]).numpy()
                else:
                    cls_feats = self._feature_cache.get("cls_feats", {})
                    if not cls_feats:
                        raise RuntimeError(f"Classification branch hook did not capture data for {image_path}")

                    pooled_rows = []
                    ordered_rows = []
                    for row_idx, instance in grouped_instances:
                        shrunk_box = self._shrink_box(
                            np.asarray(instance["box_xyxy"], dtype=np.float32),
                            self.roi_shrink,
                        )
                        mapped_box_input = self._map_box_to_letterbox(
                            shrunk_box,
                            scale,
                            pad_x,
                            pad_y,
                        )
                        scale_idx = self._resolve_cls_scale_index(mapped_box_input)
                        feat_map = cls_feats.get(scale_idx)
                        if feat_map is None:
                            available = sorted(cls_feats.keys())
                            raise RuntimeError(f"Missing cls-head feature for scale {scale_idx}, available={available}")
                        feat_map = feat_map.float().cpu()
                        feat_h, feat_w = feat_map.shape[-2:]
                        mapped_box = mapped_box_input.copy()
                        mapped_box[[0, 2]] *= feat_w / float(self.input_size)
                        mapped_box[[1, 3]] *= feat_h / float(self.input_size)
                        mapped_box[2] = max(mapped_box[2], mapped_box[0] + 1e-3)
                        mapped_box[3] = max(mapped_box[3], mapped_box[1] + 1e-3)
                        roi_tensor = torch.tensor(
                            np.asarray([[0.0, *mapped_box]], dtype=np.float32),
                            dtype=torch.float32,
                        )
                        roi_feats = tv_roi_align(
                            feat_map,
                            roi_tensor,
                            output_size=self.roi_size,
                            spatial_scale=1.0,
                            aligned=True,
                        )
                        pooled_rows.append(roi_feats.mean(dim=[2, 3]).numpy()[0])
                        ordered_rows.append((row_idx, instance))

                    pooled = np.stack(pooled_rows, axis=0)

                if features is None:
                    features = np.zeros((len(instances), pooled.shape[1]), dtype=np.float32)

                for local_idx, (row_idx, instance) in enumerate(ordered_rows):
                    features[row_idx] = pooled[local_idx]
                    labels[row_idx] = int(instance["class_id"])
                    boxes[row_idx] = np.asarray(instance["box_xyxy"], dtype=np.float32)
                    image_ids[row_idx] = image_idx
                    same_cls = pred_cls == int(instance["class_id"])
                    if np.any(same_cls):
                        ious = self._box_iou_np(boxes[row_idx], pred_boxes[same_cls])
                        keep = ious >= 0.5
                        if np.any(keep):
                            scores[row_idx] = float(pred_conf[same_cls][keep].max())
        finally:
            self._remove_hooks()

        return {
            "features": features,
            "labels": labels,
            "scores": scores,
            "boxes": boxes,
            "image_ids": image_ids,
        }


# ─────────────────────────────────────────────────────────────────────────────
# 3. 主训练器
# ─────────────────────────────────────────────────────────────────────────────
class YOLODetectionTimeVisTrainer:
    """
    YOLOv8n 检测 + TimeVis 可视化一体化训练器

    与分类版的核心区别：
      - 每个 epoch 的 train_data.npy 存的是 RoI 特征（N_instances × feature_dim）
      - NormalDataProvider 读取这些特征时，feature() 直接返回输入
      - TimeVis 流程（空间边+时间边+VisModel）完全复用分类版
    """

    def __init__(self, data_dir: str, epochs: int = 100, device: str = 'cuda',
                 batch_size: int = 8, lr: float = 0.01,
                 score_threshold: float = 0.25,
                 max_instances_per_epoch: int = 5000,
                 yolo_amp: bool = False,
                 yolo_pretrained: bool = False,
                 reuse_yolo_checkpoints: bool = False,
                 render_only: bool = False,
                 no_background: bool = False,
                 diagnose_projections: bool = False,
                 feature_source: str = 'neck_p4',
                 roi_shrink: float = 1.0,
                 undetected_origin: bool = False,
                 experiment_tag: str = '',
                 force_reextract: bool = False,
                 yolo_workers: int = 0,
                 yolo_imgsz: int = 512,
                 # TimeVis 参数
                 n_neighbors: int = 15,
                 s_n_epochs: int = 5,
                 t_n_epochs: int = 100,
                 max_vis_epoch: int = 20,
                 patient: int = 3,
                 resolution: int = 200):

        self.data_dir   = Path(data_dir)
        self.epochs     = epochs
        self.device     = device
        self.batch_size = batch_size
        self.lr         = lr
        self.score_threshold = score_threshold
        self.max_instances   = max_instances_per_epoch
        self.yolo_amp = yolo_amp
        self.yolo_pretrained = yolo_pretrained
        self.reuse_yolo_checkpoints = reuse_yolo_checkpoints
        self.render_only = render_only
        self.no_background = no_background
        self.diagnose_projections = diagnose_projections
        self.feature_source = feature_source
        self.roi_shrink = roi_shrink
        self.undetected_origin = undetected_origin
        self.experiment_tag = experiment_tag
        self.force_reextract = force_reextract
        self.yolo_workers = yolo_workers
        self.yolo_imgsz = yolo_imgsz

        # TimeVis 超参
        self.n_neighbors  = n_neighbors
        self.s_n_epochs   = s_n_epochs
        self.t_n_epochs   = t_n_epochs
        self.max_vis_epoch = max_vis_epoch
        self.patient      = patient
        self.resolution   = resolution

        # 加载 config.json
        self.config = self._load_or_create_config()
        self.classes     = self.config['CLASSES']
        self.num_classes = len(self.classes)
        self.feature_dim = self.config['DETECTION'].get('FEATURE_DIM', 256)

        # 输出目录
        self.model_dir = self.data_dir / 'Model'
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.experiments_dir = self.model_dir / 'experiments'
        self.experiments_dir.mkdir(parents=True, exist_ok=True)
        self.experiment_name = self._build_experiment_name()
        self.experiment_dir = self.experiments_dir / self.experiment_name
        self.experiment_dir.mkdir(parents=True, exist_ok=True)
        self.preview_dir = self.experiment_dir / 'vis_previews'
        self.preview_dir.mkdir(parents=True, exist_ok=True)
        self.final_vis_dir = self.experiment_dir / 'final_visualizations'
        self.final_vis_dir.mkdir(parents=True, exist_ok=True)
        self.diagnostic_dir = self.experiment_dir / 'projection_diagnostics'
        self.diagnostic_dir.mkdir(parents=True, exist_ok=True)
        self._frcnn_history_cache = None

        # YAML 路径（优先使用数据集目录下的 dataset.yaml）
        dataset_yaml = self.data_dir / 'dataset.yaml'
        if dataset_yaml.exists():
            self.yaml_path = dataset_yaml
        else:
            self.yaml_path = Path(__file__).parent.parent / 'data' / 'custom_3class.yaml'

        logger.info(f"数据目录: {self.data_dir}")
        logger.info(f"类别: {self.classes}")
        logger.info(f"特征维度: {self.feature_dim}")
        logger.info(f"训练 epochs: {self.epochs}")
        logger.info(f"YOLO 数据配置: {self.yaml_path}")
        logger.info(f"实验输出目录: {self.experiment_dir}")
        logger.info(f"未检出置原点: {self.undetected_origin}")

    def _slugify(self, text: str) -> str:
        text = re.sub(r'[^a-zA-Z0-9._-]+', '_', text.strip())
        text = re.sub(r'_+', '_', text).strip('._-')
        return text or 'default'

    def _build_experiment_name(self) -> str:
        if self.experiment_tag:
            return self._slugify(self.experiment_tag)

        shrink_text = f"{self.roi_shrink:.2f}".rstrip('0').rstrip('.')
        shrink_text = shrink_text.replace('.', 'p')
        bg_text = 'nobg' if self.no_background else 'bg'
        origin_text = 'origin' if self.undetected_origin else 'std'
        return self._slugify(f"{self.feature_source}_shrink_{shrink_text}_{bg_text}_{origin_text}")

    def _experiment_epoch_dir(self, epoch: int) -> Path:
        epoch_dir = self.experiment_dir / f'Epoch_{epoch}'
        epoch_dir.mkdir(parents=True, exist_ok=True)
        return epoch_dir

    # ── 配置 ──────────────────────────────────────────────────────────────────
    def _load_or_create_config(self) -> Dict:
        cfg_path = self.data_dir / 'config.json'
        if cfg_path.exists():
            with open(cfg_path) as f:
                return json.load(f)
        # 默认配置（3 类）
        cfg = {
            "TASK_TYPE": "detection",
            "DATASET": "coco_3class",
            "CLASSES": ["person", "cat", "dog"],
            "NUM_CLASSES": 3,
            "EPOCH_START": 1,
            "EPOCH_END": self.epochs,
            "EPOCH_PERIOD": 1,
            "GPU": 0,
            "TRAINING": {"train_num": 0, "test_num": 0},
            "DETECTION": {
                "MODEL": "yolov8n",
                "FEATURE_DIM": 256,
                "SCORE_THRESHOLD": 0.25,
                "SELECTED_CLASSES": [0, 1, 2],
            },
            "VISUALIZATION": {
                "ENCODER_DIMS": [256, 128, 128, 128, 2],
                "DECODER_DIMS": [2, 128, 128, 128, 256],
                "N_NEIGHBORS": 15,
                "S_N_EPOCHS": 5,
                "T_N_EPOCHS": 100,
                "MAX_EPOCH": 20,
                "PATIENT": 3,
                "RESOLUTION": 200,
                "SEMANTIC_LAMBDA": 0.35,
                "SEMANTIC_EDGE_LABEL_BOOST": 0.15,
                "SEMANTIC_EDGE_STATUS_BOOST": 0.10,
                "SEMANTIC_STATUS_WEIGHTS": {
                    "0": 1.0,
                    "1": 0.85,
                    "2": 0.60,
                    "3": 0.35
                },
                "BG_WHITE_MARGIN_THRESHOLD": 0.06,
                "BG_WHITE_COLOR_SCALE": 0.92,
                "BG_WHITE_DIFF_SCALE": 1.00,
                "BALANCED_RENDER_MAX_PER_CLASS": 2500,
            }
        }
        with open(cfg_path, 'w') as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)
        return cfg

    # ── Phase 1：YOLOv8 训练 + 每 epoch 提取特征 ─────────────────────────────
    def phase1_train_and_extract(self):
        return self._phase1_train_and_extract_continuous()
        """训练 YOLOv8n，每个 epoch 结束后提取 RoI 特征保存为 train_data.npy"""
        if not YOLO_AVAILABLE:
            raise RuntimeError("请先安装 ultralytics: pip install ultralytics")

        logger.info("\n" + "="*60)
        logger.info("Phase 1: YOLOv8n 训练 + 特征提取")
        logger.info("="*60)

        # 检查 YAML 是否存在
        if not self.yaml_path.exists():
            raise FileNotFoundError(
                f"找不到 {self.yaml_path}，请先运行:\n"
                f"  python scripts/prepare_yolo_detection_data.py --coco-root /path/to/coco"
            )

        # 初始化 YOLOv8n
        yolo = YOLO('yolov8n.yaml').to(self.device)  # 首个 epoch 从结构开始

        train_img_dir = self.data_dir / 'images' / 'train'
        if not train_img_dir.exists():
            raise FileNotFoundError(f"训练图像目录不存在: {train_img_dir}")

        yolo_project_dir = (self.model_dir / 'yolo_runs').resolve()
        yolo_project_dir.mkdir(parents=True, exist_ok=True)

        gt_instances = self._build_gt_anchored_instances(train_img_dir)
        with open(self.model_dir / 'instance_index.json', 'w') as f:
            json.dump(gt_instances, f, indent=2)

        extractor = GTAnchoredFeatureExtractor(
            model=yolo,
            device=self.device,
            input_size=max(320, int(self.yolo_imgsz)),
            feature_layer_idx=18,
            feature_source=self.feature_source,
            roi_shrink=self.roi_shrink,
            score_threshold=self.score_threshold,
        )

        completed_epochs = self._discover_completed_epochs()
        gt_static_completed_epochs = []
        if not self.force_reextract:
            for completed_epoch in completed_epochs:
                meta = self._read_detection_meta(self.model_dir / f'Epoch_{completed_epoch}')
                if self._epoch_matches_current_feature_setup(meta):
                    gt_static_completed_epochs.append(completed_epoch)
        all_instance_counts = []
        current_batch = max(1, int(self.batch_size))
        current_imgsz = max(320, int(self.yolo_imgsz))
        last_best_ckpt = None
        start_epoch = 1

        while start_epoch in gt_static_completed_epochs:
            start_epoch += 1

        if start_epoch > self.epochs:
            logger.info(f"Epoch 1-{self.epochs} already contain GT-anchored features, skipping Phase 1")
            return

        if start_epoch > 1:
            latest_epoch_dir = self.model_dir / f'Epoch_{start_epoch-1}'
            self._migrate_detection_epoch_layout(latest_epoch_dir)
            latest_subject_model = latest_epoch_dir / 'subject_model.pt'
            latest_meta = self._read_detection_meta(latest_epoch_dir)
            if latest_subject_model.exists():
                last_best_ckpt = latest_subject_model
            current_batch = max(1, int(latest_meta.get('yolo_batch', current_batch)))
            current_imgsz = max(320, int(latest_meta.get('yolo_imgsz', current_imgsz)))
            yolo_best = latest_meta.get('yolo_best')
            if yolo_best and Path(yolo_best).exists():
                last_best_ckpt = Path(yolo_best)
            logger.info(f"Resuming GT-anchored Phase 1 from Epoch {start_epoch}/{self.epochs}")

        for epoch in range(start_epoch, self.epochs + 1):
            logger.info(f"\n── Epoch {epoch}/{self.epochs} ──")

            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            epoch_dir.mkdir(exist_ok=True)
            epoch_run_dir = yolo_project_dir / f'epoch_{epoch}'
            existing_best = epoch_run_dir / 'weights' / 'best.pt'

            # 从第2个 epoch 开始，直接加载上个 epoch 的权重继续训练，
            # 避免 Ultralytics 的 resume 路径在离线/自定义流程中触发 KeyError('model')
            if existing_best.exists():
                logger.info(f"  Reusing existing YOLO checkpoint for Epoch {epoch}: {existing_best}")
                yolo = YOLO(str(existing_best)).to(self.device)
                if hasattr(yolo, 'model') and hasattr(yolo.model, 'to'):
                    yolo.model = yolo.model.to(self.device)
                if hasattr(yolo, 'model') and hasattr(yolo.model, 'eval'):
                    yolo.model.eval()
                extractor.model = yolo
            elif epoch > 1:
                if self.reuse_yolo_checkpoints:
                    raise FileNotFoundError(
                        f"Expected existing checkpoint for Epoch {epoch}, but not found: {existing_best}"
                    )
                prev_best = last_best_ckpt
                if prev_best is not None and prev_best.exists():
                    yolo = YOLO(str(prev_best)).to(self.device)
                    if hasattr(yolo, 'model') and hasattr(yolo.model, 'to'):
                        yolo.model = yolo.model.to(self.device)
                    if hasattr(yolo, 'model') and hasattr(yolo.model, 'eval'):
                        yolo.model.eval()
                else:
                    logger.warning(f"  上一轮权重不存在，回退为 yolov8n.yaml: {prev_best}")
                    yolo = YOLO('yolov8n.yaml').to(self.device)
                    if hasattr(yolo, 'model') and hasattr(yolo.model, 'to'):
                        yolo.model = yolo.model.to(self.device)
                    if hasattr(yolo, 'model') and hasattr(yolo.model, 'eval'):
                        yolo.model.eval()
                extractor.model = yolo
            elif self.reuse_yolo_checkpoints:
                raise FileNotFoundError(
                    f"Expected existing checkpoint for Epoch {epoch}, but not found: {existing_best}"
                )

            # 训练 1 个 epoch
            train_ok = bool(existing_best.exists())
            local_batch = current_batch
            local_imgsz = current_imgsz
            train_save_dir = epoch_run_dir if existing_best.exists() else None
            if not existing_best.exists():
                for _ in range(6):
                    try:
                        if self.device.startswith('cuda') and torch.cuda.is_available():
                            torch.cuda.empty_cache()
                        gc.collect()

                        yolo.train(
                            data=str(self.yaml_path),
                            epochs=1,
                            batch=local_batch,
                            imgsz=local_imgsz,
                            device=self.device,
                            lr0=self.lr,
                            amp=self.yolo_amp,
                            pretrained=self.yolo_pretrained,
                            resume=False,
                            verbose=False,
                            project=str(yolo_project_dir),
                            name=f'epoch_{epoch}',
                            exist_ok=True,
                            workers=self.yolo_workers,
                        )
                        train_save_dir = Path(getattr(getattr(yolo, 'trainer', None), 'save_dir', yolo_project_dir / f'epoch_{epoch}'))
                        train_ok = True
                        break
                    except Exception as e:
                        err = str(e).lower()
                        if 'out of memory' not in err:
                            raise
                        if local_batch > 1:
                            new_batch = max(1, local_batch // 2)
                            logger.warning(f"  CUDA OOM: batch {local_batch} -> {new_batch}, retrying")
                            local_batch = new_batch
                            continue
                        if local_imgsz > 320:
                            new_imgsz = max(320, local_imgsz // 2)
                            logger.warning(f"  CUDA OOM: imgsz {local_imgsz} -> {new_imgsz}, retrying")
                            local_imgsz = new_imgsz
                            continue
                        raise
            if not train_ok:
                raise RuntimeError(f"Epoch {epoch} training failed after all batch/imgsz fallback attempts")
            current_batch = local_batch
            current_imgsz = local_imgsz
            yolo = yolo.to(self.device)
            if hasattr(yolo, 'model') and hasattr(yolo.model, 'to'):
                yolo.model = yolo.model.to(self.device)
            if hasattr(yolo, 'model') and hasattr(yolo.model, 'eval'):
                yolo.model.eval()
            extractor.model = yolo
            extractor.input_size = current_imgsz

            logger.info(
                f"  Extracting GT-anchored features for Epoch {epoch} "
                f"(source={self.feature_source}, roi_shrink={self.roi_shrink})..."
            )
            feat_dict = extractor.extract_from_instances(gt_instances)

            n_inst = len(feat_dict['features'])
            logger.info(f"  GT-anchored instance count: {n_inst}")
            if n_inst == 0:
                raise RuntimeError(f"Epoch {epoch} produced zero GT-anchored features")
            logger.info(f"  Extracted {n_inst} instances, feature dim {feat_dict['features'].shape[1]}")

            actual_dim = feat_dict['features'].shape[1]
            if actual_dim != self.feature_dim:
                logger.info(f"  Feature dim updated: {self.feature_dim} -> {actual_dim}")
                self.feature_dim = actual_dim
                self._update_config_feature_dim(actual_dim)

            np.save(epoch_dir / 'train_data.npy', feat_dict['features'].astype(np.float32))
            np.save(epoch_dir / 'instance_labels.npy', feat_dict['labels'])
            np.save(epoch_dir / 'detection_scores.npy', feat_dict['scores'])
            np.save(epoch_dir / 'bounding_boxes.npy',   feat_dict['boxes'])
            np.save(epoch_dir / 'image_ids.npy',        feat_dict['image_ids'])

            best_pt = Path(train_save_dir) / 'weights' / 'best.pt' if train_save_dir is not None else None
            if best_pt is not None and best_pt.exists():
                import shutil
                shutil.copy2(best_pt, epoch_dir / 'subject_model.pt')
                shutil.copy2(best_pt, epoch_dir / 'subject_model.pth')
                last_best_ckpt = best_pt
            else:
                logger.warning(f"  best.pt not found for current epoch: {best_pt}")
                last_best_ckpt = None

            # detection-specific metadata; avoid using index.json because singleVis treats it as sample indices
            with open(epoch_dir / 'detection_meta.json', 'w') as f:
                json.dump({
                    'epoch': epoch,
                    'num_instances': n_inst,
                    'feature_dim': actual_dim,
                    'classes': self.classes,
                    'yolo_best': str(best_pt) if best_pt is not None else None,
                    'yolo_batch': int(current_batch),
                    'yolo_imgsz': int(current_imgsz),
                    'anchoring_mode': f'gt_static_{self.feature_source}',
                    'instance_index_file': str(self.model_dir / 'instance_index.json'),
                    'feature_source': self.feature_source,
                    'roi_shrink': float(self.roi_shrink),
                }, f, indent=2)

            all_instance_counts.append(n_inst)
            logger.info(f"  Saved GT-anchored epoch data to {epoch_dir}")

        if all_instance_counts:
            median_n = int(np.median(all_instance_counts))
            self.config['TRAINING']['train_num'] = median_n
            self._save_config()
            logger.info(f"\n✓ Phase 1 completed, median instance count across epochs: {median_n}")

    def _phase1_train_and_extract_continuous(self):
        if not YOLO_AVAILABLE:
            raise RuntimeError("è¯·å…ˆå®‰è£… ultralytics: pip install ultralytics")

        logger.info("\n" + "="*60)
        logger.info("Phase 1: YOLOv8n è¿žç»­è®­ç»ƒ + æŒ‰ epoch checkpoint æå–ç‰¹å¾")
        logger.info("="*60)

        if not self.yaml_path.exists():
            raise FileNotFoundError(
                f"æ‰¾ä¸åˆ° {self.yaml_path}ï¼Œè¯·å…ˆè¿è¡Œ:\n"
                f"  python scripts/prepare_yolo_detection_data.py --coco-root /path/to/coco"
            )

        train_img_dir = self.data_dir / 'images' / 'train'
        if not train_img_dir.exists():
            raise FileNotFoundError(f"è®­ç»ƒå›¾åƒç›®å½•ä¸å­˜åœ¨: {train_img_dir}")

        yolo_project_dir = (self.model_dir / 'yolo_runs').resolve()
        yolo_project_dir.mkdir(parents=True, exist_ok=True)
        continuous_run_dir = yolo_project_dir / 'continuous_train'
        weights_dir = continuous_run_dir / 'weights'
        epoch_checkpoint_dir = continuous_run_dir / 'epoch_checkpoints'

        gt_instances = self._build_gt_anchored_instances(train_img_dir)
        with open(self.model_dir / 'instance_index.json', 'w') as f:
            json.dump(gt_instances, f, indent=2)

        base_model_spec = 'yolov8n.pt' if self.yolo_pretrained else 'yolov8n.yaml'
        base_yolo = YOLO(base_model_spec).to(self.device)
        extractor = GTAnchoredFeatureExtractor(
            model=base_yolo,
            device=self.device,
            input_size=max(320, int(self.yolo_imgsz)),
            feature_layer_idx=18,
            feature_source=self.feature_source,
            roi_shrink=self.roi_shrink,
            score_threshold=self.score_threshold,
        )

        completed_epochs = self._discover_completed_epochs()
        gt_static_completed_epochs = []
        if not self.force_reextract:
            for completed_epoch in completed_epochs:
                meta = self._read_detection_meta(self.model_dir / f'Epoch_{completed_epoch}')
                if self._epoch_matches_current_feature_setup(meta):
                    gt_static_completed_epochs.append(completed_epoch)

        if len(gt_static_completed_epochs) >= self.epochs and not self.force_reextract:
            logger.info(f"Epoch 1-{self.epochs} already contain GT-anchored features, skipping Phase 1")
            return

        current_batch = max(1, int(self.batch_size))
        current_imgsz = max(320, int(self.yolo_imgsz))

        if not self.reuse_yolo_checkpoints:
            have_all_epoch_checkpoints = epoch_checkpoint_dir.exists() and all(
                self._find_saved_epoch_checkpoint(epoch_checkpoint_dir, epoch) is not None
                for epoch in range(1, self.epochs + 1)
            )

            if not have_all_epoch_checkpoints or self.force_reextract:
                logger.info(
                    "Running YOLO continuous training once before feature extraction "
                    f"(epochs={self.epochs}, batch={current_batch}, imgsz={current_imgsz})"
                )
                train_ok = False
                local_batch = current_batch
                local_imgsz = current_imgsz
                for _ in range(6):
                    try:
                        if self.device.startswith('cuda') and torch.cuda.is_available():
                            torch.cuda.empty_cache()
                        gc.collect()

                        yolo = YOLO(base_model_spec).to(self.device)
                        epoch_checkpoint_dir.mkdir(parents=True, exist_ok=True)
                        if hasattr(yolo, 'add_callback'):
                            epoch_callback = self._make_epoch_checkpoint_callback(
                                epoch_checkpoint_dir=epoch_checkpoint_dir,
                                fallback_weights_dir=weights_dir,
                            )
                            yolo.add_callback('on_model_save', epoch_callback)
                            yolo.add_callback('on_train_end', epoch_callback)
                        yolo.train(
                            data=str(self.yaml_path),
                            epochs=self.epochs,
                            batch=local_batch,
                            imgsz=local_imgsz,
                            device=self.device,
                            lr0=self.lr,
                            amp=self.yolo_amp,
                            pretrained=self.yolo_pretrained,
                            resume=False,
                            verbose=False,
                            project=str(yolo_project_dir),
                            name='continuous_train',
                            exist_ok=True,
                            workers=self.yolo_workers,
                            save_period=1,
                        )
                        if not all(
                            self._find_saved_epoch_checkpoint(epoch_checkpoint_dir, epoch) is not None
                            for epoch in range(1, self.epochs + 1)
                        ):
                            raise RuntimeError(
                                "Continuous training finished but per-epoch checkpoints were not fully saved under "
                                f"{epoch_checkpoint_dir}"
                            )
                        train_ok = True
                        current_batch = local_batch
                        current_imgsz = local_imgsz
                        break
                    except Exception as e:
                        err = str(e).lower()
                        if 'out of memory' not in err:
                            raise
                        if local_batch > 1:
                            new_batch = max(1, local_batch // 2)
                            logger.warning(f"  CUDA OOM: batch {local_batch} -> {new_batch}, retrying")
                            local_batch = new_batch
                            continue
                        if local_imgsz > 320:
                            new_imgsz = max(320, local_imgsz // 2)
                            logger.warning(f"  CUDA OOM: imgsz {local_imgsz} -> {new_imgsz}, retrying")
                            local_imgsz = new_imgsz
                            continue
                        raise
                if not train_ok:
                    raise RuntimeError("YOLO continuous training failed after all batch/imgsz fallback attempts")
            else:
                logger.info(f"Reusing existing continuous YOLO checkpoints from: {epoch_checkpoint_dir}")

        all_instance_counts = []
        for epoch in range(1, self.epochs + 1):
            logger.info(f"\nâ”€â”€ Epoch {epoch}/{self.epochs} â”€â”€")
            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            epoch_dir.mkdir(exist_ok=True)

            if (epoch in gt_static_completed_epochs) and (not self.force_reextract):
                logger.info(f"  GT-anchored epoch data already exists for Epoch {epoch}, skipping extraction")
                train_data = np.load(epoch_dir / 'train_data.npy', mmap_mode='r')
                all_instance_counts.append(len(train_data))
                continue

            if self.reuse_yolo_checkpoints:
                epoch_ckpt = yolo_project_dir / f'epoch_{epoch}' / 'weights' / 'best.pt'
            else:
                epoch_ckpt = self._find_saved_epoch_checkpoint(epoch_checkpoint_dir, epoch)

            if epoch_ckpt is None or not epoch_ckpt.exists():
                raise FileNotFoundError(
                    f"Checkpoint for Epoch {epoch} not found under "
                    f"{(yolo_project_dir / f'epoch_{epoch}' / 'weights') if self.reuse_yolo_checkpoints else epoch_checkpoint_dir}"
                )

            logger.info(f"  Loading YOLO checkpoint for feature extraction: {epoch_ckpt}")
            yolo = YOLO(str(epoch_ckpt)).to(self.device)
            if hasattr(yolo, 'model') and hasattr(yolo.model, 'to'):
                yolo.model = yolo.model.to(self.device)
            if hasattr(yolo, 'model') and hasattr(yolo.model, 'eval'):
                yolo.model.eval()
            extractor.model = yolo
            extractor.input_size = current_imgsz

            logger.info(
                f"  Extracting GT-anchored features for Epoch {epoch} "
                f"(source={self.feature_source}, roi_shrink={self.roi_shrink})..."
            )
            feat_dict = extractor.extract_from_instances(gt_instances)

            n_inst = len(feat_dict['features'])
            logger.info(f"  GT-anchored instance count: {n_inst}")
            if n_inst == 0:
                raise RuntimeError(f"Epoch {epoch} produced zero GT-anchored features")
            logger.info(f"  Extracted {n_inst} instances, feature dim {feat_dict['features'].shape[1]}")

            actual_dim = feat_dict['features'].shape[1]
            if actual_dim != self.feature_dim:
                logger.info(f"  Feature dim updated: {self.feature_dim} -> {actual_dim}")
                self.feature_dim = actual_dim
                self._update_config_feature_dim(actual_dim)

            np.save(epoch_dir / 'train_data.npy', feat_dict['features'].astype(np.float32))
            np.save(epoch_dir / 'instance_labels.npy', feat_dict['labels'])
            np.save(epoch_dir / 'detection_scores.npy', feat_dict['scores'])
            np.save(epoch_dir / 'bounding_boxes.npy', feat_dict['boxes'])
            np.save(epoch_dir / 'image_ids.npy', feat_dict['image_ids'])

            import shutil
            shutil.copy2(epoch_ckpt, epoch_dir / 'subject_model.pt')
            shutil.copy2(epoch_ckpt, epoch_dir / 'subject_model.pth')

            with open(epoch_dir / 'detection_meta.json', 'w') as f:
                json.dump({
                    'epoch': epoch,
                    'num_instances': n_inst,
                    'feature_dim': actual_dim,
                    'classes': self.classes,
                    'yolo_best': str(epoch_ckpt),
                    'yolo_batch': int(current_batch),
                    'yolo_imgsz': int(current_imgsz),
                    'anchoring_mode': f'gt_static_{self.feature_source}',
                    'instance_index_file': str(self.model_dir / 'instance_index.json'),
                    'feature_source': self.feature_source,
                    'roi_shrink': float(self.roi_shrink),
                    'training_mode': 'continuous_yolo_train_then_extract',
                }, f, indent=2)

            all_instance_counts.append(n_inst)
            logger.info(f"  Saved GT-anchored epoch data to {epoch_dir}")

        if all_instance_counts:
            median_n = int(np.median(all_instance_counts))
            self.config['TRAINING']['train_num'] = median_n
            self._save_config()
            logger.info(f"\nâœ“ Phase 1 completed, median instance count across epochs: {median_n}")

    def _make_epoch_checkpoint_callback(self, epoch_checkpoint_dir: Path, fallback_weights_dir: Path):
        epoch_checkpoint_dir.mkdir(parents=True, exist_ok=True)

        def _callback(trainer):
            try:
                epoch_num = int(getattr(trainer, 'epoch', -1)) + 1
                if epoch_num <= 0:
                    return

                source_candidates = []
                trainer_last = getattr(trainer, 'last', None)
                if trainer_last:
                    source_candidates.append(Path(trainer_last))
                source_candidates.append(fallback_weights_dir / 'last.pt')
                source_candidates.append(fallback_weights_dir / 'best.pt')

                source_ckpt = next((path for path in source_candidates if path and path.exists()), None)
                if source_ckpt is None:
                    logger.warning(
                        f"  Epoch {epoch_num}: no checkpoint file found to snapshot under {epoch_checkpoint_dir}"
                    )
                    return

                target_ckpt = epoch_checkpoint_dir / f'epoch_{epoch_num:03d}.pt'
                shutil.copy2(source_ckpt, target_ckpt)
                logger.info(f"  Saved continuous epoch checkpoint: {target_ckpt.name}")
            except Exception as e:
                logger.warning(f"  Failed to snapshot continuous epoch checkpoint: {e}")

        return _callback

    def _find_saved_epoch_checkpoint(self, weights_dir: Path, epoch: int) -> Optional[Path]:
        if not weights_dir.exists():
            return None

        direct_candidates = [
            weights_dir / f'epoch{epoch}.pt',
            weights_dir / f'epoch_{epoch}.pt',
            weights_dir / f'epoch-{epoch}.pt',
            weights_dir / f'epoch{epoch:03d}.pt',
            weights_dir / f'epoch_{epoch:03d}.pt',
        ]
        for candidate in direct_candidates:
            if candidate.exists():
                return candidate

        for candidate in sorted(weights_dir.glob('epoch*.pt')):
            numbers = re.findall(r'\d+', candidate.stem)
            if numbers and int(numbers[-1]) == epoch:
                return candidate

        if epoch == self.epochs:
            last_pt = weights_dir / 'last.pt'
            if last_pt.exists():
                return last_pt

        return None

    def _update_config_feature_dim(self, dim: int):
        self.config['DETECTION']['FEATURE_DIM'] = dim
        vis = self.config['VISUALIZATION']
        vis['ENCODER_DIMS'] = [dim, dim//2, dim//2, dim//2, 2]
        vis['DECODER_DIMS'] = [2, dim//2, dim//2, dim//2, dim]
        vis.setdefault('SEMANTIC_LAMBDA', 0.35)
        vis.setdefault('SEMANTIC_EDGE_LABEL_BOOST', 0.15)
        vis.setdefault('SEMANTIC_EDGE_STATUS_BOOST', 0.10)
        vis.setdefault('SEMANTIC_STATUS_WEIGHTS', {
            "0": 1.0,
            "1": 0.85,
            "2": 0.60,
            "3": 0.35
        })
        vis.setdefault('BG_WHITE_MARGIN_THRESHOLD', 0.06)
        vis.setdefault('BG_WHITE_COLOR_SCALE', 0.92)
        vis.setdefault('BG_WHITE_DIFF_SCALE', 1.00)
        vis.setdefault('BALANCED_RENDER_MAX_PER_CLASS', 2500)
        self._save_config()

    def _get_detection_semantic_settings(self) -> Dict:
        vis = self.config.setdefault('VISUALIZATION', {})
        vis.setdefault('SEMANTIC_LAMBDA', 0.35)
        vis.setdefault('SEMANTIC_EDGE_LABEL_BOOST', 0.15)
        vis.setdefault('SEMANTIC_EDGE_STATUS_BOOST', 0.10)
        vis.setdefault('SEMANTIC_STATUS_WEIGHTS', {
            "0": 1.0,
            "1": 0.85,
            "2": 0.60,
            "3": 0.35
        })
        vis.setdefault('BG_WHITE_MARGIN_THRESHOLD', 0.06)
        vis.setdefault('BG_WHITE_COLOR_SCALE', 0.92)
        vis.setdefault('BG_WHITE_DIFF_SCALE', 1.00)
        vis.setdefault('BALANCED_RENDER_MAX_PER_CLASS', 2500)
        return vis

    def _build_detection_semantic_metadata(self, available_epochs: List[int],
                                           time_step_nums,
                                           shared_count: int,
                                           total_features: int) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Optional[np.ndarray]]:
        epoch_counts: List[int] = []
        try:
            raw_counts = [int(x) for x in np.asarray(time_step_nums).astype(np.int64).tolist()]
            if len(raw_counts) == len(available_epochs):
                epoch_counts = raw_counts
        except Exception:
            epoch_counts = []

        if not epoch_counts:
            epoch_counts = [int(shared_count)] * len(available_epochs)

        sample_epochs: List[np.ndarray] = []
        sample_labels: List[np.ndarray] = []
        sample_status: List[np.ndarray] = []

        for epoch, expected_count in zip(available_epochs, epoch_counts):
            source_epoch_dir = self.model_dir / f'Epoch_{epoch}'
            labels_path = source_epoch_dir / 'instance_labels.npy'
            if not labels_path.exists():
                logger.warning(f"  Epoch {epoch} 缺少 instance_labels.npy，跳过检测语义增强")
                return None, None, None

            labels = np.load(labels_path).astype(np.int64)
            actual_count = min(len(labels), int(expected_count))
            labels = labels[:actual_count]

            status, _ = self._load_detection_annotations(epoch, actual_count)
            status = status[:actual_count].astype(np.int64)

            sample_epochs.append(np.full((actual_count,), int(epoch), dtype=np.int64))
            sample_labels.append(labels)
            sample_status.append(status)

        epoch_arr = np.concatenate(sample_epochs, axis=0)
        label_arr = np.concatenate(sample_labels, axis=0)
        status_arr = np.concatenate(sample_status, axis=0)

        if len(epoch_arr) != int(total_features):
            logger.warning(
                f"  检测语义元数据长度 ({len(epoch_arr)}) 与特征向量数 ({int(total_features)}) 不一致，"
                "本轮将跳过语义增强。"
            )
            return None, None, None

        return epoch_arr, label_arr, status_arr

    def _apply_detection_semantic_edge_weights(self, edge_to: np.ndarray, edge_from: np.ndarray,
                                               probs: np.ndarray,
                                               sample_labels: Optional[np.ndarray],
                                               sample_status: Optional[np.ndarray],
                                               vis_cfg: Dict) -> np.ndarray:
        if sample_labels is None or sample_status is None or len(probs) == 0:
            return probs

        label_boost = float(vis_cfg.get('SEMANTIC_EDGE_LABEL_BOOST', 0.15))
        status_boost = float(vis_cfg.get('SEMANTIC_EDGE_STATUS_BOOST', 0.10))
        if label_boost <= 0.0 and status_boost <= 0.0:
            return probs

        weights = np.ones_like(probs, dtype=np.float32)
        if label_boost > 0.0:
            same_label = sample_labels[edge_to] == sample_labels[edge_from]
            weights += label_boost * same_label.astype(np.float32)
        if status_boost > 0.0:
            same_status = sample_status[edge_to] == sample_status[edge_from]
            weights += status_boost * same_status.astype(np.float32)

        weighted = probs.astype(np.float32) * weights
        weighted = weighted / (weighted.max() + 1e-3)
        return weighted

    def _save_config(self):
        with open(self.data_dir / 'config.json', 'w') as f:
            json.dump(self.config, f, indent=4, ensure_ascii=False)

    def _read_detection_meta(self, epoch_dir: Path) -> Dict:
        meta_path = epoch_dir / 'detection_meta.json'
        if meta_path.exists():
            with open(meta_path, 'r') as f:
                return json.load(f)

        legacy_meta_path = epoch_dir / 'index.json'
        if legacy_meta_path.exists():
            try:
                with open(legacy_meta_path, 'r') as f:
                    legacy_data = json.load(f)
                if isinstance(legacy_data, dict):
                    return legacy_data
            except Exception:
                return {}
        return {}

    def _epoch_matches_current_feature_setup(self, meta: Dict) -> bool:
        if not meta:
            return False
        if not str(meta.get('anchoring_mode', '')).startswith('gt_static'):
            return False
        if meta.get('feature_source') != self.feature_source:
            return False
        try:
            saved_shrink = float(meta.get('roi_shrink', 1.0))
        except (TypeError, ValueError):
            return False
        return abs(saved_shrink - float(self.roi_shrink)) < 1e-8

    def _migrate_detection_epoch_layout(self, epoch_dir: Path):
        legacy_index_path = epoch_dir / 'index.json'
        meta_path = epoch_dir / 'detection_meta.json'
        subject_pt = epoch_dir / 'subject_model.pt'
        subject_pth = epoch_dir / 'subject_model.pth'

        if legacy_index_path.exists():
            try:
                with open(legacy_index_path, 'r') as f:
                    legacy_data = json.load(f)
                if isinstance(legacy_data, dict):
                    with open(meta_path, 'w') as f:
                        json.dump(legacy_data, f, indent=2)
                    legacy_index_path.unlink()
                    logger.info(f"Migrated detection metadata: {epoch_dir.name}/index.json -> detection_meta.json")
            except Exception as e:
                logger.warning(f"Failed to migrate legacy index.json in {epoch_dir}: {e}")

        if subject_pt.exists() and not subject_pth.exists():
            import shutil
            shutil.copy2(subject_pt, subject_pth)

    def _discover_voc_root(self) -> Path:
        candidates = [
            self.data_dir / "VOCdevkit" / "VOC2007",
            self.data_dir / "VOC2007",
        ]
        for candidate in candidates:
            if (candidate / "Annotations").exists() and (candidate / "JPEGImages").exists():
                return candidate
        raise FileNotFoundError(
            f"GT static anchoring requires VOC annotations, but no VOC root was found under {self.data_dir}"
        )

    def _build_gt_anchored_instances(self, train_img_dir: Path) -> List[Dict]:
        class_map = {name: idx for idx, name in enumerate(self.classes)}
        voc_root = self._discover_voc_root()
        ann_dir = voc_root / "Annotations"

        train_images = sorted(list(train_img_dir.glob("*.jpg")) + list(train_img_dir.glob("*.png")))
        if not train_images:
            raise FileNotFoundError(f"No training images found under {train_img_dir}")

        instances = []
        for img_path in train_images:
            xml_path = ann_dir / f"{img_path.stem}.xml"
            if not xml_path.exists():
                raise FileNotFoundError(f"Missing VOC annotation for {img_path.name}: {xml_path}")

            root = ET.parse(xml_path).getroot()
            obj_idx = -1
            for obj in root.findall("object"):
                obj_idx += 1
                cls_name = obj.findtext("name")
                if cls_name not in class_map:
                    continue
                difficult = obj.findtext("difficult")
                if difficult is not None and difficult.strip() == "1":
                    continue

                bbox = obj.find("bndbox")
                if bbox is None:
                    continue

                x1 = float(bbox.findtext("xmin", "0"))
                y1 = float(bbox.findtext("ymin", "0"))
                x2 = float(bbox.findtext("xmax", "0"))
                y2 = float(bbox.findtext("ymax", "0"))
                if x2 <= x1 or y2 <= y1:
                    continue

                instances.append({
                    "instance_id": f"{img_path.stem}_{obj_idx}",
                    "image_id": img_path.stem,
                    "gt_index": obj_idx,
                    "image_path": str(img_path),
                    "class_name": cls_name,
                    "class_id": class_map[cls_name],
                    "box_xyxy": [x1, y1, x2, y2],
                })

        if not instances:
            raise RuntimeError(f"No valid GT instances found for classes {self.classes}")

        return instances

    def _prepare_phase2_shared_indices(self, available_epochs: List[int]) -> int:
        """
        singleVis assumes the same sample-index space across epochs.
        Detection epochs contain variable numbers of RoI instances, so we
        create a shared prefix index for all epochs using the minimum size.
        """
        epoch_sizes = {}
        for epoch in available_epochs:
            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            train_data = np.load(epoch_dir / 'train_data.npy', mmap_mode='r')
            epoch_sizes[epoch] = len(train_data)

        shared_count = min(epoch_sizes.values())
        if shared_count <= 0:
            raise RuntimeError("Phase 2 failed: at least one epoch has empty train_data.npy")

        logger.info(f"Using shared Phase 2 sample count: {shared_count} (epoch sizes: {epoch_sizes})")

        shared_indices = list(range(shared_count))
        for epoch in available_epochs:
            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            index_path = epoch_dir / 'index.json'
            with open(index_path, 'w') as f:
                json.dump(shared_indices, f)

        self.config['TRAINING']['train_num'] = shared_count
        self._save_config()
        return shared_count

    def _discover_completed_epochs(self) -> List[int]:
        completed = []
        if not self.model_dir.exists():
            return completed

        for epoch_dir in self.model_dir.iterdir():
            if not epoch_dir.is_dir() or not epoch_dir.name.startswith('Epoch_'):
                continue
            try:
                epoch_num = int(epoch_dir.name.split('_')[1])
            except (IndexError, ValueError):
                continue
            if (epoch_dir / 'train_data.npy').exists():
                completed.append(epoch_num)
        return sorted(completed)

    # ── Phase 2：TimeVis 训练（与分类版完全相同的流程） ──────────────────────
    def phase2_timevis(self):
        """
        用与分类任务完全相同的 TimeVis 流程训练投影模型，
        然后为每个 epoch 生成 embedding.npy / scale.npy / bgimg.png
        """
        if not TIMEVIS_AVAILABLE:
            raise RuntimeError("TimeVis 模块不可用，请检查 Vis/ 目录")

        logger.info("\n" + "="*60)
        logger.info("Phase 2: TimeVis 可视化训练（空间边 + 时间边）")
        logger.info("="*60)

        # 找出有 train_data.npy 的 epoch
        available_epochs = sorted([
            int(d.name.split('_')[1])
            for d in self.model_dir.iterdir()
            if d.is_dir() and d.name.startswith('Epoch_')
            and (d / 'train_data.npy').exists()
        ])

        if not available_epochs:
            raise RuntimeError("没有找到任何 train_data.npy，请先运行 Phase 1")

        for epoch in available_epochs:
            self._migrate_detection_epoch_layout(self.model_dir / f'Epoch_{epoch}')

        shared_train_num = self._prepare_phase2_shared_indices(available_epochs)

        start_epoch = available_epochs[0]
        end_epoch   = available_epochs[-1]
        logger.info(f"可用 epochs: {available_epochs}")

        # 更新 config
        self.config['EPOCH_START'] = start_epoch
        self.config['EPOCH_END']   = end_epoch
        self._save_config()

        if self.render_only:
            logger.info("\n[2.render] Re-exporting visuals from existing embeddings and TimeVis weights...")
            vis_cfg = self.config.get('VISUALIZATION', {})
            encoder_dims = vis_cfg.get('ENCODER_DIMS', [self.feature_dim, 128, 128, 128, 2])
            decoder_dims = vis_cfg.get('DECODER_DIMS', [2, 128, 128, 128, self.feature_dim])
            vis_model_path = self.experiment_dir / 'timevis_detection.pth'
            if not vis_model_path.exists():
                raise FileNotFoundError(f"Missing existing VisModel weights: {vis_model_path}")

            proxy_model = DetectionProxyModel(self.feature_dim, self.num_classes).to(self.device)
            proxy_model.eval()

            vis_model = VisModel(encoder_dims, decoder_dims).to(self.device)
            state = torch.load(vis_model_path, map_location=self.device)
            vis_model.load_state_dict(state['state_dict'])
            vis_model.eval()

            global_bounds = self._compute_global_preview_bounds(available_epochs)
            for epoch in available_epochs:
                epoch_dir = self._experiment_epoch_dir(epoch)
                embedding_path = epoch_dir / 'embedding.npy'
                if not embedding_path.exists():
                    raise FileNotFoundError(f"Missing existing embedding.npy: {embedding_path}")
                embeddings = np.load(embedding_path)
                embeddings = self._apply_undetected_origin(epoch, embeddings)
                np.save(embedding_path, embeddings)
                if not self.no_background:
                    self._generate_background(
                        epoch_dir,
                        embeddings,
                        vis_model,
                        proxy_model,
                        epoch,
                        bounds_override=global_bounds,
                    )
                self._generate_visualization_preview(epoch_dir, embeddings, epoch, global_bounds=global_bounds)
                bg_path = epoch_dir / 'bgimg.png'
                bgscale_path = epoch_dir / 'bgscale.npy'
                if bg_path.exists():
                    try:
                        shutil.copy2(bg_path, self.final_vis_dir / f'epoch_{epoch:03d}_bgraw.png')
                    except Exception:
                        pass
                if bgscale_path.exists():
                    try:
                        shutil.copy2(bgscale_path, self.final_vis_dir / f'epoch_{epoch:03d}_bgscale.npy')
                    except Exception:
                        pass
                logger.info(f"  [render-only] Epoch {epoch}: visuals regenerated")
            self._export_preview_animation()
            self._export_preview_animation(pattern='overlay_epoch_*.png', output_name='timevis_overlay_epochs.gif')
            self._export_preview_animation(pattern='balanced_epoch_*.png', output_name='timevis_epochs_balanced.gif')
            self._export_preview_animation(pattern='overlay_balanced_epoch_*.png', output_name='timevis_overlay_epochs_balanced.gif')
            if self.diagnose_projections:
                self._export_projection_diagnostics(available_epochs)
            logger.info("\n" + "="*60)
            logger.info("Render-only export completed!")
            logger.info("="*60)
            return

        if self.render_only:
            logger.info("\n[2.render] 直接使用已有 embedding.npy 导出散点图...")
            global_bounds = self._compute_global_preview_bounds(available_epochs)
            for epoch in available_epochs:
                epoch_dir = self._experiment_epoch_dir(epoch)
                embedding_path = epoch_dir / 'embedding.npy'
                if not embedding_path.exists():
                    raise FileNotFoundError(f"找不到已有 embedding.npy: {embedding_path}")
                embeddings = np.load(embedding_path)
                embeddings = self._apply_undetected_origin(epoch, embeddings)
                np.save(embedding_path, embeddings)
                self._generate_visualization_preview(epoch_dir, embeddings, epoch, global_bounds=global_bounds)
                bg_path = epoch_dir / 'bgimg.png'
                bgscale_path = epoch_dir / 'bgscale.npy'
                if bg_path.exists():
                    try:
                        shutil.copy2(bg_path, self.final_vis_dir / f'epoch_{epoch:03d}_bgraw.png')
                    except Exception:
                        pass
                if bgscale_path.exists():
                    try:
                        shutil.copy2(bgscale_path, self.final_vis_dir / f'epoch_{epoch:03d}_bgscale.npy')
                    except Exception:
                        pass
                logger.info(f"  ✓ Epoch {epoch}: 已导出散点图")
            self._export_preview_animation()
            self._export_preview_animation(pattern='overlay_epoch_*.png', output_name='timevis_overlay_epochs.gif')
            self._export_preview_animation(pattern='balanced_epoch_*.png', output_name='timevis_epochs_balanced.gif')
            self._export_preview_animation(pattern='overlay_balanced_epoch_*.png', output_name='timevis_overlay_epochs_balanced.gif')
            if self.diagnose_projections:
                self._export_projection_diagnostics(available_epochs)
            logger.info("\n" + "="*60)
            logger.info("✓ Render-only 导出完成！")
            logger.info("="*60)
            return

        vis_cfg = self.config.get('VISUALIZATION', {})
        encoder_dims = vis_cfg.get('ENCODER_DIMS', [self.feature_dim, 128, 128, 128, 2])
        decoder_dims = vis_cfg.get('DECODER_DIMS', [2, 128, 128, 128, self.feature_dim])
        n_neighbors  = vis_cfg.get('N_NEIGHBORS', self.n_neighbors)
        s_n_epochs   = vis_cfg.get('S_N_EPOCHS',  self.s_n_epochs)
        t_n_epochs   = vis_cfg.get('T_N_EPOCHS',  self.t_n_epochs)
        max_vis_ep   = vis_cfg.get('MAX_EPOCH',   self.max_vis_epoch)
        patient      = vis_cfg.get('PATIENT',     self.patient)

        # 代理模型（供 NormalDataProvider 使用）
        proxy_model = DetectionProxyModel(self.feature_dim, self.num_classes)
        proxy_model = proxy_model.to(self.device)

        # ── 2.1 构建空间复形 ──────────────────────────────────────────────────
        logger.info("\n[2.1] 构建空间复形...")
        t0 = time.time()

        data_provider = NormalDataProvider(
            content_path=str(self.data_dir),
            model=proxy_model,
            epoch_start=start_epoch,
            epoch_end=end_epoch,
            epoch_period=1,
            device=self.device,
            classes=self.classes,
            epoch_name='Epoch',
            verbose=1,
        )

        train_num = data_provider.train_num
        init_num  = min(300, train_num)
        logger.info(f"  每 epoch 实例数: {train_num}，INIT_NUM: {init_num}")

        spatial_cons = kcSpatialEdgeConstructor(
            data_provider=data_provider,
            init_num=init_num,
            s_n_epochs=s_n_epochs,
            b_n_epochs=0,
            n_neighbors=n_neighbors,
            MAX_HAUSDORFF=None,
            ALPHA=0,
            BETA=0.1,
        )
        (s_edge_to, s_edge_from, s_probs,
         feature_vectors, time_step_nums, time_step_idxs_list,
         knn_indices, sigmas, rhos, attention) = spatial_cons.construct()

        vis_cfg = self._get_detection_semantic_settings()
        sample_epochs, sample_labels, sample_status = self._build_detection_semantic_metadata(
            available_epochs=available_epochs,
            time_step_nums=time_step_nums,
            shared_count=shared_train_num,
            total_features=len(feature_vectors),
        )

        t1 = time.time()
        logger.info(f"  ✓ 空间复形构建完成 ({t1-t0:.1f}s)，空间边: {len(s_edge_to)}")

        # ── 2.2 构建时间复形 ──────────────────────────────────────────────────
        logger.info("\n[2.2] 构建时间复形...")
        t2 = time.time()

        temporal_cons = GlobalTemporalEdgeConstructor(
            X=feature_vectors,
            time_step_nums=time_step_nums,
            sigmas=sigmas,
            rhos=rhos,
            n_neighbors=n_neighbors,
            n_epochs=t_n_epochs,
        )
        t_edge_to, t_edge_from, t_probs = temporal_cons.construct()

        t3 = time.time()
        logger.info(f"  ✓ 时间复形构建完成 ({t3-t2:.1f}s)，时间边: {len(t_edge_to)}")

        # ── 2.3 合并边 ────────────────────────────────────────────────────────
        edge_to   = np.concatenate([s_edge_to,   t_edge_to],   axis=0)
        edge_from = np.concatenate([s_edge_from, t_edge_from], axis=0)
        probs     = np.concatenate([s_probs,     t_probs],     axis=0)
        probs     = probs / (probs.max() + 1e-3)
        keep      = probs > 1e-3
        edge_to, edge_from, probs = edge_to[keep], edge_from[keep], probs[keep]
        probs = self._apply_detection_semantic_edge_weights(
            edge_to=edge_to,
            edge_from=edge_from,
            probs=probs,
            sample_labels=sample_labels,
            sample_status=sample_status,
            vis_cfg=vis_cfg,
        )
        logger.info(f"  合并后总边数: {len(edge_to)}")

        # ── 2.4 训练 VisModel ─────────────────────────────────────────────────
        logger.info("\n[2.4] 训练 VisModel...")
        t4 = time.time()

        use_detection_semantic = (
            self.config.get('DETECTION', {}).get('MODEL') == 'fasterrcnn_resnet50_fpn' and
            sample_epochs is not None and
            sample_labels is not None and
            sample_status is not None and
            float(vis_cfg.get('SEMANTIC_LAMBDA', 0.0)) > 0.0
        )
        if use_detection_semantic:
            dataset = DetectionSemanticDataHandler(
                edge_to, edge_from, feature_vectors, attention,
                sample_epochs=sample_epochs,
                sample_labels=sample_labels,
                sample_status=sample_status,
            )
            logger.info(
                "  ✓ 启用检测语义增强: semantic_lambda=%.3f, label_boost=%.3f, status_boost=%.3f",
                float(vis_cfg.get('SEMANTIC_LAMBDA', 0.0)),
                float(vis_cfg.get('SEMANTIC_EDGE_LABEL_BOOST', 0.0)),
                float(vis_cfg.get('SEMANTIC_EDGE_STATUS_BOOST', 0.0)),
            )
        else:
            dataset  = DataHandler(edge_to, edge_from, feature_vectors, attention)
            logger.info("  · 本轮未启用检测语义增强，回退为标准 TimeVis loss")

        n_samples = int(np.sum(s_n_epochs * probs) // 1)
        if len(edge_to) > pow(2, 24):
            sampler = CustomWeightedRandomSampler(probs, n_samples, replacement=True)
        else:
            sampler = WeightedRandomSampler(probs, n_samples, replacement=True)

        num_workers = 0 if platform.system() == 'Windows' else 4
        edge_loader = DataLoader(dataset, batch_size=1000, sampler=sampler,
                                 num_workers=num_workers)

        vis_model = VisModel(encoder_dims, decoder_dims).to(self.device)
        vis_model_path = self.experiment_dir / 'timevis_detection.pth'
        if self.render_only:
            if not vis_model_path.exists():
                raise FileNotFoundError(f"找不到已有的 VisModel 权重: {vis_model_path}")
            state = torch.load(vis_model_path, map_location=self.device)
            vis_model.load_state_dict(state['state_dict'])
            logger.info("  ✓ 已加载现有 VisModel，跳过训练")
        else:
            optimizer    = torch.optim.Adam(vis_model.parameters(), lr=0.01, weight_decay=1e-5)
            lr_scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=4, gamma=0.1)

            _a, _b = find_ab_params(1.0, 0.1)
            umap_loss_fn = UmapLoss(5, self.device, _a, _b, repulsion_strength=1.0)
            recon_loss_fn = ReconstructionLoss(beta=1.0)
            if use_detection_semantic:
                status_weights_cfg = vis_cfg.get('SEMANTIC_STATUS_WEIGHTS', {})
                status_weights = {}
                if isinstance(status_weights_cfg, dict):
                    for key, value in status_weights_cfg.items():
                        try:
                            status_weights[int(key)] = float(value)
                        except Exception:
                            continue
                criterion = DetectionSemanticSingleVisLoss(
                    umap_loss_fn,
                    recon_loss_fn,
                    lambd=1.0,
                    semantic_classifier_getter=self._get_epoch_background_classifier,
                    num_classes=self.num_classes,
                    semantic_lambd=float(vis_cfg.get('SEMANTIC_LAMBDA', 0.35)),
                    semantic_status_weights=status_weights,
                    device=self.device,
                )
                trainer = DetectionSemanticSingleVisTrainer(
                    vis_model, criterion, optimizer, lr_scheduler, edge_loader, self.device
                )
            else:
                criterion = SingleVisLoss(umap_loss_fn, recon_loss_fn, lambd=1.0)
                trainer = SingleVisTrainer(
                    vis_model, criterion, optimizer, lr_scheduler, edge_loader, self.device
                )
            trainer.train(patient, max_vis_ep)

            t5 = time.time()
            logger.info(f"  ✓ VisModel 训练完成 ({t5-t4:.1f}s)")

            torch.save({'state_dict': vis_model.state_dict()}, vis_model_path)

        # ── 2.5 生成每个 epoch 的嵌入和背景图 ────────────────────────────────
        logger.info("\n[2.5] 生成各 epoch 嵌入和导出图...")
        vis_model.eval()

        all_epoch_embeddings = {}
        for epoch in available_epochs:
            source_epoch_dir = self.model_dir / f'Epoch_{epoch}'
            epoch_dir = self._experiment_epoch_dir(epoch)
            train_data = np.load(source_epoch_dir / 'train_data.npy')  # (N, D)

            # 批量投影
            embeddings = self._project_features(vis_model, train_data)
            embeddings = self._apply_undetected_origin(epoch, embeddings)
            all_epoch_embeddings[epoch] = embeddings
            np.save(epoch_dir / 'embedding.npy', embeddings)

            # scale.npy
            x_min, x_max = embeddings[:, 0].min(), embeddings[:, 0].max()
            y_min, y_max = embeddings[:, 1].min(), embeddings[:, 1].max()
            np.save(epoch_dir / 'scale.npy',
                    np.array([x_min, y_min, x_max, y_max]))

            # bgimg.png（用 decoder + proxy_model 生成决策边界背景）
        global_bounds = self._compute_global_preview_bounds(available_epochs)
        if not self.no_background:
            for epoch in available_epochs:
                epoch_dir = self._experiment_epoch_dir(epoch)
                embeddings = all_epoch_embeddings[epoch]
                self._generate_background(
                    epoch_dir,
                    embeddings,
                    vis_model,
                    proxy_model,
                    epoch,
                    bounds_override=global_bounds,
                )
                bg_path = epoch_dir / 'bgimg.png'
                bgscale_path = epoch_dir / 'bgscale.npy'
                if bg_path.exists():
                    try:
                        shutil.copy2(bg_path, self.final_vis_dir / f'epoch_{epoch:03d}_bgraw.png')
                    except Exception:
                        pass
                if bgscale_path.exists():
                    try:
                        shutil.copy2(bgscale_path, self.final_vis_dir / f'epoch_{epoch:03d}_bgscale.npy')
                    except Exception:
                        pass

        for epoch in available_epochs:
            epoch_dir = self.model_dir / f'Epoch_{epoch}'
            embeddings = all_epoch_embeddings[epoch]
            self._generate_visualization_preview(epoch_dir, embeddings, epoch, global_bounds=global_bounds)
            logger.info(f"  ✓ Epoch {epoch}: {len(embeddings)} 个实例")

        self._export_preview_animation()
        self._export_preview_animation(pattern='overlay_epoch_*.png', output_name='timevis_overlay_epochs.gif')
        self._export_preview_animation(pattern='balanced_epoch_*.png', output_name='timevis_epochs_balanced.gif')
        self._export_preview_animation(pattern='overlay_balanced_epoch_*.png', output_name='timevis_overlay_epochs_balanced.gif')
        if self.diagnose_projections:
            self._export_projection_diagnostics(available_epochs)

        logger.info("\n" + "="*60)
        logger.info("✓ Phase 2 完成！")
        logger.info("="*60)

    def _project_features(self, vis_model: nn.Module,
                           features: np.ndarray, batch_size: int = 1000) -> np.ndarray:
        """批量将高维特征投影到 2D"""
        vis_model.eval()
        results = []
        for i in range(0, len(features), batch_size):
            batch = torch.FloatTensor(features[i:i+batch_size]).to(self.device)
            with torch.no_grad():
                emb = vis_model.encoder(batch).cpu().numpy()
            results.append(emb)
        return np.concatenate(results, axis=0)

    def _get_epoch_background_classifier(self, epoch: int) -> Optional[nn.Module]:
        """
        For Faster R-CNN experiments, load the real RoI classifier head
        (cls_score) from the epoch checkpoint so background rendering uses the
        detector's actual classification head instead of the proxy model.
        """
        det_cfg = self.config.get('DETECTION', {})
        if det_cfg.get('MODEL') != 'fasterrcnn_resnet50_fpn':
            return None

        cache = getattr(self, '_epoch_background_classifier_cache', None)
        if cache is None:
            cache = {}
            self._epoch_background_classifier_cache = cache
        if epoch in cache:
            return cache[epoch]

        ckpt_path = self.model_dir / 'frcnn_runs' / 'continuous_train' / 'epoch_checkpoints' / f'epoch_{epoch:03d}.pt'
        if not ckpt_path.exists():
            logger.warning(f"  Epoch {epoch} 缺少 Faster R-CNN checkpoint，背景图回退为代理分类器")
            cache[epoch] = None
            return None

        payload = torch.load(ckpt_path, map_location=self.device)
        state = payload.get('model_state_dict', payload)
        weight_key = 'roi_heads.box_predictor.cls_score.weight'
        bias_key = 'roi_heads.box_predictor.cls_score.bias'
        if weight_key not in state or bias_key not in state:
            logger.warning(f"  Epoch {epoch} 的 checkpoint 缺少 cls_score，背景图回退为代理分类器")
            cache[epoch] = None
            return None

        weight = state[weight_key]
        bias = state[bias_key]
        classifier = nn.Linear(int(weight.shape[1]), int(weight.shape[0]))
        classifier.weight.data.copy_(weight)
        classifier.bias.data.copy_(bias)
        for param in classifier.parameters():
            param.requires_grad = False
        classifier = classifier.to(self.device)
        classifier.eval()
        cache[epoch] = classifier
        return classifier

    def _get_semantic_palette(self, pastel_factor: float = 0.18) -> np.ndarray:
        import matplotlib.pyplot as plt

        class_names = [str(c).lower() for c in self.classes]
        if class_names == ['car', 'van', 'truck', 'tram']:
            base = np.array([
                [0.08, 0.45, 0.86],  # car: saturated blue
                [0.90, 0.28, 0.14],  # van: orange-red
                [0.72, 0.26, 0.76],  # truck: purple-magenta
                [0.00, 0.66, 0.64],  # tram: teal
            ], dtype=np.float32)
        else:
            cmap = plt.colormaps.get_cmap('tab10')
            denom = max(self.num_classes - 1, 1)
            base = np.array([cmap(i / denom)[:3] for i in range(self.num_classes)], dtype=np.float32)
        return base * (1.0 - pastel_factor) + pastel_factor * np.ones_like(base, dtype=np.float32)

    def _get_balanced_render_indices(self, labels: np.ndarray, max_per_class: int) -> np.ndarray:
        labels = np.asarray(labels)
        if max_per_class <= 0 or len(labels) == 0:
            return np.arange(len(labels), dtype=np.int64)

        rng = np.random.default_rng(42)
        selected = []
        for lbl in np.unique(labels):
            cls_idx = np.where(labels == lbl)[0]
            if len(cls_idx) <= max_per_class:
                selected.append(cls_idx)
            else:
                picked = np.sort(rng.choice(cls_idx, size=max_per_class, replace=False))
                selected.append(picked)
        if not selected:
            return np.arange(len(labels), dtype=np.int64)
        merged = np.concatenate(selected)
        merged.sort()
        return merged.astype(np.int64)

    def _get_figure_size(self, bounds: Tuple[float, float, float, float],
                         max_side: float = 8.0, min_side: float = 5.8) -> Tuple[float, float]:
        return max_side, max_side

    def _normalize_bounds(self, bounds: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
        x_min, y_min, x_max, y_max = (float(v) for v in bounds)
        if x_min > x_max:
            x_min, x_max = x_max, x_min
        if y_min > y_max:
            y_min, y_max = y_max, y_min
        return (x_min, y_min, x_max, y_max)

    def _square_bounds(self, bounds: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
        x_min, y_min, x_max, y_max = self._normalize_bounds(bounds)
        width = max(float(x_max - x_min), 1e-6)
        height = max(float(y_max - y_min), 1e-6)
        side = max(width, height)
        cx = (x_min + x_max) * 0.5
        cy = (y_min + y_max) * 0.5
        half = side * 0.5
        return (cx - half, cy - half, cx + half, cy + half)

    def _compute_detection_accuracy(self, status: np.ndarray) -> float:
        if status is None or len(status) == 0:
            return 0.0
        return float(np.mean(status == DETECTION_STATUS_CORRECT))

    def _load_epoch_detection_metrics(self, epoch: int) -> Optional[Dict[str, float]]:
        history_path = self.model_dir / 'frcnn_runs' / 'continuous_train' / 'training_history.json'
        if not history_path.exists():
            return None

        if self._frcnn_history_cache is None:
            try:
                with open(history_path, 'r', encoding='utf-8') as f:
                    payload = json.load(f)
                if isinstance(payload, list):
                    self._frcnn_history_cache = payload
                else:
                    self._frcnn_history_cache = []
            except Exception as e:
                logger.warning(f"  读取 Faster R-CNN training_history.json 失败: {e}")
                self._frcnn_history_cache = []

        for entry in self._frcnn_history_cache:
            try:
                if int(entry.get('epoch', -1)) != int(epoch):
                    continue
                map50 = entry.get('val_map50', entry.get('map50'))
                map50_95 = entry.get('val_map50_95', entry.get('map50_95'))
                metrics = {}
                if map50 is not None:
                    metrics['map50'] = float(map50)
                if map50_95 is not None:
                    metrics['map50_95'] = float(map50_95)
                return metrics or None
            except Exception:
                continue
        return None

    def _build_prediction_title(self, epoch: int, status: np.ndarray) -> str:
        metrics = self._load_epoch_detection_metrics(epoch)
        if metrics is not None and 'map50' in metrics:
            map50 = metrics['map50'] * 100.0
            if 'map50_95' in metrics:
                map50_95 = metrics['map50_95'] * 100.0
                return f"Epoch {epoch} - Predictions (mAP50: {map50:.2f}%, mAP50-95: {map50_95:.2f}%)"
            return f"Epoch {epoch} - Predictions (mAP50: {map50:.2f}%)"

        gt_correct = self._compute_detection_accuracy(status) * 100.0
        return f"Epoch {epoch} - Predictions (GT-Correct: {gt_correct:.2f}%)"

    def _add_semantic_legend(self, ax, palette: np.ndarray):
        import matplotlib.lines as mlines

        handles = []
        for idx, class_name in enumerate(self.classes):
            handles.append(
                mlines.Line2D(
                    [], [], linestyle='none', marker='o', markersize=6.5,
                    markerfacecolor=tuple(palette[idx].tolist()),
                    markeredgecolor=tuple(palette[idx].tolist()),
                    label=class_name,
                )
            )
        ax.legend(
            handles=handles,
            loc='upper right',
            frameon=True,
            framealpha=0.80,
            fontsize=8.0,
            borderpad=0.35,
            handletextpad=0.35,
            labelspacing=0.3,
        )

    def _predict_background_semantics(self, epoch: int, feat: torch.Tensor,
                                      proxy_model: nn.Module) -> Tuple[np.ndarray, np.ndarray]:
        """
        Predict semantic labels and boundary-aware confidence strength for background
        rendering. This follows the original TimeVis decision-view idea:
          diff = (top1 - top2) / (top1 - topmin)
        so low-confidence boundary regions can be pushed towards white.
        """
        classifier = self._get_epoch_background_classifier(epoch)
        if classifier is not None:
            logits = classifier(feat)
            if logits.shape[1] >= self.num_classes + 1:
                fg_logits = logits[:, 1:self.num_classes + 1]
            else:
                fg_logits = logits[:, :self.num_classes]
        else:
            fg_logits = proxy_model.prediction(feat)[:, :self.num_classes]

        probs = torch.softmax(fg_logits, dim=1)
        pred = torch.argmax(probs, dim=1).detach().cpu().numpy().astype(np.int64)

        probs_np = probs.detach().cpu().numpy().astype(np.float32)
        if probs_np.shape[1] > 1:
            sort_preds = np.sort(probs_np, axis=1)
            numerator = sort_preds[:, -1] - sort_preds[:, -2]
            denominator = sort_preds[:, -1] - sort_preds[:, 0]
            relative_diff = numerator / (denominator + 1e-8)
        else:
            relative_diff = np.ones((len(pred),), dtype=np.float32)

        relative_diff = np.clip(relative_diff, 0.0, 1.0)
        return pred, relative_diff

    def _generate_background(self, epoch_dir: Path, embedding: np.ndarray,
                              vis_model: nn.Module, proxy_model: nn.Module,
                              epoch: int,
                              bounds_override: Tuple[float, float, float, float] = None):
        """
        生成决策边界背景图：
          网格点 → decoder → 分类头预测 → 类别颜色
        对 Faster R-CNN 实验，优先使用真实 cls_score 头上色。
        """
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            from PIL import Image

            res = self.resolution
            if bounds_override is not None:
                x_min, y_min, x_max, y_max = self._normalize_bounds(bounds_override)
            else:
                x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
                y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
                pad_x = (x_max - x_min) * 0.1
                pad_y = (y_max - y_min) * 0.1
                x_min -= pad_x; x_max += pad_x
                y_min -= pad_y; y_max += pad_y
                x_min, y_min, x_max, y_max = self._normalize_bounds((x_min, y_min, x_max, y_max))

            xx, yy = np.meshgrid(np.linspace(x_min, x_max, res),
                                  np.linspace(y_min, y_max, res))
            grid_2d = np.c_[xx.ravel(), yy.ravel()].astype(np.float32)

            # decoder: 2D → feature_dim
            vis_model.eval()
            proxy_model.eval()
            grid_tensor = torch.FloatTensor(grid_2d).to(self.device)

            preds = []
            margins = []
            for i in range(0, len(grid_tensor), 1000):
                batch = grid_tensor[i:i+1000]
                with torch.no_grad():
                    feat = vis_model.decoder(batch)          # (B, feature_dim)
                    pred, margin = self._predict_background_semantics(epoch, feat, proxy_model)
                preds.append(pred)
                margins.append(margin)
            preds = np.concatenate(preds).reshape(res, res)
            margins = np.concatenate(margins).reshape(res, res)

            # 对齐原版 TimeVis：背景并非纯 argmax 色块，而是依据
            # diff=(top1-top2)/(top1-topmin) 向白色插值；低 diff 区域直接接近白色。
            vis_cfg = self._get_detection_semantic_settings()
            margin_threshold = float(vis_cfg.get('BG_WHITE_MARGIN_THRESHOLD', 0.15))
            color_scale = float(vis_cfg.get('BG_WHITE_COLOR_SCALE', 0.50))
            diff_scale = float(vis_cfg.get('BG_WHITE_DIFF_SCALE', 0.90))

            palette = self._get_semantic_palette(pastel_factor=0.08)
            preds_flat = preds.reshape(-1).astype(np.int64)
            diff = margins.reshape(-1).astype(np.float32).copy()
            border_mask = diff < margin_threshold
            diff[border_mask] = 0.0
            diff = diff / (diff.max() + 1e-8)
            diff = diff * diff_scale

            color = palette[preds_flat][:, :3]
            diff = diff.reshape(-1, 1)
            color = diff * color_scale * color + (1.0 - diff) * np.ones_like(color, dtype=np.float32)
            bg = np.clip(color.reshape(res, res, 3) * 255.0, 0, 255).astype(np.uint8)

            Image.fromarray(bg, 'RGB').save(epoch_dir / 'bgimg.png')
            np.save(
                epoch_dir / 'bgscale.npy',
                np.array(self._normalize_bounds((x_min, y_min, x_max, y_max)), dtype=np.float32),
            )

        except Exception as e:
            logger.warning(f"  背景图生成失败 (epoch {epoch}): {e}")
            # 回退：密度图
            self._generate_density_background(epoch_dir, embedding, bounds_override=bounds_override)

    def _generate_density_background(self, epoch_dir: Path, embedding: np.ndarray,
                                     bounds_override: Tuple[float, float, float, float] = None):
        """回退方案：简单密度图"""
        try:
            from PIL import Image
            res = self.resolution
            if bounds_override is not None:
                x_min, y_min, x_max, y_max = self._normalize_bounds(bounds_override)
            else:
                x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
                y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
                x_min, y_min, x_max, y_max = self._normalize_bounds((x_min, y_min, x_max, y_max))
            xx, yy = np.meshgrid(np.linspace(x_min, x_max, res),
                                  np.linspace(y_min, y_max, res))
            density = np.zeros((res, res))
            for pt in embedding[::max(1, len(embedding)//500)]:
                density += np.exp(-((xx-pt[0])**2 + (yy-pt[1])**2) / 0.5)
            density = (density / (density.max() + 1e-8) * 255).astype(np.uint8)
            Image.fromarray(density, 'L').save(epoch_dir / 'bgimg.png')
            np.save(
                epoch_dir / 'bgscale.npy',
                np.array(self._normalize_bounds((x_min, y_min, x_max, y_max)), dtype=np.float32),
            )
        except Exception as e:
            logger.warning(f"  密度图生成也失败: {e}")

    def _generate_visualization_preview(self, epoch_dir: Path, embedding: np.ndarray, epoch: int,
                                        global_bounds: Tuple[float, float, float, float] = None):
        """生成纯点云二维可视化图片，用于观察聚类结构。"""
        try:
            labels_path = epoch_dir / 'instance_labels.npy'
            if not labels_path.exists():
                labels_path = self.model_dir / f'Epoch_{epoch}' / 'instance_labels.npy'
            if labels_path.exists():
                labels = np.load(labels_path)
            else:
                labels = np.zeros(len(embedding), dtype=np.int32)
            status, matched_pred_labels = self._load_detection_annotations(epoch, len(labels))
            pred_title = self._build_prediction_title(epoch, status)

            if global_bounds is not None:
                x_min, y_min, x_max, y_max = global_bounds
            else:
                x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
                y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
                pad_x = max((x_max - x_min) * 0.04, 1e-6)
                pad_y = max((y_max - y_min) * 0.04, 1e-6)
                x_min, x_max = x_min - pad_x, x_max + pad_x
                y_min, y_max = y_min - pad_y, y_max + pad_y
            bounds = self._square_bounds((x_min, y_min, x_max, y_max))
            self._render_scatter_plot(
                epoch_dir / 'vis_preview.png', embedding, labels, bounds, title=pred_title,
                status=status, matched_pred_labels=matched_pred_labels
            )
            self._render_scatter_plot(
                self.preview_dir / f'epoch_{epoch:03d}.png', embedding, labels, bounds, title=pred_title,
                status=status, matched_pred_labels=matched_pred_labels
            )
            self._render_scatter_plot(
                self.final_vis_dir / f'epoch_{epoch:03d}_scatter.png', embedding, labels, bounds, title=pred_title,
                status=status, matched_pred_labels=matched_pred_labels
            )
            vis_cfg = self._get_detection_semantic_settings()
            balanced_max = int(vis_cfg.get('BALANCED_RENDER_MAX_PER_CLASS', 0))
            balanced_idx = self._get_balanced_render_indices(labels, balanced_max)
            if 0 < len(balanced_idx) < len(labels):
                balanced_embedding = embedding[balanced_idx]
                balanced_labels = labels[balanced_idx]
                balanced_status = status[balanced_idx]
                balanced_pred_labels = matched_pred_labels[balanced_idx]
                balanced_title = f"{pred_title} [Balanced]"
                self._render_scatter_plot(
                    self.preview_dir / f'balanced_epoch_{epoch:03d}.png',
                    balanced_embedding,
                    balanced_labels,
                    bounds,
                    title=balanced_title,
                    status=balanced_status,
                    matched_pred_labels=balanced_pred_labels
                )
                self._render_scatter_plot(
                    self.final_vis_dir / f'epoch_{epoch:03d}_scatter_balanced.png',
                    balanced_embedding,
                    balanced_labels,
                    bounds,
                    title=balanced_title,
                    status=balanced_status,
                    matched_pred_labels=balanced_pred_labels
                )
            exp_epoch_dir = self._experiment_epoch_dir(epoch)
            bg_path = exp_epoch_dir / 'bgimg.png'
            bgscale_path = exp_epoch_dir / 'bgscale.npy'
            if bg_path.exists():
                if bgscale_path.exists():
                    bg_bounds_arr = np.load(bgscale_path).astype(np.float32)
                    bg_bounds = self._normalize_bounds(tuple(float(v) for v in bg_bounds_arr.tolist()))
                else:
                    bg_bounds = self._normalize_bounds(bounds)
                self._render_background_plot(
                    self.final_vis_dir / f'epoch_{epoch:03d}_bgimg.png',
                    bounds,
                    bg_path,
                    bg_bounds,
                    title=pred_title,
                )
                self._render_overlay_plot(
                    epoch_dir / 'vis_overlay.png',
                    embedding,
                    labels,
                    bounds,
                    bg_path,
                    bg_bounds,
                    title=pred_title,
                    status=status,
                    matched_pred_labels=matched_pred_labels,
                )
                self._render_overlay_plot(
                    self.preview_dir / f'overlay_epoch_{epoch:03d}.png',
                    embedding,
                    labels,
                    bounds,
                    bg_path,
                    bg_bounds,
                    title=pred_title,
                    status=status,
                    matched_pred_labels=matched_pred_labels,
                )
                self._render_overlay_plot(
                    self.final_vis_dir / f'epoch_{epoch:03d}_overlay.png',
                    embedding,
                    labels,
                    bounds,
                    bg_path,
                    bg_bounds,
                    title=pred_title,
                    status=status,
                    matched_pred_labels=matched_pred_labels,
                )
                if 0 < len(balanced_idx) < len(labels):
                    self._render_overlay_plot(
                        self.preview_dir / f'overlay_balanced_epoch_{epoch:03d}.png',
                        balanced_embedding,
                        balanced_labels,
                        bounds,
                        bg_path,
                        bg_bounds,
                        title=balanced_title,
                        status=balanced_status,
                        matched_pred_labels=balanced_pred_labels,
                    )
                    self._render_overlay_plot(
                        self.final_vis_dir / f'epoch_{epoch:03d}_overlay_balanced.png',
                        balanced_embedding,
                        balanced_labels,
                        bounds,
                        bg_path,
                        bg_bounds,
                        title=balanced_title,
                        status=balanced_status,
                        matched_pred_labels=balanced_pred_labels,
                    )
        except Exception as e:
            logger.warning(f"  预览图生成失败 (epoch {epoch}): {e}")

    def _apply_undetected_origin(self, epoch: int, embedding: np.ndarray) -> np.ndarray:
        """Move undetected GT-anchored instances to the origin for a simple baseline."""
        if not self.undetected_origin:
            return embedding
        source_epoch_dir = self.model_dir / f'Epoch_{epoch}'
        status_path = source_epoch_dir / 'detection_status.npy'
        scores_path = source_epoch_dir / 'detection_scores.npy'
        if status_path.exists():
            status = np.load(status_path)
            if len(status) != len(embedding):
                logger.warning(f"  Epoch {epoch} 的 detection_status 数量与 embedding 不一致，跳过未检出置原点")
                return embedding
            adjusted = embedding.copy()
            adjusted[status == DETECTION_STATUS_MISSED] = 0.0
            return adjusted
        if not scores_path.exists():
            logger.warning(f"  Epoch {epoch} 缺少 detection_scores.npy，跳过未检出置原点")
            return embedding
        scores = np.load(scores_path)
        if len(scores) != len(embedding):
            logger.warning(f"  Epoch {epoch} 的 detection_scores 数量与 embedding 不一致，跳过未检出置原点")
            return embedding
        adjusted = embedding.copy()
        adjusted[scores <= 0] = 0.0
        return adjusted

    def _load_detection_annotations(self, epoch: int, n_samples: int) -> Tuple[np.ndarray, np.ndarray]:
        """
        Load per-instance detection status and matched predicted labels.
        status:
          0 correct
          1 misclassified with sufficient IoU
          2 low-IoU / weak overlap
          3 missed
        """
        source_epoch_dir = self.model_dir / f'Epoch_{epoch}'
        status_path = source_epoch_dir / 'detection_status.npy'
        pred_labels_path = source_epoch_dir / 'matched_pred_labels.npy'
        scores_path = source_epoch_dir / 'detection_scores.npy'
        status = np.zeros(n_samples, dtype=np.int64)
        pred_labels = np.full(n_samples, -1, dtype=np.int64)

        if status_path.exists():
            loaded_status = np.load(status_path)
            if len(loaded_status) == n_samples:
                status = loaded_status.astype(np.int64)
            else:
                logger.warning(f"  Epoch {epoch} 的 detection_status 数量与 labels 不一致，回退到 detection_scores")

        if pred_labels_path.exists():
            loaded_pred_labels = np.load(pred_labels_path)
            if len(loaded_pred_labels) == n_samples:
                pred_labels = loaded_pred_labels.astype(np.int64)

        if (not status_path.exists()) and scores_path.exists():
            scores = np.load(scores_path)
            if len(scores) == n_samples:
                status[scores <= 0] = DETECTION_STATUS_MISSED
            else:
                logger.warning(f"  Epoch {epoch} 的 detection_scores 数量与 labels 不一致，跳过状态标记")

        return status, pred_labels

    def _render_scatter_plot(self, output_path: Path, embedding: np.ndarray, labels: np.ndarray,
                             bounds: Tuple[float, float, float, float], title: str = "",
                             status: np.ndarray = None, matched_pred_labels: np.ndarray = None):
        """统一的二维散点图导出逻辑。"""
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        bounds = self._normalize_bounds(bounds)
        x_min, y_min, x_max, y_max = bounds
        fig, ax = plt.subplots(figsize=self._get_figure_size(bounds), dpi=220)
        ax.set_facecolor('white')
        correct_s = 25
        incorrect_outer_s = 49
        incorrect_inner_s = 36
        point_alpha = 0.8
        ring_linewidth = 2.5
        if status is None:
            status = np.zeros(len(labels), dtype=np.int64)
        if matched_pred_labels is None:
            matched_pred_labels = np.full(len(labels), -1, dtype=np.int64)

        palette = self._get_semantic_palette(pastel_factor=0.02)
        gray_mask = (status == DETECTION_STATUS_LOW_IOU) | (status == DETECTION_STATUS_MISSED)
        wrong_cls_mask = (status == DETECTION_STATUS_MISCLASSIFIED) & (matched_pred_labels >= 0)
        unique_labels = np.unique(labels)
        for lbl in unique_labels:
            mask = (labels == lbl) & (~wrong_cls_mask)
            color = palette[int(lbl) % self.num_classes]
            ax.scatter(
                embedding[mask, 0],
                embedding[mask, 1],
                color=color,
                s=correct_s,
                alpha=point_alpha,
                linewidths=0.0,
                edgecolors='none',
                marker='.',
                rasterized=True,
            )

        if np.any(gray_mask):
            ax.scatter(
                embedding[gray_mask, 0],
                embedding[gray_mask, 1],
                s=incorrect_outer_s,
                facecolors='none',
                edgecolors='#707070',
                linewidths=ring_linewidth,
                alpha=point_alpha,
                rasterized=True,
                zorder=2,
            )

        if np.any(wrong_cls_mask):
            # 外圈用真实标签颜色，对齐原版 TimeVis 语义。
            for lbl in unique_labels:
                mask = wrong_cls_mask & (labels == lbl)
                if not np.any(mask):
                    continue
                true_color = tuple(palette[int(lbl) % self.num_classes].tolist())
                ax.scatter(
                    embedding[mask, 0],
                    embedding[mask, 1],
                    s=incorrect_outer_s,
                    facecolors='none',
                    edgecolors=true_color,
                    linewidths=ring_linewidth,
                    alpha=point_alpha,
                    rasterized=True,
                    zorder=2,
                )

        if np.any(wrong_cls_mask):
            # 内点用预测标签颜色，对齐原版 TimeVis 语义。
            unique_pred = np.unique(matched_pred_labels[wrong_cls_mask])
            for pred_lbl in unique_pred:
                mask = wrong_cls_mask & (matched_pred_labels == pred_lbl)
                pred_color = tuple(palette[int(pred_lbl) % self.num_classes].tolist())
                ax.scatter(
                    embedding[mask, 0],
                    embedding[mask, 1],
                    color=pred_color,
                    s=incorrect_inner_s,
                    alpha=point_alpha,
                    linewidths=0.0,
                    edgecolors='none',
                    marker='.',
                    rasterized=True,
                    zorder=3,
                )

        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_aspect('equal', adjustable='box')
        if title:
            ax.set_title(title, fontsize=11)
        self._add_semantic_legend(ax, palette)
        for spine in ax.spines.values():
            spine.set_visible(False)

        fig.tight_layout(pad=0.12)
        fig.savefig(output_path, facecolor='white')
        plt.close(fig)

    def _render_overlay_plot(self, output_path: Path, embedding: np.ndarray, labels: np.ndarray,
                             bounds: Tuple[float, float, float, float],
                             bg_path: Path, bg_bounds: Tuple[float, float, float, float],
                             title: str = "", status: np.ndarray = None,
                             matched_pred_labels: np.ndarray = None):
        """Render background and sample points together."""
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from PIL import Image

        bounds = self._normalize_bounds(bounds)
        bg_bounds = self._normalize_bounds(bg_bounds)
        x_min, y_min, x_max, y_max = bounds
        fig, ax = plt.subplots(figsize=self._get_figure_size(bounds), dpi=220)
        ax.set_facecolor('white')
        correct_s = 25
        incorrect_outer_s = 49
        incorrect_inner_s = 36
        point_alpha = 0.8
        ring_linewidth = 2.5
        if status is None:
            status = np.zeros(len(labels), dtype=np.int64)
        if matched_pred_labels is None:
            matched_pred_labels = np.full(len(labels), -1, dtype=np.int64)

        bg_img = np.array(Image.open(bg_path).convert('RGB'))
        bx_min, by_min, bx_max, by_max = bg_bounds
        ax.imshow(
            bg_img,
            extent=(bx_min, bx_max, by_min, by_max),
            origin='lower',
            interpolation='nearest',
            alpha=0.46,
            zorder=0,
        )

        palette = self._get_semantic_palette(pastel_factor=0.02)
        gray_mask = (status == DETECTION_STATUS_LOW_IOU) | (status == DETECTION_STATUS_MISSED)
        wrong_cls_mask = (status == DETECTION_STATUS_MISCLASSIFIED) & (matched_pred_labels >= 0)
        unique_labels = np.unique(labels)
        for lbl in unique_labels:
            mask = (labels == lbl) & (~wrong_cls_mask)
            color = palette[int(lbl) % self.num_classes]
            ax.scatter(
                embedding[mask, 0],
                embedding[mask, 1],
                color=color,
                s=correct_s,
                alpha=point_alpha,
                linewidths=0.0,
                edgecolors='none',
                marker='.',
                rasterized=True,
                zorder=1,
            )

        if np.any(gray_mask):
            ax.scatter(
                embedding[gray_mask, 0],
                embedding[gray_mask, 1],
                s=incorrect_outer_s,
                facecolors='none',
                edgecolors='#707070',
                linewidths=ring_linewidth,
                alpha=point_alpha,
                rasterized=True,
                zorder=2,
            )

        if np.any(wrong_cls_mask):
            # 外圈 = 真实标签颜色
            for lbl in unique_labels:
                mask = wrong_cls_mask & (labels == lbl)
                if not np.any(mask):
                    continue
                true_color = tuple(palette[int(lbl) % self.num_classes].tolist())
                ax.scatter(
                    embedding[mask, 0],
                    embedding[mask, 1],
                    s=incorrect_outer_s,
                    facecolors='none',
                    edgecolors=true_color,
                    linewidths=ring_linewidth,
                    alpha=point_alpha,
                    rasterized=True,
                    zorder=2,
                )

        if np.any(wrong_cls_mask):
            # 内点 = 预测标签颜色
            unique_pred = np.unique(matched_pred_labels[wrong_cls_mask])
            for pred_lbl in unique_pred:
                mask = wrong_cls_mask & (matched_pred_labels == pred_lbl)
                pred_color = tuple(palette[int(pred_lbl) % self.num_classes].tolist())
                ax.scatter(
                    embedding[mask, 0],
                    embedding[mask, 1],
                    color=pred_color,
                    s=incorrect_inner_s,
                    alpha=point_alpha,
                    linewidths=0.0,
                    edgecolors='none',
                    marker='.',
                    rasterized=True,
                    zorder=3,
                )

        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_aspect('equal', adjustable='box')
        if title:
            ax.set_title(title, fontsize=11)
        self._add_semantic_legend(ax, palette)
        for spine in ax.spines.values():
            spine.set_visible(False)

        fig.tight_layout(pad=0.12)
        fig.savefig(output_path, facecolor='white')
        plt.close(fig)

    def _render_background_plot(self, output_path: Path,
                                bounds: Tuple[float, float, float, float],
                                bg_path: Path,
                                bg_bounds: Tuple[float, float, float, float],
                                title: str = ""):
        """Render background-only image using the same plot bounds/aspect as scatter and overlay."""
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from PIL import Image

        bounds = self._normalize_bounds(bounds)
        bg_bounds = self._normalize_bounds(bg_bounds)
        x_min, y_min, x_max, y_max = bounds
        fig, ax = plt.subplots(figsize=self._get_figure_size(bounds), dpi=220)
        ax.set_facecolor('white')

        bg_img = np.array(Image.open(bg_path).convert('RGB'))
        bx_min, by_min, bx_max, by_max = bg_bounds
        ax.imshow(
            bg_img,
            extent=(bx_min, bx_max, by_min, by_max),
            origin='lower',
            interpolation='nearest',
            alpha=1.0,
            zorder=0,
        )

        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_aspect('equal', adjustable='box')
        if title:
            ax.set_title(title, fontsize=11)
        for spine in ax.spines.values():
            spine.set_visible(False)

        fig.tight_layout(pad=0.12)
        fig.savefig(output_path, facecolor='white')
        plt.close(fig)

    def _export_preview_animation(self, duration_ms: int = 350, pattern: str = 'epoch_*.png',
                                  output_name: str = 'timevis_epochs.gif'):
        """将 vis_previews 下的逐 epoch 图片合成为 GIF。"""
        try:
            frame_paths = sorted(self.preview_dir.glob(pattern))
            if not frame_paths:
                logger.warning("  未找到任何预览图，跳过 GIF 导出")
                return

            frames = [Image.open(path).convert('P', palette=Image.Palette.ADAPTIVE) for path in frame_paths]
            gif_path = self.preview_dir / output_name
            frames[0].save(
                gif_path,
                save_all=True,
                append_images=frames[1:],
                duration=duration_ms,
                loop=0,
                optimize=False,
                disposal=2,
            )
            for frame in frames:
                frame.close()
            try:
                shutil.copy2(gif_path, self.final_vis_dir / output_name)
            except Exception:
                pass
            logger.info(f"  ✓ 已导出动图: {gif_path}")
        except Exception as e:
            logger.warning(f"  GIF 导出失败: {e}")

    def _compute_global_preview_bounds(self, available_epochs: List[int]) -> Tuple[float, float, float, float]:
        """基于所有 epoch 的 embedding 计算统一的可视化坐标范围。"""
        xs_min, ys_min, xs_max, ys_max = [], [], [], []
        for epoch in available_epochs:
            embedding_path = self._experiment_epoch_dir(epoch) / 'embedding.npy'
            if not embedding_path.exists():
                continue
            emb = np.load(embedding_path)
            if len(emb) == 0:
                continue
            xs_min.append(float(emb[:, 0].min()))
            ys_min.append(float(emb[:, 1].min()))
            xs_max.append(float(emb[:, 0].max()))
            ys_max.append(float(emb[:, 1].max()))

        if not xs_min:
            return (-1.0, -1.0, 1.0, 1.0)

        x_min, y_min = min(xs_min), min(ys_min)
        x_max, y_max = max(xs_max), max(ys_max)
        pad_x = max((x_max - x_min) * 0.05, 1e-6)
        pad_y = max((y_max - y_min) * 0.05, 1e-6)
        return self._square_bounds((x_min - pad_x, y_min - pad_y, x_max + pad_x, y_max + pad_y))

    def _export_projection_diagnostics(self, available_epochs: List[int]):
        """导出原始特征直接降维与 TimeVis 嵌入的对比图和简单指标。"""
        try:
            from sklearn.decomposition import PCA
            from sklearn.metrics import silhouette_score
            from sklearn.preprocessing import StandardScaler
            from sklearn.cluster import KMeans
            import umap
        except ImportError as e:
            logger.warning(f"  投影诊断依赖缺失，跳过: {e}")
            return

        selected_epochs = sorted(set([
            available_epochs[0],
            available_epochs[len(available_epochs) // 2],
            available_epochs[-1],
        ]))
        summary = {
            'selected_epochs': selected_epochs,
            'artifacts_dir': str(self.diagnostic_dir),
            'epochs': {},
        }

        logger.info("\n[diag] 导出原始特征直投对比图...")
        for epoch in selected_epochs:
            source_epoch_dir = self.model_dir / f'Epoch_{epoch}'
            epoch_dir = self._experiment_epoch_dir(epoch)
            features = np.load(source_epoch_dir / 'train_data.npy')
            labels = np.load(source_epoch_dir / 'instance_labels.npy')
            status, matched_pred_labels = self._load_detection_annotations(epoch, len(labels))
            boxes_path = source_epoch_dir / 'bounding_boxes.npy'
            timevis_embedding = np.load(epoch_dir / 'embedding.npy')
            boxes = np.load(boxes_path) if boxes_path.exists() else None

            scaler = StandardScaler()
            features_std = scaler.fit_transform(features)

            pca_2 = PCA(n_components=2, svd_solver='auto')
            direct_pca = pca_2.fit_transform(features_std)

            n_for_umap = min(features_std.shape[1], features_std.shape[0] - 1, 50)
            if n_for_umap >= 2:
                pca_50 = PCA(n_components=n_for_umap, svd_solver='auto')
                umap_input = pca_50.fit_transform(features_std)
            else:
                umap_input = features_std

            reducer = umap.UMAP(
                n_components=2,
                n_neighbors=min(30, max(2, len(features) - 1)),
                min_dist=0.15,
                metric='euclidean',
                random_state=42,
            )
            direct_umap = reducer.fit_transform(umap_input)

            epoch_bounds_timevis = self._bounds_from_embedding(timevis_embedding)
            epoch_bounds_pca = self._bounds_from_embedding(direct_pca)
            epoch_bounds_umap = self._bounds_from_embedding(direct_umap)

            self._render_scatter_plot(
                self.diagnostic_dir / f'epoch_{epoch:03d}_timevis.png',
                timevis_embedding,
                labels,
                epoch_bounds_timevis,
                title=f'Epoch {epoch} TimeVis',
                status=status,
                matched_pred_labels=matched_pred_labels,
            )
            self._render_scatter_plot(
                self.diagnostic_dir / f'epoch_{epoch:03d}_direct_pca.png',
                direct_pca,
                labels,
                epoch_bounds_pca,
                title=f'Epoch {epoch} Direct PCA',
                status=status,
                matched_pred_labels=matched_pred_labels,
            )
            self._render_scatter_plot(
                self.diagnostic_dir / f'epoch_{epoch:03d}_direct_umap.png',
                direct_umap,
                labels,
                epoch_bounds_umap,
                title=f'Epoch {epoch} Direct UMAP',
                status=status,
                matched_pred_labels=matched_pred_labels,
            )

            geometry_summary = None
            if boxes is not None and len(boxes) == len(direct_umap):
                geometry_summary = self._export_geometry_attribution_diagnostics(
                    epoch=epoch,
                    embedding=direct_umap,
                    boxes=boxes,
                )

            label_kinds = len(np.unique(labels))
            if label_kinds > 1:
                sample_size = min(2000, len(labels))
                sil_raw = float(silhouette_score(features_std, labels, sample_size=sample_size, random_state=42))
                sil_pca = float(silhouette_score(direct_pca, labels, sample_size=sample_size, random_state=42))
                sil_umap = float(silhouette_score(direct_umap, labels, sample_size=sample_size, random_state=42))
                sil_timevis = float(silhouette_score(timevis_embedding, labels, sample_size=sample_size, random_state=42))
            else:
                sil_raw = sil_pca = sil_umap = sil_timevis = float('nan')

            unsup_best = self._compute_best_unsupervised_clustering(direct_umap)

            summary['epochs'][str(epoch)] = {
                'num_instances': int(len(labels)),
                'class_counts': {str(int(k)): int(v) for k, v in zip(*np.unique(labels, return_counts=True))},
                'display_class_counts': {str(int(k)): int(v) for k, v in zip(*np.unique(labels, return_counts=True))},
                'empty_count': int(np.sum(status == DETECTION_STATUS_MISSED)),
                'misclassified_count': int(np.sum(status == DETECTION_STATUS_MISCLASSIFIED)),
                'low_iou_count': int(np.sum(status == DETECTION_STATUS_LOW_IOU)),
                'silhouette_raw_hd': sil_raw,
                'silhouette_direct_pca_2d': sil_pca,
                'silhouette_direct_umap_2d': sil_umap,
                'silhouette_timevis_2d': sil_timevis,
                'unsupervised_cluster_diagnostics': unsup_best,
                'geometry_attribution': geometry_summary,
            }
            logger.info(
                f"  ✓ Epoch {epoch}: raw={sil_raw:.4f}, pca={sil_pca:.4f}, "
                f"umap={sil_umap:.4f}, timevis={sil_timevis:.4f}"
            )

        with open(self.diagnostic_dir / 'projection_summary.json', 'w') as f:
            json.dump(summary, f, indent=2)
        logger.info(f"  ✓ 已导出投影诊断结果: {self.diagnostic_dir}")

    def _compute_best_unsupervised_clustering(self, embedding: np.ndarray) -> Dict:
        from sklearn.cluster import KMeans
        from sklearn.metrics import silhouette_score

        best = None
        max_k = min(6, max(2, len(embedding) - 1))
        for k in range(2, max_k + 1):
            km = KMeans(n_clusters=k, n_init=20, random_state=42)
            cluster_labels = km.fit_predict(embedding)
            sample_size = min(2000, len(embedding))
            sil = float(silhouette_score(embedding, cluster_labels, sample_size=sample_size, random_state=42))
            record = {
                'k': int(k),
                'silhouette': sil,
                'counts': np.bincount(cluster_labels).astype(int).tolist(),
            }
            if best is None or sil > best['silhouette']:
                best = record
        return best or {}

    def _render_continuous_scatter_plot(self, output_path: Path, embedding: np.ndarray, values: np.ndarray,
                                        bounds: Tuple[float, float, float, float], title: str = "",
                                        cmap_name: str = 'viridis'):
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        x_min, y_min, x_max, y_max = bounds
        fig, ax = plt.subplots(figsize=(8, 8), dpi=220)
        ax.set_facecolor('white')
        sc = ax.scatter(
            embedding[:, 0],
            embedding[:, 1],
            c=values,
            cmap=cmap_name,
            s=7,
            alpha=0.82,
            linewidths=0.0,
        )
        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=14)
        for spine in ax.spines.values():
            spine.set_visible(False)
        cbar = fig.colorbar(sc, ax=ax, fraction=0.046, pad=0.02)
        cbar.ax.tick_params(labelsize=8)
        fig.tight_layout(pad=0.12)
        fig.savefig(output_path, facecolor='white')
        plt.close(fig)

    def _export_geometry_attribution_diagnostics(self, epoch: int, embedding: np.ndarray, boxes: np.ndarray) -> Dict:
        from sklearn.cluster import KMeans

        x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
        widths = np.maximum(x2 - x1, 1e-6)
        heights = np.maximum(y2 - y1, 1e-6)
        area = widths * heights
        aspect = widths / heights
        center_x = 0.5 * (x1 + x2)
        center_y = 0.5 * (y1 + y2)

        bounds = self._bounds_from_embedding(embedding)
        self._render_continuous_scatter_plot(
            self.diagnostic_dir / f'epoch_{epoch:03d}_attr_area.png',
            embedding, np.log1p(area), bounds, title=f'Epoch {epoch} UMAP colored by log(area)', cmap_name='plasma'
        )
        self._render_continuous_scatter_plot(
            self.diagnostic_dir / f'epoch_{epoch:03d}_attr_aspect.png',
            embedding, np.log(aspect), bounds, title=f'Epoch {epoch} UMAP colored by log(aspect)', cmap_name='coolwarm'
        )
        self._render_continuous_scatter_plot(
            self.diagnostic_dir / f'epoch_{epoch:03d}_attr_center_x.png',
            embedding, center_x, bounds, title=f'Epoch {epoch} UMAP colored by center_x', cmap_name='viridis'
        )
        self._render_continuous_scatter_plot(
            self.diagnostic_dir / f'epoch_{epoch:03d}_attr_center_y.png',
            embedding, center_y, bounds, title=f'Epoch {epoch} UMAP colored by center_y', cmap_name='viridis'
        )

        km = KMeans(n_clusters=3, n_init=20, random_state=42)
        cluster_labels = km.fit_predict(embedding)
        profiles = []
        for cid in range(3):
            mask = cluster_labels == cid
            if mask.sum() == 0:
                continue
            profiles.append({
                'cluster': int(cid),
                'count': int(mask.sum()),
                'mean_log_area': float(np.log1p(area[mask]).mean()),
                'mean_log_aspect': float(np.log(aspect[mask]).mean()),
                'mean_center_x': float(center_x[mask].mean()),
                'mean_center_y': float(center_y[mask].mean()),
            })

        return {
            'kmeans_k': 3,
            'profiles': profiles,
            'global_stats': {
                'mean_log_area': float(np.log1p(area).mean()),
                'mean_log_aspect': float(np.log(aspect).mean()),
                'mean_center_x': float(center_x.mean()),
                'mean_center_y': float(center_y.mean()),
            }
        }

    def _bounds_from_embedding(self, embedding: np.ndarray) -> Tuple[float, float, float, float]:
        x_min, x_max = float(embedding[:, 0].min()), float(embedding[:, 0].max())
        y_min, y_max = float(embedding[:, 1].min()), float(embedding[:, 1].max())
        pad_x = max((x_max - x_min) * 0.05, 1e-6)
        pad_y = max((y_max - y_min) * 0.05, 1e-6)
        return (x_min - pad_x, y_min - pad_y, x_max + pad_x, y_max + pad_y)

    # ── 完整流程入口 ──────────────────────────────────────────────────────────
    def run(self, skip_phase1: bool = False):
        """运行完整流程"""
        if not skip_phase1:
            self.phase1_train_and_extract()
        self.phase2_timevis()
        logger.info("\n✓ 全部完成！结果保存在: %s", self.experiment_dir)


# ─────────────────────────────────────────────────────────────────────────────
# 入口
# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description='YOLOv8n 检测任务 TimeVis 可视化训练'
    )
    parser.add_argument('--data-dir', type=str, required=True,
                        help='数据目录（含 config.json 和 images/train/）')
    parser.add_argument('--epochs', type=int, default=100,
                        help='训练 epoch 数（默认 30）')
    parser.add_argument('--batch-size', type=int, default=8)
    parser.add_argument('--lr', type=float, default=0.01)
    parser.add_argument('--device', type=str,
                        default='cuda' if torch.cuda.is_available() else 'cpu')
    parser.add_argument('--score-threshold', type=float, default=0.25,
                        help='检测置信度阈值（默认 0.25）')
    parser.add_argument('--max-instances', type=int, default=5000,
                        help='每 epoch 最多提取的实例数（默认 5000）')
    parser.add_argument('--n-neighbors', type=int, default=15)
    parser.add_argument('--s-n-epochs', type=int, default=5,
                        help='空间边采样 epoch 数')
    parser.add_argument('--t-n-epochs', type=int, default=100,
                        help='时间边采样 epoch 数')
    parser.add_argument('--max-vis-epoch', type=int, default=20,
                        help='VisModel 最大训练 epoch 数')
    parser.add_argument('--resolution', type=int, default=200,
                        help='背景图分辨率（默认 200）')
    parser.add_argument('--skip-phase1', action='store_true',
                        help='跳过 YOLOv8 训练，直接用已有的 train_data.npy 做 TimeVis')
    parser.add_argument('--yolo-amp', action='store_true',
                        help='启用 YOLO AMP（默认关闭，避免离线环境触发在线 AMP 检查）')
    parser.add_argument('--yolo-pretrained', action='store_true',
                        help='启用 YOLO 预训练权重下载（默认关闭，离线环境建议不要开启）')
    parser.add_argument('--yolo-workers', type=int, default=0,
                        help='YOLO dataloader workers')
    parser.add_argument('--yolo-imgsz', type=int, default=512,
                        help='YOLO input image size')
    parser.add_argument('--reuse-yolo-checkpoints', action='store_true',
                        help='reuse existing epoch checkpoints and only re-extract GT-anchored features')
    parser.add_argument('--render-only', action='store_true',
                        help='load existing timevis_detection.pth and only export embeddings/preview images')
    parser.add_argument('--no-background', action='store_true',
                        help='skip bgimg generation and export scatter previews only')
    parser.add_argument('--diagnose-projections', action='store_true',
                        help='export direct PCA/UMAP vs TimeVis comparison plots and a summary JSON')
    parser.add_argument('--feature-source', type=str, default='neck_p4',
                        choices=['neck_p4', 'cls_head', 'cls_head_p3', 'cls_head_p4', 'cls_head_p5'],
                        help='feature source for GT-anchored extraction')
    parser.add_argument('--roi-shrink', type=float, default=1.0,
                        help='shrink GT box before ROIAlign to reduce background/context leakage')
    parser.add_argument('--undetected-origin', action='store_true',
                        help='set GT instances that are not detected in an epoch to (0,0) in the 2D embedding')
    parser.add_argument('--experiment-tag', type=str, default='',
                        help='optional custom subfolder name under Model/experiments')
    parser.add_argument('--force-reextract', action='store_true',
                        help='force Phase 1 to rebuild GT-anchored features even if matching metadata exists')
    args = parser.parse_args()

    trainer = YOLODetectionTimeVisTrainer(
        data_dir=args.data_dir,
        epochs=args.epochs,
        device=args.device,
        batch_size=args.batch_size,
        lr=args.lr,
        score_threshold=args.score_threshold,
        max_instances_per_epoch=args.max_instances,
        reuse_yolo_checkpoints=args.reuse_yolo_checkpoints,
        render_only=args.render_only,
        no_background=args.no_background,
        diagnose_projections=args.diagnose_projections,
        feature_source=args.feature_source,
        roi_shrink=args.roi_shrink,
        undetected_origin=args.undetected_origin,
        experiment_tag=args.experiment_tag,
        force_reextract=args.force_reextract,
        yolo_amp=args.yolo_amp,
        yolo_pretrained=args.yolo_pretrained,
        yolo_workers=args.yolo_workers,
        yolo_imgsz=args.yolo_imgsz,
        n_neighbors=args.n_neighbors,
        s_n_epochs=args.s_n_epochs,
        t_n_epochs=args.t_n_epochs,
        max_vis_epoch=args.max_vis_epoch,
        resolution=args.resolution,
    )

    try:
        trainer.run(skip_phase1=args.skip_phase1)
    except Exception as e:
        logger.error(f"训练失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
