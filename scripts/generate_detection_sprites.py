#!/usr/bin/env python3
"""
检测任务 Sprites 图像生成脚本
根据边界框裁剪图像区域，用于前端显示
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import List, Tuple
import numpy as np
import torch
from PIL import Image
from tqdm import tqdm


class DetectionSpriteGenerator:
    """检测任务 Sprites 生成器"""
    
    def __init__(
        self,
        coco_root: str,
        output_dir: str,
        sprite_size: Tuple[int, int] = (32, 32),
        padding: int = 2
    ):
        """
        初始化生成器
        
        Args:
            coco_root: COCO 数据集根目录
            output_dir: 输出目录 (training_dynamic_detection)
            sprite_size: Sprite 图像尺寸
            padding: 边界框扩展像素数
        """
        self.coco_root = Path(coco_root)
        self.output_dir = Path(output_dir)
        self.sprite_size = sprite_size
        self.padding = padding
        
        # 创建 sprites 目录
        self.sprites_dir = self.output_dir / 'sprites'
        self.sprites_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建 images 目录 (保存原始图像)
        self.images_dir = self.output_dir / 'images'
        self.images_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载数据
        self._load_data()
    
    def _load_data(self):
        """加载预处理后的数据"""
        print("Loading preprocessed data...")
        
        # 加载 COCO 标注
        ann_file = self.coco_root / 'annotations' / 'instances_val2017.json'
        with open(ann_file, 'r') as f:
            self.coco_data = json.load(f)
        
        # 构建图像索引
        self.images = {img['id']: img for img in self.coco_data['images']}
        
        # 加载预处理后的数据
        data_dir = self.output_dir / 'Detection_data'
        
        self.targets = torch.load(data_dir / 'detection_dataset_targets.pth')
        self.image_ids = torch.load(data_dir / 'detection_dataset_image_ids.pth').tolist()
        
        print(f"Loaded {len(self.image_ids)} images")
        print(f"Loaded {len(self.targets)} targets")
    
    def crop_bbox(
        self,
        image: Image.Image,
        bbox: List[float],
        padding: int = 0
    ) -> Image.Image:
        """
        裁剪边界框区域
        
        Args:
            image: PIL 图像
            bbox: 边界框 [x1, y1, x2, y2]
            padding: 扩展像素数
        
        Returns:
            裁剪后的图像
        """
        x1, y1, x2, y2 = bbox
        
        # 添加 padding
        x1 = max(0, x1 - padding)
        y1 = max(0, y1 - padding)
        x2 = min(image.width, x2 + padding)
        y2 = min(image.height, y2 + padding)
        
        # 裁剪
        cropped = image.crop((x1, y1, x2, y2))
        
        # 调整大小
        cropped_resized = cropped.resize(self.sprite_size, Image.BILINEAR)
        
        return cropped_resized
    
    def generate_sprites(self):
        """生成所有 sprites 图像"""
        print("\nGenerating sprites...")
        
        instance_idx = 0
        instance_mapping = []  # 实例索引到 (image_id, bbox_idx) 的映射
        
        for img_idx, (img_id, target) in enumerate(tqdm(
            zip(self.image_ids, self.targets),
            total=len(self.image_ids),
            desc="Processing images"
        )):
            # 加载原始图像
            img_info = self.images[img_id]
            img_path = self.coco_root / 'val2017' / img_info['file_name']
            
            if not img_path.exists():
                print(f"Warning: Image not found: {img_path}")
                continue
            
            try:
                image = Image.open(img_path).convert('RGB')
                
                # 保存原始图像到 images 目录
                output_img_path = self.images_dir / f"{img_idx}.jpg"
                image.save(output_img_path, quality=95)
                
                # 获取边界框
                boxes = target['boxes'].numpy()
                
                # 为每个边界框生成 sprite
                for bbox_idx, bbox in enumerate(boxes):
                    # 裁剪边界框区域
                    sprite = self.crop_bbox(image, bbox, padding=self.padding)
                    
                    # 保存 sprite
                    sprite_path = self.sprites_dir / f"{instance_idx}.png"
                    sprite.save(sprite_path)
                    
                    # 记录映射
                    instance_mapping.append({
                        'instance_idx': instance_idx,
                        'image_idx': img_idx,
                        'image_id': img_id,
                        'bbox_idx': bbox_idx,
                        'bbox': bbox.tolist()
                    })
                    
                    instance_idx += 1
                
            except Exception as e:
                print(f"Error processing image {img_id}: {e}")
                continue
        
        print(f"\n✓ Generated {instance_idx} sprites")
        
        # 保存实例映射
        mapping_path = self.output_dir / 'instance_mapping.json'
        with open(mapping_path, 'w') as f:
            json.dump(instance_mapping, f, indent=2)
        
        print(f"✓ Saved instance mapping: {mapping_path}")
        
        return instance_idx
    
    def create_sprite_index(self, num_instances: int):
        """创建 sprite 索引文件"""
        index = {
            'num_instances': num_instances,
            'sprite_size': self.sprite_size,
            'format': 'png',
            'naming': 'Sequential (0.png, 1.png, ...)'
        }
        
        index_path = self.sprites_dir / 'index.json'
        with open(index_path, 'w') as f:
            json.dump(index, f, indent=2)
        
        print(f"✓ Saved sprite index: {index_path}")
    
    def run(self):
        """运行完整的生成流程"""
        print("=" * 60)
        print("Detection Sprites Generator")
        print("=" * 60)
        
        # 1. 生成 sprites
        print("\n[1/2] Generating sprites...")
        num_instances = self.generate_sprites()
        
        # 2. 创建索引
        print("\n[2/2] Creating sprite index...")
        self.create_sprite_index(num_instances)
        
        print("\n" + "=" * 60)
        print("✓ Sprite generation completed!")
        print("=" * 60)
        print(f"\nOutput directories:")
        print(f"  - Sprites: {self.sprites_dir} ({num_instances} files)")
        print(f"  - Images: {self.images_dir} ({len(self.image_ids)} files)")


def main():
    parser = argparse.ArgumentParser(
        description='Generate sprites for detection task'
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
        help='Output directory (training_dynamic_detection)'
    )
    parser.add_argument(
        '--sprite-size',
        type=int,
        nargs=2,
        default=[32, 32],
        help='Sprite size (height width)'
    )
    parser.add_argument(
        '--padding',
        type=int,
        default=2,
        help='Padding around bounding box'
    )
    
    args = parser.parse_args()
    
    # 创建生成器
    generator = DetectionSpriteGenerator(
        coco_root=args.coco_root,
        output_dir=args.output_dir,
        sprite_size=tuple(args.sprite_size),
        padding=args.padding
    )
    
    # 运行生成
    try:
        generator.run()
        print("\n✓ All done!")
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
