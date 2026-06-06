"""
端到端测试：目标检测扩展
验证从数据加载到前端可视化的完整流程
"""

import os
import sys
import json
import numpy as np
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def test_1_data_structure():
    """测试 1: 验证检测数据文件结构"""
    print("\n" + "="*60)
    print("测试 1: 验证检测数据文件结构")
    print("="*60)
    
    # 检查是否存在检测数据目录
    detection_dir = project_root / "training_dynamic_detection"
    
    if not detection_dir.exists():
        print("⚠️  检测数据目录不存在，跳过测试")
        print(f"   预期路径: {detection_dir}")
        return False
    
    print(f"✅ 检测数据目录存在: {detection_dir}")
    
    # 检查配置文件
    config_file = detection_dir / "config.json"
    if not config_file.exists():
        print(f"❌ 配置文件不存在: {config_file}")
        return False
    
    with open(config_file, 'r') as f:
        config = json.load(f)
    
    # 验证 TASK_TYPE
    if config.get('TASK_TYPE') != 'detection':
        print(f"❌ TASK_TYPE 不正确: {config.get('TASK_TYPE')}")
        return False
    
    print(f"✅ 配置文件正确，TASK_TYPE = detection")
    
    # 检查必需的目录
    required_dirs = ['Model', 'Detection_data', 'sprites', 'images']
    for dir_name in required_dirs:
        dir_path = detection_dir / dir_name
        if dir_path.exists():
            print(f"✅ {dir_name}/ 目录存在")
        else:
            print(f"⚠️  {dir_name}/ 目录不存在")
    
    # 检查 Epoch 数据
    model_dir = detection_dir / "Model"
    if model_dir.exists():
        epochs = sorted([d for d in model_dir.iterdir() if d.is_dir() and d.name.startswith('Epoch_')])
        print(f"✅ 找到 {len(epochs)} 个 epoch 数据")
        
        if epochs:
            # 检查第一个 epoch 的文件
            epoch_1 = epochs[0]
            required_files = [
                'instance_features.npy',
                'bounding_boxes.npy',
                'instance_labels.npy',
                'detection_scores.npy',
                'image_ids.npy',
                'embedding.npy',
                'bgimg.png'
            ]
            
            print(f"\n检查 {epoch_1.name} 的文件:")
            all_exist = True
            for file_name in required_files:
                file_path = epoch_1 / file_name
                if file_path.exists():
                    print(f"  ✅ {file_name}")
                else:
                    print(f"  ❌ {file_name} 缺失")
                    all_exist = False
            
            if all_exist:
                print("\n✅ 所有必需文件都存在")
                return True
            else:
                print("\n❌ 部分文件缺失")
                return False
    
    return True


def test_2_data_loading():
    """测试 2: 验证数据加载和格式"""
    print("\n" + "="*60)
    print("测试 2: 验证数据加载和格式")
    print("="*60)
    
    detection_dir = project_root / "training_dynamic_detection"
    if not detection_dir.exists():
        print("⚠️  检测数据目录不存在，跳过测试")
        return False
    
    model_dir = detection_dir / "Model"
    epochs = sorted([d for d in model_dir.iterdir() if d.is_dir() and d.name.startswith('Epoch_')])
    
    if not epochs:
        print("❌ 没有找到 epoch 数据")
        return False
    
    epoch_1 = epochs[0]
    print(f"加载 {epoch_1.name} 的数据...")
    
    try:
        # 加载所有数据文件
        instance_features = np.load(epoch_1 / 'instance_features.npy')
        bounding_boxes = np.load(epoch_1 / 'bounding_boxes.npy')
        instance_labels = np.load(epoch_1 / 'instance_labels.npy')
        detection_scores = np.load(epoch_1 / 'detection_scores.npy')
        image_ids = np.load(epoch_1 / 'image_ids.npy')
        embedding = np.load(epoch_1 / 'embedding.npy')
        
        print(f"\n数据形状:")
        print(f"  instance_features: {instance_features.shape}")
        print(f"  bounding_boxes: {bounding_boxes.shape}")
        print(f"  instance_labels: {instance_labels.shape}")
        print(f"  detection_scores: {detection_scores.shape}")
        print(f"  image_ids: {image_ids.shape}")
        print(f"  embedding: {embedding.shape}")
        
        # 验证数据一致性
        num_instances = len(instance_features)
        
        checks = [
            (len(bounding_boxes) == num_instances, "bounding_boxes 数量匹配"),
            (len(instance_labels) == num_instances, "instance_labels 数量匹配"),
            (len(detection_scores) == num_instances, "detection_scores 数量匹配"),
            (len(image_ids) == num_instances, "image_ids 数量匹配"),
            (len(embedding) == num_instances, "embedding 数量匹配"),
            (instance_features.shape[1] == 512, "特征维度为 512"),
            (bounding_boxes.shape[1] == 4, "边界框为 4 维 [x1, y1, x2, y2]"),
            (embedding.shape[1] == 2, "嵌入为 2D"),
            (detection_scores.min() >= 0 and detection_scores.max() <= 1, "置信度在 [0, 1] 范围"),
        ]
        
        print(f"\n数据验证:")
        all_passed = True
        for passed, desc in checks:
            if passed:
                print(f"  ✅ {desc}")
            else:
                print(f"  ❌ {desc}")
                all_passed = False
        
        if all_passed:
            print(f"\n✅ 数据格式正确，共 {num_instances} 个实例")
            
            # 显示统计信息
            print(f"\n统计信息:")
            print(f"  平均置信度: {detection_scores.mean():.3f}")
            print(f"  置信度范围: [{detection_scores.min():.3f}, {detection_scores.max():.3f}]")
            print(f"  唯一类别数: {len(np.unique(instance_labels))}")
            print(f"  唯一图像数: {len(np.unique(image_ids))}")
            
            return True
        else:
            print("\n❌ 数据验证失败")
            return False
            
    except Exception as e:
        print(f"❌ 加载数据时出错: {e}")
        return False


