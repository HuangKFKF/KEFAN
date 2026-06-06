"""
生成示例检测数据用于快速体验
不需要下载 COCO 数据集，生成合成数据
"""

import os
import json
import argparse
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def generate_synthetic_image(width=640, height=480, num_objects=5):
    """生成合成图像和边界框"""
    # 创建随机背景
    img = Image.new('RGB', (width, height), color=(
        np.random.randint(200, 255),
        np.random.randint(200, 255),
        np.random.randint(200, 255)
    ))
    draw = ImageDraw.Draw(img)
    
    boxes = []
    labels = []
    scores = []
    
    # 类别列表
    classes = ['person', 'car', 'dog', 'cat', 'bicycle', 'bus', 'truck', 'bird']
    
    for _ in range(num_objects):
        # 随机生成边界框
        x1 = np.random.randint(0, width - 100)
        y1 = np.random.randint(0, height - 100)
        w = np.random.randint(50, 150)
        h = np.random.randint(50, 150)
        x2 = min(x1 + w, width)
        y2 = min(y1 + h, height)
        
        # 随机颜色
        color = (
            np.random.randint(0, 200),
            np.random.randint(0, 200),
            np.random.randint(0, 200)
        )
        
        # 绘制矩形
        draw.rectangle([x1, y1, x2, y2], fill=color, outline='black', width=2)
        
        # 随机类别和置信度
        label = np.random.choice(classes)
        score = np.random.uniform(0.5, 1.0)
        
        boxes.append([x1, y1, x2, y2])
        labels.append(label)
        scores.append(score)
    
    return img, boxes, labels, scores


