#!/usr/bin/env python3
"""
自动下载 COCO128 并准备 3 类检测数据集
COCO128 是官方提供的 128 张图像子集，约 6MB，适合快速验证

用法：
  python scripts/download_and_prepare_detection.py \
      --output-dir ./data/coco_3class

如果已有完整 COCO 数据集：
  python scripts/prepare_yolo_detection_data.py \
      --coco-root /path/to/coco \
      --output-dir ./data/coco_3class
"""

import sys
import os
import json
import shutil
import argparse
from pathlib import Path
import urllib.parse
import urllib.request
import zipfile
import tarfile
import xml.etree.ElementTree as ET

VOC_CLASS_PRESETS = {
    "voc6_diff": ["bicycle", "bus", "car", "cat", "dog", "horse"],
    "voc10_balanced": ["aeroplane", "bicycle", "bird", "bus", "car", "cat", "cow", "dog", "horse", "motorbike"],
    "voc10_large": ["person", "car", "dog", "cat", "horse", "bicycle", "motorbike", "bus", "bird", "train"],
    "voc10_large_noperson": ["car", "dog", "cat", "horse", "bicycle", "motorbike", "bus", "bird", "cow", "train"],
    "voc12_large": ["aeroplane", "bicycle", "bird", "boat", "bus", "car", "cat", "cow", "dog", "horse", "motorbike", "train"],
    "voc20_all": [
        "aeroplane", "bicycle", "bird", "boat", "bottle",
        "bus", "car", "cat", "chair", "cow",
        "diningtable", "dog", "horse", "motorbike", "person",
        "pottedplant", "sheep", "sofa", "train", "tvmonitor",
    ],
}

KITTI_CLASS_PRESETS = {
    "kitti_vehicle4": ["Car", "Van", "Truck", "Tram"],
}

def download_coco128(dest_dir: Path, url_override: str = None, use_tuna: bool = False):
    """用 ultralytics 下载 COCO128 数据集"""
    try:
        from ultralytics.utils import DATASETS_DIR
        from ultralytics.data.utils import check_det_dataset
        print("正在下载 COCO128（约 6MB）...")
        # ultralytics 会自动下载到 ~/datasets/coco128
        check_det_dataset('coco128.yaml')
        # 找到下载位置
        coco128_path = DATASETS_DIR / 'coco128'
        if coco128_path.exists():
            return coco128_path
    except Exception as e:
        print(f"ultralytics 下载失败: {e}")

    # 备用：手动下载
    url = url_override or "https://ultralytics.com/assets/coco128.zip"
    if use_tuna and not url_override:
        # 可用清华镜像加速，若不可用可用 --dataset-url 覆盖
        url = "https://mirrors.tuna.tsinghua.edu.cn/ultralytics/assets/coco128.zip"
    zip_path = dest_dir / "coco128.zip"
    dest_dir.mkdir(parents=True, exist_ok=True)
    print(f"从 {url} 下载...")
    urllib.request.urlretrieve(url, zip_path)
    with zipfile.ZipFile(zip_path, 'r') as z:
        z.extractall(dest_dir)
    zip_path.unlink()
    return dest_dir / "coco128"


