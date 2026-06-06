#!/usr/bin/env python3
"""
Generate full classification visualization images.

This script redraws TimeVis outputs with:
- original white decision boundaries
- original classification point style
  - correct sample: small filled dot in true-label color
  - misclassified sample: outer ring in true-label color + inner dot in predicted-label color
"""

import sys
import argparse
import json
import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
from matplotlib.lines import Line2D

vis_path = Path(__file__).parent.parent / "Vis"
sys.path.insert(0, str(vis_path))
from singleVis.SingleVisualizationModel import VisModel

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def infer_vis_dims_from_state_dict(state_dict):
    def _sorted_weight_keys(prefix):
        keys = [
            k
            for k in state_dict.keys()
            if k.startswith(prefix) and k.endswith(".weight")
        ]
        return sorted(keys, key=lambda k: int(k.split(".")[1]))

    encoder_keys = _sorted_weight_keys("encoder.")
    decoder_keys = _sorted_weight_keys("decoder.")
    if not encoder_keys or not decoder_keys:
        raise ValueError("Could not infer VisModel dims from checkpoint state_dict")

    encoder_dims = [int(state_dict[encoder_keys[0]].shape[1])]
    encoder_dims.extend(int(state_dict[k].shape[0]) for k in encoder_keys)

    decoder_dims = [int(state_dict[decoder_keys[0]].shape[1])]
    decoder_dims.extend(int(state_dict[k].shape[0]) for k in decoder_keys)
    return encoder_dims, decoder_dims


