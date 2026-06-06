#!/usr/bin/env python3
"""
YOLOv8 GT-RoI 特征提取脚本
================================
在不改变训练逻辑的前提下，加载多个 Checkpoint，
利用 RoI Align 从 P3/P4/P5 特征图中提取 GT 坐标对应的实例特征。

数据集格式：PASCAL VOC → YOLO 格式（归一化 xywh）
目标类别：Person(0), Dog(1), Cat(2), Chair(3)

用法：
  python scripts/extract_gt_features_yolov8.py \
      --weights-dir /runs/detect/train/weights \
      --data-dir    /data/voc_4class \
      --output-dir  /data/voc_4class/features \
      --epochs 1 2 3 5 10 15 20 25 28 30 \
      --device cuda
"""

import sys
import os
import argparse
import pickle
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import numpy as np
import torch
import torch.nn as nn
from torchvision.ops import roi_align
from PIL import Image

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

# ── 常量 ──────────────────────────────────────────────────────────────────────
ROI_SIZE      = 7          # RoI Align 输出尺寸
PROJ_DIM      = 512        # 线性投影目标维度
IMG_SIZE      = 640        # YOLOv8 默认输入尺寸
# 面积阈值（像素²，基于 640×640 输入）
SMALL_THRESH  = 32 * 32    # < 1024  → P3 (stride 8)
LARGE_THRESH  = 96 * 96    # > 9216  → P5 (stride 32)
# 介于两者之间 → P4 (stride 16)

CLASS_NAMES = ['person', 'dog', 'cat', 'chair']


# ─────────────────────────────────────────────────────────────────────────────
# A. 特征钩取模块
# ─────────────────────────────────────────────────────────────────────────────
class YOLOv8FeatureHooker:
    """
    在 YOLOv8 backbone 的 P3/P4/P5 输出层注册 Forward Hook，
    捕获多尺度特征图。

    YOLOv8 backbone 结构（model.model 列表索引）：
      - P3 (stride 8)  ≈ index 4  (C2f after first downsample)
      - P4 (stride 16) ≈ index 6  (C2f after second downsample)
      - P5 (stride 32) ≈ index 9  (C2f after third downsample / SPPF)
    实际索引因版本略有差异，脚本会自动探测。
    """

    def __init__(self, model: nn.Module, device: str = 'cuda'):
        self.model  = model
        self.device = device
        self.feats: Dict[str, Optional[torch.Tensor]] = {
            'P3': None, 'P4': None, 'P5': None
        }
        self._hooks = []
        self._register_hooks()

    def _find_fpn_layers(self) -> Tuple[int, int, int]:
        """
        自动探测 P3/P4/P5 对应的层索引。
        策略：找 backbone 中输出通道数依次增大的三个 C2f/Conv 模块。
        """
        layers = list(self.model.model.model)
        # 收集每层输出通道（通过 .cv2 或 .conv 属性推断）
        candidates = []
        for i, layer in enumerate(layers):
            ch = getattr(getattr(layer, 'cv2', None), 'out_channels', None) or \
                 getattr(getattr(layer, 'conv', None), 'out_channels', None)
            if ch is not None:
                candidates.append((i, ch))

        # 取通道数最大的三个，按通道升序对应 P3<P4<P5
        if len(candidates) >= 3:
            top3 = sorted(candidates, key=lambda x: x[1])[-3:]
            top3 = sorted(top3, key=lambda x: x[0])  # 按层索引排序
            return top3[0][0], top3[1][0], top3[2][0]

        # 回退：YOLOv8n 典型索引
        logger.warning("无法自动探测 FPN 层，使用默认索引 4, 6, 9")
        return 4, 6, 9

    def _register_hooks(self):
        p3_idx, p4_idx, p5_idx = self._find_fpn_layers()
        layers = list(self.model.model.model)
        logger.info(f"Hook 注册到层索引: P3={p3_idx}, P4={p4_idx}, P5={p5_idx}")

        def make_hook(name):
            def hook(module, inp, out):
                # out 可能是 tuple（C2f 返回 list），取第一个 tensor
                feat = out[0] if isinstance(out, (list, tuple)) else out
                self.feats[name] = feat.detach()
            return hook

        self._hooks.append(layers[p3_idx].register_forward_hook(make_hook('P3')))
        self._hooks.append(layers[p4_idx].register_forward_hook(make_hook('P4')))
        self._hooks.append(layers[p5_idx].register_forward_hook(make_hook('P5')))

    def clear(self):
        self.feats = {'P3': None, 'P4': None, 'P5': None}

    def remove(self):
        for h in self._hooks:
            h.remove()
        self._hooks.clear()


