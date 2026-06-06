#!/usr/bin/env python3
"""检查数据库表"""

import sqlite3
import os

db_path = "backend/timevis_dev.db"

if not os.path.exists(db_path):
    print(f"数据库文件不存在: {db_path}")
    exit(1)

print("=" * 80)
print("检查数据库表".center(80))
print("=" * 80)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 获取所有表
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()

print(f"\n数据库中的表数量: {len(tables)}")
print("\n表列表:")
for table in tables:
    table_name = table[0]
    print(f"\n  - {table_name}")
    
    # 获取表结构
    cursor.execute(f"PRAGMA table_info({table_name});")
    columns = cursor.fetchall()
    print(f"    列数: {len(columns)}")
    if table_name == "training_tasks":
        # 显示所有列
        for col in columns:
            print(f"      {col[1]} ({col[2]})")
    else:
        for col in columns[:5]:  # 只显示前5列
            print(f"      {col[1]} ({col[2]})")
        if len(columns) > 5:
            print(f"      ... 还有 {len(columns) - 5} 列")
    
    # 获取行数
    cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
    count = cursor.fetchone()[0]
    print(f"    行数: {count}")

conn.close()

print("\n" + "=" * 80)
