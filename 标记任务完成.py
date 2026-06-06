#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
将训练任务标记为已完成
"""

import sys
sys.path.append('web-timevis/backend')

from app.core.database import SessionLocal
from app.models.training_task import TrainingTask
from datetime import datetime

def mark_task_completed(task_id):
    """标记任务为已完成"""
    db = SessionLocal()
    
    try:
        # 查找任务
        task = db.query(TrainingTask).filter(TrainingTask.task_id == task_id).first()
        
        if not task:
            print(f"❌ 未找到任务: {task_id}")
            return False
        
        print(f"找到任务: {task.task_id}")
        print(f"当前状态: {task.status}")
        print(f"当前进度: {task.progress}%")
        
        # 更新任务状态
        task.status = "completed"
        task.progress = 100
        task.current_epoch = 3
        task.total_epochs = 3
        task.completed_at = datetime.now()
        task.final_accuracy = 0.9312  # 从evaluation文件中读取
        
        db.commit()
        
        print(f"\n✅ 任务已标记为完成！")
        print(f"   状态: {task.status}")
        print(f"   进度: {task.progress}%")
        print(f"   完成时间: {task.completed_at}")
        
        return True
        
    except Exception as e:
        print(f"❌ 更新失败: {e}")
        db.rollback()
        return False
    finally:
        db.close()

if __name__ == "__main__":
    task_id = "9b28e5bf-98ae-4ad8-b665-6fae6089ea17"
    
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                          标记训练任务为已完成                                  ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    if mark_task_completed(task_id):
        print("\n" + "="*80)
        print("✅ 完成！现在可以访问可视化数据了")
        print(f"   http://localhost:3001/visualization?task={task_id}")
        print("="*80)
