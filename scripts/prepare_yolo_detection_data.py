#!/usr/bin/env python3
"""
从 COCO 2017 提取 3 类子集（person/cat/dog），转成 YOLO 格式
同时生成 TimeVis 所需的 .pth 文件和 config.json

用法：
  python scripts/prepare_yolo_detection_data.py \
      --coco-root /path/to/coco \
      --output-dir ./data/coco_3class \
      --max-images 500

COCO 目录结构要求：
  coco/
  ├── annotations/instances_train2017.json
  ├── annotations/instances_val2017.json
  ├── train2017/
  └── val2017/
"""

import os
import sys
import json
import shutil
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Set
import numpy as np
from PIL import Image
from tqdm import tqdm

# COCO 中 person/cat/dog 的原始 category_id
COCO_TARGET_NAMES = ['person', 'cat', 'dog']

# 映射到新的 0-based 类别索引
NAME_TO_NEW_ID = {name: idx for idx, name in enumerate(COCO_TARGET_NAMES)}


def load_coco_annotations(ann_file: Path) -> Tuple[Dict, Dict, Dict, Dict]:
    """加载 COCO 标注，返回 (images, img2anns, cat_id2name, target_cat_ids)"""
    print(f"加载标注文件: {ann_file}")
    with open(ann_file, 'r') as f:
        data = json.load(f)

    # category_id → name
    cat_id2name = {c['id']: c['name'] for c in data['categories']}

    # 找出目标类别的 COCO category_id
    target_cat_ids: Set[int] = {
        cid for cid, name in cat_id2name.items()
        if name in COCO_TARGET_NAMES
    }
    print(f"目标类别 COCO ID: {target_cat_ids}")

    # image_id → image_info
    images = {img['id']: img for img in data['images']}

    # image_id → [ann, ...]（只保留目标类别）
    img2anns: Dict[int, List] = {}
    for ann in data['annotations']:
        if ann['category_id'] not in target_cat_ids:
            continue
        if ann.get('iscrowd', 0):
            continue
        img_id = ann['image_id']
        img2anns.setdefault(img_id, []).append(ann)

    # 只保留有目标标注的图像
    img2anns = {k: v for k, v in img2anns.items() if len(v) > 0}
    print(f"含目标类别的图像数: {len(img2anns)}")

    return images, img2anns, cat_id2name, target_cat_ids


def convert_bbox_coco2yolo(bbox, img_w, img_h):
    """COCO [x,y,w,h] → YOLO [cx,cy,w,h]（归一化）"""
    x, y, w, h = bbox
    cx = (x + w / 2) / img_w
    cy = (y + h / 2) / img_h
    nw = w / img_w
    nh = h / img_h
    # 裁剪到 [0,1]
    cx = max(0.0, min(1.0, cx))
    cy = max(0.0, min(1.0, cy))
    nw = max(0.001, min(1.0, nw))
    nh = max(0.001, min(1.0, nh))
    return cx, cy, nw, nh


def prepare_split(
    split: str,
    coco_root: Path,
    output_dir: Path,
    max_images: int,
    cat_id2name: Dict,
    target_cat_ids: Set[int],
):
    """处理一个 split（train/val），返回处理后的图像信息列表"""
    ann_file = coco_root / 'annotations' / f'instances_{split}2017.json'
    img_dir = coco_root / f'{split}2017'

    if not ann_file.exists():
        print(f"[警告] 找不到 {ann_file}，跳过 {split} split")
        return []

    images, img2anns, _, _ = load_coco_annotations(ann_file)

    # 按标注数量排序，优先选标注多的图像
    sorted_ids = sorted(img2anns.keys(),
                        key=lambda k: len(img2anns[k]), reverse=True)
    selected_ids = sorted_ids[:max_images]

    # 创建输出目录
    out_img_dir = output_dir / 'images' / split
    out_lbl_dir = output_dir / 'labels' / split
    out_img_dir.mkdir(parents=True, exist_ok=True)
    out_lbl_dir.mkdir(parents=True, exist_ok=True)

    processed = []
    print(f"\n处理 {split} split（{len(selected_ids)} 张图像）...")

    for img_id in tqdm(selected_ids):
        img_info = images[img_id]
        src_path = img_dir / img_info['file_name']
        if not src_path.exists():
            continue

        img_w = img_info['width']
        img_h = img_info['height']

        # 生成 YOLO 标注
        lines = []
        for ann in img2anns[img_id]:
            cat_name = cat_id2name[ann['category_id']]
            new_id = NAME_TO_NEW_ID[cat_name]
            cx, cy, nw, nh = convert_bbox_coco2yolo(ann['bbox'], img_w, img_h)
            lines.append(f"{new_id} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")

        if not lines:
            continue

        # 复制图像
        dst_img = out_img_dir / img_info['file_name']
        shutil.copy2(src_path, dst_img)

        # 写标注文件
        lbl_name = Path(img_info['file_name']).stem + '.txt'
        with open(out_lbl_dir / lbl_name, 'w') as f:
            f.write('\n'.join(lines))

        processed.append({
            'image_id': img_id,
            'file_name': img_info['file_name'],
            'width': img_w,
            'height': img_h,
            'num_anns': len(lines),
        })

    print(f"✓ {split}: 处理了 {len(processed)} 张图像")
    return processed


