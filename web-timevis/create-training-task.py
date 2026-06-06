#!/usr/bin/env python3
"""创建 training_dynamic 训练任务记录"""

import sys
import os
from datetime import datetime

# 添加后端路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.core.database import SessionLocal
from app.models.training_task import TrainingTask
from app.models.dataset import Dataset

def main():
    print("=" * 80)
    print("创建 training_dynamic 训练任务".center(80))
    print("=" * 80)
    
    db = SessionLocal()
    
    try:
        # 检查是否已存在
        existing = db.query(TrainingTask).filter(TrainingTask.task_id == "training_dynamic").first()
        if existing:
            print("\n✓ 训练任务 'training_dynamic' 已存在")
            print(f"  数据路径: {existing.data_path}")
            print(f"  状态: {existing.status}")
            return
        
        # 获取或创建 dataset
        dataset = db.query(Dataset).first()
        if not dataset:
            print("\n创建数据集记录...")
            dataset = Dataset(
                filename="training_dynamic",
                original_filename="training_dynamic",
                file_path="/mnt/d/training-visualizer-main/training_dynamic",
                file_size=0,
                dataset_type="cifar10",
                num_samples=60000,
                num_classes=10,
                status="uploaded"
            )
            db.add(dataset)
            db.commit()
            db.refresh(dataset)
            print(f"✓ 数据集创建成功 (ID: {dataset.id})")
        
        # 创建训练任务
        print("\n创建训练任务...")
        task = TrainingTask(
            task_id="training_dynamic",
            dataset_id=dataset.id,
            training_mode="timevis",
            config={
                "mode": "timevis",
                "epochs": 3,
                "dataset": "cifar10",
                "classes": ["plane", "car", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"]
            },
            status="completed",
            progress=100.0,
            current_epoch=3,
            total_epochs=3,
            data_path="/mnt/d/training-visualizer-main/training_dynamic",
            result_path="/mnt/d/training-visualizer-main/training_dynamic",
            model_path="/mnt/d/training-visualizer-main/training_dynamic/Model",
            visualization_path="/mnt/d/training-visualizer-main/training_dynamic",
            final_accuracy=0.9312,
            created_at=datetime.now(),
            started_at=datetime.now(),
            completed_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        db.add(task)
        db.commit()
        db.refresh(task)
        
        print(f"✓ 训练任务创建成功")
        print(f"  Task ID: {task.task_id}")
        print(f"  数据路径: {task.data_path}")
        print(f"  状态: {task.status}")
        print(f"  Epochs: {task.total_epochs}")
        
    except Exception as e:
        print(f"\n✗ 创建失败: {e}")
        db.rollback()
        raise
    finally:
        db.close()
    
    print("\n" + "=" * 80)
    print("完成！现在可以运行测试了。".center(80))
    print("=" * 80)

if __name__ == "__main__":
    main()
