#!/usr/bin/env python3
"""
简化版：使用预训练 Faster R-CNN 生成检测可视化数据
"""

import sys
import json
from pathlib import Path
import numpy as np
import torch
from torchvision import transforms
from torchvision.models.detection import fasterrcnn_resnet50_fpn
from PIL import Image
import urllib.request
from tqdm import tqdm

print("="*60)
print("生成真实 COCO 检测数据（简化版）")
print("="*60)

# 配置
OUTPUT_DIR = Path('./training_dynamic_detection')
NUM_IMAGES = 5
NUM_EPOCHS = 1
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'

print(f"\n配置:")
print(f"  输出目录: {OUTPUT_DIR}")
print(f"  图像数量: {NUM_IMAGES}")
print(f"  Epochs: {NUM_EPOCHS}")
print(f"  设备: {DEVICE}")

# COCO 类别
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

# 示例图像 URLs
IMAGE_URLS = [
    'http://images.cocodataset.org/val2017/000000039769.jpg',
    'http://images.cocodataset.org/val2017/000000397133.jpg',
    'http://images.cocodataset.org/val2017/000000037777.jpg',
    'http://images.cocodataset.org/val2017/000000252219.jpg',
    'http://images.cocodataset.org/val2017/000000087038.jpg',
]

# 步骤 1: 下载图像
print("\n" + "="*60)
print("步骤 1: 下载示例图像")
print("="*60)

images_dir = OUTPUT_DIR / 'images'
images_dir.mkdir(parents=True, exist_ok=True)

image_paths = []
for i, url in enumerate(IMAGE_URLS[:NUM_IMAGES]):
    image_path = images_dir / f'{i}.jpg'
    
    if image_path.exists():
        print(f"  图像 {i} 已存在")
        image_paths.append(image_path)
        continue
    
    try:
        print(f"  下载图像 {i}...")
        urllib.request.urlretrieve(url, image_path)
        image_paths.append(image_path)
    except Exception as e:
        print(f"  ✗ 下载失败: {e}")

print(f"✓ 下载完成，共 {len(image_paths)} 张图像")

# 步骤 2: 加载模型
print("\n" + "="*60)
print("步骤 2: 加载预训练模型")
print("="*60)

print("  加载 Faster R-CNN...")
model = fasterrcnn_resnet50_fpn(pretrained=True)
model.eval()
model.to(DEVICE)
print("✓ 模型加载完成")

# 步骤 3: 提取特征
print("\n" + "="*60)
print("步骤 3: 提取检测特征")
print("="*60)

transform = transforms.Compose([transforms.ToTensor()])

all_boxes = []
all_labels = []
all_scores = []
all_image_ids = []

for img_id, img_path in enumerate(tqdm(image_paths, desc="处理图像")):
    # 加载图像
    img = Image.open(img_path).convert('RGB')
    img_tensor = transform(img).to(DEVICE)
    
    # 检测
    with torch.no_grad():
        predictions = model([img_tensor])[0]
    
    # 过滤低置信度检测
    keep = predictions['scores'] > 0.5
    boxes = predictions['boxes'][keep].cpu().numpy()
    labels = predictions['labels'][keep].cpu().numpy()
    scores = predictions['scores'][keep].cpu().numpy()
    
    if len(boxes) > 0:
        all_boxes.append(boxes)
        all_labels.append(labels)
        all_scores.append(scores)
        all_image_ids.append(np.full(len(boxes), img_id))

# 合并结果
if len(all_boxes) == 0:
    print("✗ 没有检测到任何对象！")
    sys.exit(1)

all_boxes = np.concatenate(all_boxes, axis=0)
all_labels = np.concatenate(all_labels, axis=0)
all_scores = np.concatenate(all_scores, axis=0)
all_image_ids = np.concatenate(all_image_ids, axis=0)

print(f"✓ 检测完成，共 {len(all_boxes)} 个实例")

