#!/usr/bin/env python3
"""
测试后端集成
验证检测任务的 API 端点是否正常工作
"""

import sys
import json
from pathlib import Path


def test_backend_integration():
    """测试后端集成"""
    print("=" * 70)
    print("Backend Integration Test")
    print("=" * 70)
    
    # 添加后端路径
    backend_path = Path(__file__).parent.parent / 'web-timevis' / 'backend'
    sys.path.insert(0, str(backend_path))
    
    print("\n1. Testing imports...")
    try:
        from app.models.training_task import TrainingTask
        from app.services.training_service import TrainingService
        print("  ✓ Imports successful")
    except Exception as e:
        print(f"  ✗ Import failed: {e}")
        return False
    
    print("\n2. Testing TrainingTask model...")
    try:
        # 检查新字段是否存在
        assert hasattr(TrainingTask, 'task_type'), "task_type field missing"
        assert hasattr(TrainingTask, 'num_instances'), "num_instances field missing"
        assert hasattr(TrainingTask, 'num_classes'), "num_classes field missing"
        print("  ✓ TrainingTask model has detection fields")
    except AssertionError as e:
        print(f"  ✗ Model check failed: {e}")
        return False
    
    print("\n3. Testing TrainingService...")
    try:
        service = TrainingService()
        
        # 检查方法是否存在
        assert hasattr(service, '_load_detection_results'), "_load_detection_results method missing"
        print("  ✓ TrainingService has _load_detection_results method")
        
        # 测试方法签名
        import inspect
        sig = inspect.signature(service._load_detection_results)
        params = list(sig.parameters.keys())
        assert 'training_path' in params, "training_path parameter missing"
        assert 'epochs' in params, "epochs parameter missing"
        print("  ✓ Method signature is correct")
        
    except Exception as e:
        print(f"  ✗ Service check failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print("\n4. Testing detection results loading (mock data)...")
    try:
        # 创建测试数据
        test_dir = Path('./test_backend_detection')
        model_dir = test_dir / 'Model' / 'Epoch_1'
        model_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建配置文件
        config = {
            "TASK_TYPE": "detection",
            "CLASSES": ["person", "car", "dog"]
        }
        with open(test_dir / 'config.json', 'w') as f:
            json.dump(config, f)
        
        # 创建测试数据文件
        import numpy as np
        np.save(model_dir / 'embedding.npy', np.random.randn(10, 2))
        np.save(model_dir / 'bounding_boxes.npy', np.random.rand(10, 4) * 100)
        np.save(model_dir / 'instance_labels.npy', np.random.randint(0, 3, 10))
        np.save(model_dir / 'detection_scores.npy', np.random.rand(10))
        np.save(model_dir / 'image_ids.npy', np.random.randint(0, 5, 10))
        np.save(model_dir / 'scale.npy', np.array([0, 0, 1, 1]))
        
        # 创建背景图像
        from PIL import Image
        img = Image.new('L', (100, 100), color=128)
        img.save(model_dir / 'bgimg.png')
        
        print("  ✓ Test data created")
        
        # 测试加载
        results = service._load_detection_results(str(test_dir), epochs=1)
        
        # 验证结果
        assert len(results['epochs']) == 1, "Should have 1 epoch"
        assert len(results['embeddings']) == 1, "Should have embeddings"
        assert len(results['embeddings'][0]) == 10, "Should have 10 instances"
        assert len(results['bounding_boxes']) == 1, "Should have bounding boxes"
        assert len(results['detection_scores']) == 1, "Should have scores"
        assert len(results['image_ids']) == 1, "Should have image IDs"
        assert len(results['labels']) == 1, "Should have labels"
        assert len(results['label_colors']) == 1, "Should have colors"
        
        print(f"  ✓ Loaded {len(results['embeddings'][0])} instances")
        print(f"  ✓ Classes: {results['labels'][0][:3]}...")
        
        # 清理测试数据
        import shutil
        shutil.rmtree(test_dir)
        print("  ✓ Test data cleaned up")
        
    except Exception as e:
        print(f"  ✗ Detection loading test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print("\n" + "=" * 70)
    print("✓ All backend integration tests PASSED!")
    print("=" * 70)
    print("\nBackend is ready for detection tasks.")
    print("\nNext steps:")
    print("1. Start the backend server:")
    print("   cd web-timevis/backend")
    print("   python -m uvicorn app.main:app --reload")
    print("\n2. Test the API endpoints:")
    print("   GET /api/v1/visualization/{task_id}/epoch/{epoch}")
    print("   GET /api/v1/visualization/{task_id}/image/{image_id}")
    
    return True


if __name__ == '__main__':
    success = test_backend_integration()
    sys.exit(0 if success else 1)
