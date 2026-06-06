#!/usr/bin/env python3
"""
测试环境部署脚本
Test Environment Deployment Script
"""

import subprocess
import sys
import time
import requests
from pathlib import Path
import json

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

def run_smoke_tests():
    """运行冒烟测试"""
    print("\n" + "="*60)
    print("🧪 运行冒烟测试")
    print("="*60)
    
    tests = []
    
    # 测试 1: 健康检查
    print("\n测试 1: 健康检查")
    try:
        response = requests.get("http://localhost:8001/health")
        if response.status_code == 200:
            print("✅ 健康检查通过")
            tests.append(("健康检查", True))
        else:
            print(f"❌ 健康检查失败: {response.status_code}")
            tests.append(("健康检查", False))
    except Exception as e:
        print(f"❌ 健康检查失败: {e}")
        tests.append(("健康检查", False))
    
    # 测试 2: API 文档
    print("\n测试 2: API 文档")
    try:
        response = requests.get("http://localhost:8001/docs")
        if response.status_code == 200:
            print("✅ API 文档可访问")
            tests.append(("API 文档", True))
        else:
            print(f"❌ API 文档不可访问: {response.status_code}")
            tests.append(("API 文档", False))
    except Exception as e:
        print(f"❌ API 文档不可访问: {e}")
        tests.append(("API 文档", False))
    
    # 测试 3: 数据集列表
    print("\n测试 3: 数据集列表")
    try:
        response = requests.get("http://localhost:8001/api/v1/datasets/list")
        if response.status_code == 200:
            print(f"✅ 数据集列表: {response.json()}")
            tests.append(("数据集列表", True))
        else:
            print(f"❌ 数据集列表失败: {response.status_code}")
            tests.append(("数据集列表", False))
    except Exception as e:
        print(f"❌ 数据集列表失败: {e}")
        tests.append(("数据集列表", False))
    
    # 测试 4: 训练任务列表
    print("\n测试 4: 训练任务列表")
    try:
        response = requests.get("http://localhost:8001/api/v1/training/")
        if response.status_code == 200:
            print(f"✅ 训练任务列表: {len(response.json())} 个任务")
            tests.append(("训练任务列表", True))
        else:
            print(f"❌ 训练任务列表失败: {response.status_code}")
            tests.append(("训练任务列表", False))
    except Exception as e:
        print(f"❌ 训练任务列表失败: {e}")
        tests.append(("训练任务列表", False))
    
    # 测试 5: 前端应用
    print("\n测试 5: 前端应用")
    try:
        response = requests.get("http://localhost:3002")
        if response.status_code == 200:
            print("✅ 前端应用可访问")
            tests.append(("前端应用", True))
        else:
            print(f"❌ 前端应用不可访问: {response.status_code}")
            tests.append(("前端应用", False))
    except Exception as e:
        print(f"❌ 前端应用不可访问: {e}")
        tests.append(("前端应用", False))
    
    return tests

def main():
    """主函数"""
    print("="*60)
    print("🚀 测试环境部署")
    print("="*60)
    
    # 切换到项目目录
    project_dir = Path(__file__).parent
    import os
    os.chdir(project_dir)
    print(f"工作目录: {project_dir}\n")
    
    # 步骤 1: 停止现有服务
    print("\n" + "="*60)
    print("📦 步骤 1: 停止现有测试环境")
    print("="*60)
    run_command(
        ["docker", "compose", "-f", "docker-compose.test.yml", "down", "-v"],
        "停止并删除现有容器和数据卷",
        check=False
    )
    
    # 步骤 2: 构建镜像
    print("\n" + "="*60)
    print("🏗️  步骤 2: 构建 Docker 镜像")
    print("="*60)
    if not run_command(
        ["docker", "compose", "-f", "docker-compose.test.yml", "build", "--no-cache"],
        "构建所有服务镜像"
    ):
        print("\n❌ 镜像构建失败")
        sys.exit(1)
    
    # 步骤 3: 启动服务
    print("\n" + "="*60)
    print("🚀 步骤 3: 启动测试环境")
    print("="*60)
    if not run_command(
        ["docker", "compose", "-f", "docker-compose.test.yml", "up", "-d"],
        "启动所有服务（后台模式）"
    ):
        print("\n❌ 服务启动失败")
        sys.exit(1)
    
    # 等待服务启动
    print("\n⏳ 等待服务启动...")
    time.sleep(15)
    
    # 步骤 4: 检查服务状态
    print("\n" + "="*60)
    print("📊 步骤 4: 检查服务状态")
    print("="*60)
    run_command(
        ["docker", "compose", "-f", "docker-compose.test.yml", "ps"],
        "查看服务状态"
    )
    
    # 步骤 5: 健康检查
    print("\n" + "="*60)
    print("🏥 步骤 5: 健康检查")
    print("="*60)
    
    health_checks = [
        ("http://localhost:8001/health", "后端 API", 30, 2),
        ("http://localhost:3002", "前端应用", 30, 2),
    ]
    
    all_healthy = True
    for url, name, retries, delay in health_checks:
        if not check_service_health(url, name, retries, delay):
            all_healthy = False
    
    # 步骤 6: 冒烟测试
    if all_healthy:
        test_results = run_smoke_tests()
        
        # 打印测试结果
        print("\n" + "="*60)
        print("📊 冒烟测试结果")
        print("="*60)
        
        passed = sum(1 for _, result in test_results if result)
        total = len(test_results)
        
        for test_name, result in test_results:
            status = "✅ 通过" if result else "❌ 失败"
            print(f"{status} - {test_name}")
        
        print(f"\n总计: {passed}/{total} 测试通过")
        
        if passed < total:
            all_healthy = False
    
    # 步骤 7: 显示日志
    print("\n" + "="*60)
    print("📝 步骤 7: 查看服务日志（最近 20 行）")
    print("="*60)
    run_command(
        ["docker", "compose", "-f", "docker-compose.test.yml", "logs", "--tail=20"],
        "显示服务日志",
        check=False
    )
    
    # 总结
    print("\n" + "="*60)
    print("📊 部署总结")
    print("="*60)
    
    if all_healthy:
        print("\n✅ 测试环境部署成功！")
        print("\n访问地址:")
        print("  - 前端应用: http://localhost:3002")
        print("  - 后端 API: http://localhost:8001")
        print("  - API 文档: http://localhost:8001/docs")
        print("\n常用命令:")
        print("  - 查看日志: docker compose -f docker-compose.test.yml logs -f")
        print("  - 查看状态: docker compose -f docker-compose.test.yml ps")
        print("  - 停止服务: docker compose -f docker-compose.test.yml stop")
        print("  - 删除服务: docker compose -f docker-compose.test.yml down -v")
        print("\n下一步:")
        print("  1. 运行完整的集成测试")
        print("  2. 进行性能测试")
        print("  3. 验证所有功能")
        print("  4. 准备生产环境部署")
        return 0
    else:
        print("\n❌ 测试环境部署失败或部分服务不健康")
        print("\n故障排除:")
        print("  1. 查看日志: docker compose -f docker-compose.test.yml logs -f")
        print("  2. 检查配置: docker compose -f docker-compose.test.yml config")
        print("  3. 重新构建: docker compose -f docker-compose.test.yml build --no-cache")
        print("  4. 查看文档: DOCKER_DEPLOYMENT_GUIDE.md")
        return 1

if __name__ == "__main__":
    sys.exit(main())