# 步骤 4: 生成简单的 2D 嵌入（使用 PCA）
print("\n" + "="*60)
print("步骤 4: 生成 2D 嵌入")
print("="*60)

# 使用边界框特征作为简单的特征表示
features = np.column_stack([
    all_boxes[:, 2] - all_boxes[:, 0],  # width
    all_boxes[:, 3] - all_boxes[:, 1],  # height
    (all_boxes[:, 0] + all_boxes[:, 2]) / 2,  # center_x
    (all_boxes[:, 3] + all_boxes[:, 1]) / 2,  # center_y
    all_labels,
    all_scores
])

# 简单的归一化和投影
from sklearn.decomposition import PCA
pca = PCA(n_components=2)
embedding_2d = pca.fit_transform(features)

print(f"✓ 嵌入生成完成: {embedding_2d.shape}")

# 步骤 5: 保存结果
print("\n" + "="*60)
print("步骤 5: 保存结果")
print("="*60)

for epoch in range(1, NUM_EPOCHS + 1):
    epoch_dir = OUTPUT_DIR / 'Model' / f'Epoch_{epoch}'
    epoch_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存数据
    np.save(epoch_dir / 'bounding_boxes.npy', all_boxes)
    np.save(epoch_dir / 'instance_labels.npy', all_labels)
    np.save(epoch_dir / 'detection_scores.npy', all_scores)
    np.save(epoch_dir / 'image_ids.npy', all_image_ids)
    np.save(epoch_dir / 'embedding.npy', embedding_2d)
    np.save(epoch_dir / 'instance_features.npy', features)
    
    # 保存缩放参数
    x_min, x_max = embedding_2d[:, 0].min(), embedding_2d[:, 0].max()
    y_min, y_max = embedding_2d[:, 1].min(), embedding_2d[:, 1].max()
    scale = np.array([x_min, y_min, x_max, y_max])
    np.save(epoch_dir / 'scale.npy', scale)
    
    # 生成背景图
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 10))
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_facecolor('#f0f0f0')
    ax.axis('off')
    plt.savefig(epoch_dir / 'bgimg.png', dpi=100, bbox_inches='tight', pad_inches=0)
    plt.close()
    
    print(f"  ✓ Epoch {epoch} 保存完成")

# 创建配置文件
unique_labels = np.unique(all_labels).astype(int)
class_names = [COCO_CLASSES[i] for i in unique_labels if i < len(COCO_CLASSES)]

config = {
    "TASK_TYPE": "detection",
    "DATASET": "coco_sample",
    "CLASSES": class_names,
    "NUM_CLASSES": len(class_names),
    "EPOCH_START": 1,
    "EPOCH_END": NUM_EPOCHS,
    "EPOCH_PERIOD": 1,
    "GPU": 0,
    "DETECTION": {
        "MODEL": "faster_rcnn_resnet50_fpn",
        "PRETRAINED": True,
        "SCORE_THRESHOLD": 0.5
    },
    "VISUALIZATION": {
        "ENCODER_DIMS": [512, 256, 256, 256, 2],
        "DECODER_DIMS": [2, 256, 256, 256, 512],
        "N_NEIGHBORS": 15,
        "MAX_EPOCH": 20,
        "RESOLUTION": 300
    }
}

with open(OUTPUT_DIR / 'config.json', 'w') as f:
    json.dump(config, f, indent=2)

print("  ✓ 配置文件保存完成")

# 完成
print("\n" + "="*60)
print("✓ 完成！")
print("="*60)
print(f"\n数据集位置: {OUTPUT_DIR.absolute()}")
print(f"检测实例数: {len(all_boxes)}")
print(f"类别: {', '.join(class_names)}")
print("\n下一步:")
print("1. 启动服务: .\\一键启动.bat")
print("2. 访问: http://localhost:3000")
print("3. 选择数据集: training_dynamic_detection")
print("4. 查看可视化！")
