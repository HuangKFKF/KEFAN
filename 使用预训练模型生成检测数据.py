#!/usr/bin/env python3
"""
使用预训练 Faster R-CNN 模型生成检测可视化数据
无需下载完整 COCO 数据集，使用 torchvision 内置的示例图像
"""

import sys
import json
import argparse
from pathlib import Path
import numpy as np
import torch
from torchvision import transforms
from PIL import Image
import urllib.request
from tqdm import tqdm
import logging

# 添加 Vis 模块路径 - 修复路径问题
script_dir = Path(__file__).parent.absolute()
vis_path = script_dir / 'Vis'
print(f"Script directory: {script_dir}")
print(f"Vis path: {vis_path}")
print(f"Vis exists: {vis_path.exists()}")

if not vis_path.exists():
    raise RuntimeError(f"Cannot find Vis directory at {vis_path}")

sys.path.insert(0, str(vis_path))

from detection.feature_extractor import DetectionFeatureExtractor
from detection.timevis_adapter import TimeVisDetectionAdapter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# COCO 类别名称
COCO_CLASSES = [
    '__background__', 'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus',
    'train', 'truck', 'boat', 'traffic light', 'fire hydrant', 'N/A', 'stop sign',
    'parking meter', 'bench', 'bird', 'cat', 'dog', 'horse', 'sheep', 'cow',
    'elephant', 'bear', 'zebra', 'giraffe', 'N/A', 'backpack', 'umbrella', 'N/A', 'N/A',
    'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard', 'sports ball',
    'kite', 'baseball bat', 'baseball glove', 'skateboard', 'surfboard', 'tennis racket',
    'bottle', 'N/A', 'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl',
    'banana', 'apple', 'sandwich', 'orange', 'broccoli', 'carrot', 'hot dog', 'pizza',
    'donut', 'cake', 'chair', 'couch', 'potted plant', 'bed', 'N/A', 'dining table',
    'N/A', 'N/A', 'toilet', 'N/A', 'tv', 'laptop', 'mouse', 'remote', 'keyboard', 'cell phone',
    'microwave', 'oven', 'toaster', 'sink', 'refrigerator', 'N/A', 'book',
    'clock', 'vase', 'scissors', 'teddy bear', 'hair drier', 'toothbrush'
]

# 示例图像 URLs（来自 COCO 验证集）
SAMPLE_IMAGE_URLS = [
    'http://images.cocodataset.org/val2017/000000039769.jpg',  # 猫
    'http://images.cocodataset.org/val2017/000000397133.jpg',  # 餐桌
    'http://images.cocodataset.org/val2017/000000037777.jpg',  # 交通
    'http://images.cocodataset.org/val2017/000000252219.jpg',  # 厨房
    'http://images.cocodataset.org/val2017/000000087038.jpg',  # 卧室
    'http://images.cocodataset.org/val2017/000000174482.jpg',  # 客厅
    'http://images.cocodataset.org/val2017/000000403385.jpg',  # 运动
    'http://images.cocodataset.org/val2017/000000006818.jpg',  # 滑雪
    'http://images.cocodataset.org/val2017/000000074058.jpg',  # 冲浪
    'http://images.cocodataset.org/val2017/000000060623.jpg',  # 棒球
]


def download_sample_images(output_dir: Path, num_images: int = 10):
    """下载示例图像"""
    logger.info(f"Downloading {num_images} sample images...")
    
    images_dir = output_dir / 'images'
    images_dir.mkdir(parents=True, exist_ok=True)
    
    image_paths = []
    for i, url in enumerate(SAMPLE_IMAGE_URLS[:num_images]):
        image_path = images_dir / f'{i}.jpg'
        
        if image_path.exists():
            logger.info(f"  Image {i} already exists, skipping")
            image_paths.append(image_path)
            continue
        
        try:
            logger.info(f"  Downloading image {i} from {url}")
            urllib.request.urlretrieve(url, image_path)
            image_paths.append(image_path)
        except Exception as e:
            logger.warning(f"  Failed to download image {i}: {e}")
    
    logger.info(f"✓ Downloaded {len(image_paths)} images")
    return image_paths


