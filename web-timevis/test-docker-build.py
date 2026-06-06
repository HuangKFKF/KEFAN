#!/usr/bin/env python3
"""
Test Docker Build Script
测试 Docker 镜像构建
"""

import subprocess
import sys
import time
from pathlib import Path

def run_command(cmd, description):
    """运行命令并显示结果"""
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
            check=True
        )
        print("✅ 成功")
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ 失败: {e}")
        if e.stdout:
            print("标准输出:")
            print(e.stdout)
        if e.stderr:
            print("错误输出:")
            print(e.stderr)
        return False

def check_docker():
    """检查 Docker 是否可用"""
    print("🔍 检查 Docker 环境...")
    
    # 检查 Docker 命令
    try:
        result = subprocess.run(
            ["docker", "--version"],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✅ Docker 已安装: {result.stdout.strip()}")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ Docker 未安装或不可用")
        print("请先安装 Docker: https://docs.docker.com/get-docker/")
        return False
    
    # 检查 Docker Compose
    try:
        result = subprocess.run(
            ["docker", "compose", "version"],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✅ Docker Compose 已安装: {result.stdout.strip()}")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ Docker Compose 未安装或不可用")
        return False
    
    # 检查 Docker 守护进程
    try:
        subprocess.run(
            ["docker", "ps"],
            capture_output=True,
            check=True
        )
        print("✅ Docker 守护进程正在运行")
    except subprocess.CalledProcessError:
        print("❌ Docker 守护进程未运行")
        print("请启动 Docker Desktop 或 Docker 服务")
        return False
    
    return True

def test_build_images():
    """测试构建 Docker 镜像"""
    print("\n" + "="*60)
    print("🏗️  开始构建 Docker 镜像")
    print("="*60)
    
    images = [
        ("Dockerfile.api", "web-timevis-api", "后端 API 服务"),
        ("Dockerfile.worker", "web-timevis-worker", "训练工作器"),
        ("Dockerfile.frontend", "web-timevis-frontend", "前端应用"),
    ]
    
    results = []
    
    for dockerfile, image_name, description in images:
        success = run_command(
            ["docker", "build", "-f", dockerfile, "-t", image_name, "."],
            f"构建 {description} ({dockerfile})"
        )
        results.append((description, success))
    
    return results

def test_docker_compose():
    """测试 Docker Compose 配置"""
    print("\n" + "="*60)
    print("🔍 验证 Docker Compose 配置")
    print("="*60)
    
    success = run_command(
        ["docker", "compose", "config"],
        "验证 docker-compose.yml 配置"
    )
    
    return success

def print_summary(build_results, compose_ok):
    """打印测试总结"""
    print("\n" + "="*60)
    print("📊 测试总结")
    print("="*60)
    
    print("\n镜像构建结果:")
    all_success = True
    for description, success in build_results:
        status = "✅ 成功" if success else "❌ 失败"
        print(f"  {status} - {description}")
        if not success:
            all_success = False
    
    print(f"\nDocker Compose 配置: {'✅ 有效' if compose_ok else '❌ 无效'}")
    
    if all_success and compose_ok:
        print("\n" + "="*60)
        print("✅ 所有测试通过！")
        print("="*60)
        print("\n下一步:")
        print("1. 启动服务: docker compose up -d")
        print("2. 查看日志: docker compose logs -f")
        print("3. 停止服务: docker compose down")
        print("4. 访问应用:")
        print("   - 前端: http://localhost:3000")
        print("   - 后端 API: http://localhost:8000")
        print("   - API 文档: http://localhost:8000/docs")
        return True
    else:
        print("\n" + "="*60)
        print("❌ 部分测试失败")
        print("="*60)
        print("\n请检查上述错误信息并修复问题")
        return False

def main():
    """主函数"""
    print("="*60)
    print("🐳 Docker 部署测试")
    print("="*60)
    
    # 切换到项目目录
    project_dir = Path(__file__).parent
    import os
    os.chdir(project_dir)
    print(f"工作目录: {project_dir}")
    
    # 检查 Docker 环境
    if not check_docker():
        sys.exit(1)
    
    # 测试构建镜像
    build_results = test_build_images()
    
    # 测试 Docker Compose 配置
    compose_ok = test_docker_compose()
    
    # 打印总结
    success = print_summary(build_results, compose_ok)
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