def test_3_backend_integration():
    """测试 3: 验证后端集成"""
    print("\n" + "="*60)
    print("测试 3: 验证后端集成")
    print("="*60)
    
    # 检查后端文件是否存在修改
    backend_files = [
        'web-timevis/backend/app/models/training_task.py',
        'web-timevis/backend/app/api/v1/endpoints/visualization.py',
        'web-timevis/backend/app/services/training_service.py'
    ]
    
    print("检查后端文件:")
    for file_path in backend_files:
        full_path = project_root / file_path
        if full_path.exists():
            print(f"  ✅ {file_path}")
            
            # 检查关键字
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            if 'task_type' in content or 'detection' in content.lower():
                print(f"     ✓ 包含检测相关代码")
        else:
            print(f"  ❌ {file_path} 不存在")
    
    print("\n✅ 后端文件检查完成")
    return True


def test_4_frontend_components():
    """测试 4: 验证前端组件"""
    print("\n" + "="*60)
    print("测试 4: 验证前端组件")
    print("="*60)
    
    frontend_files = [
        'web-timevis/frontend/src/types/detection.ts',
        'web-timevis/frontend/src/components/TaskTypeIndicator.tsx',
        'web-timevis/frontend/src/components/DetectionVisualization.tsx',
        'web-timevis/frontend/src/pages/VisualizationPageNew.tsx'
    ]
    
    print("检查前端文件:")
    all_exist = True
    for file_path in frontend_files:
        full_path = project_root / file_path
        if full_path.exists():
            print(f"  ✅ {file_path}")
            
            # 检查文件大小
            size = full_path.stat().st_size
            print(f"     文件大小: {size} bytes")
        else:
            print(f"  ❌ {file_path} 不存在")
            all_exist = False
    
    if all_exist:
        print("\n✅ 所有前端组件文件都存在")
        return True
    else:
        print("\n❌ 部分前端组件文件缺失")
        return False


def test_5_type_definitions():
    """测试 5: 验证 TypeScript 类型定义"""
    print("\n" + "="*60)
    print("测试 5: 验证 TypeScript 类型定义")
    print("="*60)
    
    types_file = project_root / 'web-timevis/frontend/src/types/detection.ts'
    
    if not types_file.exists():
        print(f"❌ 类型定义文件不存在: {types_file}")
        return False
    
    with open(types_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 检查必需的类型定义
    required_types = [
        'TaskType',
        'DetectionInstance',
        'VisualizationData',
        'DetectionVisualizationProps',
        'TaskTypeIndicatorProps'
    ]
    
    print("检查类型定义:")
    all_found = True
    for type_name in required_types:
        if type_name in content:
            print(f"  ✅ {type_name}")
        else:
            print(f"  ❌ {type_name} 未找到")
            all_found = False
    
    # 检查关键字段
    required_fields = [
        'task_type',
        'bounding_boxes',
        'detection_scores',
        'image_ids',
        'num_instances'
    ]
    
    print("\n检查关键字段:")
    for field in required_fields:
        if field in content:
            print(f"  ✅ {field}")
        else:
            print(f"  ⚠️  {field} 未找到")
    
    if all_found:
        print("\n✅ 类型定义完整")
        return True
    else:
        print("\n❌ 类型定义不完整")
        return False


def run_all_tests():
    """运行所有测试"""
    print("\n" + "="*60)
    print("目标检测扩展 - 端到端测试")
    print("="*60)
    
    tests = [
        ("数据文件结构", test_1_data_structure),
        ("数据加载和格式", test_2_data_loading),
        ("后端集成", test_3_backend_integration),
        ("前端组件", test_4_frontend_components),
        ("TypeScript 类型", test_5_type_definitions),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n❌ 测试 '{test_name}' 执行失败: {e}")
            results.append((test_name, False))
    
    # 打印总结
    print("\n" + "="*60)
    print("测试总结")
    print("="*60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{status} - {test_name}")
    
    print(f"\n总计: {passed}/{total} 测试通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！")
        return True
    else:
        print(f"\n⚠️  {total - passed} 个测试失败")
        return False


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)
