"""
Detection Feature Extractor
实现基于 RoI Align + FPN 的实例级特征提取
"""

import torch
import torch.nn as nn
from torch import Tensor
from typing import Dict, List, Tuple, Optional
import numpy as np
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class DetectionFeatureExtractor:
    """
    目标检测模型的实例级特征提取器
    支持 RoI Align + FPN 多尺度特征提取
    """
    
    def __init__(
        self,
        model: Optional[nn.Module] = None,
        model_path: Optional[str] = None,
        num_classes: Optional[int] = None,
        device: str = 'cuda' if torch.cuda.is_available() else 'cpu',
        score_threshold: float = 0.5,
        nms_threshold: float = 0.5,
        max_detections: int = 100
    ):
        """
        初始化检测特征提取器
        
        Args:
            model: 已加载的 Faster R-CNN 模型（优先级高于 model_path）
            model_path: 检测模型权重路径 (None 表示使用预训练模型)
            num_classes: Faster R-CNN 的类别数（包含 background）
            device: 计算设备 ('cuda' 或 'cpu')
            score_threshold: 置信度阈值
            nms_threshold: NMS 阈值
            max_detections: 每张图像最大检测数
        """
        self.device = torch.device(device)
        self.score_threshold = score_threshold
        self.nms_threshold = nms_threshold
        self.max_detections = max_detections
        
        # 加载模型
        if model is not None:
            self.model = model
            logger.info("Using provided Faster R-CNN model instance")
        else:
            self.model = self._load_detection_model(model_path, num_classes=num_classes)
        self.model.eval()
        self.model.to(self.device)
        
        logger.info(f"DetectionFeatureExtractor initialized on {device}")
    
    def _load_detection_model(self, model_path: Optional[str] = None, num_classes: Optional[int] = None):
        """
        加载 Faster R-CNN 模型
        
        Args:
            model_path: 模型权重路径
        
        Returns:
            Faster R-CNN 模型
        """
        from torchvision.models.detection import fasterrcnn_resnet50_fpn
        from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
        
        # 加载预训练模型
        model = fasterrcnn_resnet50_fpn(pretrained=(model_path is None))

        if num_classes is not None:
            in_features = model.roi_heads.box_predictor.cls_score.in_features
            model.roi_heads.box_predictor = FastRCNNPredictor(in_features, num_classes)

        # 如果提供了自定义权重，加载它们
        if model_path is not None:
            checkpoint = torch.load(model_path, map_location=self.device)
            if 'model_state_dict' in checkpoint:
                model.load_state_dict(checkpoint['model_state_dict'])
            else:
                model.load_state_dict(checkpoint)
            logger.info(f"Loaded custom weights from {model_path}")
        else:
            logger.info("Using pretrained COCO weights")
        
        return model
    
    def _select_fpn_level(self, boxes: Tensor) -> Tensor:
        """
        根据边界框尺寸选择 FPN 层级
        
        公式: level = floor(4 + log2(sqrt(w*h) / 224))
        限制在 [2, 5] 范围内
        
        Args:
            boxes: (N, 4) 边界框 [x1, y1, x2, y2]
        
        Returns:
            (N,) FPN 层级索引 [2, 3, 4, 5]
        """
        # 计算框的宽度和高度
        widths = boxes[:, 2] - boxes[:, 0]
        heights = boxes[:, 3] - boxes[:, 1]
        
        # 计算框的面积的平方根
        areas = torch.sqrt(widths * heights)
        
        # 计算目标层级
        # level = floor(4 + log2(sqrt(area) / 224))
        target_levels = torch.floor(4 + torch.log2(areas / 224.0))
        
        # 限制在 [2, 5] 范围 (P2 到 P5)
        target_levels = torch.clamp(target_levels, min=2, max=5)
        
        return target_levels.long()
    
    def _roi_align_multi_scale(
        self,
        fpn_features: Dict[str, Tensor],
        boxes: Tensor,
        image_shapes: List[Tuple[int, int]],
        output_size: Tuple[int, int] = (7, 7)
    ) -> Tensor:
        """
        多尺度 RoI Align 特征提取
        
        Args:
            fpn_features: {'P2': tensor, 'P3': tensor, 'P4': tensor, 'P5': tensor}
            boxes: (N, 4) 边界框 [x1, y1, x2, y2]
            image_shapes: 原始图像尺寸列表 [(H, W), ...]
            output_size: RoI Align 输出尺寸
        
        Returns:
            (N, C, H, W) RoI 特征
        """
        from torchvision.ops import roi_align
        
        # 选择每个框的 FPN 层级
        levels = self._select_fpn_level(boxes)
        
        # 按层级分组处理
        roi_features_list = []
        roi_indices = []
        
        for level in [2, 3, 4, 5]:
            # 获取该层级的框
            level_mask = (levels == level)
            if not level_mask.any():
                continue
            
            level_boxes = boxes[level_mask]
            level_features = fpn_features[f'P{level}']
            
            # 计算该层级的空间缩放比例
            # P2: 1/4, P3: 1/8, P4: 1/16, P5: 1/32
            spatial_scale = 1.0 / (2 ** level)
            
            # RoI Align: 输出 7x7 特征
            # torchvision.ops.roi_align 期望 boxes 格式为 List[Tensor[L, 4]]
            # 不需要添加 batch 索引，直接传入 boxes 列表
            level_roi_features = roi_align(
                level_features,
                [level_boxes],  # 直接传入 boxes，不需要 batch 索引
                output_size=output_size,
                spatial_scale=spatial_scale,
                sampling_ratio=2  # 每个 bin 采样 2x2 点
            )
            
            roi_features_list.append(level_roi_features)
            roi_indices.extend(torch.where(level_mask)[0].tolist())
        
        # 合并所有层级的特征
        if len(roi_features_list) == 0:
            # 没有有效的 RoI
            return torch.empty(0, fpn_features['P2'].shape[1], *output_size, device=boxes.device)
        
        roi_features = torch.cat(roi_features_list, dim=0)
        
        # 恢复原始顺序
        sorted_indices = sorted(range(len(roi_indices)), key=lambda i: roi_indices[i])
        roi_features = roi_features[sorted_indices]
        
        return roi_features
    
    def extract_instance_features(
        self,
        images: List[Tensor],
        targets: Optional[List[Dict]] = None,
        return_detections: bool = True
    ) -> Dict[str, np.ndarray]:
        """
        提取所有图像中检测实例的特征
        
        Args:
            images: 图像列表 [(3, H, W), ...]
            targets: 标注信息 (训练时提供，用于 ground truth)
            return_detections: 是否返回检测结果 (False 时使用 targets)
        
        Returns:
            {
                'features': (N, 512) 实例特征
                'boxes': (N, 4) 边界框 [x1, y1, x2, y2]
                'labels': (N,) 类别标签
                'scores': (N,) 置信度分数
                'image_ids': (N,) 图像索引
            }
        """
        all_features = []
        all_boxes = []
        all_labels = []
        all_scores = []
        all_image_ids = []
        
        with torch.no_grad():
            for img_idx, image in enumerate(images):
                # 确保图像在正确的设备上
                if not isinstance(image, Tensor):
                    image = torch.from_numpy(image)
                image = image.to(self.device)
                
                # 如果图像是 (H, W, 3)，转换为 (3, H, W)
                if image.dim() == 3 and image.shape[2] == 3:
                    image = image.permute(2, 0, 1)
                
                # 归一化到 [0, 1]
                if image.max() > 1.0:
                    image = image.float() / 255.0
                
                # 前向传播
                if return_detections:
                    # 使用模型检测
                    detections = self.model([image])
                    detection = detections[0]
                    
                    # 过滤低置信度检测
                    keep = detection['scores'] > self.score_threshold
                    boxes = detection['boxes'][keep]
                    labels = detection['labels'][keep]
                    scores = detection['scores'][keep]
                    
                    # 限制检测数量
                    if len(boxes) > self.max_detections:
                        boxes = boxes[:self.max_detections]
                        labels = labels[:self.max_detections]
                        scores = scores[:self.max_detections]
                else:
                    # 使用 ground truth
                    if targets is None or img_idx >= len(targets):
                        continue
                    target = targets[img_idx]
                    boxes = target['boxes'].to(self.device)
                    labels = target['labels'].to(self.device)
                    scores = torch.ones(len(boxes), device=self.device)
                
                if len(boxes) == 0:
                    continue
                
                # 提取 FPN 特征
                fpn_features = self._extract_fpn_features(image)
                
                # RoI Align 提取实例特征
                roi_features = self._roi_align_multi_scale(
                    fpn_features,
                    boxes,
                    [(image.shape[1], image.shape[2])]
                )
                
                # 通过 RoI Head 的 FC 层提取 512 维特征
                instance_features = self._extract_roi_head_features(roi_features)
                
                # 收集结果
                all_features.append(instance_features.cpu().numpy())
                all_boxes.append(boxes.cpu().numpy())
                all_labels.append(labels.cpu().numpy())
                all_scores.append(scores.cpu().numpy())
                all_image_ids.extend([img_idx] * len(boxes))
        
        # 合并所有结果
        if len(all_features) == 0:
            return {
                'features': np.empty((0, 512)),
                'boxes': np.empty((0, 4)),
                'labels': np.empty((0,)),
                'scores': np.empty((0,)),
                'image_ids': np.empty((0,))
            }
        
        return {
            'features': np.concatenate(all_features, axis=0),
            'boxes': np.concatenate(all_boxes, axis=0),
            'labels': np.concatenate(all_labels, axis=0),
            'scores': np.concatenate(all_scores, axis=0),
            'image_ids': np.array(all_image_ids)
        }
    
    def _extract_fpn_features(self, image: Tensor) -> Dict[str, Tensor]:
        """
        提取 FPN 特征图
        
        Args:
            image: (3, H, W) 图像张量
        
        Returns:
            {'P2': tensor, 'P3': tensor, 'P4': tensor, 'P5': tensor}
        """
        # 通过 backbone 提取特征
        features = self.model.backbone(image.unsqueeze(0))
        
        # FPN 特征
        fpn_features = {}
        for level, feat in features.items():
            if level in ['0', '1', '2', '3']:  # C2, C3, C4, C5
                fpn_level = int(level) + 2  # 转换为 P2, P3, P4, P5
                fpn_features[f'P{fpn_level}'] = feat
        
        return fpn_features
    
    def _extract_roi_head_features(self, roi_features: Tensor) -> Tensor:
        """
        通过 RoI Head 的 FC 层提取实例级原生特征
        
        Args:
            roi_features: (N, C, 7, 7) RoI 特征
        
        Returns:
            (N, D) 实例特征，D 由 Faster R-CNN box_head 决定
        """
        # 展平 RoI 特征
        roi_features_flat = roi_features.flatten(start_dim=1)
        
        # 通过 RoI Head 的 box_head (FC 层)
        # Faster R-CNN 的 box_head 通常是两个 FC 层: 2048 → 1024 → 1024
        box_head = self.model.roi_heads.box_head
        features = box_head(roi_features_flat)

        return features


def test_feature_extractor():
    """测试特征提取器"""
    print("Testing DetectionFeatureExtractor...")
    
    # 创建提取器
    extractor = DetectionFeatureExtractor(device='cpu')
    
    # 创建测试图像
    test_images = [torch.randn(3, 224, 224) for _ in range(2)]
    
    # 提取特征
    results = extractor.extract_instance_features(test_images)
    
    print(f"Features shape: {results['features'].shape}")
    print(f"Boxes shape: {results['boxes'].shape}")
    print(f"Labels shape: {results['labels'].shape}")
    print(f"Scores shape: {results['scores'].shape}")
    print(f"Image IDs shape: {results['image_ids'].shape}")
    
    print("✓ Test passed!")


if __name__ == '__main__':
    test_feature_extractor()