def _extract_archive_to_dir(archive_path: Path, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    if archive_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(archive_path, 'r') as z:
            z.extractall(output_dir)
    else:
        with tarfile.open(archive_path, "r:*") as t:
            t.extractall(output_dir)

    # 若只有一个顶层目录，则把内容提升到 output_dir
    entries = [p for p in output_dir.iterdir() if p.is_dir() or p.is_file()]
    if len(entries) == 1 and entries[0].is_dir():
        root_dir = entries[0]
        for item in root_dir.iterdir():
            shutil.move(str(item), output_dir / item.name)
        shutil.rmtree(root_dir)


def download_and_extract_dataset(url: str, output_dir: Path):
    """下载并解压自定义数据集压缩包"""
    parsed = urllib.parse.urlparse(url)
    filename = Path(parsed.path).name or "dataset.zip"
    tmp_dir = output_dir / "_tmp_download"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    archive_path = tmp_dir / filename
    print(f"从 {url} 下载数据集...")
    urllib.request.urlretrieve(url, archive_path)
    print("解压数据集...")
    _extract_archive_to_dir(archive_path, output_dir)
    shutil.rmtree(tmp_dir, ignore_errors=True)


def download_with_fallback(urls, archive_path: Path):
    """按顺序尝试多个下载地址，直到成功。"""
    last_error = None
    for url in urls:
        if not url:
            continue
        try:
            print(f"尝试下载: {url}")
            urllib.request.urlretrieve(url, archive_path)
            print(f"下载成功: {url}")
            return url
        except Exception as e:
            last_error = e
            print(f"下载失败: {url} -> {e}")
    raise RuntimeError(f"所有下载地址都失败了: {last_error}")


def _read_split_ids(voc_root: Path):
    """读取 VOC 的 train/val 切分列表"""
    set_dir = voc_root / "ImageSets" / "Main"
    train_txt = set_dir / "train.txt"
    val_txt = set_dir / "val.txt"
    trainval_txt = set_dir / "trainval.txt"

    def _load_ids(path: Path):
        if not path.exists():
            return []
        with open(path, "r") as f:
            return [line.strip() for line in f if line.strip()]

    train_ids = _load_ids(train_txt)
    val_ids = _load_ids(val_txt)
    if not train_ids and trainval_txt.exists():
        train_ids = _load_ids(trainval_txt)
    return train_ids, val_ids


def _voc_xml_to_yolo(xml_path: Path, class_map):
    """VOC XML -> YOLO labels"""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    size = root.find("size")
    if size is None:
        return [], None
    img_w = int(size.findtext("width", "0"))
    img_h = int(size.findtext("height", "0"))
    if img_w <= 0 or img_h <= 0:
        return [], None

    labels = []
    for obj in root.findall("object"):
        name = obj.findtext("name", "").strip()
        if name not in class_map:
            continue
        difficult = obj.findtext("difficult", "0")
        if str(difficult).strip() == "1":
            continue
        bbox = obj.find("bndbox")
        if bbox is None:
            continue
        xmin = float(bbox.findtext("xmin", "0"))
        ymin = float(bbox.findtext("ymin", "0"))
        xmax = float(bbox.findtext("xmax", "0"))
        ymax = float(bbox.findtext("ymax", "0"))

        # clamp
        xmin = max(0.0, min(xmin, img_w - 1))
        xmax = max(0.0, min(xmax, img_w - 1))
        ymin = max(0.0, min(ymin, img_h - 1))
        ymax = max(0.0, min(ymax, img_h - 1))
        if xmax <= xmin or ymax <= ymin:
            continue

        cx = (xmin + xmax) / 2.0 / img_w
        cy = (ymin + ymax) / 2.0 / img_h
        w = (xmax - xmin) / img_w
        h = (ymax - ymin) / img_h
        labels.append((class_map[name], cx, cy, w, h))

    return labels, (img_w, img_h)


def prepare_voc_selected_classes(voc_root: Path, output_dir: Path, class_names, dataset_name=None):
    """VOC2007 -> YOLO configurable class subset"""
    class_names = [str(name).strip() for name in class_names if str(name).strip()]
    if len(class_names) < 2:
        raise ValueError("VOC custom subset needs at least 2 classes")

    class_map = {name: idx for idx, name in enumerate(class_names)}
    dataset_name = dataset_name or f"voc_{len(class_names)}class"

    ann_dir = voc_root / "Annotations"
    img_dir = voc_root / "JPEGImages"
    if not ann_dir.exists() or not img_dir.exists():
        raise FileNotFoundError("VOC directory missing Annotations or JPEGImages")

    train_ids, val_ids = _read_split_ids(voc_root)
    if not train_ids and not val_ids:
        train_ids = [p.stem for p in ann_dir.glob("*.xml")]

    out_img_train = output_dir / "images" / "train"
    out_lbl_train = output_dir / "labels" / "train"
    out_img_val = output_dir / "images" / "val"
    out_lbl_val = output_dir / "labels" / "val"
    for d in [out_img_train, out_lbl_train, out_img_val, out_lbl_val]:
        d.mkdir(parents=True, exist_ok=True)

    def _process_ids(ids, out_img_dir, out_lbl_dir):
        copied = 0
        class_counts = {name: 0 for name in class_names}
        for img_id in ids:
            xml_path = ann_dir / f"{img_id}.xml"
            img_path_jpg = img_dir / f"{img_id}.jpg"
            img_path_png = img_dir / f"{img_id}.png"
            img_path = img_path_jpg if img_path_jpg.exists() else img_path_png
            if not xml_path.exists() or not img_path.exists():
                continue
            labels, _ = _voc_xml_to_yolo(xml_path, class_map)
            if not labels:
                continue
            shutil.copy2(img_path, out_img_dir / img_path.name)
            with open(out_lbl_dir / f"{img_id}.txt", "w") as f:
                for cid, cx, cy, w, h in labels:
                    f.write(f"{cid} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")
                    class_counts[class_names[cid]] += 1
            copied += 1
        return copied, class_counts

    train_count, train_class_counts = _process_ids(train_ids, out_img_train, out_lbl_train)
    if val_ids:
        val_count, val_class_counts = _process_ids(val_ids, out_img_val, out_lbl_val)
    else:
        val_count = 0
        val_class_counts = {name: 0 for name in class_names}

    abs_path = str(output_dir.absolute())
    names_block = "\n".join([f"  {idx}: {name}" for idx, name in enumerate(class_names)])
    yaml_content = f"""nc: {len(class_names)}
names:
{names_block}

path: {abs_path}
train: images/train
val:   images/val
"""
    yaml_path = output_dir / "dataset.yaml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)

    config = {
        "TASK_TYPE": "detection",
        "DATASET": dataset_name,
        "CLASSES": class_names,
        "NUM_CLASSES": len(class_names),
        "EPOCH_START": 1,
        "EPOCH_END": 30,
        "EPOCH_PERIOD": 1,
        "GPU": 0,
        "TRAINING": {
            "train_num": train_count,
            "test_num": val_count,
            "loader_tr_args": {"batch_size": 8, "num_workers": 4},
            "loader_te_args": {"batch_size": 8, "num_workers": 4},
            "train_class_counts": train_class_counts,
            "val_class_counts": val_class_counts,
        },
        "DETECTION": {
            "MODEL": "yolov8n",
            "FEATURE_DIM": 256,
            "SCORE_THRESHOLD": 0.25,
            "SELECTED_CLASSES": list(range(len(class_names))),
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
        },
    }
    cfg_path = output_dir / "config.json"
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)

    print(f"VOC subset prepared: train={train_count}, val={val_count}")
    print(f"  classes: {class_names}")
    print(f"  train instances per class: {train_class_counts}")
    print(f"  val instances per class: {val_class_counts}")
    print(f"  dataset.yaml: {yaml_path}")
    print(f"  config.json: {cfg_path}")