class ClassificationPlotGenerator:
    DEFAULT_CLASSES = {
        "mnist": [str(i) for i in range(10)],
        "fmnist": [
            "T-shirt/top",
            "Trouser",
            "Pullover",
            "Dress",
            "Coat",
            "Sandal",
            "Shirt",
            "Sneaker",
            "Bag",
            "Ankle boot",
        ],
        "cifar10": [
            "airplane",
            "automobile",
            "bird",
            "cat",
            "deer",
            "dog",
            "frog",
            "horse",
            "ship",
            "truck",
        ],
    }

    def __init__(self, content_path: str, device: str = "cuda"):
        self.content_path = Path(content_path)
        self.device = device
        self.model_dir = self.content_path / "Model"
        self.config = self._load_config()
        self.dataset = str(self.config.get("DATASET", "cifar10")).lower()
        self.class_names = self._load_class_names()

        logger.info("ClassificationPlotGenerator initialized")
        logger.info(f"Content path: {self.content_path}")
        logger.info(f"Device: {self.device}")
        logger.info(f"Dataset: {self.dataset}")
        logger.info(f"Classes: {self.class_names}")

    def _load_config(self):
        config_path = self.content_path / "config.json"
        if not config_path.exists():
            return {}
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _load_class_names(self):
        classes = self.config.get("CLASSES")
        if isinstance(classes, list) and classes:
            return classes
        return self.DEFAULT_CLASSES.get(self.dataset, self.DEFAULT_CLASSES["cifar10"])

    def _resolve_vis_model_path(self, epoch_dir: Path):
        epoch_proxy = epoch_dir / "proxy.pth"
        global_timevis = self.model_dir / "timevis.pth"
        if epoch_proxy.exists():
            return epoch_proxy
        if global_timevis.exists():
            return global_timevis
        return None

    def _build_classifier(self):
        from torchvision.models import resnet18

        num_classes = len(self.class_names)
        classifier = resnet18(pretrained=False, num_classes=num_classes)
        classifier.maxpool = nn.Identity()

        if self.dataset in {"mnist", "fmnist"}:
            classifier.conv1 = nn.Conv2d(
                1, 64, kernel_size=3, stride=1, padding=1, bias=False
            )
        else:
            classifier.conv1 = nn.Conv2d(
                3, 64, kernel_size=3, stride=1, padding=1, bias=False
            )
        return classifier

    def _load_train_labels_and_predictions(self, epoch_dir: Path):
        labels = None
        preds = None

        labels_path = epoch_dir / "train_labels.npy"
        if labels_path.exists():
            labels = np.load(labels_path)
        else:
            logger.warning("  train_labels.npy not found, using dummy labels")

        pred_path = epoch_dir / "train_pred.npy"
        if pred_path.exists():
            pred_raw = np.load(pred_path)
            if pred_raw.ndim > 1:
                preds = np.argmax(pred_raw, axis=1)
            else:
                preds = pred_raw.astype(int)
        else:
            logger.warning("  train_pred.npy not found, falling back to labels")

        if labels is None:
            return None, None
        if preds is None:
            preds = labels.copy()
        return labels.astype(int), preds.astype(int)

    def generate_background_with_confidence(self, epoch: int, resolution: int = 200):
        epoch_dir = self.model_dir / f"Epoch_{epoch}"

        embedding = np.load(epoch_dir / "embedding.npy")
        logger.info(f"  Loaded embedding: {embedding.shape}")

        x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
        y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()

        x_range = x_max - x_min
        y_range = y_max - y_min
        x_min -= x_range * 0.1
        x_max += x_range * 0.1
        y_min -= y_range * 0.1
        y_max += y_range * 0.1

        xx, yy = np.meshgrid(
            np.linspace(x_min, x_max, resolution),
            np.linspace(y_min, y_max, resolution),
        )
        grid_2d = np.c_[xx.ravel(), yy.ravel()]

        vis_model_path = self._resolve_vis_model_path(epoch_dir)
        if vis_model_path is None:
            raise FileNotFoundError(
                f"Neither {epoch_dir / 'proxy.pth'} nor {self.model_dir / 'timevis.pth'} exists"
            )

        checkpoint = torch.load(vis_model_path, map_location=self.device)
        encoder_dims, decoder_dims = infer_vis_dims_from_state_dict(
            checkpoint["state_dict"]
        )
        logger.info(f"  Inferred vis dims: encoder={encoder_dims}, decoder={decoder_dims}")
        vis_model = VisModel(encoder_dims, decoder_dims).to(self.device)
        vis_model.load_state_dict(checkpoint["state_dict"])
        vis_model.eval()
        logger.info(f"  Loaded visualization model: {vis_model_path.name}")

        classifier = self._build_classifier()
        classifier.load_state_dict(
            torch.load(epoch_dir / "subject_model.pth", map_location=self.device)
        )
        classifier.to(self.device)
        classifier.eval()
        logger.info("  Loaded classification model")

        grid_2d_tensor = torch.FloatTensor(grid_2d).to(self.device)
        with torch.no_grad():
            grid_features = vis_model.decoder(grid_2d_tensor).cpu().numpy()

        logger.info(f"  Inverse projection: {grid_2d.shape} -> {grid_features.shape}")

        batch_size = 1000
        predictions = []
        confidences = []
        all_probs = []

        with torch.no_grad():
            for i in range(0, len(grid_features), batch_size):
                batch_features = torch.FloatTensor(grid_features[i : i + batch_size]).to(
                    self.device
                )
                logits = classifier.fc(batch_features)
                probs = torch.softmax(logits, dim=1)
                max_probs, pred = torch.max(probs, dim=1)
                predictions.append(pred.cpu().numpy())
                confidences.append(max_probs.cpu().numpy())
                all_probs.append(probs.cpu().numpy())

        predictions = np.concatenate(predictions)
        confidences = np.concatenate(confidences)
        all_probs = np.concatenate(all_probs, axis=0).astype(np.float32) + 1e-8

        predictions = predictions.reshape(resolution, resolution)
        confidences = confidences.reshape(resolution, resolution)

        unique_classes, counts = np.unique(predictions, return_counts=True)
        logger.info(
            f"  Predicted classes: {dict(zip(unique_classes.tolist(), counts.tolist()))}"
        )
        logger.info(
            f"  Confidence range: [{confidences.min():.3f}, {confidences.max():.3f}]"
        )
        logger.info(f"  Confidence mean: {confidences.mean():.3f}")

        cmap = plt.cm.get_cmap("tab10", len(self.class_names))
        sort_preds = np.sort(all_probs, axis=1)
        diff = (sort_preds[:, -1] - sort_preds[:, -2]) / (
            sort_preds[:, -1] - sort_preds[:, 0] + 1e-8
        )
        border = np.zeros(len(diff), dtype=np.uint8) + 0.05
        border[diff < 0.15] = 1
        diff[border == 1] = 0.0
        diff = diff / (diff.max() + 1e-8)
        diff = diff * 0.9

        mesh_classes = np.argmax(all_probs, axis=1)
        mesh_max_class = max(int(mesh_classes.max()), 1)
        color = cmap(mesh_classes / mesh_max_class)[:, :3]
        diff = diff.reshape(-1, 1)
        color = diff * 0.5 * color + (1.0 - diff) * np.ones(
            color.shape, dtype=np.float32
        )
        color_uint8 = np.clip(
            color.reshape(resolution, resolution, 3) * 255.0, 0, 255
        ).astype(np.uint8)

        background_rgba = np.zeros((resolution, resolution, 4), dtype=np.uint8)
        background_rgba[:, :, :3] = color_uint8
        background_rgba[:, :, 3] = 255

        logger.info("  ✓ Background with confidence generated")
        return background_rgba, x_min, x_max, y_min, y_max

    def generate_plot(self, epoch: int, output_path: Path = None, resolution: int = 200):
        epoch_dir = self.model_dir / f"Epoch_{epoch}"
        logger.info(f"\nGenerating plot for Epoch {epoch}...")

        background_rgba, x_min, x_max, y_min, y_max = self.generate_background_with_confidence(
            epoch, resolution
        )
        embedding = np.load(epoch_dir / "embedding.npy")
        labels, preds = self._load_train_labels_and_predictions(epoch_dir)
        if labels is None:
            labels = np.zeros(len(embedding), dtype=int)
            preds = labels.copy()

        logger.info(f"  Loaded {len(embedding)} samples")

        fig, ax = plt.subplots(figsize=(12, 10), dpi=100)
        ax.imshow(
            background_rgba,
            extent=[x_min, x_max, y_min, y_max],
            origin="lower",
            aspect="auto",
            interpolation="bilinear",
        )

        max_points = 5000
        if len(embedding) > max_points:
            sample_idx = np.random.choice(len(embedding), max_points, replace=False)
            embedding_sampled = embedding[sample_idx]
            labels_sampled = labels[sample_idx]
            preds_sampled = preds[sample_idx]
            logger.info(f"  Sampled {max_points} points for visualization")
        else:
            embedding_sampled = embedding
            labels_sampled = labels
            preds_sampled = preds

        if not (len(embedding_sampled) == len(labels_sampled) == len(preds_sampled)):
            min_len = min(len(embedding_sampled), len(labels_sampled), len(preds_sampled))
            embedding_sampled = embedding_sampled[:min_len]
            labels_sampled = labels_sampled[:min_len]
            preds_sampled = preds_sampled[:min_len]

        correct_mask = labels_sampled == preds_sampled
        mis_mask = ~correct_mask
        logger.info(
            f"  Correct samples: {int(correct_mask.sum())}, misclassified samples: {int(mis_mask.sum())}"
        )

        class_count = len(self.class_names)
        cmap = plt.cm.get_cmap("tab10", class_count)
        colors = [cmap(i) for i in range(class_count)]

        for class_id in range(class_count):
            mask = np.logical_and(labels_sampled == class_id, correct_mask)
            if mask.sum() > 0:
                ax.scatter(
                    embedding_sampled[mask, 0],
                    embedding_sampled[mask, 1],
                    c=[colors[class_id]],
                    s=16,
                    alpha=0.85,
                    linewidths=0.0,
                    zorder=2,
                )

        for class_id in range(class_count):
            mask = np.logical_and(labels_sampled == class_id, mis_mask)
            if mask.sum() > 0:
                ax.scatter(
                    embedding_sampled[mask, 0],
                    embedding_sampled[mask, 1],
                    s=72,
                    facecolors="none",
                    edgecolors=[colors[class_id]],
                    linewidths=2.2,
                    alpha=0.95,
                    zorder=3,
                )

        for class_id in range(class_count):
            mask = np.logical_and(preds_sampled == class_id, mis_mask)
            if mask.sum() > 0:
                ax.scatter(
                    embedding_sampled[mask, 0],
                    embedding_sampled[mask, 1],
                    c=[colors[class_id]],
                    s=26,
                    alpha=0.95,
                    linewidths=0.0,
                    zorder=4,
                )

        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_xlabel("Dimension 1", fontsize=12)
        ax.set_ylabel("Dimension 2", fontsize=12)
        full_acc = float((labels == preds).mean() * 100.0) if len(labels) else 0.0
        ax.set_title(
            f"{self.content_path.name} - Epoch {epoch} (Train Acc: {full_acc:.2f}%)",
            fontsize=14,
            fontweight="bold",
        )

        legend_handles = [
            Line2D(
                [0],
                [0],
                marker="o",
                linestyle="None",
                markersize=7,
                markerfacecolor=colors[i],
                markeredgecolor=colors[i],
                label=self.class_names[i],
            )
            for i in range(class_count)
        ]
        ax.legend(
            handles=legend_handles,
            loc="upper right",
            fontsize=10,
            framealpha=0.9,
            ncol=2,
        )
        ax.grid(True, alpha=0.3, linestyle="--", linewidth=0.5)

        if output_path is None:
            output_path = epoch_dir / "visualization.png"

        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        plt.close()
        logger.info(f"  ✓ Plot saved to {output_path}")

    def generate_all_plots(self, start_epoch: int, end_epoch: int, resolution: int = 200):
        logger.info("\n" + "=" * 70)
        logger.info("Generate Classification Visualization Plots")
        logger.info("=" * 70)
        logger.info(f"Epochs: {start_epoch} - {end_epoch}")
        logger.info(f"Resolution: {resolution}x{resolution}")
        logger.info("=" * 70 + "\n")

        success_count = 0
        fail_count = 0

        for epoch in range(start_epoch, end_epoch + 1):
            epoch_dir = self.model_dir / f"Epoch_{epoch}"
            if not (epoch_dir / "embedding.npy").exists():
                logger.warning(f"Epoch {epoch}: embedding.npy not found, skipping")
                fail_count += 1
                continue
            if self._resolve_vis_model_path(epoch_dir) is None:
                logger.warning(
                    f"Epoch {epoch}: neither proxy.pth nor Model/timevis.pth found, skipping"
                )
                fail_count += 1
                continue
            if not (epoch_dir / "subject_model.pth").exists():
                logger.warning(f"Epoch {epoch}: subject_model.pth not found, skipping")
                fail_count += 1
                continue

            try:
                self.generate_plot(epoch, resolution=resolution)
                success_count += 1
            except Exception as exc:
                logger.error(f"  ✗ Failed to generate plot for epoch {epoch}: {exc}")
                import traceback

                traceback.print_exc()
                fail_count += 1

        logger.info("\n" + "=" * 70)
        logger.info("✓ Batch generation completed!")
        logger.info("=" * 70)
        logger.info(f"Success: {success_count}")
        logger.info(f"Failed: {fail_count}")
        logger.info("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Generate classification visualization plots")
    parser.add_argument(
        "--content_path",
        type=str,
        required=True,
        help="Data directory (training_classification)",
    )
    parser.add_argument(
        "--epoch",
        type=int,
        default=None,
        help="Single epoch number (if not specified, generate all)",
    )
    parser.add_argument("--start", type=int, default=1, help="Start epoch")
    parser.add_argument("--end", type=int, default=30, help="End epoch")
    parser.add_argument(
        "--resolution",
        type=int,
        default=200,
        help="Background image resolution (default: 200)",
    )
    parser.add_argument(
        "--device",
        type=str,
        default="cuda" if torch.cuda.is_available() else "cpu",
        help="Device (cuda or cpu)",
    )
    args = parser.parse_args()

    generator = ClassificationPlotGenerator(
        content_path=args.content_path,
        device=args.device,
    )

    try:
        if args.epoch is not None:
            generator.generate_plot(args.epoch, resolution=args.resolution)
        else:
            generator.generate_all_plots(
                start_epoch=args.start,
                end_epoch=args.end,
                resolution=args.resolution,
            )
    except Exception as exc:
        logger.error(f"Generation failed: {exc}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