def generate_sample_data(output_dir, num_images=10, num_instances_per_image=5):
    """生成示例检测数据"""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print(f"生成示例数据到: {output_path}")
    
    # 创建目录结构
    (output_path / "images").mkdir(exist_ok=True)
    (output_path / "sprites").mkdir(exist_ok=True)
    (output_path / "Detection_data").mkdir(exist_ok=True)
    (output_path / "Model").mkdir(exist_ok=True)
    
    # 类别列表
    classes = ['person', 'car', 'dog', 'cat', 'bicycle', 'bus', 'truck', 'bird']
    
    # 生成配置文件
    config = {
        "TASK_TYPE": "detection",
        "DATASET": "synthetic",
        "CLASSES": classes,
        "NUM_CLASSES": len(classes),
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
        "TRAINING": {
            "loader_tr_args": {"batch_size": 4, "num_workers": 4},
            "loader_te_args": {"batch_size": 4, "num_workers": 4},
            "optimizer_args": {"lr": 0.001, "momentum": 0.9, "weight_decay": 0.0001},
            "train_num": num_images,
            "test_num": 0
        },
        "VISUALIZATION": {
            "ENCODER_DIMS": [512, 256, 256, 256, 2],
            "DECODER_DIMS": [2, 256, 256, 256, 512],
            "N_NEIGHBORS": 15,
            "MAX_EPOCH": 20,
            "RESOLUTION": 300
        }
    }
    
    with open(output_path / "config.json", 'w') as f:
        json.dump(config, f, indent=2)
    
    print("✅ 配置文件已创建")
    
    # 生成图像和标注
    all_boxes = []
    all_labels = []
    all_scores = []
    all_image_ids = []
    
    print(f"\n生成 {num_images} 张图像...")
    for img_id in range(num_images):
        # 生成图像
        img, boxes, labels, scores = generate_synthetic_image(
            num_objects=num_instances_per_image
        )
        
        # 保存图像
        img.save(output_path / "images" / f"{img_id}.jpg")
        
        # 收集数据
        for box, label, score in zip(boxes, labels, scores):
            all_boxes.append(box)
            all_labels.append(classes.index(label))
            all_scores.append(score)
            all_image_ids.append(img_id)
        
        if (img_id + 1) % 5 == 0:
            print(f"  已生成 {img_id + 1}/{num_images} 张图像")
    
    print(f"✅ 图像已生成，共 {len(all_boxes)} 个实例")
    
    # 生成 sprites（裁剪检测框）
    print("\n生成 sprites...")
    sprite_count = 0
    for img_id in range(num_images):
        img = Image.open(output_path / "images" / f"{img_id}.jpg")
        
        # 找到该图像的所有实例
        instance_indices = [i for i, iid in enumerate(all_image_ids) if iid == img_id]
        
        for idx in instance_indices:
            box = all_boxes[idx]
            x1, y1, x2, y2 = map(int, box)
            
            # 裁剪并调整大小
            cropped = img.crop((x1, y1, x2, y2))
            cropped = cropped.resize((32, 32), Image.LANCZOS)
            cropped.save(output_path / "sprites" / f"{idx}.png")
            sprite_count += 1
    
    print(f"✅ Sprites 已生成，共 {sprite_count} 个")
    
    # 生成每个 epoch 的数据
    print("\n生成 epoch 数据...")
    for epoch in range(1, 4):  # 3 个 epochs
        epoch_dir = output_path / "Model" / f"Epoch_{epoch}"
        epoch_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成随机特征（模拟真实特征）
        num_instances = len(all_boxes)
        instance_features = np.random.randn(num_instances, 512).astype(np.float32)
        
        # 使用 PCA 降维到 2D（模拟 TimeVis 投影）
        from sklearn.decomposition import PCA
        pca = PCA(n_components=2)
        embedding = pca.fit_transform(instance_features)
        
        # 归一化到 [0, 1]
        embedding = (embedding - embedding.min()) / (embedding.max() - embedding.min())
        
        # 保存数据
        np.save(epoch_dir / "instance_features.npy", instance_features)
        np.save(epoch_dir / "bounding_boxes.npy", np.array(all_boxes, dtype=np.float32))
        np.save(epoch_dir / "instance_labels.npy", np.array(all_labels, dtype=np.int32))
        np.save(epoch_dir / "detection_scores.npy", np.array(all_scores, dtype=np.float32))
        np.save(epoch_dir / "image_ids.npy", np.array(all_image_ids, dtype=np.int32))
        np.save(epoch_dir / "embedding.npy", embedding.astype(np.float32))
        
        # 生成背景图（简单的散点图）
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        
        plt.figure(figsize=(10, 10))
        
        # 按类别着色
        for class_idx, class_name in enumerate(classes):
            mask = np.array(all_labels) == class_idx
            if mask.any():
                plt.scatter(
                    embedding[mask, 0], 
                    embedding[mask, 1],
                    label=class_name,
                    alpha=0.6,
                    s=20
                )
        
        plt.legend()
        plt.axis('off')
        plt.tight_layout()
        plt.savefig(epoch_dir / "bgimg.png", dpi=100, bbox_inches='tight', pad_inches=0)
        plt.close()
        
        # 保存缩放参数
        scale = np.array([
            embedding[:, 0].min(), embedding[:, 0].max(),
            embedding[:, 1].min(), embedding[:, 1].max()
        ], dtype=np.float32)
        np.save(epoch_dir / "scale.npy", scale)
        
        print(f"  ✅ Epoch {epoch} 数据已生成")
    
    print("\n" + "="*60)
    print("✅ 示例数据生成完成！")
    print("="*60)
    print(f"\n数据位置: {output_path}")
    print(f"图像数量: {num_images}")
    print(f"实例数量: {num_instances}")
    print(f"类别数量: {len(classes)}")
    print(f"Epochs: 3")
    
    print("\n下一步:")
    print("1. 启动后端: cd web-timevis/backend && python -m uvicorn app.main:app --reload")
    print("2. 启动前端: cd web-timevis/frontend && npm start")
    print("3. 打开浏览器: http://localhost:3000")
    print("4. 选择检测任务开始可视化！")


def main():
    parser = argparse.ArgumentParser(description='生成示例检测数据')
    parser.add_argument('--output-dir', type=str, 
                       default='./training_dynamic_detection_sample',
                       help='输出目录')
    parser.add_argument('--num-images', type=int, default=10,
                       help='生成的图像数量')
    parser.add_argument('--num-instances', type=int, default=5,
                       help='每张图像的实例数量')
    
    args = parser.parse_args()
    
    # 检查依赖
    try:
        from sklearn.decomposition import PCA
        import matplotlib.pyplot as plt
    except ImportError as e:
        print(f"❌ 缺少依赖: {e}")
        print("\n请安装:")
        print("  pip install scikit-learn matplotlib")
        return
    
    generate_sample_data(
        args.output_dir,
        args.num_images,
        args.num_instances
    )


if __name__ == '__main__':
    main()