def _kitti_line_to_yolo(line: str, class_map):
    parts = line.strip().split()
    if len(parts) < 8:
        return None
    name = parts[0].strip()
    if name not in class_map:
        return None
    try:
        xmin = float(parts[4])
        ymin = float(parts[5])
        xmax = float(parts[6])
        ymax = float(parts[7])
    except Exception:
        return None
    return name, xmin, ymin, xmax, ymax


def prepare_kitti_selected_classes(kitti_root: Path, output_dir: Path, selected_classes, dataset_name=None,
                                   val_every: int = 5):
    """KITTI object detection -> YOLO configurable class subset.

    Expected structure:
      kitti_root/training/image_2/*.png|jpg
      kitti_root/training/label_2/*.txt
    Since KITTI official test split has no public labels, we build an internal
    deterministic train/val split from the labeled training set.
    """
    selected_classes = [str(name).strip() for name in selected_classes if str(name).strip()]
    if len(selected_classes) < 1:
        raise ValueError("KITTI custom subset needs at least 1 class")

    img_dir = kitti_root / "training" / "image_2"
    lbl_dir = kitti_root / "training" / "label_2"
    if not img_dir.exists() or not lbl_dir.exists():
        raise FileNotFoundError("KITTI directory missing training/image_2 or training/label_2")

    display_names = [name.lower() for name in selected_classes]
    class_map = {name: idx for idx, name in enumerate(selected_classes)}
    dataset_name = dataset_name or f"kitti_{len(selected_classes)}class"

    out_img_train = output_dir / "images" / "train"
    out_lbl_train = output_dir / "labels" / "train"
    out_img_val = output_dir / "images" / "val"
    out_lbl_val = output_dir / "labels" / "val"
    for d in [out_img_train, out_lbl_train, out_img_val, out_lbl_val]:
        d.mkdir(parents=True, exist_ok=True)

    image_paths = sorted(list(img_dir.glob("*.png")) + list(img_dir.glob("*.jpg")) + list(img_dir.glob("*.jpeg")))

    train_count = 0
    val_count = 0
    train_class_counts = {name: 0 for name in display_names}
    val_class_counts = {name: 0 for name in display_names}

    for idx, img_path in enumerate(image_paths):
        img_id = img_path.stem
        lbl_path = lbl_dir / f"{img_id}.txt"
        if not lbl_path.exists():
            continue

        try:
            from PIL import Image
            with Image.open(img_path) as im:
                img_w, img_h = im.size
        except Exception:
            continue
        if img_w <= 0 or img_h <= 0:
            continue

        labels = []
        with open(lbl_path, "r", encoding="utf-8") as f:
            for line in f:
                parsed = _kitti_line_to_yolo(line, class_map)
                if parsed is None:
                    continue
                name, xmin, ymin, xmax, ymax = parsed
                xmin = max(0.0, min(xmin, img_w - 1))
                xmax = max(0.0, min(xmax, img_w - 1))
                ymin = max(0.0, min(ymin, img_h - 1))
                ymax = max(0.0, min(ymax, img_h - 1))
                if xmax <= xmin or ymax <= ymin:
                    continue
                cid = class_map[name]
                cx = (xmin + xmax) / 2.0 / img_w
                cy = (ymin + ymax) / 2.0 / img_h
                w = (xmax - xmin) / img_w
                h = (ymax - ymin) / img_h
                labels.append((cid, cx, cy, w, h))

        if not labels:
            continue

        is_val = (idx % max(2, int(val_every))) == 0
        out_img_dir = out_img_val if is_val else out_img_train
        out_lbl_dir = out_lbl_val if is_val else out_lbl_train
        class_counts = val_class_counts if is_val else train_class_counts

        shutil.copy2(img_path, out_img_dir / img_path.name)
        with open(out_lbl_dir / f"{img_id}.txt", "w", encoding="utf-8") as f:
            for cid, cx, cy, w, h in labels:
                f.write(f"{cid} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")
                class_counts[display_names[cid]] += 1

        if is_val:
            val_count += 1
        else:
            train_count += 1

    abs_path = str(output_dir.absolute())
    names_block = "\n".join([f"  {idx}: {name}" for idx, name in enumerate(display_names)])
    yaml_content = f"""nc: {len(display_names)}
names:
{names_block}

path: {abs_path}
train: images/train
val:   images/val
"""
    yaml_path = output_dir / "dataset.yaml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)

    config = {
        "TASK_TYPE": "detection",
        "DATASET": dataset_name,
        "CLASSES": display_names,
        "NUM_CLASSES": len(display_names),
        "EPOCH_START": 1,
        "EPOCH_END": 60,
        "EPOCH_PERIOD": 1,
        "GPU": 0,
        "TRAINING": {
            "train_num": train_count,
            "test_num": val_count,
            "loader_tr_args": {"batch_size": 8, "num_workers": 4},
            "loader_te_args": {"batch_size": 8, "num_workers": 4},
            "train_class_counts": train_class_counts,
            "val_class_counts": val_class_counts,
        },
        "DETECTION": {
            "MODEL": "yolov8n",
            "FEATURE_DIM": 256,
            "SCORE_THRESHOLD": 0.25,
            "SELECTED_CLASSES": list(range(len(display_names))),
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
        },
    }
    cfg_path = output_dir / "config.json"
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)

    print(f"KITTI subset prepared: train={train_count}, val={val_count}")
    print(f"  classes: {display_names}")
    print(f"  train instances per class: {train_class_counts}")
    print(f"  val instances per class: {val_class_counts}")
    print(f"  split rule: every {max(2, int(val_every))}th labeled image -> val")
    print(f"  dataset.yaml: {yaml_path}")
    print(f"  config.json: {cfg_path}")


