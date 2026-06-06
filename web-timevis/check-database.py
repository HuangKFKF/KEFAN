#!/usr/bin/env python3
"""检查数据库中的训练任务"""

import sys
import os

# 添加后端路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.core.database import SessionLocal
from app.models.training_task import TrainingTask

def main():
    print("=" * 80)
    print("检查数据库中的训练任务".center(80))
    print("=" * 80)
    
    db = SessionLocal()
    
    try:
        tasks = db.query(TrainingTask).all()
        print(f"\n训练任务数量: {len(tasks)}")
        
        if tasks:
            print("\n任务列表:")
            for task in tasks:
                print(f"  - ID: {task.task_id}")
                print(f"    名称: {task.name}")
                print(f"    数据路径: {task.data_path}")
                print(f"    状态: {task.status}")
                print()
        else:
            print("\n⚠ 数据库中没有训练任务！")
            print("\n需要创建训练任务记录。")
            print("建议的任务 ID: training_dynamic")
            print("建议的数据路径: /mnt/d/training-visualizer-main/training_dynamic")
            
    finally:
        db.close()
    
    print("=" * 80)

if __name__ == "__main__":
    main()