def update_yaml(output_dir: Path):
    """更新 data/custom_3class.yaml 中的路径"""
    yaml_path = Path(__file__).parent.parent / 'data' / 'custom_3class.yaml'
    abs_path = str(output_dir.absolute()).replace('\\', '/')
    content = f"""# YOLOv8 3类检测数据集配置
# 类别：person(人) / cat(猫) / dog(狗)

nc: 3
names:
  0: person
  1: cat
  2: dog

path: {abs_path}
train: images/train
val:   images/val
"""
    with open(yaml_path, 'w') as f:
        f.write(content)
    print(f"✓ 更新 YAML: {yaml_path}")


def create_timevis_config(output_dir: Path, num_train: int, num_val: int):
    """生成 TimeVis 所需的 config.json（flat 格式）"""
    config = {
        "TASK_TYPE": "detection",
        "DATASET": "coco_3class",
        "CLASSES": COCO_TARGET_NAMES,
        "NUM_CLASSES": len(COCO_TARGET_NAMES),
        "EPOCH_START": 1,
        "EPOCH_END": 30,
        "EPOCH_PERIOD": 1,
        "GPU": 0,
        "TRAINING": {
            "train_num": num_train,
            "test_num": num_val,
            "loader_tr_args": {"batch_size": 8, "num_workers": 4},
            "loader_te_args": {"batch_size": 8, "num_workers": 4},
        },
        "DETECTION": {
            "MODEL": "yolov8n",
            "BACKBONE": "yolov8",
            "FEATURE_DIM": 256,
            "SCORE_THRESHOLD": 0.25,
            "NMS_THRESHOLD": 0.45,
            "MAX_DETECTIONS_PER_IMAGE": 100,
            "SELECTED_CLASSES": [0, 1, 2],
            "SAMPLES_PER_CLASS": 500,
        },
        "VISUALIZATION": {
            "ENCODER_DIMS": [256, 128, 128, 2],
            "DECODER_DIMS": [2, 128, 128, 256],
            "N_NEIGHBORS": 15,
            "MAX_EPOCH": 20,
            "RESOLUTION": 300,
        }
    }
    config_path = output_dir / 'config.json'
    with open(config_path, 'w') as f:
        json.dump(config, f, indent=4, ensure_ascii=False)
    print(f"✓ 生成 config.json: {config_path}")


def main():
    parser = argparse.ArgumentParser(description='从 COCO 提取 3 类子集，转成 YOLO 格式')
    parser.add_argument('--coco-root', type=str, default='./data/coco',
                        help='COCO 数据集根目录')
    parser.add_argument('--output-dir', type=str, default='./data/coco_3class',
                        help='输出目录')
    parser.add_argument('--max-images', type=int, default=500,
                        help='训练集最大图像数（默认 500）')
    parser.add_argument('--max-val', type=int, default=100,
                        help='验证集最大图像数（默认 100）')
    args = parser.parse_args()

    coco_root = Path(args.coco_root)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("COCO → YOLO 3类子集转换")
    print(f"类别: {COCO_TARGET_NAMES}")
    print(f"COCO 根目录: {coco_root}")
    print(f"输出目录: {output_dir}")
    print("=" * 60)

    # 加载类别映射（用 val 标注文件，因为 train 可能很大）
    val_ann = coco_root / 'annotations' / 'instances_val2017.json'
    if not val_ann.exists():
        print(f"错误: 找不到 {val_ann}")
        sys.exit(1)

    with open(val_ann, 'r') as f:
        val_data = json.load(f)
    cat_id2name = {c['id']: c['name'] for c in val_data['categories']}
    target_cat_ids = {cid for cid, name in cat_id2name.items() if name in COCO_TARGET_NAMES}

    # 处理 train split
    train_info = prepare_split(
        'train', coco_root, output_dir,
        args.max_images, cat_id2name, target_cat_ids
    )

    # 处理 val split
    val_info = prepare_split(
        'val', coco_root, output_dir,
        args.max_val, cat_id2name, target_cat_ids
    )

    # 更新 YAML
    update_yaml(output_dir)

    # 生成 TimeVis config.json
    create_timevis_config(output_dir, len(train_info), len(val_info))

    # 保存图像列表
    meta = {'train': train_info, 'val': val_info}
    with open(output_dir / 'dataset_meta.json', 'w') as f:
        json.dump(meta, f, indent=2)

    print("\n" + "=" * 60)
    print("✓ 数据准备完成！")
    print(f"  训练集: {len(train_info)} 张图像")
    print(f"  验证集: {len(val_info)} 张图像")
    print(f"  输出目录: {output_dir.absolute()}")
    print("\n下一步：")
    print(f"  python scripts/train_yolo_detection_timevis.py \\")
    print(f"      --data-dir {output_dir} --epochs 30")
    print("=" * 60)


if __name__ == '__main__':
    main()