def prepare_voc_4class(voc_root: Path, output_dir: Path):
    """VOC2007 -> YOLO 4类(person/dog/cat/chair)"""
    class_names = ["person", "dog", "cat", "chair"]
    class_map = {name: idx for idx, name in enumerate(class_names)}

    ann_dir = voc_root / "Annotations"
    img_dir = voc_root / "JPEGImages"
    if not ann_dir.exists() or not img_dir.exists():
        raise FileNotFoundError("VOC 目录缺少 Annotations 或 JPEGImages")

    train_ids, val_ids = _read_split_ids(voc_root)
    if not train_ids and not val_ids:
        # fallback: use all xml as train
        train_ids = [p.stem for p in ann_dir.glob("*.xml")]

    out_img_train = output_dir / "images" / "train"
    out_lbl_train = output_dir / "labels" / "train"
    out_img_val = output_dir / "images" / "val"
    out_lbl_val = output_dir / "labels" / "val"
    for d in [out_img_train, out_lbl_train, out_img_val, out_lbl_val]:
        d.mkdir(parents=True, exist_ok=True)

    def _process_ids(ids, out_img_dir, out_lbl_dir):
        copied = 0
        for img_id in ids:
            xml_path = ann_dir / f"{img_id}.xml"
            img_path_jpg = img_dir / f"{img_id}.jpg"
            img_path_png = img_dir / f"{img_id}.png"
            img_path = img_path_jpg if img_path_jpg.exists() else img_path_png
            if not xml_path.exists() or not img_path.exists():
                continue
            labels, _ = _voc_xml_to_yolo(xml_path, class_map)
            if not labels:
                continue
            shutil.copy2(img_path, out_img_dir / img_path.name)
            with open(out_lbl_dir / f"{img_id}.txt", "w") as f:
                for cid, cx, cy, w, h in labels:
                    f.write(f"{cid} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")
            copied += 1
        return copied

    train_count = _process_ids(train_ids, out_img_train, out_lbl_train)
    val_count = _process_ids(val_ids, out_img_val, out_lbl_val) if val_ids else 0

    # dataset.yaml
    abs_path = str(output_dir.absolute())
    yaml_content = f"""nc: 4
names:
  0: person
  1: dog
  2: cat
  3: chair

path: {abs_path}
train: images/train
val:   images/val
"""
    yaml_path = output_dir / "dataset.yaml"
    with open(yaml_path, "w") as f:
        f.write(yaml_content)

    # TimeVis config.json
    config = {
        "TASK_TYPE": "detection",
        "DATASET": "voc_4class",
        "CLASSES": class_names,
        "NUM_CLASSES": 4,
        "EPOCH_START": 1,
        "EPOCH_END": 30,
        "EPOCH_PERIOD": 1,
        "GPU": 0,
        "TRAINING": {
            "train_num": train_count,
            "test_num": val_count,
            "loader_tr_args": {"batch_size": 8, "num_workers": 4},
            "loader_te_args": {"batch_size": 8, "num_workers": 4},
        },
        "DETECTION": {
            "MODEL": "yolov8n",
            "FEATURE_DIM": 256,
            "SCORE_THRESHOLD": 0.25,
            "SELECTED_CLASSES": [0, 1, 2, 3],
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
        }
    }
    cfg_path = output_dir / "config.json"
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)

    print(f"✓ VOC 转换完成: train={train_count}, val={val_count}")
    print(f"  dataset.yaml: {yaml_path}")
    print(f"  config.json: {cfg_path}")


