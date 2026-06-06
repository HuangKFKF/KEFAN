#!/usr/bin/env python3
import sqlite3

conn = sqlite3.connect('web-timevis/backend/timevis_dev.db')
cursor = conn.cursor()

# Check table schema
cursor.execute("PRAGMA table_info(training_tasks)")
columns = cursor.fetchall()
print("Training tasks columns:")
for col in columns:
    print(f"  {col[1]} ({col[2]})")
print()

# Check new task
cursor.execute("SELECT * FROM training_tasks WHERE task_id LIKE 'b5c4f3c9%'")
result = cursor.fetchall()

if result:
    print("Found task:")
    for row in result:
        print(row)
else:
    print("No task found with ID starting with b5c4f3c9")

conn.close()
