#!/usr/bin/env python3
"""
检测数据预处理脚本
将 COCO 数据集转换为系统所需格式
生成 .pth 文件和配置文件
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np
import torch
from PIL import Image
from tqdm import tqdm


class COCODetectionPreprocessor:
    """COCO 检测数据预处理器"""
    
    def __init__(
        self,
        coco_root: str,
        output_dir: str,
        max_images: int = 5000,
        image_size: Tuple[int, int] = (224, 224)
    ):
        """
        初始化预处理器
        
        Args:
            coco_root: COCO 数据集根目录
            output_dir: 输出目录
            max_images: 最大图像数量
            image_size: 图像尺寸 (H, W)
        """
        self.coco_root = Path(coco_root)
        self.output_dir = Path(output_dir)
        self.max_images = max_images
        self.image_size = image_size
        
        # 创建输出目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载 COCO 标注
        self.ann_file = self.coco_root / 'annotations' / 'instances_val2017.json'
        self.image_dir = self.coco_root / 'val2017'
        
        print(f"Loading COCO annotations from: {self.ann_file}")
        with open(self.ann_file, 'r') as f:
            self.coco_data = json.load(f)
        
        # 构建索引
        self._build_indices()
    
    def _build_indices(self):
        """构建图像和类别索引"""
        # 图像 ID 到图像信息的映射
        self.images = {img['id']: img for img in self.coco_data['images']}
        
        # 图像 ID 到标注列表的映射
        self.img_to_anns = {}
        for ann in self.coco_data['annotations']:
            img_id = ann['image_id']
            if img_id not in self.img_to_anns:
                self.img_to_anns[img_id] = []
            self.img_to_anns[img_id].append(ann)
        
        # 类别 ID 到类别名称的映射
        self.categories = {cat['id']: cat['name'] for cat in self.coco_data['categories']}
        self.cat_id_to_idx = {cat_id: idx for idx, cat_id in enumerate(sorted(self.categories.keys()))}
        
        print(f"Loaded {len(self.images)} images")
        print(f"Loaded {len(self.coco_data['annotations'])} annotations")
        print(f"Loaded {len(self.categories)} categories")
    
    def select_images(self) -> List[int]:
        """
        选择要处理的图像
        优先选择标注数量多的图像
        
        Returns:
            图像 ID 列表
        """
        # 计算每张图像的标注数量
        img_ann_counts = [
            (img_id, len(self.img_to_anns.get(img_id, [])))
            for img_id in self.images.keys()
        ]
        
        # 按标注数量排序 (降序)
        img_ann_counts.sort(key=lambda x: x[1], reverse=True)
        
        # 选择前 N 张图像
        selected_ids = [img_id for img_id, _ in img_ann_counts[:self.max_images]]
        
        total_anns = sum(len(self.img_to_anns.get(img_id, [])) for img_id in selected_ids)
        print(f"\nSelected {len(selected_ids)} images with {total_anns} annotations")
        
        return selected_ids
    
    def process_images(self, image_ids: List[int]) -> Tuple[torch.Tensor, List[Dict]]:
        """
        处理图像并提取标注
        
        Args:
            image_ids: 图像 ID 列表
        
        Returns:
            (images_tensor, targets_list)
            - images_tensor: (N, 3, H, W) 图像张量
            - targets_list: 标注列表
        """
        images_list = []
        targets_list = []
        valid_image_ids = []
        
        print("\nProcessing images...")
        for img_id in tqdm(image_ids):
            img_info = self.images[img_id]
            img_path = self.image_dir / img_info['file_name']
            
            if not img_path.exists():
                print(f"Warning: Image not found: {img_path}")
                continue
            
            try:
                # 加载图像
                img = Image.open(img_path).convert('RGB')
                
                # 调整大小
                img_resized = img.resize(self.image_size, Image.BILINEAR)
                
                # 转换为张量 [0, 1]
                img_array = np.array(img_resized).astype(np.float32) / 255.0
                img_tensor = torch.from_numpy(img_array).permute(2, 0, 1)  # (3, H, W)
                
                images_list.append(img_tensor)
                
                # 处理标注
                anns = self.img_to_anns.get(img_id, [])
                
                boxes = []
                labels = []
                areas = []
                iscrowd = []
                
                for ann in anns:
                    # 跳过 crowd 标注
                    if ann.get('iscrowd', 0) == 1:
                        continue
                    
                    # 获取边界框 [x, y, w, h]
                    bbox = ann['bbox']
                    x, y, w, h = bbox
                    
                    # 转换为 [x1, y1, x2, y2]
                    x1, y1 = x, y
                    x2, y2 = x + w, y + h
                    
                    # 缩放到调整后的图像尺寸
                    orig_w, orig_h = img.size
                    scale_x = self.image_size[1] / orig_w
                    scale_y = self.image_size[0] / orig_h
                    
                    x1 = x1 * scale_x
                    y1 = y1 * scale_y
                    x2 = x2 * scale_x
                    y2 = y2 * scale_y
                    
                    # 验证边界框
                    if x2 <= x1 or y2 <= y1:
                        continue
                    
                    boxes.append([x1, y1, x2, y2])
                    
                    # 转换类别 ID 到索引
                    cat_id = ann['category_id']
                    cat_idx = self.cat_id_to_idx[cat_id]
                    labels.append(cat_idx)
                    
                    areas.append(ann['area'])
                    iscrowd.append(ann.get('iscrowd', 0))
                
                # 如果没有有效标注，跳过该图像
                if len(boxes) == 0:
                    continue
                
                target = {
                    'boxes': torch.tensor(boxes, dtype=torch.float32),
                    'labels': torch.tensor(labels, dtype=torch.int64),
                    'image_id': torch.tensor([img_id], dtype=torch.int64),
                    'area': torch.tensor(areas, dtype=torch.float32),
                    'iscrowd': torch.tensor(iscrowd, dtype=torch.int64)
                }
                
                targets_list.append(target)
                valid_image_ids.append(img_id)
                
            except Exception as e:
                print(f"Error processing image {img_id}: {e}")
                continue
        
        # 堆叠图像
        images_tensor = torch.stack(images_list)
        
        print(f"Processed {len(images_tensor)} valid images")
        
        return images_tensor, targets_list, valid_image_ids
    
    def save_dataset(
        self,
        images: torch.Tensor,
        targets: List[Dict],
        image_ids: List[int]
    ):
        """
        保存数据集为 .pth 文件
        
        Args:
            images: 图像张量
            targets: 标注列表
            image_ids: 图像 ID 列表
        """
        print("\nSaving dataset...")
        
        # 创建数据目录
        data_dir = self.output_dir / 'Detection_data'
        data_dir.mkdir(exist_ok=True)
        
        # 保存图像
        images_path = data_dir / 'detection_dataset_images.pth'
        torch.save(images, images_path)
        print(f"✓ Saved images: {images_path}")
        
        # 保存标注
        targets_path = data_dir / 'detection_dataset_targets.pth'
        torch.save(targets, targets_path)
        print(f"✓ Saved targets: {targets_path}")
        
        # 保存图像 ID 映射
        image_ids_path = data_dir / 'detection_dataset_image_ids.pth'
        torch.save(torch.tensor(image_ids), image_ids_path)
        print(f"✓ Saved image IDs: {image_ids_path}")
    
    def create_config(self):
        """创建配置文件"""
        print("\nCreating config file...")
        
        # 获取类别名称列表 (按索引排序)
        sorted_cat_ids = sorted(self.categories.keys())
        class_names = [self.categories[cat_id] for cat_id in sorted_cat_ids]
        
        config = {
            "TASK_TYPE": "detection",
            "DATASET": "coco",
            "CLASSES": class_names,
            "NUM_CLASSES": len(class_names),
            "EPOCH_START": 1,
            "EPOCH_END": 10,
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
            
            "TRAINING": {
                "loader_tr_args": {"batch_size": 4, "num_workers": 4},
                "loader_te_args": {"batch_size": 4, "num_workers": 4},
                "optimizer_args": {"lr": 0.001, "momentum": 0.9, "weight_decay": 0.0001},
                "train_num": self.max_images,
                "test_num": 0
            },
            
            "VISUALIZATION": {
                "ENCODER_DIMS": [512, 256, 256, 256, 2],
                "DECODER_DIMS": [2, 256, 256, 256, 512],
                "N_NEIGHBORS": 15,
                "MAX_EPOCH": 20,
                "S_N_EPOCHS": 5,
                "T_N_EPOCHS": 100,
                "PATIENT": 3,
                "RESOLUTION": 300,
                "VIS_MODEL_NAME": "detection_vis",
                "EVALUATION_NAME": "evaluation_detection"
            }
        }
        
        config_path = self.output_dir / 'config.json'
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=4)
        
        print(f"✓ Saved config: {config_path}")
    
    def create_readme(self):
        """创建 README 文件"""
        readme_content = f"""# COCO Detection Dataset