def prepare_from_coco128(coco128_path: Path, output_dir: Path, target_classes=None):
    """
    从 COCO128 提取目标类别，生成 TimeVis 所需结构

    COCO128 已经是 YOLO 格式：
      coco128/images/train2017/*.jpg
      coco128/labels/train2017/*.txt  (class_id cx cy w h)

    COCO128 类别 ID（与完整 COCO 一致）：
      0: person, 15: cat, 16: dog
    """
    if target_classes is None:
        # COCO 原始 ID → 新 ID 映射
        target_classes = {0: 0, 15: 1, 16: 2}  # person→0, cat→1, dog→2
    class_names = ['person', 'cat', 'dog']

    img_src = coco128_path / 'images' / 'train2017'
    lbl_src = coco128_path / 'labels' / 'train2017'

    if not img_src.exists():
        # 有些版本路径不同
        img_src = coco128_path / 'images' / 'train'
        lbl_src = coco128_path / 'labels' / 'train'

    if not img_src.exists():
        raise FileNotFoundError(f"找不到图像目录: {img_src}")

    out_img = output_dir / 'images' / 'train'
    out_lbl = output_dir / 'labels' / 'train'
    out_img_val = output_dir / 'images' / 'val'
    out_lbl_val = output_dir / 'labels' / 'val'
    for d in [out_img, out_lbl, out_img_val, out_lbl_val]:
        d.mkdir(parents=True, exist_ok=True)

    copied = 0
    img_paths = sorted(img_src.glob('*.jpg')) + sorted(img_src.glob('*.png'))

    for img_path in img_paths:
        lbl_path = lbl_src / (img_path.stem + '.txt')
        if not lbl_path.exists():
            continue

        # 读取标注，过滤目标类别
        new_lines = []
        with open(lbl_path) as f:
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                orig_id = int(parts[0])
                if orig_id in target_classes:
                    new_id = target_classes[orig_id]
                    new_lines.append(f"{new_id} {' '.join(parts[1:])}")

        if not new_lines:
            continue

        # 复制图像和标注（90% train, 10% val）
        if copied % 10 == 9:
            shutil.copy2(img_path, out_img_val / img_path.name)
            with open(out_lbl_val / (img_path.stem + '.txt'), 'w') as f:
                f.write('\n'.join(new_lines))
        else:
            shutil.copy2(img_path, out_img / img_path.name)
            with open(out_lbl / (img_path.stem + '.txt'), 'w') as f:
                f.write('\n'.join(new_lines))
        copied += 1

    print(f"✓ 复制了 {copied} 张含目标类别的图像")
    return copied


