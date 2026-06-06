#!/usr/bin/env python3
"""
Calculate traditional detection metrics and visualization-aligned status ratios.

Outputs both JSON and CSV files. The script is designed for Faster R-CNN
training runs produced by ``train_frcnn_detection_timevis.py``.

Metrics exported per epoch:
  - correct_detection_ratio
  - misclassified_ratio
  - gray_ratio (= low_iou + missed)
  - precision_iou50
  - recall_iou50
  - map50
  - map50_95
  - ar100
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.train_frcnn_detection_timevis import (
    DETECTION_STATUS_CORRECT,
    DETECTION_STATUS_MISCLASSIFIED,
    DETECTION_STATUS_LOW_IOU,
    DETECTION_STATUS_MISSED,
    FasterRCNNDetectionTimeVisTrainer,
    _box_iou_np,
)
try:
    from scripts.train_yolo_detection_timevis import YOLODetectionTimeVisTrainer
except Exception:
    YOLODetectionTimeVisTrainer = None


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _load_dataset_config(data_dir: Path) -> Dict:
    config_path = data_dir / "config.json"
    if not config_path.exists():
        return {}
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _detect_backend(data_dir: Path, model_dir: Path) -> str:
    cfg = _load_dataset_config(data_dir)
    det_cfg = cfg.get("DETECTION", {}) if isinstance(cfg, dict) else {}
    model_name = str(det_cfg.get("MODEL", "")).lower()
    if "faster" in model_name or "frcnn" in model_name:
        return "frcnn"
    if "yolo" in model_name:
        return "yolo"

    for epoch_dir in sorted(model_dir.glob("Epoch_*")):
        meta_path = epoch_dir / "detection_meta.json"
        if not meta_path.exists():
            continue
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            continue
        if "frcnn_checkpoint" in meta:
            return "frcnn"
        if "yolo_best" in meta or "feature_source" in meta:
            return "yolo"

    for epoch_dir in sorted(model_dir.glob("Epoch_*")):
        if _has_score_only_status_artifacts(epoch_dir):
            return "score_only"

    if (model_dir / "frcnn_runs").exists():
        return "frcnn"
    if (model_dir / "yolo_runs").exists():
        return "yolo"
    return "frcnn"


def _status_metrics_from_array(status: np.ndarray) -> Dict[str, float]:
    num_instances = int(len(status))
    correct_count = int(np.sum(status == DETECTION_STATUS_CORRECT))
    misclassified_count = int(np.sum(status == DETECTION_STATUS_MISCLASSIFIED))
    low_iou_count = int(np.sum(status == DETECTION_STATUS_LOW_IOU))
    missed_count = int(np.sum(status == DETECTION_STATUS_MISSED))
    gray_count = low_iou_count + missed_count

    denom = float(max(num_instances, 1))
    return {
        "num_instances": num_instances,
        "correct_count": correct_count,
        "misclassified_count": misclassified_count,
        "low_iou_count": low_iou_count,
        "missed_count": missed_count,
        "gray_count": gray_count,
        "correct_detection_ratio": correct_count / denom,
        "misclassified_ratio": misclassified_count / denom,
        "low_iou_ratio": low_iou_count / denom,
        "missed_ratio": missed_count / denom,
        "gray_ratio": gray_count / denom,
    }


def _parse_epochs(epoch_spec: str, available_epochs: Sequence[int]) -> List[int]:
    if not available_epochs:
        return []
    if epoch_spec.strip().lower() == "all":
        return list(available_epochs)
    if "-" in epoch_spec:
        start, end = [int(part.strip()) for part in epoch_spec.split("-", 1)]
        return [epoch for epoch in available_epochs if start <= epoch <= end]
    requested = [int(part.strip()) for part in epoch_spec.split(",") if part.strip()]
    return [epoch for epoch in available_epochs if epoch in requested]


def _load_history_map(history_path: Path) -> Dict[int, Dict]:
    if not history_path.exists():
        return {}
    with open(history_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    history_map: Dict[int, Dict] = {}
    for entry in payload:
        try:
            history_map[int(entry["epoch"])] = entry
        except Exception:
            continue
    return history_map


def _has_legacy_status_artifacts(epoch_dir: Path) -> bool:
    legacy_paths = [
        epoch_dir / "detection_scores.npy",
        epoch_dir / "matched_pred_labels.npy",
        epoch_dir / "matched_ious.npy",
        epoch_dir / "instance_labels.npy",
    ]
    return all(path.exists() for path in legacy_paths)


def _has_score_only_status_artifacts(epoch_dir: Path) -> bool:
    score_only_paths = [
        epoch_dir / "detection_scores.npy",
        epoch_dir / "instance_labels.npy",
    ]
    return all(path.exists() for path in score_only_paths)


def _epoch_has_status_data(epoch_dir: Path, backend: str) -> bool:
    if (epoch_dir / "detection_status.npy").exists() or _has_legacy_status_artifacts(epoch_dir):
        return True
    if backend in {"yolo", "score_only"} and _has_score_only_status_artifacts(epoch_dir):
        return True
    return False


def _discover_available_epochs(model_dir: Path, backend: str) -> List[int]:
    epochs: List[int] = []
    for epoch_dir in model_dir.iterdir():
        if not epoch_dir.is_dir() or not epoch_dir.name.startswith("Epoch_"):
            continue
        try:
            epoch = int(epoch_dir.name.split("_", 1)[1])
        except Exception:
            continue
        if _epoch_has_status_data(epoch_dir, backend):
            epochs.append(epoch)
    return sorted(epochs)


def _reconstruct_status_from_legacy_files(epoch_dir: Path) -> np.ndarray:
    scores = np.load(epoch_dir / "detection_scores.npy")
    pred_labels = np.load(epoch_dir / "matched_pred_labels.npy")
    matched_ious = np.load(epoch_dir / "matched_ious.npy")
    true_labels = np.load(epoch_dir / "instance_labels.npy")

    if not (len(scores) == len(pred_labels) == len(matched_ious) == len(true_labels)):
        raise ValueError(
            f"Legacy status artifacts have inconsistent lengths under {epoch_dir}: "
            f"scores={len(scores)}, pred_labels={len(pred_labels)}, "
            f"matched_ious={len(matched_ious)}, true_labels={len(true_labels)}"
        )

    status = np.full((len(true_labels),), DETECTION_STATUS_MISSED, dtype=np.int64)

    # Older runs may miss detection_status.npy but still keep the intermediate
    # match artifacts. detection_scores.npy is positive only for true positive
    # matches, so it lets us recover the original priority order exactly.
    correct_mask = scores > 0
    misclassified_mask = (~correct_mask) & (matched_ious >= 0.5) & (pred_labels >= 0) & (pred_labels != true_labels)
    low_iou_mask = (~correct_mask) & (~misclassified_mask) & (matched_ious > 0.1)

    status[correct_mask] = DETECTION_STATUS_CORRECT
    status[misclassified_mask] = DETECTION_STATUS_MISCLASSIFIED
    status[low_iou_mask] = DETECTION_STATUS_LOW_IOU
    return status


def _load_score_only_status_metrics(epoch_dir: Path) -> Dict[str, float]:
    scores = np.load(epoch_dir / "detection_scores.npy")
    status = np.full((len(scores),), DETECTION_STATUS_MISSED, dtype=np.int64)
    status[scores > 0] = DETECTION_STATUS_CORRECT
    return _status_metrics_from_array(status)


def _load_status_metrics(epoch_dir: Path) -> Dict[str, float]:
    status_path = epoch_dir / "detection_status.npy"
    if status_path.exists():
        status = np.load(status_path)
    elif _has_legacy_status_artifacts(epoch_dir):
        logger.warning(
            "Epoch %s is missing detection_status.npy; reconstructing status from legacy match artifacts.",
            epoch_dir.name,
        )
        status = _reconstruct_status_from_legacy_files(epoch_dir)
    else:
        raise FileNotFoundError(
            f"Missing status artifacts under {epoch_dir}. "
            "Expected detection_status.npy or the legacy files: "
            "detection_scores.npy, matched_pred_labels.npy, matched_ious.npy, instance_labels.npy."
        )
    return _status_metrics_from_array(status)


def _find_first_existing(paths: Sequence[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _load_frcnn_model_for_epoch(trainer: FasterRCNNDetectionTimeVisTrainer, epoch: int):
    ckpt_path = trainer.epoch_checkpoint_dir / f"epoch_{epoch:03d}.pt"
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Missing checkpoint for epoch {epoch}: {ckpt_path}")

    payload = torch.load(ckpt_path, map_location=trainer.device)
    model = trainer._build_model()
    state_dict = payload.get("model_state_dict", payload)
    model.load_state_dict(state_dict)
    model.to(trainer.device)
    model.eval()
    return model


def _load_yolo_model_for_epoch(epoch_dir: Path):
    if YOLODetectionTimeVisTrainer is None:
        raise RuntimeError("YOLO support is unavailable in this environment.")

    from ultralytics import YOLO

    model_path = _find_first_existing([
        epoch_dir / "subject_model.pt",
        epoch_dir / "subject_model.pth",
    ])
    if model_path is None:
        raise FileNotFoundError(
            f"Missing YOLO subject model under {epoch_dir}. "
            "Expected subject_model.pt or subject_model.pth."
        )
    return YOLO(str(model_path))


def _compute_frcnn_precision_recall_iou50(trainer: FasterRCNNDetectionTimeVisTrainer, model) -> Tuple[float, float]:
    total_tp = 0
    total_fp = 0
    total_gt = 0

    with torch.no_grad():
        for images, targets, _ in trainer.val_loader:
            for image, target in zip(images, targets):
                gt_boxes = target["boxes"].detach().cpu().numpy()
                gt_labels = target["labels"].detach().cpu().numpy()
                total_gt += int(len(gt_labels))

                pred = model([image.to(trainer.device)])[0]
                pred_boxes = pred["boxes"].detach().cpu().numpy()
                pred_labels = pred["labels"].detach().cpu().numpy()
                pred_scores = pred["scores"].detach().cpu().numpy()

                keep = pred_scores >= float(trainer.score_threshold)
                pred_boxes = pred_boxes[keep]
                pred_labels = pred_labels[keep]
                pred_scores = pred_scores[keep]

                if len(pred_boxes) == 0:
                    continue

                order = np.argsort(-pred_scores)
                pred_boxes = pred_boxes[order]
                pred_labels = pred_labels[order]

                matched_gt = np.zeros((len(gt_labels),), dtype=bool)

                for pred_box, pred_label in zip(pred_boxes, pred_labels):
                    candidate_idx = np.where((gt_labels == pred_label) & (~matched_gt))[0]
                    if len(candidate_idx) == 0:
                        total_fp += 1
                        continue

                    ious = _box_iou_np(pred_box, gt_boxes[candidate_idx])
                    if len(ious) == 0:
                        total_fp += 1
                        continue

                    best_local = int(np.argmax(ious))
                    best_iou = float(ious[best_local])
                    if best_iou >= 0.5:
                        matched_gt[candidate_idx[best_local]] = True
                        total_tp += 1
                    else:
                        total_fp += 1

    precision = float(total_tp / max(total_tp + total_fp, 1))
    recall = float(total_tp / max(total_gt, 1))
    return precision, recall


def _compute_yolo_status_metrics(trainer: "YOLODetectionTimeVisTrainer", epoch_dir: Path) -> Dict[str, float]:
    model = _load_yolo_model_for_epoch(epoch_dir)
    train_img_dir = trainer.data_dir / "images" / "train"
    gt_instances = trainer._build_gt_anchored_instances(train_img_dir)

    grouped: Dict[str, List[Tuple[int, Dict]]] = {}
    for idx, instance in enumerate(gt_instances):
        grouped.setdefault(str(instance["image_path"]), []).append((idx, instance))

    status = np.full((len(gt_instances),), DETECTION_STATUS_MISSED, dtype=np.int64)

    for image_path, grouped_instances in grouped.items():
        pred_result = model(
            image_path,
            verbose=False,
            conf=float(trainer.score_threshold),
            device=trainer.device,
        )[0]
        pred_boxes = (
            pred_result.boxes.xyxy.detach().cpu().numpy()
            if len(pred_result.boxes)
            else np.empty((0, 4), dtype=np.float32)
        )
        pred_cls = (
            pred_result.boxes.cls.detach().cpu().numpy().astype(np.int64)
            if len(pred_result.boxes)
            else np.empty((0,), dtype=np.int64)
        )

        for row_idx, instance in grouped_instances:
            gt_box = np.asarray(instance["box_xyxy"], dtype=np.float32)
            gt_cls = int(instance["class_id"])

            if len(pred_boxes) == 0:
                continue

            same_cls = pred_cls == gt_cls
            if np.any(same_cls):
                same_ious = _box_iou_np(gt_box, pred_boxes[same_cls])
                if np.any(same_ious >= 0.5):
                    status[row_idx] = DETECTION_STATUS_CORRECT
                    continue

            all_ious = _box_iou_np(gt_box, pred_boxes)
            if len(all_ious) == 0:
                continue

            best_idx = int(np.argmax(all_ious))
            best_iou = float(all_ious[best_idx])
            best_cls = int(pred_cls[best_idx])

            if best_iou >= 0.5 and best_cls != gt_cls:
                status[row_idx] = DETECTION_STATUS_MISCLASSIFIED
            elif best_iou > 0.1:
                status[row_idx] = DETECTION_STATUS_LOW_IOU

    return _status_metrics_from_array(status)


def _extract_yolo_metrics_from_record(record: Dict[str, object]) -> Dict[str, Optional[float]]:
    normalized = {str(k).strip(): v for k, v in record.items()}

    def _pick(*candidates: str) -> Optional[float]:
        for key in candidates:
            if key not in normalized:
                continue
            value = normalized[key]
            if value in (None, "", "nan"):
                continue
            try:
                return float(value)
            except Exception:
                continue
        return None

    return {
        "precision_iou50": _pick("metrics/precision(B)", "metrics/precision", "precision"),
        "recall_iou50": _pick("metrics/recall(B)", "metrics/recall", "recall"),
        "map50": _pick("metrics/mAP50(B)", "metrics/mAP50", "map50"),
        "map50_95": _pick("metrics/mAP50-95(B)", "metrics/mAP50-95(B)", "metrics/mAP50-95", "map50_95"),
        "ar100": _pick("val_ar100", "ar100"),
    }


def _load_yolo_history_map(results_csv_path: Path) -> Dict[int, Dict]:
    if not results_csv_path.exists():
        return {}

    history_map: Dict[int, Dict] = {}
    with open(results_csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_idx, row in enumerate(reader, start=1):
            history_map[row_idx] = row
            epoch_value = row.get("epoch")
            if epoch_value is None:
                continue
            try:
                epoch_num = int(float(epoch_value))
            except Exception:
                continue
            history_map.setdefault(epoch_num, row)
            history_map.setdefault(epoch_num + 1, row)
    return history_map


def _evaluate_yolo_val_metrics(trainer: "YOLODetectionTimeVisTrainer", epoch_dir: Path) -> Dict[str, Optional[float]]:
    model = _load_yolo_model_for_epoch(epoch_dir)
    val_result = model.val(
        data=str(trainer.yaml_path),
        batch=max(1, int(trainer.batch_size)),
        imgsz=max(320, int(trainer.yolo_imgsz)),
        device=trainer.device,
        conf=float(trainer.score_threshold),
        verbose=False,
        plots=False,
        save=False,
        workers=0,
    )

    metrics = {
        "precision_iou50": None,
        "recall_iou50": None,
        "map50": None,
        "map50_95": None,
        "ar100": None,
    }

    results_dict = getattr(val_result, "results_dict", None)
    if isinstance(results_dict, dict):
        metrics.update(_extract_yolo_metrics_from_record(results_dict))

    box = getattr(val_result, "box", None)
    if box is not None:
        if metrics["precision_iou50"] is None and hasattr(box, "mp"):
            metrics["precision_iou50"] = float(box.mp)
        if metrics["recall_iou50"] is None and hasattr(box, "mr"):
            metrics["recall_iou50"] = float(box.mr)
        if metrics["map50"] is None and hasattr(box, "map50"):
            metrics["map50"] = float(box.map50)
        if metrics["map50_95"] is None and hasattr(box, "map"):
            metrics["map50_95"] = float(box.map)

    return metrics


def _load_or_eval_traditional_metrics(
    trainer,
    history_map: Dict[int, Dict],
    epoch: int,
) -> Dict[str, Optional[float]]:
    record = history_map.get(epoch, {})
    if isinstance(trainer, FasterRCNNDetectionTimeVisTrainer):
        map50 = record.get("val_map50")
        map50_95 = record.get("val_map50_95")
        ar100 = record.get("val_ar100")

        model = None
        precision = record.get("val_precision_iou50")
        recall = record.get("val_recall_iou50")

        if precision is None or recall is None or map50 is None or map50_95 is None or ar100 is None:
            model = _load_frcnn_model_for_epoch(trainer, epoch)

        if precision is None or recall is None:
            precision, recall = _compute_frcnn_precision_recall_iou50(trainer, model)

        if map50 is None or map50_95 is None or ar100 is None:
            val_metrics = trainer._evaluate_on_val(model)
            map50 = val_metrics["map50"]
            map50_95 = val_metrics["map50_95"]
            ar100 = val_metrics["ar100"]

        return {
            "precision_iou50": float(precision),
            "recall_iou50": float(recall),
            "map50": float(map50),
            "map50_95": float(map50_95),
            "ar100": float(ar100),
        }

    if YOLODetectionTimeVisTrainer is not None and isinstance(trainer, YOLODetectionTimeVisTrainer):
        metrics = _extract_yolo_metrics_from_record(record)
        if any(value is None for key, value in metrics.items() if key != "ar100"):
            epoch_dir = trainer.model_dir / f"Epoch_{epoch}"
            val_metrics = _evaluate_yolo_val_metrics(trainer, epoch_dir)
            for key, value in val_metrics.items():
                if metrics.get(key) is None:
                    metrics[key] = value
        return metrics

    raise TypeError(f"Unsupported trainer type: {type(trainer)!r}")


def _resolve_output_paths(data_dir: Path, experiment_tag: Optional[str], output_stem: str) -> Tuple[Path, Path]:
    if experiment_tag:
        output_dir = data_dir / "Model" / "experiments" / experiment_tag
    else:
        output_dir = data_dir / "Model"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir / f"{output_stem}.json", output_dir / f"{output_stem}.csv"


def main():
    parser = argparse.ArgumentParser(description="Calculate baseline metrics for detection experiments.")
    parser.add_argument("--data-dir", required=True, help="Detection dataset root (contains Model/, images/, labels/).")
    parser.add_argument("--epochs", default="all", help="Epochs to evaluate, e.g. all / 1,40 / 1-30")
    parser.add_argument("--device", default="cuda", help="Device used for validation re-evaluation.")
    parser.add_argument("--batch-size", type=int, default=2, help="Validation batch size for checkpoint evaluation.")
    parser.add_argument("--score-threshold", type=float, default=0.25, help="Detection score threshold.")
    parser.add_argument("--experiment-tag", default=None, help="Optional experiment tag; if given, save outputs under that experiment dir.")
    parser.add_argument("--output", default="detection_baseline_metrics", help="Output filename stem.")
    parser.add_argument("--pretty-name", default=None, help="Optional display name for the dataset.")
    parser.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "frcnn", "yolo", "score_only"],
        help="Detection backend override. Use yolo/score_only for older 4-class YOLO-style runs.",
    )
    args = parser.parse_args()

    data_dir = Path(args.data_dir).resolve()
    model_dir = data_dir / "Model"
    backend = _detect_backend(data_dir, model_dir) if args.backend == "auto" else args.backend
    available_epochs = _discover_available_epochs(model_dir, backend)
    selected_epochs = _parse_epochs(args.epochs, available_epochs)
    if not selected_epochs:
        raw_epoch_dirs = sorted(
            epoch_dir.name
            for epoch_dir in model_dir.iterdir()
            if epoch_dir.is_dir() and epoch_dir.name.startswith("Epoch_")
        )
        raise ValueError(
            f"No matching epochs found under {model_dir} for spec: {args.epochs}. "
            f"Detected backend={backend}. Usable epochs={available_epochs}. Raw epoch dirs={raw_epoch_dirs}. "
            "Each usable epoch must contain detection_status.npy, or the legacy files "
            "detection_scores.npy + matched_pred_labels.npy + matched_ious.npy + instance_labels.npy, "
            "or (for old YOLO-style runs) at least detection_scores.npy + instance_labels.npy."
        )

    dataset_display = data_dir.name
    cfg = _load_dataset_config(data_dir)
    if cfg:
        dataset_display = cfg.get("DATASET", dataset_display)
    if args.pretty_name:
        dataset_display = args.pretty_name

    metric_backend = backend
    if backend == "frcnn":
        trainer = FasterRCNNDetectionTimeVisTrainer(
            data_dir=str(data_dir),
            epochs=max(selected_epochs),
            device=args.device,
            batch_size=args.batch_size,
            score_threshold=args.score_threshold,
            eval_every=1,
            freeze_backbone_epochs=0,
            frcnn_pretrained=False,
            render_only=False,
            no_background=False,
            diagnose_projections=False,
            experiment_tag=args.experiment_tag,
        )
        history_map = _load_history_map(trainer.training_history_path)
    elif backend == "yolo":
        if YOLODetectionTimeVisTrainer is None:
            raise RuntimeError("YOLO support is unavailable in this environment.")
        trainer = YOLODetectionTimeVisTrainer(
            data_dir=str(data_dir),
            epochs=max(selected_epochs),
            device=args.device,
            batch_size=args.batch_size,
            score_threshold=args.score_threshold,
            experiment_tag=args.experiment_tag or "",
            yolo_pretrained=False,
            reuse_yolo_checkpoints=True,
            render_only=False,
            no_background=False,
            diagnose_projections=False,
        )
        history_map = _load_yolo_history_map(trainer.model_dir / "yolo_runs" / "continuous_train" / "results.csv")
    elif backend == "score_only":
        if YOLODetectionTimeVisTrainer is not None and ((model_dir / "yolo_runs").exists() or (data_dir / "dataset.yaml").exists()):
            trainer = YOLODetectionTimeVisTrainer(
                data_dir=str(data_dir),
                epochs=max(selected_epochs),
                device=args.device,
                batch_size=args.batch_size,
                score_threshold=args.score_threshold,
                experiment_tag=args.experiment_tag or "",
                yolo_pretrained=False,
                reuse_yolo_checkpoints=True,
                render_only=False,
                no_background=False,
                diagnose_projections=False,
            )
            history_map = _load_yolo_history_map(trainer.model_dir / "yolo_runs" / "continuous_train" / "results.csv")
            metric_backend = "yolo"
        else:
            trainer = None
            history_map = {}
    else:
        raise ValueError(f"Unsupported detection backend: {backend}")

    rows: List[Dict[str, object]] = []
    for epoch in selected_epochs:
        logger.info("Evaluating %s epoch %d ...", dataset_display, epoch)
        epoch_dir = model_dir / f"Epoch_{epoch}"
        if metric_backend == "yolo" and not (epoch_dir / "detection_status.npy").exists() and not _has_legacy_status_artifacts(epoch_dir):
            try:
                status_metrics = _compute_yolo_status_metrics(trainer, epoch_dir)
            except Exception as e:
                logger.warning(
                    "Failed to reconstruct exact YOLO detection status for %s epoch %d: %s. "
                    "Falling back to detection_scores-only status.",
                    dataset_display,
                    epoch,
                    e,
                )
                status_metrics = _load_score_only_status_metrics(epoch_dir)
        elif backend == "score_only":
            status_metrics = _load_score_only_status_metrics(epoch_dir)
        else:
            status_metrics = _load_status_metrics(epoch_dir)
        if trainer is None:
            traditional_metrics = {
                "precision_iou50": None,
                "recall_iou50": None,
                "map50": None,
                "map50_95": None,
                "ar100": None,
            }
        else:
            traditional_metrics = _load_or_eval_traditional_metrics(trainer, history_map, epoch)
        row = {
            "dataset": dataset_display,
            "epoch": int(epoch),
            "backend": backend,
            **status_metrics,
            **traditional_metrics,
        }
        rows.append(row)

    json_path, csv_path = _resolve_output_paths(data_dir, args.experiment_tag, args.output)

    payload = {
        "data_dir": str(data_dir),
        "dataset": dataset_display,
        "backend": backend,
        "epochs": selected_epochs,
        "metrics": rows,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    fieldnames = [
        "dataset",
        "epoch",
        "backend",
        "num_instances",
        "correct_count",
        "misclassified_count",
        "low_iou_count",
        "missed_count",
        "gray_count",
        "correct_detection_ratio",
        "misclassified_ratio",
        "low_iou_ratio",
        "missed_ratio",
        "gray_ratio",
        "precision_iou50",
        "recall_iou50",
        "map50",
        "map50_95",
        "ar100",
    ]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    logger.info("Saved JSON: %s", json_path)
    logger.info("Saved CSV: %s", csv_path)
    logger.info("Done. Rows: %d", len(rows))


if __name__ == "__main__":
    main()
