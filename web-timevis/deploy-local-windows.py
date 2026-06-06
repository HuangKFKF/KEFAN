#!/usr/bin/env python3
"""
Windows 本地部署脚本（不使用 Docker）
Local Deployment Script for Windows (without Docker)
"""

import subprocess
import sys
import time
import os
from pathlib import Path

def run_command(cmd, description, cwd=None, check=True):
    """运行命令"""
    print(f"\n{'='*60}")
    print(f"🔧 {description}")
    print(f"{'='*60}")
    print(f"命令: {cmd}")
    print()
    
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=check
        )
        if result.returncode == 0:
            print("✅ 成功")
            if result.stdout:
                print(result.stdout)
            return True
        else:
            print(f"❌ 失败 (返回码: {result.returncode})")
            if result.stderr:
                print(result.stderr)
            return False
    except subprocess.CalledProcessError as e:
        print(f"❌ 失败: {e}")
        if e.stderr:
            print(e.stderr)
        return False

def check_python():
    """检查 Python 环境"""
    print("🔍 检查 Python 环境...")
    try:
        result = subprocess.run(
            ["python", "--version"],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✅ Python 已安装: {result.stdout.strip()}")
        return True
    except:
        print("❌ Python 未安装")
        return False

def check_node():
    """检查 Node.js 环境"""
    print("\n🔍 检查 Node.js 环境...")
    try:
        result = subprocess.run(
            ["node", "--version"],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✅ Node.js 已安装: {result.stdout.strip()}")
        return True
    except:
        print("❌ Node.js 未安装")
        return False

def main():
    """主函数"""
    print("="*60)
    print("🚀 Windows 本地部署（不使用 Docker）")
    print("="*60)
    
    # 切换到项目目录
    project_dir = Path(__file__).parent
    os.chdir(project_dir)
    print(f"工作目录: {project_dir}\n")
    
    # 检查环境
    if not check_python():
        print("\n请先安装 Python 3.8+")
        sys.exit(1)
    
    if not check_node():
        print("\n请先安装 Node.js 16+")
        sys.exit(1)
    
    # 步骤 1: 安装后端依赖
    print("\n" + "="*60)
    print("📦 步骤 1: 安装后端依赖")
    print("="*60)
    
    backend_dir = project_dir / "backend"
    if not run_command(
        "pip install -r requirements.txt",
        "安装 Python 依赖",
        cwd=backend_dir
    ):
        print("\n⚠️  后端依赖安装失败，但继续...")
    
    # 步骤 2: 安装前端依赖
    print("\n" + "="*60)
    print("📦 步骤 2: 安装前端依赖")
    print("="*60)
    
    frontend_dir = project_dir / "frontend"
    if not run_command(
        "npm install --legacy-peer-deps",
        "安装 Node.js 依赖",
        cwd=frontend_dir
    ):
        print("\n⚠️  前端依赖安装失败，但继续...")
    
    # 步骤 3: 创建必要的目录
    print("\n" + "="*60)
    print("📁 步骤 3: 创建必要的目录")
    print("="*60)
    
    dirs = ["uploads", "models", "logs", "data"]
    for dir_name in dirs:
        dir_path = project_dir / dir_name
        dir_path.mkdir(exist_ok=True)
        print(f"✅ 创建目录: {dir_name}")
    
    # 步骤 4: 检查数据库
    print("\n" + "="*60)
    print("🗄️  步骤 4: 检查数据库")
    print("="*60)
    
    db_file = backend_dir / "timevis_dev.db"
    if db_file.exists():
        print(f"✅ 数据库文件存在: {db_file}")
    else:
        print(f"⚠️  数据库文件不存在，将在首次运行时创建")
    
    # 步骤 5: 显示启动命令
    print("\n" + "="*60)
    print("🚀 步骤 5: 启动服务")
    print("="*60)
    
    print("\n现在可以启动服务了！")
    print("\n方法 1: 使用一键启动脚本（推荐）")
    print("  python start-full-dev.py")
    
    print("\n方法 2: 分别启动")
    print("  # 终端 1 - 启动后端")
    print("  cd backend")
    print("  python -m uvicorn app.main:app --reload --port 8001")
    print()
    print("  # 终端 2 - 启动前端")
    print("  cd frontend")
    print("  npm start")
    
    print("\n访问地址:")
    print("  - 前端应用: http://localhost:3000")
    print("  - 后端 API: http://localhost:8001")
    print("  - API 文档: http://localhost:8001/docs")
    
    print("\n" + "="*60)
    print("✅ 本地部署准备完成")
    print("="*60)
    
    # 询问是否立即启动
    print("\n是否立即启动服务？(y/n): ", end="")
    try:
        choice = input().strip().lower()
        if choice == 'y':
            print("\n启动服务...")
            run_command(
                "python start-full-dev.py",
                "启动完整开发环境",
                cwd=project_dir,
                check=False
            )
    except:
        pass
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
