#!/usr/bin/env python3
"""
测试检测实现
验证所有组件是否正常工作
"""

import sys
import os
from pathlib import Path
import torch
import numpy as np
from typing import Dict
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


class DetectionImplementationTester:
    """检测实现测试器"""
    
    def __init__(self):
        self.test_results = {}
        self.all_passed = True
    
    def run_all_tests(self):
        """运行所有测试"""
        print("=" * 70)
        print("Detection Implementation Test Suite")
        print("=" * 70)
        
        tests = [
            ("1. Import Tests", self.test_imports),
            ("2. Feature Extractor Test", self.test_feature_extractor),
            ("3. Data Loader Test", self.test_data_loader),
            ("4. TimeVis Adapter Test", self.test_timevis_adapter),
            ("5. End-to-End Pipeline Test", self.test_end_to_end),
        ]
        
        for test_name, test_func in tests:
            print(f"\n{'='*70}")
            print(f"{test_name}")
            print("=" * 70)
            
            try:
                test_func()
                self.test_results[test_name] = "PASSED"
                print(f"✓ {test_name} PASSED")
            except Exception as e:
                self.test_results[test_name] = f"FAILED: {str(e)}"
                self.all_passed = False
                print(f"✗ {test_name} FAILED")
                print(f"  Error: {e}")
                import traceback
                traceback.print_exc()
        
        self.print_summary()
    
    def test_imports(self):
        """测试所有必要的导入"""
        print("\nTesting imports...")
        
        # 基础库
        import torch
        import torchvision
        import numpy
        from PIL import Image
        print("  ✓ Basic libraries (torch, torchvision, numpy, PIL)")
        
        # 添加 Vis 路径
        vis_path = Path(__file__).parent.parent / 'Vis'
        if str(vis_path) not in sys.path:
            sys.path.insert(0, str(vis_path))
        
        # 检测模块
        from detection.feature_extractor import DetectionFeatureExtractor
        print("  ✓ DetectionFeatureExtractor")
        
        from detection.data_loader import COCODetectionDataset, create_detection_dataloader
        print("  ✓ Data loader modules")
        
        from detection.timevis_adapter import TimeVisDetectionAdapter
        print("  ✓ TimeVisDetectionAdapter")
        
        print("\n✓ All imports successful")
    
    def test_feature_extractor(self):
        """测试特征提取器"""
        print("\nTesting DetectionFeatureExtractor...")
        
        # 添加路径
        vis_path = Path(__file__).parent.parent / 'Vis'
        if str(vis_path) not in sys.path:
            sys.path.insert(0, str(vis_path))
        
        from detection.feature_extractor import DetectionFeatureExtractor
        
        # 创建提取器 (使用 CPU 避免 CUDA 问题)
        print("  Creating feature extractor (CPU mode)...")
        extractor = DetectionFeatureExtractor(device='cpu')
        print("  ✓ Feature extractor created")
        
        # 测试 FPN 层级选择
        print("  Testing FPN level selection...")
        test_boxes = torch.tensor([
            [10, 10, 50, 50],    # 小框 → P2
            [10, 10, 150, 150],  # 中框 → P3
            [10, 10, 300, 300],  # 大框 → P4/P5
        ])
        levels = extractor._select_fpn_level(test_boxes)
        print(f"    Box sizes: 40x40, 140x140, 290x290")
        print(f"    Selected levels: {levels.tolist()}")
        assert levels[0] <= levels[1] <= levels[2], "Levels should increase with box size"
        print("  ✓ FPN level selection works correctly")
        
        # 测试特征提取 (使用小图像)
        print("  Testing feature extraction...")
        test_images = [torch.randn(3, 224, 224) for _ in range(2)]
        results = extractor.extract_instance_features(test_images)
        
        print(f"    Extracted {len(results['features'])} instances")
        print(f"    Features shape: {results['features'].shape}")
        print(f"    Boxes shape: {results['boxes'].shape}")
        
        assert results['features'].shape[1] == 512, "Features should be 512-dim"
        assert results['boxes'].shape[1] == 4, "Boxes should have 4 coordinates"
        print("  ✓ Feature extraction works correctly")
    
    def test_data_loader(self):
        """测试数据加载器"""
        print("\nTesting Data Loader...")
        
        # 添加路径
        vis_path = Path(__file__).parent.parent / 'Vis'
        if str(vis_path) not in sys.path:
            sys.path.insert(0, str(vis_path))
        
        from detection.data_loader import COCODetectionDataset
        
        # 创建测试数据
        print("  Creating test dataset...")
        test_dir = Path('./test_detection_data/Detection_data')
        test_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成虚拟数据
        num_images = 5
        test_images = torch.randn(num_images, 3, 224, 224)
        test_targets = []
        for i in range(num_images):
            test_targets.append({
                'boxes': torch.tensor([[10, 10, 50, 50], [60, 60, 100, 100]], dtype=torch.float32),
                'labels': torch.tensor([1, 2], dtype=torch.int64),
                'image_id': torch.tensor([i], dtype=torch.int64),
                'area': torch.tensor([1600, 1600], dtype=torch.float32),
                'iscrowd': torch.tensor([0, 0], dtype=torch.int64)
            })
        test_image_ids = torch.arange(num_images)
        
        # 保存测试数据
        torch.save(test_images, test_dir / 'detection_dataset_images.pth')
        torch.save(test_targets, test_dir / 'detection_dataset_targets.pth')
        torch.save(test_image_ids, test_dir / 'detection_dataset_image_ids.pth')
        print("  ✓ Test data created")
        
        # 创建数据集
        print("  Loading dataset...")
        dataset = COCODetectionDataset(data_dir=test_dir)
        print(f"    Dataset size: {len(dataset)}")
        
        # 测试获取样本
        image, target = dataset[0]
        print(f"    Image shape: {image.shape}")
        print(f"    Boxes shape: {target['boxes'].shape}")
        print(f"    Labels shape: {target['labels'].shape}")
        
        assert len(dataset) == num_images, f"Dataset size should be {num_images}"
        assert image.shape == (3, 224, 224), "Image shape should be (3, 224, 224)"
        print("  ✓ Data loader works correctly")
        
        # 清理测试数据
        import shutil
        shutil.rmtree('./test_detection_data')
        print("  ✓ Test data cleaned up")
    
    def test_timevis_adapter(self):
        """测试 TimeVis 适配器"""
        print("\nTesting TimeVis Adapter...")
        
        # 添加路径
        vis_path = Path(__file__).parent.parent / 'Vis'
        if str(vis_path) not in sys.path:
            sys.path.insert(0, str(vis_path))
        
        from detection.timevis_adapter import TimeVisDetectionAdapter
        
        # 创建配置
        config = {
            'VISUALIZATION': {
                'ENCODER_DIMS': [512, 256, 256, 256, 256, 2],
                'DECODER_DIMS': [2, 256, 256, 256, 256, 512],
                'LEARNING_RATE': 0.001
            }
        }
        
        # 创建适配器
        print("  Creating adapter...")
        adapter = TimeVisDetectionAdapter(config)
        print("  ✓ Adapter created")
        
        # 创建测试数据
        print("  Testing projection...")
        num_instances = 50
        instance_features = np.random.randn(num_instances, 512).astype(np.float32)
        
        metadata = {
            'boxes': np.random.rand(num_instances, 4) * 100,
            'labels': np.random.randint(0, 10, num_instances),
            'scores': np.random.rand(num_instances),
            'image_ids': np.random.randint(0, 10, num_instances)
        }
        
        # 投影
        result = adapter.project_instances(instance_features, metadata)
        
        print(f"    Embedding 2D shape: {result['embedding_2d'].shape}")
        print(f"    Bounding boxes shape: {result['bounding_boxes'].shape}")
        
        assert result['embedding_2d'].shape == (num_instances, 2), "Embedding should be (N, 2)"
        assert result['bounding_boxes'].shape == (num_instances, 4), "Boxes should be (N, 4)"
        print("  ✓ TimeVis adapter works correctly")
    
    def test_end_to_end(self):
        """测试端到端流程"""
        print("\nTesting End-to-End Pipeline...")
        
        # 添加路径
        vis_path = Path(__file__).parent.parent / 'Vis'
        if str(vis_path) not in sys.path:
            sys.path.insert(0, str(vis_path))
        
        from detection.feature_extractor import DetectionFeatureExtractor
        from detection.data_loader import COCODetectionDataset
        from detection.timevis_adapter import TimeVisDetectionAdapter
        
        # 1. 创建测试数据
        print("  Step 1: Creating test data...")
        test_dir = Path('./test_e2e_data/Detection_data')
        test_dir.mkdir(parents=True, exist_ok=True)
        
        num_images = 3
        test_images = torch.randn(num_images, 3, 224, 224)
        test_targets = []
        for i in range(num_images):
            test_targets.append({
                'boxes': torch.tensor([[20, 20, 80, 80]], dtype=torch.float32),
                'labels': torch.tensor([i % 3], dtype=torch.int64),
                'image_id': torch.tensor([i], dtype=torch.int64),
                'area': torch.tensor([3600], dtype=torch.float32),
                'iscrowd': torch.tensor([0], dtype=torch.int64)
            })
        test_image_ids = torch.arange(num_images)
        
        torch.save(test_images, test_dir / 'detection_dataset_images.pth')
        torch.save(test_targets, test_dir / 'detection_dataset_targets.pth')
        torch.save(test_image_ids, test_dir / 'detection_dataset_image_ids.pth')
        print("    ✓ Test data created")
        
        # 2. 加载数据
        print("  Step 2: Loading data...")
        dataset = COCODetectionDataset(data_dir=test_dir)
        images = [dataset[i][0] for i in range(len(dataset))]
        targets = [dataset[i][1] for i in range(len(dataset))]
        print(f"    ✓ Loaded {len(images)} images")
        
        # 3. 提取特征
        print("  Step 3: Extracting features...")
        extractor = DetectionFeatureExtractor(device='cpu')
        features_dict = extractor.extract_instance_features(
            images=images,
            targets=targets,
            return_detections=False  # 使用 ground truth
        )
        print(f"    ✓ Extracted {len(features_dict['features'])} instances")
        
        # 4. 投影到 2D
        print("  Step 4: Projecting to 2D...")
        config = {
            'VISUALIZATION': {
                'ENCODER_DIMS': [512, 256, 256, 256, 256, 2],
                'DECODER_DIMS': [2, 256, 256, 256, 256, 512]
            }
        }
        adapter = TimeVisDetectionAdapter(config)
        
        metadata = {
            'boxes': features_dict['boxes'],
            'labels': features_dict['labels'],
            'scores': features_dict['scores'],
            'image_ids': features_dict['image_ids']
        }
        
        result = adapter.project_instances(features_dict['features'], metadata)
        print(f"    ✓ Projected to 2D: {result['embedding_2d'].shape}")
        
        # 5. 验证结果
        print("  Step 5: Validating results...")
        assert len(result['embedding_2d']) == len(features_dict['features']), "Embedding count mismatch"
        assert result['embedding_2d'].shape[1] == 2, "Embedding should be 2D"
        assert len(result['bounding_boxes']) == len(result['embedding_2d']), "Boxes count mismatch"
        print("    ✓ All validations passed")
        
        # 清理
        import shutil
        shutil.rmtree('./test_e2e_data')
        print("  ✓ Test data cleaned up")
        
        print("\n✓ End-to-End pipeline works correctly!")
    
    def print_summary(self):
        """打印测试总结"""
        print("\n" + "=" * 70)
        print("Test Summary")
        print("=" * 70)
        
        for test_name, result in self.test_results.items():
            status = "✓ PASSED" if result == "PASSED" else f"✗ {result}"
            print(f"{test_name}: {status}")
        
        print("=" * 70)
        
        if self.all_passed:
            print("\n🎉 All tests PASSED! The implementation is working correctly.")
            print("\nNext steps:")
            print("1. Run data preparation:")
            print("   python scripts/setup_detection_data.py --max-images 100")
            print("\n2. Run training:")
            print("   python scripts/train_detection_timevis.py --content_path ./training_dynamic_detection --end_epoch 1")
        else:
            print("\n⚠️  Some tests FAILED. Please check the errors above.")
            print("\nCommon issues:")
            print("- Missing dependencies: pip install torch torchvision numpy pillow")
            print("- CUDA not available: Tests use CPU mode by default")
            print("- Import errors: Make sure you're in the project root directory")


def main():
    """主函数"""
    print("\n" + "=" * 70)
    print("Detection Implementation Test")
    print("=" * 70)
    print("\nThis script will test all components of the detection implementation.")
    print("Tests will run in CPU mode to avoid CUDA issues.")
    print("\nPress Ctrl+C to cancel, or wait 3 seconds to continue...")
    
    import time
    try:
        time.sleep(3)
    except KeyboardInterrupt:
        print("\n\nTest cancelled by user.")
        return
    
    # 运行测试
    tester = DetectionImplementationTester()
    tester.run_all_tests()


if __name__ == '__main__':
    main()
