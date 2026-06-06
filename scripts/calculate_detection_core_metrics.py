#!/usr/bin/env python3
"""
Calculate four core evaluation metrics for detection TimeVis experiments.

Metrics:
1. NN preserving (high-dim feature neighbors vs 2D embedding neighbors)
2. Boundary preservation (detection-adapted approximation using low-margin instances)
3. PPR / inverse projection preservation
4. Temporal continuity

Outputs a JSON file under:
  <data_dir>/Model/experiments/<experiment_tag>/core_metrics_detection.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np
import torch
from torch import nn


REPO_ROOT = Path(__file__).resolve().parent.parent
VIS_ROOT = REPO_ROOT / "Vis"
if str(VIS_ROOT) not in sys.path:
    sys.path.insert(0, str(VIS_ROOT))

from singleVis.SingleVisualizationModel import VisModel
from singleVis.backend import find_neighbor_preserving_rate
from singleVis.eval.evaluate import (
    evaluate_inv_accu,
    evaluate_proj_boundary_perseverance_knn,
    evaluate_proj_nn_perseverance_knn,
    evaluate_proj_temporal_perseverance_corr,
    evaluate_vis_error,
)


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _parse_epochs(epoch_spec: str | None, available_epochs: Sequence[int]) -> List[int]:
    if not available_epochs:
        return []
    if epoch_spec is None or epoch_spec.strip().lower() == "all":
        return list(available_epochs)
    if "-" in epoch_spec:
        start, end = [int(part.strip()) for part in epoch_spec.split("-", 1)]
        return [epoch for epoch in available_epochs if start <= epoch <= end]
    parsed = [int(part.strip()) for part in epoch_spec.split(",") if part.strip()]
    return [epoch for epoch in available_epochs if epoch in parsed]


def _discover_available_epochs(data_dir: Path, experiment_dir: Path) -> List[int]:
    model_dir = data_dir / "Model"
    epochs: List[int] = []
    for epoch_dir in model_dir.iterdir():
        if not epoch_dir.is_dir() or not epoch_dir.name.startswith("Epoch_"):
            continue
        try:
            epoch = int(epoch_dir.name.split("_")[1])
        except (IndexError, ValueError):
            continue
        if not (epoch_dir / "train_data.npy").exists():
            continue
        if not (experiment_dir / f"Epoch_{epoch}" / "embedding.npy").exists():
            continue
        epochs.append(epoch)
    return sorted(epochs)


def _load_detection_config(data_dir: Path) -> Dict:
    config_path = data_dir / "config.json"
    if not config_path.exists():
        raise FileNotFoundError(f"Missing config.json under {data_dir}")
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _build_vis_model(feature_dim: int, config: Dict, device: str) -> VisModel:
    vis_cfg = config.get("VISUALIZATION", {})
    encoder_dims = vis_cfg.get("ENCODER_DIMS", [feature_dim, feature_dim // 2, feature_dim // 2, feature_dim // 2, 2])
    decoder_dims = vis_cfg.get("DECODER_DIMS", [2, feature_dim // 2, feature_dim // 2, feature_dim // 2, feature_dim])

    encoder_dims = list(encoder_dims)
    decoder_dims = list(decoder_dims)
    encoder_dims[0] = int(feature_dim)
    decoder_dims[-1] = int(feature_dim)

    model = VisModel(encoder_dims, decoder_dims).to(device)
    return model


def _load_vis_model(experiment_dir: Path, feature_dim: int, config: Dict, device: str) -> VisModel:
    vis_model = _build_vis_model(feature_dim, config, device)
    vis_model_path = experiment_dir / "timevis_detection.pth"
    if not vis_model_path.exists():
        raise FileNotFoundError(f"Missing TimeVis weights: {vis_model_path}")
    payload = torch.load(vis_model_path, map_location=device)
    vis_model.load_state_dict(payload["state_dict"])
    vis_model.eval()
    return vis_model


def _load_epoch_classifier(data_dir: Path, epoch: int, device: str) -> nn.Linear:
    ckpt_path = (
        data_dir
        / "Model"
        / "frcnn_runs"
        / "continuous_train"
        / "epoch_checkpoints"
        / f"epoch_{epoch:03d}.pt"
    )
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Missing Faster R-CNN checkpoint: {ckpt_path}")

    payload = torch.load(ckpt_path, map_location=device)
    state = payload.get("model_state_dict", payload)
    weight_key = "roi_heads.box_predictor.cls_score.weight"
    bias_key = "roi_heads.box_predictor.cls_score.bias"
    if weight_key not in state or bias_key not in state:
        raise KeyError(f"Checkpoint missing cls_score weights: {ckpt_path}")

    weight = state[weight_key]
    bias = state[bias_key]
    classifier = nn.Linear(int(weight.shape[1]), int(weight.shape[0]))
    classifier.weight.data.copy_(weight)
    classifier.bias.data.copy_(bias)
    classifier = classifier.to(device)
    classifier.eval()
    return classifier


def _batched_decode(vis_model: VisModel, embedding: np.ndarray, device: str, batch_size: int) -> np.ndarray:
    outputs: List[np.ndarray] = []
    with torch.no_grad():
        for start in range(0, len(embedding), batch_size):
            batch = torch.from_numpy(embedding[start:start + batch_size]).to(device=device, dtype=torch.float32)
            decoded = vis_model.decoder(batch).detach().cpu().numpy()
            outputs.append(decoded)
    return np.concatenate(outputs, axis=0) if outputs else np.zeros((0, vis_model.decoder[-1].out_features), dtype=np.float32)


def _batched_logits(classifier: nn.Module, features: np.ndarray, device: str, batch_size: int) -> np.ndarray:
    outputs: List[np.ndarray] = []
    with torch.no_grad():
        for start in range(0, len(features), batch_size):
            batch = torch.from_numpy(features[start:start + batch_size]).to(device=device, dtype=torch.float32)
            logits = classifier(batch).detach().cpu().numpy()
            outputs.append(logits)
    return np.concatenate(outputs, axis=0) if outputs else np.zeros((0, classifier.out_features), dtype=np.float32)


def _compute_boundary_metric(
    features: np.ndarray,
    embedding: np.ndarray,
    logits: np.ndarray,
    n_neighbors: int,
    boundary_ratio: float,
    max_boundary_samples: int,
) -> Tuple[float | None, int]:
    # Ignore explicit background for semantic boundary estimation when possible.
    semantic_logits = logits[:, 1:] if logits.shape[1] > 2 else logits
    if semantic_logits.shape[1] < 2 or len(features) <= n_neighbors:
        return None, 0

    top2 = np.partition(semantic_logits, -2, axis=1)[:, -2:]
    margins = top2[:, 1] - top2[:, 0]
    margins = np.abs(margins)

    boundary_count = max(n_neighbors * 4, int(round(len(features) * boundary_ratio)))
    boundary_count = min(max_boundary_samples, max(boundary_count, n_neighbors), len(features))
    boundary_indices = np.argsort(margins)[:boundary_count]
    high_centers = features[boundary_indices]
    low_centers = embedding[boundary_indices]

    score = evaluate_proj_boundary_perseverance_knn(
        features,
        embedding,
        high_centers,
        low_centers,
        n_neighbors=n_neighbors,
    )
    return float(score), int(boundary_count)


def _compute_temporal_metric(
    data_dir: Path,
    experiment_dir: Path,
    available_epochs: Sequence[int],
    temporal_k: int,
) -> Tuple[float | None, float | None]:
    if len(available_epochs) < 3:
        return None, None

    alpha_steps: List[np.ndarray] = []
    delta_steps: List[np.ndarray] = []
    for prev_epoch, curr_epoch in zip(available_epochs[:-1], available_epochs[1:]):
        prev_features = np.load(data_dir / "Model" / f"Epoch_{prev_epoch}" / "train_data.npy")
        curr_features = np.load(data_dir / "Model" / f"Epoch_{curr_epoch}" / "train_data.npy")
        prev_embedding = np.load(experiment_dir / f"Epoch_{prev_epoch}" / "embedding.npy")
        curr_embedding = np.load(experiment_dir / f"Epoch_{curr_epoch}" / "embedding.npy")

        if len(prev_features) != len(curr_features) or len(prev_embedding) != len(curr_embedding):
            raise ValueError(
                f"Epoch size mismatch between {prev_epoch} and {curr_epoch}: "
                f"{len(prev_features)}/{len(curr_features)} and {len(prev_embedding)}/{len(curr_embedding)}"
            )

        alpha_steps.append(find_neighbor_preserving_rate(prev_features, curr_features, n_neighbors=temporal_k))
        delta_steps.append(np.linalg.norm(prev_embedding - curr_embedding, axis=1))

    alpha = np.stack(alpha_steps, axis=0)
    delta_x = np.stack(delta_steps, axis=0)
    corr, std = evaluate_proj_temporal_perseverance_corr(alpha, delta_x)
    return float(corr), float(std)


def main():
    parser = argparse.ArgumentParser(description="Calculate 4 core metrics for detection TimeVis experiments")
    parser.add_argument("--data-dir", type=str, required=True, help="Detection dataset directory, e.g. data/voc_6class_diff")
    parser.add_argument("--experiment-tag", type=str, required=True, help="Experiment tag under Model/experiments")
    parser.add_argument("--epochs", type=str, default="all", help='Epochs to evaluate, e.g. "1,10,20,40" or "1-40" or "all"')
    parser.add_argument("--n-neighbors", type=int, default=15, help="Neighborhood size for NN / boundary metrics")
    parser.add_argument("--temporal-k", type=int, default=5, help="Neighbor size for temporal continuity")
    parser.add_argument("--boundary-ratio", type=float, default=0.15, help="Fraction of lowest-margin samples used as approximate boundary references")
    parser.add_argument("--max-boundary-samples", type=int, default=512, help="Cap for approximate boundary reference samples")
    parser.add_argument("--batch-size", type=int, default=2048, help="Batch size for inverse projection / classifier inference")
    parser.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu", help="cuda or cpu")
    parser.add_argument("--output", type=str, default="core_metrics_detection", help="Output file basename inside the experiment directory")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    experiment_dir = data_dir / "Model" / "experiments" / args.experiment_tag
    if not experiment_dir.exists():
        raise FileNotFoundError(f"Missing experiment directory: {experiment_dir}")

    config = _load_detection_config(data_dir)
    available_epochs = _discover_available_epochs(data_dir, experiment_dir)
    selected_epochs = _parse_epochs(args.epochs, available_epochs)
    if not selected_epochs:
        raise RuntimeError(f"No evaluable epochs found under {experiment_dir}")

    sample_epoch = selected_epochs[0]
    sample_features = np.load(data_dir / "Model" / f"Epoch_{sample_epoch}" / "train_data.npy")
    feature_dim = int(sample_features.shape[1])

    logger.info("\n" + "=" * 70)
    logger.info("Detection TimeVis Core Metrics")
    logger.info("=" * 70)
    logger.info("Data dir: %s", data_dir)
    logger.info("Experiment: %s", args.experiment_tag)
    logger.info("Available epochs: %s", available_epochs)
    logger.info("Selected epochs: %s", selected_epochs)
    logger.info("Feature dim: %d", feature_dim)
    logger.info("n_neighbors=%d, temporal_k=%d", args.n_neighbors, args.temporal_k)
    logger.info("=" * 70)

    vis_model = _load_vis_model(experiment_dir, feature_dim, config, args.device)

    results = {
        "experiment_tag": args.experiment_tag,
        "data_dir": str(data_dir),
        "selected_epochs": selected_epochs,
        "available_epochs": available_epochs,
        "feature_dim": feature_dim,
        "n_neighbors": int(args.n_neighbors),
        "temporal_k": int(args.temporal_k),
        "boundary_ratio": float(args.boundary_ratio),
        "epochs": {},
    }

    temporal_corr, temporal_std = _compute_temporal_metric(
        data_dir=data_dir,
        experiment_dir=experiment_dir,
        available_epochs=available_epochs,
        temporal_k=args.temporal_k,
    )
    results["temporal_train_global"] = {
        "correlation": temporal_corr,
        "std": temporal_std,
    }

    for epoch in selected_epochs:
        logger.info("Evaluating epoch %d...", epoch)
        source_epoch_dir = data_dir / "Model" / f"Epoch_{epoch}"
        experiment_epoch_dir = experiment_dir / f"Epoch_{epoch}"

        features = np.load(source_epoch_dir / "train_data.npy")
        labels = np.load(source_epoch_dir / "instance_labels.npy")
        embedding = np.load(experiment_epoch_dir / "embedding.npy")
        if len(features) != len(embedding):
            raise ValueError(f"Epoch {epoch}: feature count {len(features)} != embedding count {len(embedding)}")

        classifier = _load_epoch_classifier(data_dir, epoch, args.device)
        orig_logits = _batched_logits(classifier, features, args.device, args.batch_size)
        inv_features = _batched_decode(vis_model, embedding, args.device, args.batch_size)
        inv_logits = _batched_logits(classifier, inv_features, args.device, args.batch_size)

        orig_pred = orig_logits.argmax(axis=1)
        inv_pred = inv_logits.argmax(axis=1)

        nn_score = evaluate_proj_nn_perseverance_knn(
            features,
            embedding,
            n_neighbors=args.n_neighbors,
            metric="euclidean",
        )
        boundary_score, boundary_count = _compute_boundary_metric(
            features=features,
            embedding=embedding,
            logits=orig_logits,
            n_neighbors=args.n_neighbors,
            boundary_ratio=args.boundary_ratio,
            max_boundary_samples=args.max_boundary_samples,
        )
        ppr_score = evaluate_inv_accu(orig_pred, inv_pred)
        ppr_error = evaluate_vis_error(orig_pred, inv_pred)

        epoch_result = {
            "num_instances": int(len(labels)),
            "nn_train": float(nn_score),
            "boundary_train": None if boundary_score is None else float(boundary_score),
            "boundary_reference_count": int(boundary_count),
            "ppr_train": float(ppr_score),
            "vis_error_train": int(ppr_error),
            "temporal_train": {
                "correlation": temporal_corr,
                "std": temporal_std,
            },
            "class_counts": {str(int(k)): int(v) for k, v in zip(*np.unique(labels, return_counts=True))},
            "prediction_distribution_original": {
                str(int(k)): int(v) for k, v in zip(*np.unique(orig_pred, return_counts=True))
            },
            "prediction_distribution_inverse": {
                str(int(k)): int(v) for k, v in zip(*np.unique(inv_pred, return_counts=True))
            },
        }
        results["epochs"][str(epoch)] = epoch_result

        logger.info(
            "  nn=%.4f  boundary=%s  ppr=%.4f  vis_error=%d  temporal_corr=%s",
            nn_score,
            "None" if boundary_score is None else f"{boundary_score:.4f}",
            ppr_score,
            ppr_error,
            "None" if temporal_corr is None else f"{temporal_corr:.4f}",
        )

    output_path = experiment_dir / f"{args.output}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    logger.info("\nSaved detection core metrics to: %s", output_path)


if __name__ == "__main__":
    main()
