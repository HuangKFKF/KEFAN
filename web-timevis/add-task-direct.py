#!/usr/bin/env python3
"""直接使用 sqlite3 添加训练任务"""

import sqlite3
from datetime import datetime

db_path = "backend/timevis_dev.db"

print("=" * 80)
print("添加 training_dynamic 任务".center(80))
print("=" * 80)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 检查现有任务
print("\n当前任务:")
cursor.execute("SELECT task_id, result_path, status FROM training_tasks;")
for row in cursor.fetchall():
    print(f"  - {row[0]}: {row[1]} ({row[2]})")

# 检查是否已存在
cursor.execute("SELECT COUNT(*) FROM training_tasks WHERE task_id = 'training_dynamic';")
count = cursor.fetchone()[0]

if count > 0:
    print("\n✓ 任务 'training_dynamic' 已存在")
else:
    print("\n添加新任务...")
    
    now = datetime.now().isoformat()
    
    cursor.execute("""
        INSERT INTO training_tasks (
            task_id,
            dataset_id,
            training_mode,
            config,
            status,
            progress,
            current_epoch,
            total_epochs,
            result_path,
            model_path,
            visualization_path,
            final_accuracy,
            created_at,
            started_at,
            completed_at,
            updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        'training_dynamic',
        1,
        'timevis',
        '{"mode": "timevis", "epochs": 3, "dataset": "cifar10", "classes": ["plane", "car", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"]}',
        'completed',
        100.0,
        3,
        3,
        '/mnt/d/training-visualizer-main/training_dynamic',
        '/mnt/d/training-visualizer-main/training_dynamic/Model',
        '/mnt/d/training-visualizer-main/training_dynamic',
        0.9312,
        now,
        now,
        now,
        now
    ))
    
    conn.commit()
    print("✓ 任务添加成功")

# 显示最终结果
print("\n最终任务列表:")
cursor.execute("SELECT task_id, result_path, status FROM training_tasks;")
for row in cursor.fetchall():
    print(f"  - {row[0]}: {row[1]} ({row[2]})")

conn.close()

print("\n" + "=" * 80)
print("完成！".center(80))
print("=" * 80)