# ─────────────────────────────────────────────────────────────────────────────
# 线性投影层（共享，跨 epoch 保持一致）
# ─────────────────────────────────────────────────────────────────────────────
class RoIProjector(nn.Module):
    """将 RoI Align 输出 (C × 7 × 7) 展平后投影到 512 维"""

    def __init__(self, in_channels: int, proj_dim: int = PROJ_DIM):
        super().__init__()
        self.proj = nn.Linear(in_channels * ROI_SIZE * ROI_SIZE, proj_dim)
        nn.init.xavier_uniform_(self.proj.weight)
        nn.init.zeros_(self.proj.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (N, C, 7, 7)
        return self.proj(x.flatten(1))


# ─────────────────────────────────────────────────────────────────────────────
# B. 核心提取函数
# ─────────────────────────────────────────────────────────────────────────────
def xywh_norm_to_xyxy_pixel(boxes_xywh: np.ndarray,
                              img_w: int, img_h: int) -> np.ndarray:
    """
    YOLO 归一化 xywh → 像素 xyxy
    boxes_xywh: (N, 4)  [cx_norm, cy_norm, w_norm, h_norm]
    """
    cx = boxes_xywh[:, 0] * img_w
    cy = boxes_xywh[:, 1] * img_h
    bw = boxes_xywh[:, 2] * img_w
    bh = boxes_xywh[:, 3] * img_h
    x1 = cx - bw / 2
    y1 = cy - bh / 2
    x2 = cx + bw / 2
    y2 = cy + bh / 2
    return np.stack([x1, y1, x2, y2], axis=1)


def assign_fpn_level(boxes_xyxy: np.ndarray) -> np.ndarray:
    """
    根据 GT 框面积分配 FPN 层级
    返回 level 数组：0=P3, 1=P4, 2=P5
    """
    areas = (boxes_xyxy[:, 2] - boxes_xyxy[:, 0]) * \
            (boxes_xyxy[:, 3] - boxes_xyxy[:, 1])
    levels = np.ones(len(areas), dtype=np.int32)  # 默认 P4
    levels[areas < SMALL_THRESH] = 0              # 小目标 → P3
    levels[areas > LARGE_THRESH] = 2              # 大目标 → P5
    return levels


def extract_roi_features(
    feat_maps: Dict[str, torch.Tensor],   # {'P3': tensor, 'P4': tensor, 'P5': tensor}
    boxes_xyxy: np.ndarray,               # (N, 4) 像素坐标
    img_w: int,
    img_h: int,
    projectors: Dict[str, RoIProjector],
    device: str,
) -> torch.Tensor:
    """
    对每个 GT 框，根据面积选择对应 FPN 层，执行 RoI Align，
    再经线性层投影到 512 维。

    返回: (N, 512) float32 tensor（CPU）
    """
    if len(boxes_xyxy) == 0:
        return torch.zeros(0, PROJ_DIM)

    levels = assign_fpn_level(boxes_xyxy)
    level_names = ['P3', 'P4', 'P5']
    strides     = [8, 16, 32]

    all_feats   = torch.zeros(len(boxes_xyxy), PROJ_DIM)

    for lvl_idx, (lvl_name, stride) in enumerate(zip(level_names, strides)):
        mask = levels == lvl_idx
        if mask.sum() == 0:
            continue

        feat_map = feat_maps[lvl_name]  # (1, C, H_f, W_f)
        if feat_map is None:
            logger.warning(f"特征图 {lvl_name} 为 None，跳过")
            continue

        # 将像素坐标缩放到特征图尺度
        scale = 1.0 / stride
        boxes_sel = boxes_xyxy[mask]  # (M, 4)
        boxes_feat = torch.tensor(boxes_sel * scale, dtype=torch.float32, device=device)

        # roi_align 需要 (M, 5)：[batch_idx, x1, y1, x2, y2]
        batch_idx = torch.zeros(len(boxes_feat), 1, device=device)
        rois = torch.cat([batch_idx, boxes_feat], dim=1)

        roi_out = roi_align(
            feat_map.to(device),
            rois,
            output_size=(ROI_SIZE, ROI_SIZE),
            spatial_scale=1.0,   # 坐标已缩放到特征图尺度
            aligned=True,
        )  # (M, C, 7, 7)

        proj = projectors[lvl_name].to(device)
        with torch.no_grad():
            projected = proj(roi_out).cpu()  # (M, 512)

        all_feats[mask] = projected

    return all_feats


# ─────────────────────────────────────────────────────────────────────────────
# 读取 YOLO 格式标注
# ─────────────────────────────────────────────────────────────────────────────
def load_yolo_labels(label_path: Path) -> Tuple[np.ndarray, np.ndarray]:
    """
    读取 YOLO 格式标注文件
    返回: (cls_ids: (N,), boxes_xywh: (N, 4))
    """
    if not label_path.exists():
        return np.array([], dtype=np.int32), np.zeros((0, 4), dtype=np.float32)

    cls_ids, boxes = [], []
    with open(label_path) as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            cls_ids.append(int(parts[0]))
            boxes.append([float(x) for x in parts[1:5]])

    if not cls_ids:
        return np.array([], dtype=np.int32), np.zeros((0, 4), dtype=np.float32)

    return np.array(cls_ids, dtype=np.int32), np.array(boxes, dtype=np.float32)


# ─────────────────────────────────────────────────────────────────────────────
# C. 离线批处理主循环
# ─────────────────────────────────────────────────────────────────────────────
def process_epoch(
    epoch: int,
    weight_path: Path,
    val_img_dir: Path,
    val_lbl_dir: Path,
    projectors: Dict[str, RoIProjector],
    device: str,
    target_classes: List[int],
) -> List[Dict]:
    """
    加载一个 checkpoint，遍历验证集，提取所有 GT 实例特征。
    返回该 epoch 的记录列表。
    """
    from ultralytics import YOLO

    logger.info(f"\n{'='*60}")
    logger.info(f"Epoch {epoch}: 加载权重 {weight_path}")
    logger.info(f"{'='*60}")

    # 加载模型
    yolo = YOLO(str(weight_path))
    yolo.model.eval()
    yolo.model.to(device)

    # 注册 Hook
    hooker = YOLOv8FeatureHooker(yolo.model, device)

    # 推断 P3/P4/P5 通道数（用一张虚拟图触发一次前向）
    dummy = torch.zeros(1, 3, IMG_SIZE, IMG_SIZE, device=device)
    with torch.no_grad():
        yolo.model(dummy)
    ch_map = {k: v.shape[1] for k, v in hooker.feats.items() if v is not None}
    logger.info(f"特征图通道数: {ch_map}")

    # 初始化/更新投影层（首次调用时按实际通道数创建）
    for lvl, ch in ch_map.items():
        if lvl not in projectors or projectors[lvl].proj.in_features != ch * ROI_SIZE * ROI_SIZE:
            projectors[lvl] = RoIProjector(ch, PROJ_DIM)
            projectors[lvl].eval()

    # 遍历验证集
    img_paths = sorted(list(val_img_dir.glob('*.jpg')) +
                       list(val_img_dir.glob('*.png')))
    logger.info(f"验证集图像数: {len(img_paths)}")

    records = []

    for img_path in img_paths:
        lbl_path = val_lbl_dir / (img_path.stem + '.txt')
        cls_ids, boxes_xywh = load_yolo_labels(lbl_path)

        if len(cls_ids) == 0:
            continue

        # 过滤目标类别
        keep = np.isin(cls_ids, target_classes)
        if keep.sum() == 0:
            continue
        cls_ids    = cls_ids[keep]
        boxes_xywh = boxes_xywh[keep]

        # 加载图像并 resize 到 640×640
        img = Image.open(img_path).convert('RGB')
        orig_w, orig_h = img.size
        img_resized = img.resize((IMG_SIZE, IMG_SIZE), Image.BILINEAR)
        img_tensor = torch.from_numpy(
            np.array(img_resized).astype(np.float32) / 255.0
        ).permute(2, 0, 1).unsqueeze(0).to(device)  # (1, 3, 640, 640)

        # 前向传播（触发 Hook）
        hooker.clear()
        with torch.no_grad():
            yolo.model(img_tensor)

        if any(v is None for v in hooker.feats.values()):
            logger.warning(f"  {img_path.name}: 部分特征图为 None，跳过")
            continue

        # 坐标转换：归一化 xywh → 像素 xyxy（基于 640×640）
        boxes_xyxy = xywh_norm_to_xyxy_pixel(boxes_xywh, IMG_SIZE, IMG_SIZE)

        # 提取 RoI 特征
        feats = extract_roi_features(
            hooker.feats, boxes_xyxy, IMG_SIZE, IMG_SIZE,
            projectors, device
        )  # (N, 512)

        # 获取模型在 GT 位置的置信度（可选）
        # 用检测结果中与 GT IoU 最大的框的置信度近似
        confs = _get_gt_confs(yolo, img_tensor, boxes_xyxy, device)

        # 构建记录
        for i, (cls_id, feat) in enumerate(zip(cls_ids, feats)):
            inst_id = f"{img_path.stem}_{i:04d}"
            records.append({
                'epoch':   epoch,
                'inst_id': inst_id,
                'cls_id':  int(cls_id),
                'feature': feat.numpy().astype(np.float32),
                'conf':    float(confs[i]) if confs is not None else 0.0,
            })

    logger.info(f"  Epoch {epoch}: 提取 {len(records)} 个实例特征")

    # 清理显存
    hooker.remove()
    del yolo
    torch.cuda.empty_cache()

    return records


def _get_gt_confs(yolo, img_tensor: torch.Tensor,
                  gt_boxes_xyxy: np.ndarray, device: str) -> Optional[np.ndarray]:
    """
    用检测结果中与每个 GT 框 IoU 最大的预测框的置信度近似 GT 置信度。
    如果没有检测结果，返回全零数组。
    """
    try:
        from torchvision.ops import box_iou
        with torch.no_grad():
            results = yolo.model(img_tensor)
        # results 是 (1, num_preds, 85) 格式
        preds = results[0]  # (num_preds, 85)
        if preds.shape[0] == 0:
            return np.zeros(len(gt_boxes_xyxy))

        pred_boxes = preds[:, :4].cpu()   # xyxy
        pred_confs = preds[:, 4].cpu()    # objectness

        gt_t = torch.tensor(gt_boxes_xyxy, dtype=torch.float32)
        iou  = box_iou(gt_t, pred_boxes)  # (N_gt, N_pred)
        best_iou_idx = iou.argmax(dim=1)
        confs = pred_confs[best_iou_idx].numpy()
        return confs
    except Exception:
        return np.zeros(len(gt_boxes_xyxy))


# ─────────────────────────────────────────────────────────────────────────────
# 主函数
# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description='YOLOv8 GT-RoI 特征提取（多 Checkpoint）'
    )
    parser.add_argument('--weights-dir', type=str, required=True,
                        help='权重目录，含 epoch1.pt, epoch5.pt ... 等文件')
    parser.add_argument('--data-dir', type=str, required=True,
                        help='数据集根目录，含 images/val 和 labels/val')
    parser.add_argument('--output-dir', type=str, required=True,
                        help='特征输出目录')
    parser.add_argument('--epochs', type=int, nargs='+',
                        default=[1, 2, 3, 5, 10, 15, 20, 25, 28, 30],
                        help='要提取的 epoch 列表')
    parser.add_argument('--device', type=str,
                        default='cuda' if torch.cuda.is_available() else 'cpu')
    parser.add_argument('--classes', type=int, nargs='+',
                        default=[0, 1, 2, 3],
                        help='目标类别 ID（默认 0-3: person/dog/cat/chair）')
    parser.add_argument('--weight-prefix', type=str, default='epoch',
                        help='权重文件名前缀（默认 epoch，即 epoch1.pt）')
    args = parser.parse_args()

    weights_dir = Path(args.weights_dir)
    data_dir    = Path(args.data_dir)
    output_dir  = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    val_img_dir = data_dir / 'images' / 'val'
    val_lbl_dir = data_dir / 'labels' / 'val'

    if not val_img_dir.exists():
        logger.error(f"验证集图像目录不存在: {val_img_dir}")
        sys.exit(1)

    logger.info(f"权重目录: {weights_dir}")
    logger.info(f"数据目录: {data_dir}")
    logger.info(f"输出目录: {output_dir}")
    logger.info(f"Epochs:   {args.epochs}")
    logger.info(f"类别:     {[CLASS_NAMES[c] for c in args.classes if c < len(CLASS_NAMES)]}")

    # 共享投影层（跨 epoch 保持一致，保证特征空间可比）
    projectors: Dict[str, RoIProjector] = {}

    all_records = []

    for epoch in args.epochs:
        # 查找权重文件
        weight_path = weights_dir / f"{args.weight_prefix}{epoch}.pt"
        if not weight_path.exists():
            # 尝试 last.pt / best.pt 作为回退
            alt = weights_dir / f"epoch_{epoch}.pt"
            if alt.exists():
                weight_path = alt
            else:
                logger.warning(f"找不到 epoch {epoch} 的权重文件: {weight_path}，跳过")
                continue

        records = process_epoch(
            epoch=epoch,
            weight_path=weight_path,
            val_img_dir=val_img_dir,
            val_lbl_dir=val_lbl_dir,
            projectors=projectors,
            device=args.device,
            target_classes=args.classes,
        )
        all_records.extend(records)

    if not all_records:
        logger.error("没有提取到任何特征，请检查权重路径和数据集路径")
        sys.exit(1)

    # ── 持久化 ────────────────────────────────────────────────────────────────
    # 1. 完整 pkl（含所有字段）
    pkl_path = output_dir / 'gt_roi_features.pkl'
    with open(pkl_path, 'wb') as f:
        pickle.dump(all_records, f)
    logger.info(f"\n✓ 保存 pkl: {pkl_path}  ({len(all_records)} 条记录)")

    # 2. 按 epoch 分组，保存 train_data.npy（供 TimeVis 直接使用）
    epochs_seen = sorted(set(r['epoch'] for r in all_records))
    inst_ids_ref = None  # 第一个 epoch 的 inst_id 顺序作为参考

    for ep in epochs_seen:
        ep_records = [r for r in all_records if r['epoch'] == ep]

        # 建立 inst_id → record 映射
        id2rec = {r['inst_id']: r for r in ep_records}

        # 第一个 epoch 确定实例顺序
        if inst_ids_ref is None:
            inst_ids_ref = [r['inst_id'] for r in ep_records]
            # 保存实例元数据（inst_id / cls_id，所有 epoch 共享）
            meta = {
                'inst_ids':  inst_ids_ref,
                'cls_ids':   [r['cls_id'] for r in ep_records],
                'class_names': CLASS_NAMES,
            }
            np.save(output_dir / 'instance_meta.npy', meta)
            logger.info(f"  保存实例元数据: {len(inst_ids_ref)} 个实例")

        # 按参考顺序对齐特征（缺失的用零向量填充）
        feats = np.stack([
            id2rec[iid]['feature'] if iid in id2rec
            else np.zeros(PROJ_DIM, dtype=np.float32)
            for iid in inst_ids_ref
        ])  # (N, 512)

        ep_dir = output_dir / f'Epoch_{ep}'
        ep_dir.mkdir(exist_ok=True)
        np.save(ep_dir / 'train_data.npy', feats)

        # 保存标签和置信度
        cls_arr  = np.array([id2rec.get(iid, {}).get('cls_id', -1) for iid in inst_ids_ref])
        conf_arr = np.array([id2rec.get(iid, {}).get('conf', 0.0)  for iid in inst_ids_ref])
        np.save(ep_dir / 'instance_labels.npy', cls_arr)
        np.save(ep_dir / 'detection_scores.npy', conf_arr)

        logger.info(f"  Epoch {ep}: train_data.npy shape={feats.shape}")

    # 3. 保存投影层权重（供后续复用）
    proj_state = {k: v.state_dict() for k, v in projectors.items()}
    torch.save(proj_state, output_dir / 'roi_projectors.pth')

    logger.info(f"\n{'='*60}")
    logger.info(f"✓ 全部完成！")
    logger.info(f"  总记录数: {len(all_records)}")
    logger.info(f"  Epochs:   {epochs_seen}")
    logger.info(f"  输出目录: {output_dir}")
    logger.info(f"\n下一步（TimeVis 可视化）：")
    logger.info(f"  python scripts/train_yolo_detection_timevis.py \\")
    logger.info(f"      --data-dir {output_dir} --skip-phase1")
    logger.info(f"{'='*60}")


if __name__ == '__main__':
    main()