def load_images(image_paths: list):
    """加载图像"""
    logger.info("Loading images...")
    
    transform = transforms.Compose([
        transforms.ToTensor()
    ])
    
    images = []
    for path in image_paths:
        img = Image.open(path).convert('RGB')
        img_tensor = transform(img)
        images.append(img_tensor)
    
    logger.info(f"✓ Loaded {len(images)} images")
    return images


def extract_features(images: list, device: str):
    """提取检测特征"""
    logger.info("Extracting detection features...")
    
    # 初始化特征提取器（使用预训练模型）
    extractor = DetectionFeatureExtractor(
        model_path=None,  # 使用预训练模型
        device=device,
        score_threshold=0.5,
        nms_threshold=0.5,
        max_detections=100
    )
    
    # 提取特征
    all_features = []
    all_boxes = []
    all_labels = []
    all_scores = []
    all_image_ids = []
    
    for img_id, img in enumerate(tqdm(images, desc="Processing images")):
        results = extractor.extract_instance_features(
            images=[img],
            targets=None,
            return_detections=True
        )
        
        if len(results['features']) > 0:
            all_features.append(results['features'])
            all_boxes.append(results['boxes'])
            all_labels.append(results['labels'])
            all_scores.append(results['scores'])
            
            # 添加图像 ID
            image_ids = np.full(len(results['features']), img_id)
            all_image_ids.append(image_ids)
    
    # 合并结果
    if len(all_features) == 0:
        raise ValueError("No detections found in any image!")
    
    features_dict = {
        'features': np.concatenate(all_features, axis=0),
        'boxes': np.concatenate(all_boxes, axis=0),
        'labels': np.concatenate(all_labels, axis=0),
        'scores': np.concatenate(all_scores, axis=0),
        'image_ids': np.concatenate(all_image_ids, axis=0)
    }
    
    logger.info(f"✓ Extracted {len(features_dict['features'])} instances")
    logger.info(f"  - Features shape: {features_dict['features'].shape}")
    logger.info(f"  - Unique labels: {np.unique(features_dict['labels'])}")
    
    return features_dict


def project_features(features_dict: dict, config: dict):
    """投影特征到 2D"""
    logger.info("Projecting features to 2D...")
    
    # 初始化适配器
    adapter = TimeVisDetectionAdapter(config)
    
    # 准备元数据
    metadata = {
        'boxes': features_dict['boxes'],
        'labels': features_dict['labels'],
        'scores': features_dict['scores'],
        'image_ids': features_dict['image_ids']
    }
    
    # 投影
    result = adapter.project_instances(
        instance_features=features_dict['features'],
        metadata=metadata
    )
    
    logger.info(f"✓ Projection completed")
    logger.info(f"  - Embedding 2D shape: {result['embedding_2d'].shape}")
    
    return result


def save_results(output_dir: Path, epoch: int, features_dict: dict, projection_result: dict):
    """保存结果"""
    logger.info(f"Saving results for Epoch {epoch}...")
    
    # 创建目录
    epoch_dir = output_dir / 'Model' / f'Epoch_{epoch}'
    epoch_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存特征
    np.save(epoch_dir / 'instance_features.npy', features_dict['features'])
    np.save(epoch_dir / 'bounding_boxes.npy', features_dict['boxes'])
    np.save(epoch_dir / 'instance_labels.npy', features_dict['labels'])
    np.save(epoch_dir / 'detection_scores.npy', features_dict['scores'])
    np.save(epoch_dir / 'image_ids.npy', features_dict['image_ids'])
    
    # 保存嵌入
    np.save(epoch_dir / 'embedding.npy', projection_result['embedding_2d'])
    
    # 保存缩放参数
    embedding = projection_result['embedding_2d']
    x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
    y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
    scale = np.array([x_min, y_min, x_max, y_max])
    np.save(epoch_dir / 'scale.npy', scale)
    
    # 生成简单的背景图（纯色）
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 10))
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_facecolor('#f0f0f0')
    ax.axis('off')
    plt.savefig(epoch_dir / 'bgimg.png', dpi=100, bbox_inches='tight', pad_inches=0)
    plt.close()
    
    logger.info(f"✓ Results saved to {epoch_dir}")