def create_yaml(output_dir: Path):
    """生成 YOLO 数据集配置"""
    abs_path = str(output_dir.absolute())
    content = f"""nc: 3
names:
  0: person
  1: cat
  2: dog

path: {abs_path}
train: images/train
val:   images/val
"""
    yaml_path = output_dir / 'dataset.yaml'
    with open(yaml_path, 'w') as f:
        f.write(content)
    # 同时更新全局 yaml
    global_yaml = Path(__file__).parent.parent / 'data' / 'custom_3class.yaml'
    global_yaml.parent.mkdir(exist_ok=True)
    with open(global_yaml, 'w') as f:
        f.write(content)
    print(f"✓ 生成 dataset.yaml: {yaml_path}")
    return yaml_path


def create_config(output_dir: Path, num_train: int):
    """生成 TimeVis config.json"""
    config = {
        "TASK_TYPE": "detection",
        "DATASET": "coco128_3class",
        "CLASSES": ["person", "cat", "dog"],
        "NUM_CLASSES": 3,
        "EPOCH_START": 1,
        "EPOCH_END": 30,
        "EPOCH_PERIOD": 1,
        "GPU": 0,
        "TRAINING": {
            "train_num": num_train,
            "test_num": 0,
            "loader_tr_args": {"batch_size": 8, "num_workers": 4},
        },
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
        }
    }
    cfg_path = output_dir / 'config.json'
    with open(cfg_path, 'w') as f:
        json.dump(config, f, indent=4, ensure_ascii=False)
    print(f"✓ 生成 config.json: {cfg_path}")


