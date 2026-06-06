#!/usr/bin/env python3
"""
Calculate traditional classification metrics from saved per-epoch logits and labels.

Metrics:
- Accuracy
- Loss (cross entropy from saved logits)
- Precision
- Recall
- F1

Supports MNIST / Fashion-MNIST / CIFAR10 training outputs produced by
train_classification_generic.py and related scripts.
"""

import argparse
import csv
import json
import logging
from pathlib import Path

import numpy as np


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def parse_epochs(epoch_arg, config):
    start = int(config.get("EPOCH_START", 1))
    end = int(config.get("EPOCH_END", 1))
    period = int(config.get("EPOCH_PERIOD", 1))

    if epoch_arg is None or str(epoch_arg).lower() == "all":
        return list(range(start, end + 1, period))
    if "-" in epoch_arg:
        range_start, range_end = map(int, epoch_arg.split("-", 1))
        return list(range(range_start, range_end + 1, period))
    return [int(e.strip()) for e in epoch_arg.split(",") if e.strip()]


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def softmax_cross_entropy_from_logits(logits: np.ndarray, labels: np.ndarray) -> float:
    logits = logits.astype(np.float64)
    labels = labels.astype(np.int64)

    shifted = logits - np.max(logits, axis=1, keepdims=True)
    logsumexp = np.log(np.sum(np.exp(shifted), axis=1, keepdims=True))
    log_probs = shifted - logsumexp
    nll = -log_probs[np.arange(len(labels)), labels]
    return float(np.mean(nll))


def confusion_matrix_np(y_true: np.ndarray, y_pred: np.ndarray, num_classes: int) -> np.ndarray:
    cm = np.zeros((num_classes, num_classes), dtype=np.int64)
    for t, p in zip(y_true.astype(np.int64), y_pred.astype(np.int64)):
        if 0 <= t < num_classes and 0 <= p < num_classes:
            cm[t, p] += 1
    return cm


def compute_classification_metrics(logits: np.ndarray, labels: np.ndarray, class_names: list[str]) -> dict:
    labels = labels.astype(np.int64)
    preds = np.argmax(logits, axis=1).astype(np.int64)
    num_classes = len(class_names)

    accuracy = float(np.mean(preds == labels))
    loss = softmax_cross_entropy_from_logits(logits, labels)
    cm = confusion_matrix_np(labels, preds, num_classes)

    tp = np.diag(cm).astype(np.float64)
    fp = np.sum(cm, axis=0).astype(np.float64) - tp
    fn = np.sum(cm, axis=1).astype(np.float64) - tp
    support = np.sum(cm, axis=1).astype(np.float64)

    precision_per_class = np.divide(
        tp,
        tp + fp,
        out=np.zeros_like(tp, dtype=np.float64),
        where=(tp + fp) > 0,
    )
    recall_per_class = np.divide(
        tp,
        tp + fn,
        out=np.zeros_like(tp, dtype=np.float64),
        where=(tp + fn) > 0,
    )
    f1_per_class = np.divide(
        2 * precision_per_class * recall_per_class,
        precision_per_class + recall_per_class,
        out=np.zeros_like(tp, dtype=np.float64),
        where=(precision_per_class + recall_per_class) > 0,
    )

    total_support = float(np.sum(support))
    weights = support / total_support if total_support > 0 else np.zeros_like(support)

    metrics = {
        "accuracy": accuracy,
        "loss": loss,
        "precision_macro": float(np.mean(precision_per_class)),
        "recall_macro": float(np.mean(recall_per_class)),
        "f1_macro": float(np.mean(f1_per_class)),
        "precision_weighted": float(np.sum(precision_per_class * weights)),
        "recall_weighted": float(np.sum(recall_per_class * weights)),
        "f1_weighted": float(np.sum(f1_per_class * weights)),
        "per_class": {
            class_names[i]: {
                "precision": float(precision_per_class[i]),
                "recall": float(recall_per_class[i]),
                "f1": float(f1_per_class[i]),
                "support": int(support[i]),
            }
            for i in range(num_classes)
        },
    }
    return metrics


def summarize_split(per_epoch_metrics: dict) -> dict:
    if not per_epoch_metrics:
        return {}

    epoch_items = sorted((int(k), v) for k, v in per_epoch_metrics.items())
    accuracies = [v["accuracy"] for _, v in epoch_items]
    losses = [v["loss"] for _, v in epoch_items]
    f1s = [v["f1_macro"] for _, v in epoch_items]

    best_acc_epoch, best_acc_metrics = max(epoch_items, key=lambda x: x[1]["accuracy"])
    best_f1_epoch, best_f1_metrics = max(epoch_items, key=lambda x: x[1]["f1_macro"])
    final_epoch, final_metrics = epoch_items[-1]

    return {
        "avg_accuracy": float(np.mean(accuracies)),
        "avg_loss": float(np.mean(losses)),
        "avg_f1_macro": float(np.mean(f1s)),
        "best_accuracy": float(best_acc_metrics["accuracy"]),
        "best_accuracy_epoch": int(best_acc_epoch),
        "best_f1_macro": float(best_f1_metrics["f1_macro"]),
        "best_f1_macro_epoch": int(best_f1_epoch),
        "final_epoch": int(final_epoch),
        "final_accuracy": float(final_metrics["accuracy"]),
        "final_loss": float(final_metrics["loss"]),
        "final_precision_macro": float(final_metrics["precision_macro"]),
        "final_recall_macro": float(final_metrics["recall_macro"]),
        "final_f1_macro": float(final_metrics["f1_macro"]),
    }