def create_config(output_dir: Path, num_classes: int):
    """创建配置文件"""
    logger.info("Creating config file...")
    
    # 获取使用的类别
    unique_classes = set()
    for epoch_dir in (output_dir / 'Model').glob('Epoch_*'):
        labels = np.load(epoch_dir / 'instance_labels.npy')
        unique_classes.update(labels.tolist())
    
    class_names = [COCO_CLASSES[int(i)] for i in sorted(unique_classes) if int(i) < len(COCO_CLASSES)]
    
    config = {
        "TASK_TYPE": "detection",
        "DATASET": "coco_sample",
        "CLASSES": class_names,
        "NUM_CLASSES": len(class_names),
        "EPOCH_START": 1,
        "EPOCH_END": 3,
        "EPOCH_PERIOD": 1,
        "GPU": 0,
        "DETECTION": {
            "MODEL": "faster_rcnn_resnet50_fpn",
            "PRETRAINED": True,
            "BACKBONE": "resnet50",
            "FPN_LEVELS": [2, 3, 4, 5],
            "ROI_OUTPUT_SIZE": [7, 7],
            "FEATURE_DIM": 512,
            "SCORE_THRESHOLD": 0.5,
            "NMS_THRESHOLD": 0.5,
            "MAX_DETECTIONS_PER_IMAGE": 100
        },
        "VISUALIZATION": {
            "ENCODER_DIMS": [512, 256, 256, 256, 2],
            "DECODER_DIMS": [2, 256, 256, 256, 512],
            "N_NEIGHBORS": 15,
            "MAX_EPOCH": 20,
            "RESOLUTION": 300
        }
    }
    
    config_path = output_dir / 'config.json'
    with open(config_path, 'w') as f:
        json.dump(config, f, indent=2)
    
    logger.info(f"✓ Config saved to {config_path}")
    logger.info(f"  - Classes: {', '.join(class_names)}")


def main():
    parser = argparse.ArgumentParser(description='Generate detection visualization using pretrained model')
    parser.add_argument('--output-dir', type=str, default='./training_dynamic_detection',
                        help='Output directory')
    parser.add_argument('--num-images', type=int, default=10,
                        help='Number of sample images to use')
    parser.add_argument('--num-epochs', type=int, default=3,
                        help='Number of epochs to generate')
    parser.add_argument('--device', type=str, default='cuda' if torch.cuda.is_available() else 'cpu',
                        help='Device to use (cuda or cpu)')
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info("="*60)
    logger.info("Detection Visualization Generation")
    logger.info("="*60)
    logger.info(f"Output dir: {output_dir}")
    logger.info(f"Num images: {args.num_images}")
    logger.info(f"Num epochs: {args.num_epochs}")
    logger.info(f"Device: {args.device}")
    logger.info("="*60)
    
    # 步骤 1: 下载示例图像
    image_paths = download_sample_images(output_dir, args.num_images)
    
    # 步骤 2: 加载图像
    images = load_images(image_paths)
    
    # 步骤 3: 提取特征
    features_dict = extract_features(images, args.device)
    
    # 创建临时配置
    temp_config = {
        "VISUALIZATION": {
            "ENCODER_DIMS": [512, 256, 256, 256, 2],
            "DECODER_DIMS": [2, 256, 256, 256, 512],
            "N_NEIGHBORS": 15,
            "MAX_EPOCH": 20,
            "RESOLUTION": 300
        }
    }
    
    # 步骤 4: 为每个 epoch 生成数据
    for epoch in range(1, args.num_epochs + 1):
        logger.info(f"\n{'='*60}")
        logger.info(f"Generating Epoch {epoch}")
        logger.info(f"{'='*60}")
        
        # 投影特征
        projection_result = project_features(features_dict, temp_config)
        
        # 保存结果
        save_results(output_dir, epoch, features_dict, projection_result)
    
    # 步骤 5: 创建配置文件
    create_config(output_dir, len(np.unique(features_dict['labels'])))
    
    logger.info("\n" + "="*60)
    logger.info("✓ Detection visualization generation completed!")
    logger.info("="*60)
    logger.info(f"\nDataset location: {output_dir.absolute()}")
    logger.info(f"Total instances: {len(features_dict['features'])}")
    logger.info(f"Epochs: {args.num_epochs}")
    logger.info("\nNext steps:")
    logger.info("1. Start services: 一键启动.bat")
    logger.info("2. Visit: http://localhost:3000")
    logger.info(f"3. Select dataset: {output_dir.name}")
    logger.info("4. View real COCO detection visualization!")


if __name__ == '__main__':
    main()
