#!/usr/bin/env python3
"""
部署和验证脚本
Deploy and Verify Script
"""

import subprocess
import sys
import time
import requests
from pathlib import Path

def run_command(cmd, description, check=True):
    """运行命令"""
    print(f"\n{'='*60}")
    print(f"🔧 {description}")
    print(f"{'='*60}")
    print(f"命令: {' '.join(cmd)}")
    print()
    
    try:
        result = subprocess.run(
            cmd,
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
    except FileNotFoundError:
        print(f"❌ 命令未找到: {cmd[0]}")
        return False

def check_service_health(url, service_name, max_retries=30, delay=2):
    """检查服务健康状态"""
    print(f"\n🔍 检查 {service_name} 健康状态...")
    print(f"URL: {url}")
    
    for i in range(max_retries):
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                print(f"✅ {service_name} 健康检查通过")
                return True
            else:
                print(f"⚠️  尝试 {i+1}/{max_retries}: 状态码 {response.status_code}")
        except requests.exceptions.RequestException as e:
            print(f"⚠️  尝试 {i+1}/{max_retries}: {e}")
        
        if i < max_retries - 1:
            time.sleep(delay)
    
    print(f"❌ {service_name} 健康检查失败")
    return False

def main():
    """主函数"""
    print("="*60)
    print("🚀 Docker 部署和验证")
    print("="*60)
    
    # 切换到项目目录
    project_dir = Path(__file__).parent
    import os
    os.chdir(project_dir)
    print(f"工作目录: {project_dir}\n")
    
    # 步骤 1: 停止现有服务
    print("\n" + "="*60)
    print("📦 步骤 1: 停止现有服务")
    print("="*60)
    run_command(
        ["docker", "compose", "down"],
        "停止并删除现有容器",
        check=False
    )
    
    # 步骤 2: 构建镜像
    print("\n" + "="*60)
    print("🏗️  步骤 2: 构建 Docker 镜像")
    print("="*60)
    if not run_command(
        ["docker", "compose", "build", "--no-cache"],
        "构建所有服务镜像"
    ):
        print("\n❌ 镜像构建失败")
        sys.exit(1)
    
    # 步骤 3: 启动服务
    print("\n" + "="*60)
    print("🚀 步骤 3: 启动服务")
    print("="*60)
    if not run_command(
        ["docker", "compose", "up", "-d"],
        "启动所有服务（后台模式）"
    ):
        print("\n❌ 服务启动失败")
        sys.exit(1)
    
    # 等待服务启动
    print("\n⏳ 等待服务启动...")
    time.sleep(10)
    
    # 步骤 4: 检查服务状态
    print("\n" + "="*60)
    print("📊 步骤 4: 检查服务状态")
    print("="*60)
    run_command(
        ["docker", "compose", "ps"],
        "查看服务状态"
    )
    
    # 步骤 5: 健康检查
    print("\n" + "="*60)
    print("🏥 步骤 5: 健康检查")
    print("="*60)
    
    health_checks = [
        ("http://localhost:8000/health", "后端 API", 30, 2),
        ("http://localhost:3000", "前端应用", 30, 2),
    ]
    
    all_healthy = True
    for url, name, retries, delay in health_checks:
        if not check_service_health(url, name, retries, delay):
            all_healthy = False
    
    # 步骤 6: 测试 API 端点
    if all_healthy:
        print("\n" + "="*60)
        print("🧪 步骤 6: 测试 API 端点")
        print("="*60)
        
        try:
            # 测试健康检查
            response = requests.get("http://localhost:8000/health")
            print(f"✅ 健康检查: {response.json()}")
            
            # 测试 API 文档
            response = requests.get("http://localhost:8000/docs")
            if response.status_code == 200:
                print("✅ API 文档可访问")
            
            # 测试数据集列表
            response = requests.get("http://localhost:8000/api/v1/datasets/list")
            print(f"✅ 数据集列表: {response.json()}")
            
        except Exception as e:
            print(f"⚠️  API 测试出现错误: {e}")
            all_healthy = False
    
    # 步骤 7: 显示日志
    print("\n" + "="*60)
    print("📝 步骤 7: 查看服务日志（最近 20 行）")
    print("="*60)
    run_command(
        ["docker", "compose", "logs", "--tail=20"],
        "显示服务日志",
        check=False
    )
    
    # 总结
    print("\n" + "="*60)
    print("📊 部署总结")
    print("="*60)
    
    if all_healthy:
        print("\n✅ 部署成功！所有服务正常运行")
        print("\n访问地址:")
        print("  - 前端应用: http://localhost:3000")
        print("  - 后端 API: http://localhost:8000")
        print("  - API 文档: http://localhost:8000/docs")
        print("\n常用命令:")
        print("  - 查看日志: docker compose logs -f")
        print("  - 查看状态: docker compose ps")
        print("  - 停止服务: docker compose stop")
        print("  - 重启服务: docker compose restart")
        print("  - 删除服务: docker compose down")
        return 0
    else:
        print("\n❌ 部署失败或部分服务不健康")
        print("\n故障排除:")
        print("  1. 查看日志: docker compose logs -f")
        print("  2. 检查配置: docker compose config")
        print("  3. 重新构建: docker compose build --no-cache")
        print("  4. 查看文档: DOCKER_DEPLOYMENT_GUIDE.md")
        return 1

if __name__ == "__main__":
    sys.exit(main())
