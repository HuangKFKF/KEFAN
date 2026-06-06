#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${1:-$HOME/Vis}"
DATA_TAR="${2:-$ROOT_DIR/data/cifar-10-python.tar.gz}"
OUTPUT_DIR="${3:-$ROOT_DIR/training_cifar10_retrain}"
EPOCHS="${4:-100}"
DEVICE="${5:-cuda}"
RESOLUTION="${6:-300}"
GIF_DURATION="${7:-180}"

cd "$ROOT_DIR"

if [ ! -f "$DATA_TAR" ]; then
  echo "CIFAR-10 archive not found: $DATA_TAR" >&2
  exit 1
fi

mkdir -p "$ROOT_DIR/data"
if [ ! -d "$ROOT_DIR/data/cifar-10-batches-py" ]; then
  tar -xzf "$DATA_TAR" -C "$ROOT_DIR/data"
fi

source "$HOME/miniconda3/etc/profile.d/conda.sh"
conda activate Vis

python scripts/train_classification_generic.py \
  --dataset cifar10 \
  --epochs "$EPOCHS" \
  --batch_size 128 \
  --lr 0.1 \
  --output_dir "$OUTPUT_DIR" \
  --device "$DEVICE"

python -m scripts.train_classification_visualization_timevis \
  --content_path "$OUTPUT_DIR" \
  --device "$DEVICE"

python scripts/batch_regenerate_classification_backgrounds.py \
  --content_path "$OUTPUT_DIR" \
  --start 1 \
  --end "$EPOCHS" \
  --resolution "$RESOLUTION" \
  --device "$DEVICE"

python scripts/generate_classification_plots.py \
  --content_path "$OUTPUT_DIR" \
  --start 1 \
  --end "$EPOCHS" \
  --resolution "$RESOLUTION" \
  --device "$DEVICE"

mkdir -p "$OUTPUT_DIR/Model/visualizations"

for d in "$OUTPUT_DIR"/Model/Epoch_*; do
  [ -d "$d" ] || continue
  n="$(basename "$d" | sed 's/Epoch_//')"
  if [ -f "$d/visualization.png" ]; then
    cp "$d/visualization.png" "$OUTPUT_DIR/Model/visualizations/epoch_${n}.png"
  fi
done

python scripts/make_epoch_gif.py \
  --image-dir "$OUTPUT_DIR/Model/visualizations" \
  --pattern "epoch_*.png" \
  --output timevis_epochs_fast.gif \
  --duration "$GIF_DURATION"

echo "Done: $OUTPUT_DIR/Model/visualizations/timevis_epochs_fast.gif"
