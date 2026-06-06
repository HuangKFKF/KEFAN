#!/bin/bash
# 使用 SQL 直接添加训练任务记录

cd backend

sqlite3 timevis_dev.db <<EOF
-- 检查现有任务
SELECT 'Current tasks:' as info;
SELECT task_id, data_path, status FROM training_tasks;

-- 添加新任务（如果不存在）
INSERT OR IGNORE INTO training_tasks (
    task_id,
    dataset_id,
    training_mode,
    config,
    status,
    progress,
    current_epoch,
    total_epochs,
    data_path,
    result_path,
    model_path,
    visualization_path,
    final_accuracy,
    created_at,
    started_at,
    completed_at,
    updated_at
) VALUES (
    'training_dynamic',
    1,
    'timevis',
    '{"mode": "timevis", "epochs": 3, "dataset": "cifar10", "classes": ["plane", "car", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"]}',
    'completed',
    100.0,
    3,
    3,
    '/mnt/d/training-visualizer-main/training_dynamic',
    '/mnt/d/training-visualizer-main/training_dynamic',
    '/mnt/d/training-visualizer-main/training_dynamic/Model',
    '/mnt/d/training-visualizer-main/training_dynamic',
    0.9312,
    datetime('now'),
    datetime('now'),
    datetime('now'),
    datetime('now')
);

-- 显示结果
SELECT 'After insert:' as info;
SELECT task_id, data_path, status FROM training_tasks;
EOF

echo "Done!"
