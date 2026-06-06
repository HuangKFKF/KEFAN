#!/usr/bin/env python3
"""
本地开发环境启动脚本
在没有Docker的情况下运行基本的API服务器
"""
import subprocess
import sys
import os
import time
from pathlib import Path

def check_python_packages():
    """检查必需的Python包"""
    print("🔍 检查Python依赖...")
    
    required_packages = [
        'fastapi', 'uvicorn', 'pydantic', 'pydantic-settings'
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"   ✅ {package}")
        except ImportError:
            missing_packages.append(package)
            print(f"   ❌ {package} - 未安装")
    
    if missing_packages:
        print(f"\n⚠️ 缺少依赖包: {', '.join(missing_packages)}")
        print("请运行以下命令安装:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    
    print("✅ 所有基础依赖都已安装")
    return True

def create_minimal_config():
    """创建最小化配置"""
    print("🔧 创建本地开发配置...")
    
    # 更新.env文件为本地开发模式
    env_content = """# Local Development Configuration
DEBUG=true
SECRET_KEY=local-dev-secret-key

# 本地开发模式 - 使用SQLite
DATABASE_URL=sqlite:///./timevis_dev.db

# 本地Redis (如果没有Redis，某些功能会被禁用)
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2

# 文件设置
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE=2147483648

# 开发设置
USE_GPU=false
ENABLE_METRICS=false
LOG_LEVEL=DEBUG
LOG_FORMAT=text
SERVE_STATIC=false
"""
    
    with open('.env', 'w', encoding='utf-8') as f:
        f.write(env_content)
    
    print("✅ 本地开发配置已创建")

def update_database_config():
    """更新数据库配置为SQLite"""
    print("🔧 配置SQLite数据库...")
    
    # 创建简化的数据库配置
    db_config = '''"""
本地开发数据库配置 - 使用SQLite
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy import MetaData
import logging

logger = logging.getLogger(__name__)

# 使用SQLite进行本地开发
DATABASE_URL = "sqlite:///./timevis_dev.db"

# 创建同步引擎用于本地开发
engine = create_engine(
    DATABASE_URL,
    echo=True,  # 显示SQL语句
    connect_args={"check_same_thread": False}  # SQLite特定设置
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 数据库元数据
metadata = MetaData()

class Base(DeclarativeBase):
    """所有数据库模型的基类"""
    metadata = metadata

def init_db():
    """初始化数据库表"""
    try:
        # 导入所有模型以确保它们被注册
        from app.models import dataset, training_task, visualization
        
        # 创建所有表
        Base.metadata.create_all(bind=engine)
        
        logger.info("SQLite数据库表创建成功")
    except Exception as e:
        logger.error(f"初始化数据库失败: {e}")
        raise

def get_db():
    """获取数据库会话的依赖"""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def close_db():
    """关闭数据库连接"""
    logger.info("数据库连接已关闭")
'''
    
    # 备份原始文件
    original_db_file = Path("backend/app/core/database.py")
    backup_file = Path("backend/app/core/database_async.py.backup")
    
    if original_db_file.exists() and not backup_file.exists():
        original_db_file.rename(backup_file)
        print("   📁 原始异步数据库配置已备份")
    
    # 写入新的同步配置
    with open("backend/app/core/database.py", 'w', encoding='utf-8') as f:
        f.write(db_config)
    
    print("✅ SQLite数据库配置已创建")

def start_api_server():
    """启动API服务器"""
    print("🚀 启动FastAPI开发服务器...")
    print("   访问地址: http://localhost:8000")
    print("   API文档: http://localhost:8000/docs")
    print("   按 Ctrl+C 停止服务器")
    print("-" * 50)
    
    try:
        # 切换到backend目录并启动服务器
        os.chdir("backend")
        subprocess.run([
            sys.executable, "-m", "uvicorn", 
            "app.main:app", 
            "--reload", 
            "--host", "0.0.0.0", 
            "--port", "8000"
        ])
    except KeyboardInterrupt:
        print("\n\n✅ 服务器已停止")
    except Exception as e:
        print(f"\n❌ 启动服务器失败: {e}")

def main():
    """主函数"""
    print("🚀 Time-Travelling Visualization - 本地开发模式")
    print("=" * 60)
    
    # 检查依赖
    if not check_python_packages():
        print("\n❌ 请先安装必需的Python包")
        return 1
    
    # 创建配置
    create_minimal_config()
    
    # 配置数据库
    update_database_config()
    
    print("\n✅ 本地开发环境准备完成！")
    print("\n📋 功能说明:")
    print("  • 使用SQLite数据库（无需PostgreSQL）")
    print("  • 禁用Redis相关功能（任务队列等）")
    print("  • 基础API功能可用")
    print("  • 文件上传功能可用")
    print("  • 实时训练功能受限（无Celery）")
    
    print("\n🚀 启动开发服务器...")
    start_api_server()
    
    return 0

if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⚠️ 启动被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ 启动过程中发生异常: {e}")
        sys.exit(1)