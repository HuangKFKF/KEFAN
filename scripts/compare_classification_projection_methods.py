#!/usr/bin/env python3
"""
Compare TimeVis / PCA / UMAP / t-SNE on four core metrics for classification experiments.

Core metrics:
1. NN preservation
2. Boundary preservation
3. PPR (inverse projection preservation)
4. Temporal continuity

The script is intended for quick, fair comparison on a fixed stratified subset.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
VIS_ROOT = REPO_ROOT / "Vis"
if str(VIS_ROOT) not in sys.path:
    sys.path.insert(0, str(VIS_ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import torch
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.neighbors import KNeighborsRegressor
from umap import UMAP

try:
    from scripts.train_classification_generic import ResNet18Wrapper
except ImportError:
    from train_classification_generic import ResNet18Wrapper
from singleVis.SingleVisualizationModel import VisModel
from singleVis.backend import find_neighbor_preserving_rate
from singleVis.data import NormalDataProvider
from singleVis.eval.evaluate import (
    evaluate_inv_accu,
    evaluate_proj_boundary_perseverance_knn,
    evaluate_proj_nn_perseverance_knn,
    evaluate_proj_temporal_perseverance_corr,
    evaluate_vis_error,
)
from singleVis.projector import TimeVisProjector


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _parse_epochs(epoch_spec: Optional[str], available_epochs: Iterable[int]) -> List[int]:
    available = list(available_epochs)
    if epoch_spec is None or epoch_spec.strip().lower() == "all":
        return available
    if "-" in epoch_spec:
        start, end = [int(part.strip()) for part in epoch_spec.split("-", 1)]
        return [epoch for epoch in available if start <= epoch <= end]
    requested = [int(part.strip()) for part in epoch_spec.split(",") if part.strip()]
    return [epoch for epoch in available if epoch in requested]


def _parse_method_names(method_spec: Optional[str], available_methods: Iterable[str]) -> List[str]:
    available = list(available_methods)
    if method_spec is None or method_spec.strip().lower() == "all":
        return available
    requested = [part.strip().lower() for part in method_spec.split(",") if part.strip()]
    return [name for name in available if name.lower() in requested]


def _build_data_provider(content_path: Path, device: str) -> Tuple[NormalDataProvider, Dict]:
    with open(content_path / "config.json", "r", encoding="utf-8") as f:
        config = json.load(f)

    training_config = config.get("TRAINING", {})
    num_classes = training_config.get("num_class", 10)
    dataset_name = config.get("DATASET", "").lower()
    input_channels = 1 if dataset_name in {"mnist", "fmnist"} else 3
    classes = config.get("CLASSES", [str(i) for i in range(num_classes)])

    model = ResNet18Wrapper(num_classes=num_classes, input_channels=input_channels).to(device)
    provider = NormalDataProvider(
        content_path=str(content_path),
        model=model,
        epoch_start=int(config.get("EPOCH_START", 1)),
        epoch_end=int(config.get("EPOCH_END", 50)),
        epoch_period=int(config.get("EPOCH_PERIOD", 1)),
        device=device,
        classes=classes,
        epoch_name="Epoch",
        verbose=0,
    )
    return provider, config


def _build_timevis_projector(content_path: Path, config: Dict, device: str) -> TimeVisProjector:
    vis_cfg = config.get("VISUALIZATION", {})
    encoder_dims = vis_cfg.get("ENCODER_DIMS", [512, 256, 256, 256, 256, 2])
    decoder_dims = vis_cfg.get("DECODER_DIMS", [2, 256, 256, 256, 256, 512])
    vis_model = VisModel(encoder_dims, decoder_dims)
    projector = TimeVisProjector(
        vis_model=vis_model,
        content_path=str(content_path),
        vis_model_name="timevis",
        device=device,
    )
    projector.load(iteration=int(config.get("EPOCH_END", 50)))
    return projector


def _stratified_indices(labels: np.ndarray, sample_size: Optional[int], seed: int) -> np.ndarray:
    labels = np.asarray(labels)
    n = len(labels)
    if sample_size is None or sample_size <= 0 or sample_size >= n:
        return np.arange(n)

    rng = np.random.default_rng(seed)
    unique, counts = np.unique(labels, return_counts=True)
    target_total = int(sample_size)

    proportional = counts / counts.sum() * target_total
    base = np.floor(proportional).astype(int)
    base = np.maximum(base, 1)

    while base.sum() > target_total:
        reducible = np.where(base > 1)[0]
        if len(reducible) == 0:
            break
        idx = reducible[np.argmax(base[reducible])]
        base[idx] -= 1

    while base.sum() < target_total:
        idx = int(np.argmax(proportional - base))
        base[idx] += 1

    selected = []
    for cls, take in zip(unique, base):
        cls_idx = np.where(labels == cls)[0]
        if take >= len(cls_idx):
            selected.append(cls_idx)
        else:
            selected.append(rng.choice(cls_idx, size=take, replace=False))
    indices = np.concatenate(selected)
    indices.sort()
    return indices


def _safe_inverse_transform(model, embedding: np.ndarray, train_embedding: np.ndarray, train_features: np.ndarray) -> np.ndarray:
    if hasattr(model, "inverse_transform"):
        try:
            inv = model.inverse_transform(embedding)
            if inv is not None:
                return np.asarray(inv, dtype=np.float32)
        except Exception:
            pass

    reg = KNeighborsRegressor(n_neighbors=min(10, len(train_embedding)))
    reg.fit(train_embedding, train_features)
    return reg.predict(embedding).astype(np.float32)


@dataclass
class MethodEpochResult:
    nn_train: float
    boundary_train: float
    ppr_train: float
    vis_error_train: int


class MethodProjector:
    name: str

    def fit_transform_epoch(
        self,
        epoch: int,
        train_data: np.ndarray,
        test_data: np.ndarray,
        border_data: np.ndarray,
        test_border_data: np.ndarray,
    ) -> Dict[str, np.ndarray]:
        raise NotImplementedError


class TimeVisMethodProjector(MethodProjector):
    def __init__(self, projector: TimeVisProjector):
        self.name = "timevis"
        self.projector = projector

    def fit_transform_epoch(self, epoch, train_data, test_data, border_data, test_border_data):
        train_embedding = self.projector.batch_project(epoch, train_data)
        test_embedding = self.projector.batch_project(epoch, test_data)
        border_embedding = self.projector.batch_project(epoch, border_data)
        test_border_embedding = self.projector.batch_project(epoch, test_border_data)
        inv_train = self.projector.batch_inverse(epoch, train_embedding)
        return {
            "train_embedding": train_embedding,
            "test_embedding": test_embedding,
            "border_embedding": border_embedding,
            "test_border_embedding": test_border_embedding,
            "inv_train": inv_train,
        }


class PCAMethodProjector(MethodProjector):
    def __init__(self):
        self.name = "pca"

    def fit_transform_epoch(self, epoch, train_data, test_data, border_data, test_border_data):
        model = PCA(n_components=2, random_state=42)
        train_embedding = model.fit_transform(train_data)
        test_embedding = model.transform(test_data)
        border_embedding = model.transform(border_data)
        test_border_embedding = model.transform(test_border_data)
        inv_train = model.inverse_transform(train_embedding).astype(np.float32)
        return {
            "train_embedding": train_embedding.astype(np.float32),
            "test_embedding": test_embedding.astype(np.float32),
            "border_embedding": border_embedding.astype(np.float32),
            "test_border_embedding": test_border_embedding.astype(np.float32),
            "inv_train": inv_train,
        }


class UMAPMethodProjector(MethodProjector):
    def __init__(self, n_neighbors: int, seed: int):
        self.name = "umap"
        self.n_neighbors = n_neighbors
        self.seed = seed

    def fit_transform_epoch(self, epoch, train_data, test_data, border_data, test_border_data):
        model = UMAP(
            n_components=2,
            n_neighbors=self.n_neighbors,
            metric="euclidean",
            min_dist=0.1,
            random_state=self.seed,
            transform_seed=self.seed,
            low_memory=True,
        )
        train_embedding = model.fit_transform(train_data)
        test_embedding = model.transform(test_data)
        border_embedding = model.transform(border_data)
        test_border_embedding = model.transform(test_border_data)
        inv_train = _safe_inverse_transform(model, train_embedding, train_embedding, train_data)
        return {
            "train_embedding": train_embedding.astype(np.float32),
            "test_embedding": test_embedding.astype(np.float32),
            "border_embedding": border_embedding.astype(np.float32),
            "test_border_embedding": test_border_embedding.astype(np.float32),
            "inv_train": inv_train,
        }


class TSNEMethodProjector(MethodProjector):
    def __init__(self, perplexity: float, seed: int):
        self.name = "tsne"
        self.perplexity = perplexity
        self.seed = seed

    def fit_transform_epoch(self, epoch, train_data, test_data, border_data, test_border_data):
        arrays = [train_data, test_data, border_data, test_border_data]
        lengths = [len(arr) for arr in arrays]
        non_empty = [arr for arr in arrays if len(arr) > 0]
        if not non_empty:
            raise RuntimeError("t-SNE received no data to embed.")

        merged = np.concatenate(non_empty, axis=0).astype(np.float32)
        n_samples = len(merged)
        max_valid_perplexity = max(2.0, float(n_samples - 1))
        perplexity = min(float(self.perplexity), max_valid_perplexity)
        if perplexity >= n_samples:
            perplexity = max(2.0, float(n_samples - 1))

        model = TSNE(
            n_components=2,
            perplexity=perplexity,
            metric="euclidean",
            init="pca",
            learning_rate="auto",
            random_state=self.seed,
        )
        merged_embedding = model.fit_transform(merged).astype(np.float32)

        split_embeddings = []
        cursor = 0
        for arr in arrays:
            if len(arr) == 0:
                split_embeddings.append(np.zeros((0, 2), dtype=np.float32))
            else:
                split_embeddings.append(merged_embedding[cursor: cursor + len(arr)])
                cursor += len(arr)

        train_embedding, test_embedding, border_embedding, test_border_embedding = split_embeddings
        inv_train = _safe_inverse_transform(model, train_embedding, train_embedding, train_data)
        return {
            "train_embedding": train_embedding,
            "test_embedding": test_embedding,
            "border_embedding": border_embedding,
            "test_border_embedding": test_border_embedding,
            "inv_train": inv_train,
        }


def _compute_epoch_result(
    provider: NormalDataProvider,
    epoch: int,
    method: MethodProjector,
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    border_count: Optional[int],
    n_neighbors: int,
) -> Tuple[MethodEpochResult, np.ndarray]:
    train_data_full = provider.train_representation(epoch).reshape(provider.train_num, -1)
    test_data_full = provider.test_representation(epoch).reshape(provider.test_num, -1)
    border_data_full = provider.border_representation(epoch).reshape(-1, train_data_full.shape[1])
    test_border_data_full = provider.test_border_representation(epoch).reshape(-1, train_data_full.shape[1])

    train_data = train_data_full[train_idx]
    test_data = test_data_full[test_idx]
    if border_count and border_count < len(border_data_full):
        border_data = border_data_full[:border_count]
        test_border_data = test_border_data_full[: min(border_count, len(test_border_data_full))]
    else:
        border_data = border_data_full
        test_border_data = test_border_data_full

    proj = method.fit_transform_epoch(epoch, train_data, test_data, border_data, test_border_data)

    nn_train = float(
        evaluate_proj_nn_perseverance_knn(train_data, proj["train_embedding"], n_neighbors=n_neighbors)
    )
    boundary_train = float(
        evaluate_proj_boundary_perseverance_knn(
            train_data,
            proj["train_embedding"],
            border_data,
            proj["border_embedding"],
            n_neighbors=n_neighbors,
        )
    )

    train_pred = provider.get_pred(epoch, train_data).argmax(axis=1)
    inv_pred = provider.get_pred(epoch, proj["inv_train"]).argmax(axis=1)
    ppr_train = float(evaluate_inv_accu(train_pred, inv_pred))
    vis_error_train = int(evaluate_vis_error(train_pred, inv_pred))

    result = MethodEpochResult(
        nn_train=nn_train,
        boundary_train=boundary_train,
        ppr_train=ppr_train,
        vis_error_train=vis_error_train,
    )
    return result, proj["train_embedding"]


def _compute_temporal_metric(
    provider: NormalDataProvider,
    epochs: List[int],
    train_idx: np.ndarray,
    method: MethodProjector,
    border_count: Optional[int],
    n_neighbors: int,
) -> Tuple[Optional[float], Optional[float]]:
    if len(epochs) < 2:
        return None, None

    embeddings = []
    sampled_data = []
    dummy_test_idx = np.array([], dtype=int)

    for epoch in epochs:
        train_data_full = provider.train_representation(epoch).reshape(provider.train_num, -1)
        border_data_full = provider.border_representation(epoch).reshape(-1, train_data_full.shape[1])
        train_data = train_data_full[train_idx]
        if border_count and border_count < len(border_data_full):
            border_data = border_data_full[:border_count]
        else:
            border_data = border_data_full

        proj = method.fit_transform_epoch(
            epoch,
            train_data=train_data,
            test_data=np.zeros((1, train_data.shape[1]), dtype=np.float32),
            border_data=border_data,
            test_border_data=border_data[:1],
        )
        embeddings.append(proj["train_embedding"])
        sampled_data.append(train_data)

    alpha_steps = []
    delta_steps = []
    for prev_data, curr_data, prev_emb, curr_emb in zip(sampled_data[:-1], sampled_data[1:], embeddings[:-1], embeddings[1:]):
        alpha_steps.append(find_neighbor_preserving_rate(prev_data, curr_data, n_neighbors=n_neighbors))
        delta_steps.append(np.linalg.norm(prev_emb - curr_emb, axis=1))

    alpha = np.stack(alpha_steps, axis=0)
    delta = np.stack(delta_steps, axis=0)
    corr, std = evaluate_proj_temporal_perseverance_corr(alpha, delta)
    return float(corr), float(std)


def _result_to_dict(result: MethodEpochResult) -> Dict[str, float]:
    return {
        "nn_train": result.nn_train,
        "boundary_train": result.boundary_train,
        "ppr_train": result.ppr_train,
        "vis_error_train": result.vis_error_train,
    }


def main():
    parser = argparse.ArgumentParser(description="Compare TimeVis, PCA, UMAP, and t-SNE on four core metrics")
    parser.add_argument("--content-path", type=str, required=True, help="Classification training directory, e.g. training_fmnist")
    parser.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--epochs", type=str, default="1,10,20,30,40,50", help='Epochs to compare, e.g. "1,10,20,30,40,50"')
    parser.add_argument("--n-neighbors", type=int, default=15)
    parser.add_argument("--temporal-k", type=int, default=5)
    parser.add_argument(
        "--temporal-methods",
        type=str,
        default="timevis,umap",
        help='Methods to evaluate on temporal continuity, e.g. "timevis,umap" or "all"',
    )
    parser.add_argument("--train-sample-size", type=int, default=5000)
    parser.add_argument("--test-sample-size", type=int, default=1000)
    parser.add_argument("--boundary-sample-size", type=int, default=1000)
    parser.add_argument("--tsne-perplexity", type=float, default=30.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=str, default="projection_method_comparison")
    args = parser.parse_args()

    content_path = Path(args.content_path)
    provider, config = _build_data_provider(content_path, args.device)
    available_epochs = list(range(provider.s, provider.e + 1, provider.p))
    selected_epochs = _parse_epochs(args.epochs, available_epochs)
    if not selected_epochs:
        raise RuntimeError("No valid epochs selected.")

    train_labels = provider.train_labels(selected_epochs[0])
    test_labels = provider.test_labels(selected_epochs[0])
    train_idx = _stratified_indices(train_labels, args.train_sample_size, args.seed)
    test_idx = _stratified_indices(test_labels, args.test_sample_size, args.seed + 1)

    logger.info("\n" + "=" * 72)
    logger.info("Classification Projection Method Comparison")
    logger.info("=" * 72)
    logger.info("Content path: %s", content_path)
    logger.info("Selected epochs: %s", selected_epochs)
    logger.info("Train sample size: %d / %d", len(train_idx), len(train_labels))
    logger.info("Test sample size: %d / %d", len(test_idx), len(test_labels))
    logger.info("Boundary sample size: %d", args.boundary_sample_size)
    logger.info("=" * 72)

    methods: List[MethodProjector] = [
        TimeVisMethodProjector(_build_timevis_projector(content_path, config, args.device)),
        PCAMethodProjector(),
        UMAPMethodProjector(n_neighbors=args.n_neighbors, seed=args.seed),
        TSNEMethodProjector(perplexity=args.tsne_perplexity, seed=args.seed),
    ]
    method_names = [method.name for method in methods]
    temporal_methods = _parse_method_names(args.temporal_methods, method_names)
    logger.info("Temporal continuity methods: %s", temporal_methods)

    results = {
        "content_path": str(content_path),
        "selected_epochs": selected_epochs,
        "sample_sizes": {
            "train": int(len(train_idx)),
            "test": int(len(test_idx)),
            "boundary": int(args.boundary_sample_size),
        },
        "temporal_methods": temporal_methods,
        "methods": {},
    }

    for method in methods:
        logger.info("\nEvaluating method: %s", method.name)
        per_epoch: Dict[str, Dict[str, float]] = {}
        values_nn: List[float] = []
        values_b: List[float] = []
        values_ppr: List[float] = []

        for epoch in selected_epochs:
            logger.info("  Epoch %d...", epoch)
            epoch_result, _ = _compute_epoch_result(
                provider=provider,
                epoch=epoch,
                method=method,
                train_idx=train_idx,
                test_idx=test_idx,
                border_count=args.boundary_sample_size,
                n_neighbors=args.n_neighbors,
            )
            per_epoch[str(epoch)] = _result_to_dict(epoch_result)
            values_nn.append(epoch_result.nn_train)
            values_b.append(epoch_result.boundary_train)
            values_ppr.append(epoch_result.ppr_train)
            logger.info(
                "    nn=%.4f  boundary=%.4f  ppr=%.4f  vis_error=%d",
                epoch_result.nn_train,
                epoch_result.boundary_train,
                epoch_result.ppr_train,
                epoch_result.vis_error_train,
            )

        if method.name in temporal_methods:
            temporal_corr, temporal_std = _compute_temporal_metric(
                provider=provider,
                epochs=selected_epochs,
                train_idx=train_idx,
                method=method,
                border_count=args.boundary_sample_size,
                n_neighbors=args.temporal_k,
            )
        else:
            temporal_corr, temporal_std = None, None

        results["methods"][method.name] = {
            "per_epoch": per_epoch,
            "summary": {
                "avg_nn_train": float(np.mean(values_nn)),
                "avg_boundary_train": float(np.mean(values_b)),
                "avg_ppr_train": float(np.mean(values_ppr)),
                "temporal_train_corr": temporal_corr,
                "temporal_train_std": temporal_std,
            },
        }

        logger.info(
            "  Summary -> avg_nn=%.4f  avg_boundary=%.4f  avg_ppr=%.4f  temporal=%s",
            np.mean(values_nn),
            np.mean(values_b),
            np.mean(values_ppr),
            "None" if temporal_corr is None else f"{temporal_corr:.4f}",
        )

    output_path = content_path / "Model" / f"{args.output}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    logger.info("\nSaved method comparison to: %s", output_path)


if __name__ == "__main__":
    main()