## Dataset Information

- **Source**: COCO 2017 Validation Set
- **Number of Images**: {self.max_images}
- **Number of Categories**: {len(self.categories)}
- **Image Size**: {self.image_size[0]}x{self.image_size[1]}

## Directory Structure

```
{self.output_dir.name}/
├── config.json                          # Configuration file
├── Detection_data/
│   ├── detection_dataset_images.pth     # Image tensors (N, 3, H, W)
│   ├── detection_dataset_targets.pth    # Annotations (boxes, labels, etc.)
│   └── detection_dataset_image_ids.pth  # COCO image IDs
└── README.md                            # This file
```

## Usage

1. Train detection model:
```bash
python scripts/train_detection_timevis.py --content_path {self.output_dir}
```

2. View visualization results in the web interface

## Categories

{', '.join(list(self.categories.values())[:20])}...

Total: {len(self.categories)} categories
"""
        
        readme_path = self.output_dir / 'README.md'
        with open(readme_path, 'w') as f:
            f.write(readme_content)
        
        print(f"✓ Saved README: {readme_path}")
    
    def run(self):
        """运行完整的预处理流程"""
        print("=" * 60)
        print("COCO Detection Data Preprocessor")
        print("=" * 60)
        
        # 1. 选择图像
        print("\n[1/5] Selecting images...")
        image_ids = self.select_images()
        
        # 2. 处理图像和标注
        print("\n[2/5] Processing images and annotations...")
        images, targets, valid_ids = self.process_images(image_ids)
        
        # 3. 保存数据集
        print("\n[3/5] Saving dataset...")
        self.save_dataset(images, targets, valid_ids)
        
        # 4. 创建配置文件
        print("\n[4/5] Creating config file...")
        self.create_config()
        
        # 5. 创建 README
        print("\n[5/5] Creating README...")
        self.create_readme()
        
        print("\n" + "=" * 60)
        print("✓ Data preprocessing completed!")
        print("=" * 60)
        print(f"\nOutput directory: {self.output_dir.absolute()}")
        print(f"  - Images: {len(images)} images")
        print(f"  - Annotations: {len(targets)} targets")
        print(f"  - Config: config.json")


def main():
    parser = argparse.ArgumentParser(
        description='Preprocess COCO detection data'
    )
    parser.add_argument(
        '--coco-root',
        type=str,
        default='./data/coco',
        help='COCO dataset root directory'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='./training_dynamic_detection',
        help='Output directory'
    )
    parser.add_argument(
        '--max-images',
        type=int,
        default=1000,
        help='Maximum number of images to process'
    )
    parser.add_argument(
        '--image-size',
        type=int,
        nargs=2,
        default=[224, 224],
        help='Image size (height width)'
    )
    
    args = parser.parse_args()
    
    # 创建预处理器
    preprocessor = COCODetectionPreprocessor(
        coco_root=args.coco_root,
        output_dir=args.output_dir,
        max_images=args.max_images,
        image_size=tuple(args.image_size)
    )
    
    # 运行预处理
    try:
        preprocessor.run()
        print("\n✓ All done!")
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