def write_csv(csv_path: Path, per_epoch: dict):
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "epoch",
        "split",
        "accuracy",
        "loss",
        "precision_macro",
        "recall_macro",
        "f1_macro",
        "precision_weighted",
        "recall_weighted",
        "f1_weighted",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for epoch in sorted(per_epoch.keys(), key=int):
            epoch_metrics = per_epoch[epoch]
            for split in ["train", "test"]:
                if split not in epoch_metrics:
                    continue
                metrics = epoch_metrics[split]
                writer.writerow(
                    {
                        "epoch": int(epoch),
                        "split": split,
                        "accuracy": metrics["accuracy"],
                        "loss": metrics["loss"],
                        "precision_macro": metrics["precision_macro"],
                        "recall_macro": metrics["recall_macro"],
                        "f1_macro": metrics["f1_macro"],
                        "precision_weighted": metrics["precision_weighted"],
                        "recall_weighted": metrics["recall_weighted"],
                        "f1_weighted": metrics["f1_weighted"],
                    }
                )


def main():
    parser = argparse.ArgumentParser(
        description="Calculate traditional classification metrics from saved epoch outputs"
    )
    parser.add_argument(
        "--content_path",
        type=str,
        required=True,
        help="Training output directory, e.g. /home/user1/Vis/training_fmnist",
    )
    parser.add_argument(
        "--epochs",
        type=str,
        default="all",
        help='Epochs to evaluate, e.g. "all", "1-50", or "1,10,20,30"',
    )
    parser.add_argument(
        "--output",
        type=str,
        default="classification_baseline_metrics",
        help="Output basename under Model/",
    )
    args = parser.parse_args()

    content_path = Path(args.content_path)
    model_dir = content_path / "Model"
    config_path = content_path / "config.json"

    if not config_path.exists():
        raise FileNotFoundError(f"config.json not found: {config_path}")

    config = load_json(config_path)
    class_names = config.get("CLASSES", [str(i) for i in range(10)])
    epochs = parse_epochs(args.epochs, config)

    logger.info("\n" + "=" * 70)
    logger.info("Classification Baseline Metrics")
    logger.info("=" * 70)
    logger.info(f"Content path: {content_path}")
    logger.info(f"Dataset: {config.get('DATASET', 'unknown')}")
    logger.info(f"Epochs: {epochs}")
    logger.info(f"Classes: {class_names}")
    logger.info("=" * 70 + "\n")

    results = {
        "content_path": str(content_path),
        "dataset": config.get("DATASET", "unknown"),
        "class_names": class_names,
        "selected_epochs": epochs,
        "per_epoch": {},
        "summary": {},
    }

    for epoch in epochs:
        epoch_dir = model_dir / f"Epoch_{epoch}"
        train_pred_path = epoch_dir / "train_pred.npy"
        train_labels_path = epoch_dir / "train_labels.npy"
        test_pred_path = epoch_dir / "test_pred.npy"
        test_labels_path = epoch_dir / "test_labels.npy"

        if not (train_pred_path.exists() and train_labels_path.exists() and test_pred_path.exists() and test_labels_path.exists()):
            logger.warning(f"Epoch {epoch}: missing prediction/label files, skipping")
            continue

        train_logits = np.load(train_pred_path)
        train_labels = np.load(train_labels_path)
        test_logits = np.load(test_pred_path)
        test_labels = np.load(test_labels_path)

        epoch_metrics = {
            "train": compute_classification_metrics(train_logits, train_labels, class_names),
            "test": compute_classification_metrics(test_logits, test_labels, class_names),
        }
        results["per_epoch"][str(epoch)] = epoch_metrics

        logger.info(
            f"Epoch {epoch}: "
            f"train_acc={epoch_metrics['train']['accuracy']:.4f}, "
            f"test_acc={epoch_metrics['test']['accuracy']:.4f}, "
            f"train_f1={epoch_metrics['train']['f1_macro']:.4f}, "
            f"test_f1={epoch_metrics['test']['f1_macro']:.4f}"
        )

    train_per_epoch = {
        epoch: metrics["train"] for epoch, metrics in results["per_epoch"].items()
    }
    test_per_epoch = {
        epoch: metrics["test"] for epoch, metrics in results["per_epoch"].items()
    }
    results["summary"]["train"] = summarize_split(train_per_epoch)
    results["summary"]["test"] = summarize_split(test_per_epoch)

    json_path = model_dir / f"{args.output}.json"
    csv_path = model_dir / f"{args.output}.csv"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    write_csv(csv_path, results["per_epoch"])

    logger.info("\n" + "=" * 70)
    logger.info("✓ Baseline metrics completed!")
    logger.info("=" * 70)
    logger.info(f"JSON: {json_path}")
    logger.info(f"CSV:  {csv_path}")
    if results["summary"].get("test"):
        test_summary = results["summary"]["test"]
        logger.info(
            f"Best test accuracy: {test_summary['best_accuracy']:.4f} "
            f"(epoch {test_summary['best_accuracy_epoch']})"
        )
        logger.info(
            f"Best test F1-macro: {test_summary['best_f1_macro']:.4f} "
            f"(epoch {test_summary['best_f1_macro_epoch']})"
        )
        logger.info(
            f"Final test accuracy/F1: {test_summary['final_accuracy']:.4f} / "
            f"{test_summary['final_f1_macro']:.4f}"
        )
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