def main():
    parser = argparse.ArgumentParser(description='下载 COCO128 并准备 3 类检测数据集')
    parser.add_argument('--output-dir', type=str, default='./data/coco_3class',
                        help='输出目录（默认 ./data/coco_3class）')
    parser.add_argument('--coco128-path', type=str, default=None,
                        help='已有 COCO128 目录路径（跳过下载）')
    parser.add_argument(
        '--dataset-url',
        type=str,
        default=os.environ.get(
            'TIMEVIS_DATASET_URL',
            'http://host.robots.ox.ac.uk/pascal/VOC/voc2007/VOCtrainval_06-Nov-2007.tar'
        ),
        help='自定义数据集下载地址（zip/tar）。若提供，将直接下载并解压到 output-dir'
    )
    parser.add_argument('--use-tuna', action='store_true',
                        help='下载 COCO128 时使用清华镜像（如不可用可改用 --dataset-url）')
    parser.add_argument(
        '--voc-preset',
        type=str,
        default='voc12_large',
        choices=sorted(VOC_CLASS_PRESETS.keys()),
        help='Predefined VOC class subset preset. Default: voc12_large'
    )
    parser.add_argument(
        '--voc-classes',
        type=str,
        default='',
        help='Comma-separated VOC subset classes. If provided, overrides --voc-preset'
    )
    parser.add_argument(
        '--voc-dataset-name',
        type=str,
        default='',
        help='Optional VOC subset dataset name. Default: voc_<num_classes>class'
    )
    parser.add_argument(
        '--kitti-root',
        type=str,
        default='',
        help='Local KITTI root path. Expected training/image_2 and training/label_2 under it.'
    )
    parser.add_argument(
        '--kitti-preset',
        type=str,
        default='kitti_vehicle4',
        choices=sorted(KITTI_CLASS_PRESETS.keys()),
        help='Predefined KITTI class subset preset. Default: kitti_vehicle4'
    )
    parser.add_argument(
        '--kitti-classes',
        type=str,
        default='',
        help='Comma-separated KITTI subset classes. If provided, overrides --kitti-preset'
    )
    parser.add_argument(
        '--kitti-dataset-name',
        type=str,
        default='',
        help='Optional KITTI subset dataset name. Default: kitti_<num_classes>class'
    )
    parser.add_argument(
        '--kitti-val-every',
        type=int,
        default=5,
        help='Deterministic internal split for KITTI: every Nth labeled image goes to val. Default: 5'
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("COCO128 → 3类检测数据集准备")
    print(f"输出目录: {output_dir.absolute()}")
    print("=" * 60)

    # 0.5 Local KITTI -> configurable subset
    if args.kitti_root.strip():
        kitti_root = Path(args.kitti_root.strip())
        if args.kitti_classes.strip():
            kitti_classes = [c.strip() for c in args.kitti_classes.split(",") if c.strip()]
            print(f"检测到本地 KITTI 数据集，开始转换为自定义 YOLO 子集: {kitti_classes}")
        else:
            kitti_classes = list(KITTI_CLASS_PRESETS[args.kitti_preset])
            print(f"检测到本地 KITTI 数据集，开始转换为 KITTI 预设子集 {args.kitti_preset}: {kitti_classes}")
        prepare_kitti_selected_classes(
            kitti_root,
            output_dir,
            kitti_classes,
            dataset_name=(args.kitti_dataset_name.strip() or (args.kitti_preset if not args.kitti_classes.strip() else None)),
            val_every=args.kitti_val_every,
        )
        print("\n" + "=" * 60)
        print("✓ KITTI 子集准备完成！")
        print(f"  数据集目录: {output_dir.absolute()}")
        print("=" * 60)
        return

    # 0. 自定义数据集：直接下载解压
    if args.dataset_url:
        dataset_url = args.dataset_url
        parsed = urllib.parse.urlparse(dataset_url)
        filename = Path(parsed.path).name or "dataset.tar"
        tmp_dir = output_dir / "_tmp_download"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        archive_path = tmp_dir / filename
        candidate_urls = [
            dataset_url,
            "http://host.robots.ox.ac.uk/pascal/VOC/voc2007/VOCtrainval_06-Nov-2007.tar",
            "https://www.robots.ox.ac.uk/~vgg/projects/pascal/VOC/voc2007/VOCtrainval_06-Nov-2007.tar",
        ]
        download_with_fallback(candidate_urls, archive_path)
        _extract_archive_to_dir(archive_path, output_dir)
        shutil.rmtree(tmp_dir, ignore_errors=True)
        # 尝试识别 VOC 结构并转换为 YOLO
        voc_root = output_dir / "VOCdevkit" / "VOC2007"
        if voc_root.exists():
            if args.voc_classes.strip():
                voc_classes = [c.strip() for c in args.voc_classes.split(",") if c.strip()]
                print(f"检测到 VOC2007 数据集，开始转换为自定义 YOLO 子集: {voc_classes}")
            else:
                voc_classes = list(VOC_CLASS_PRESETS[args.voc_preset])
                print(f"检测到 VOC2007 数据集，开始转换为 VOC 预设子集 {args.voc_preset}: {voc_classes}")
            prepare_voc_selected_classes(
                voc_root,
                output_dir,
                voc_classes,
                dataset_name=(args.voc_dataset_name.strip() or (args.voc_preset if not args.voc_classes.strip() else None)),
            )
        print("\n" + "=" * 60)
        print("✓ 数据集下载并解压完成！")
        print(f"  数据集目录: {output_dir.absolute()}")
        print("  如需继续训练，请按你的训练脚本/配置执行。")
        print("=" * 60)
        return

    # 1. 获取 COCO128
    if args.coco128_path:
        coco128_path = Path(args.coco128_path)
        print(f"使用已有 COCO128: {coco128_path}")
    else:
        tmp_dir = output_dir / '_tmp'
        coco128_path = download_coco128(tmp_dir, use_tuna=args.use_tuna)
        print(f"COCO128 路径: {coco128_path}")

    # 2. 提取 3 类
    num_copied = prepare_from_coco128(coco128_path, output_dir)

    # 3. 生成配置
    yaml_path = create_yaml(output_dir)
    create_config(output_dir, num_copied)

    # 4. 清理临时目录
    tmp_dir = output_dir / '_tmp'
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)

    print("\n" + "=" * 60)
    print("✓ 数据准备完成！")
    print(f"  训练图像: {len(list((output_dir/'images'/'train').glob('*')))} 张")
    print(f"  验证图像: {len(list((output_dir/'images'/'val').glob('*')))} 张")
    print(f"  YAML: {yaml_path}")
    print("\n下一步：")
    print(f"  python scripts/train_yolo_detection_timevis.py \\")
    print(f"      --data-dir {output_dir} --epochs 30 --device cuda")
    print("=" * 60)


if __name__ == '__main__':
    main()
