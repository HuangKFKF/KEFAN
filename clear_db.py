import sqlite3

conn = sqlite3.connect('web-timevis/backend/timevis_dev.db')
cursor = conn.cursor()

# Show all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', tables)

# Show count in training_tasks
try:
    cursor.execute("SELECT COUNT(*) FROM training_tasks")
    count = cursor.fetchone()[0]
    print(f'Training tasks count: {count}')
    
    # Delete all
    cursor.execute("DELETE FROM training_tasks")
    conn.commit()
    print(f'Deleted all tasks')
except Exception as e:
    print(f'Error: {e}')

conn.close()
