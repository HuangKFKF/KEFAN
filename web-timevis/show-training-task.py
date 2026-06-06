#!/usr/bin/env python3
"""显示训练任务详情"""

import sqlite3
import json

db_path = "backend/timevis_dev.db"

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print("=" * 80)
print("训练任务详情".center(80))
print("=" * 80)

cursor.execute("SELECT * FROM training_tasks;")
tasks = cursor.fetchall()

# 获取列名
cursor.execute("PRAGMA table_info(training_tasks);")
columns = [col[1] for col in cursor.fetchall()]

for task in tasks:
    print("\n任务信息:")
    for i, col in enumerate(columns):
        value = task[i]
        if col == 'config' and value:
            try:
                value = json.loads(value)
                value = json.dumps(value, indent=2, ensure_ascii=False)
            except:
                pass
        print(f"  {col}: {value}")

conn.close()

print("\n" + "=" * 80)
