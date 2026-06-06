"""
Detection Data Loader
COCO 格式检测数据集加载器
"""

import torch
from torch.utils.data import Dataset, DataLoader
from typing import Tuple, Dict, List, Optional, Callable
import numpy as np
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class COCODetectionDataset(Dataset):
    """
    COCO 格式检测数据集加载器
    加载预处理后的 .pth 文件
    """
    
    def __init__(
        self,
        data_dir: str,
        transforms: Optional[Callable] = None
    ):
        """
        初始化数据集
        
        Args:
            data_dir: 数据目录 (training_dynamic_detection/Detection_data)
            transforms: 数据增强 (可选)
        """
        self.data_dir = Path(data_dir)
        self.transforms = transforms
        
        # 加载数据
        self._load_data()
        
        logger.info(f"Loaded {len(self)} samples from {data_dir}")
    
    def _load_data(self):
        """加载预处理后的数据"""
        # 加载图像
        images_path = self.data_dir / 'detection_dataset_images.pth'
        self.images = torch.load(images_path)
        
        # 加载标注
        targets_path = self.data_dir / 'detection_dataset_targets.pth'
        self.targets = torch.load(targets_path)
        
        # 加载图像 ID
        image_ids_path = self.data_dir / 'detection_dataset_image_ids.pth'
        self.image_ids = torch.load(image_ids_path)
        
        logger.info(f"Images shape: {self.images.shape}")
        logger.info(f"Number of targets: {len(self.targets)}")
    
    def __len__(self) -> int:
        return len(self.images)
    
    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, Dict]:
        """
        获取一个样本
        
        Args:
            idx: 样本索引
        
        Returns:
            (image, target)
            - image: (3, H, W) 图像张量
            - target: {
                'boxes': (N, 4) 边界框
                'labels': (N,) 类别标签
                'image_id': int 图像 ID
                'area': (N,) 框面积
                'iscrowd': (N,) 是否为群体标注
              }
        """
        image = self.images[idx]
        target = self.targets[idx]
        
        # 应用数据增强
        if self.transforms is not None:
            image, target = self.transforms(image, target)
        
        return image, target


class PreprocessedDetectionDataset(Dataset):
    """
    预处理后的检测数据集
    直接加载已提取的实例特征
    """
    
    def __init__(
        self,
        features_dir: str,
        epoch: int = 1
    ):
        """
        初始化数据集
        
        Args:
            features_dir: 特征目录 (training_dynamic_detection/Model)
            epoch: Epoch 编号
        """
        self.features_dir = Path(features_dir)
        self.epoch = epoch
        
        # 加载数据
        self._load_features()
        
        logger.info(f"Loaded {len(self)} instances from epoch {epoch}")
    
    def _load_features(self):
        """加载已提取的特征"""
        epoch_dir = self.features_dir / f'Epoch_{self.epoch}'
        
        # 加载实例特征
        self.features = np.load(epoch_dir / 'instance_features.npy')
        
        # 加载边界框
        self.boxes = np.load(epoch_dir / 'bounding_boxes.npy')
        
        # 加载标签
        self.labels = np.load(epoch_dir / 'instance_labels.npy')
        
        # 加载置信度
        self.scores = np.load(epoch_dir / 'detection_scores.npy')
        
        # 加载图像 ID
        self.image_ids = np.load(epoch_dir / 'image_ids.npy')
        
        logger.info(f"Features shape: {self.features.shape}")
        logger.info(f"Boxes shape: {self.boxes.shape}")
    
    def __len__(self) -> int:
        return len(self.features)
    
    def __getitem__(self, idx: int) -> Dict:
        """
        获取一个实例
        
        Args:
            idx: 实例索引
        
        Returns:
            {
                'feature': (512,) 实例特征
                'box': (4,) 边界框
                'label': int 类别标签
                'score': float 置信度
                'image_id': int 图像 ID
            }
        """
        return {
            'feature': self.features[idx],
            'box': self.boxes[idx],
            'label': self.labels[idx],
            'score': self.scores[idx],
            'image_id': self.image_ids[idx]
        }


def collate_fn(batch: List[Tuple[torch.Tensor, Dict]]) -> Tuple[List[torch.Tensor], List[Dict]]:
    """
    自定义 collate 函数
    处理可变数量的边界框
    
    Args:
        batch: [(image, target), ...]
    
    Returns:
        (images, targets)
        - images: [image1, image2, ...]
        - targets: [target1, target2, ...]
    """
    images = []
    targets = []
    
    for image, target in batch:
        images.append(image)
        targets.append(target)
    
    return images, targets


def create_detection_dataloader(
    data_dir: str,
    batch_size: int = 4,
    num_workers: int = 4,
    shuffle: bool = True,
    transforms: Optional[Callable] = None
) -> DataLoader:
    """
    创建检测数据加载器
    
    Args:
        data_dir: 数据目录
        batch_size: 批大小
        num_workers: 工作进程数
        shuffle: 是否打乱
        transforms: 数据增强
    
    Returns:
        DataLoader
    """
    dataset = COCODetectionDataset(
        data_dir=data_dir,
        transforms=transforms
    )
    
    dataloader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=num_workers,
        collate_fn=collate_fn,
        pin_memory=True
    )
    
    return dataloader


def test_data_loader():
    """测试数据加载器"""
    print("Testing COCODetectionDataset...")
    
    # 创建测试数据
    data_dir = Path('./test_data/Detection_data')
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # 创建虚拟数据
    test_images = torch.randn(10, 3, 224, 224)
    test_targets = []
    for i in range(10):
        test_targets.append({
            'boxes': torch.tensor([[10, 10, 50, 50], [60, 60, 100, 100]], dtype=torch.float32),
            'labels': torch.tensor([1, 2], dtype=torch.int64),
            'image_id': torch.tensor([i], dtype=torch.int64),
            'area': torch.tensor([1600, 1600], dtype=torch.float32),
            'iscrowd': torch.tensor([0, 0], dtype=torch.int64)
        })
    test_image_ids = torch.arange(10)
    
    # 保存测试数据
    torch.save(test_images, data_dir / 'detection_dataset_images.pth')
    torch.save(test_targets, data_dir / 'detection_dataset_targets.pth')
    torch.save(test_image_ids, data_dir / 'detection_dataset_image_ids.pth')
    
    # 创建数据集
    dataset = COCODetectionDataset(data_dir=data_dir)
    
    print(f"Dataset size: {len(dataset)}")
    
    # 测试获取样本
    image, target = dataset[0]
    print(f"Image shape: {image.shape}")
    print(f"Boxes shape: {target['boxes'].shape}")
    print(f"Labels shape: {target['labels'].shape}")
    
    # 创建数据加载器
    dataloader = create_detection_dataloader(
        data_dir=data_dir,
        batch_size=2,
        num_workers=0,
        shuffle=False
    )
    
    # 测试迭代
    for images, targets in dataloader:
        print(f"Batch size: {len(images)}")
        print(f"First image shape: {images[0].shape}")
        print(f"First target boxes: {targets[0]['boxes'].shape}")
        break
    
    print("✓ Test passed!")
    
    # 清理测试数据
    import shutil
    shutil.rmtree('./test_data')


if __name__ == '__main__':
    test_data_loader()
