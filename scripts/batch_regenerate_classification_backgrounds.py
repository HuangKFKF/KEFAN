#!/usr/bin/env python3
"""
Batch regenerate classification backgrounds with original TimeVis white boundaries.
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
from PIL import Image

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


class BackgroundRegenerator:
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

        logger.info("BackgroundRegenerator initialized")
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

        classifier = resnet18(pretrained=False, num_classes=len(self.class_names))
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

    def regenerate_background(self, epoch: int, resolution: int = 200):
        epoch_dir = self.model_dir / f"Epoch_{epoch}"

        if not (epoch_dir / "embedding.npy").exists():
            logger.warning(f"Epoch {epoch}: embedding.npy not found, skipping")
            return False

        vis_model_path = self._resolve_vis_model_path(epoch_dir)
        if vis_model_path is None:
            logger.warning(
                f"Epoch {epoch}: neither proxy.pth nor Model/timevis.pth found, skipping"
            )
            return False

        if not (epoch_dir / "subject_model.pth").exists():
            logger.warning(f"Epoch {epoch}: subject_model.pth not found, skipping")
            return False

        logger.info(f"\nRegenerating background for Epoch {epoch}...")

        try:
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

            checkpoint = torch.load(vis_model_path, map_location=self.device)
            encoder_dims, decoder_dims = infer_vis_dims_from_state_dict(
                checkpoint["state_dict"]
            )
            logger.info(f"  Inferred vis dims: encoder={encoder_dims}, decoder={decoder_dims}")
            vis_model = VisModel(encoder_dims, decoder_dims).to(self.device)
            vis_model.load_state_dict(checkpoint["state_dict"])
            vis_model.eval()
            logger.info(f"  Loaded vis model: {vis_model_path.name}")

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
            all_probs = []

            with torch.no_grad():
                for i in range(0, len(grid_features), batch_size):
                    batch_features = torch.FloatTensor(
                        grid_features[i : i + batch_size]
                    ).to(self.device)
                    logits = classifier.fc(batch_features)
                    probs = torch.softmax(logits, dim=1)
                    pred = torch.argmax(logits, dim=1).cpu().numpy()
                    predictions.append(pred)
                    all_probs.append(probs.cpu().numpy())

            predictions = np.concatenate(predictions)
            all_probs = np.concatenate(all_probs, axis=0).astype(np.float32) + 1e-8
            predictions = predictions.reshape(resolution, resolution)

            unique_classes, counts = np.unique(predictions, return_counts=True)
            logger.info(
                f"  Predicted classes: {dict(zip(unique_classes.tolist(), counts.tolist()))}"
            )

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
            background = np.clip(
                color.reshape(resolution, resolution, 3) * 255.0, 0, 255
            ).astype(np.uint8)

            logger.info(f"  White boundary ratio: {float(np.mean(border == 1)):.3f}")

            img = Image.fromarray(background, mode="RGB")
            img.save(epoch_dir / "bgimg.png")
            logger.info(f"  ✓ Background saved to {epoch_dir / 'bgimg.png'}")
            return True
        except Exception as exc:
            logger.error(f"  ✗ Failed to regenerate background: {exc}")
            import traceback

            traceback.print_exc()
            return False

    def regenerate_all(self, start_epoch: int, end_epoch: int, resolution: int = 200):
        logger.info("\n" + "=" * 70)
        logger.info("Batch Regenerate Classification Backgrounds")
        logger.info("=" * 70)
        logger.info(f"Epochs: {start_epoch} - {end_epoch}")
        logger.info(f"Resolution: {resolution}x{resolution}")
        logger.info("=" * 70 + "\n")

        success_count = 0
        fail_count = 0

        for epoch in range(start_epoch, end_epoch + 1):
            if self.regenerate_background(epoch, resolution):
                success_count += 1
            else:
                fail_count += 1

        logger.info("\n" + "=" * 70)
        logger.info("✓ Batch regeneration completed!")
        logger.info("=" * 70)
        logger.info(f"Success: {success_count}")
        logger.info(f"Failed: {fail_count}")
        logger.info("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="Batch regenerate classification backgrounds"
    )
    parser.add_argument("--content_path", type=str, required=True, help="Data directory")
    parser.add_argument("--start", type=int, required=True, help="Start epoch")
    parser.add_argument("--end", type=int, required=True, help="End epoch")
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

    regenerator = BackgroundRegenerator(
        content_path=args.content_path,
        device=args.device,
    )

    try:
        regenerator.regenerate_all(
            start_epoch=args.start,
            end_epoch=args.end,
            resolution=args.resolution,
        )
    except Exception as exc:
        logger.error(f"Regeneration failed: {exc}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
