"""
数据库迁移脚本：添加 task_type 列到 training_tasks 表
"""
import sqlite3
import os
from pathlib import Path

def migrate_database():
    """添加 task_type 列到 training_tasks 表"""
    
    # 数据库文件路径
    db_path = Path(__file__).parent / "timevis_dev.db"
    
    if not db_path.exists():
        print(f"❌ 数据库文件不存在: {db_path}")
        print("ℹ️  数据库将在首次启动时自动创建")
        return
    
    print(f"📂 数据库路径: {db_path}")
    
    # 连接数据库
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    try:
        # 检查列是否已存在
        cursor.execute("PRAGMA table_info(training_tasks)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if 'task_type' in columns:
            print("✅ task_type 列已存在，无需迁移")
            return
        
        print("🔧 开始迁移...")
        
        # 添加 task_type 列
        cursor.execute("""
            ALTER TABLE training_tasks 
            ADD COLUMN task_type VARCHAR(50) DEFAULT 'classification'
        """)
        
        # 添加 num_instances 列（如果不存在）
        if 'num_instances' not in columns:
            cursor.execute("""
                ALTER TABLE training_tasks 
                ADD COLUMN num_instances INTEGER
            """)
            print("✅ 添加了 num_instances 列")
        
        conn.commit()
        print("✅ 迁移成功！")
        
        # 验证
        cursor.execute("PRAGMA table_info(training_tasks)")
        columns = [row[1] for row in cursor.fetchall()]
        print(f"\n📋 当前列: {', '.join(columns)}")
        
    except sqlite3.OperationalError as e:
        print(f"❌ 迁移失败: {e}")
        conn.rollback()
    finally:
        conn.close()


if __name__ == "__main__":
    print("="*60)
    print("数据库迁移：添加 task_type 列")
    print("="*60)
    print()
    
    migrate_database()
    
    print()
    print("="*60)
    print("迁移完成")
    print("="*60)
    print()
    print("下一步：")
    print("1. 重启后端服务")
    print("2. 刷新浏览器页面")
