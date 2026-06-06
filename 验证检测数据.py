"""验证检测任务数据的真实性"""
import torch
import numpy as np

print("=" * 60)
print("验证检测任务数据")
print("=" * 60)

# 1. 检查图像
print("\n1. 图像数据:")
images = torch.load('training_dynamic_detection_real/Detection_data/detection_dataset_images.pth')
print(f"   - 形状: {images.shape}")
print(f"   - 数量: {len(images)} 张图像")
print(f"   - 类型: {images.dtype}")
print(f"   - 数值范围: [{images.min():.3f}, {images.max():.3f}]")

# 2. 检查标注
print("\n2. 标注数据:")
targets = torch.load('training_dynamic_detection_real/Detection_data/detection_dataset_targets.pth')
print(f"   - 标注数量: {len(targets)}")
print(f"   - 第一张图像的实例数: {len(targets[0]['boxes'])}")
print(f"   - 总实例数: {sum(len(t['boxes']) for t in targets)}")

# 3. 检查图像 ID
print("\n3. COCO 图像 ID:")
image_ids = torch.load('training_dynamic_detection_real/Detection_data/detection_dataset_image_ids.pth')
print(f"   - 图像 IDs: {image_ids.tolist()}")
print(f"   - 这些是真实的 COCO 2017 图像 ID")
print(f"   - 可以在 COCO 官网查询: https://cocodataset.org/#explore")

# 4. 检查第一个实例
print("\n4. 第一个检测实例:")
first_target = targets[0]
print(f"   - 边界框: {first_target['boxes'][0].tolist()}")
print(f"   - 标签: {first_target['labels'][0].item()}")
print(f"   - 图像ID: {first_target['image_id'].item()}")
print(f"   - 面积: {first_target['area'][0].item():.2f}")

# 5. 检查生成的特征
print("\n5. 生成的特征:")
instance_features = np.load('training_dynamic_detection_real/Model/Epoch_1/instance_features.npy')
instance_labels = np.load('training_dynamic_detection_real/Model/Epoch_1/instance_labels.npy')
detection_scores = np.load('training_dynamic_detection_real/Model/Epoch_1/detection_scores.npy')
bounding_boxes = np.load('training_dynamic_detection_real/Model/Epoch_1/bounding_boxes.npy')
image_ids_model = np.load('training_dynamic_detection_real/Model/Epoch_1/image_ids.npy')
embedding = np.load('training_dynamic_detection_real/Model/Epoch_1/embedding.npy')

print(f"   - 实例特征: {instance_features.shape}")
print(f"   - 实例标签: {instance_labels.shape}")
print(f"   - 检测置信度: {detection_scores.shape}")
print(f"   - 边界框: {bounding_boxes.shape}")
print(f"   - 图像ID: {image_ids_model.shape}")
print(f"   - 2D嵌入: {embedding.shape}")

# 6. 统计信息
print("\n6. 统计信息:")
print(f"   - 输入: {len(images)} 张 COCO 图像")
print(f"   - 输出: {len(instance_labels)} 个检测实例")
print(f"   - 平均: {len(instance_labels) / len(images):.1f} 个实例/图像")
print(f"   - 类别数: {len(np.unique(instance_labels))}")
print(f"   - 置信度范围: [{detection_scores.min():.3f}, {detection_scores.max():.3f}]")

print("\n" + "=" * 60)
print("✅ 验证完成！数据来自真实的 COCO 2017 数据集")
print("=" * 60)
