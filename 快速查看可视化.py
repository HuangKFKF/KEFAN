#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速查看训练可视化
通过API直接访问训练数据
"""

import requests
import json
from pathlib import Path

BASE_URL = "http://localhost:8001"
FRONTEND_URL = "http://localhost:3001"

def check_backend():
    """检查后端是否运行"""
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=2)
        return response.status_code == 200
    except:
        return False

def get_training_tasks():
    """获取训练任务列表"""
    try:
        response = requests.get(f"{BASE_URL}/api/v1/training/")
        if response.status_code == 200:
            data = response.json()
            return data.get("tasks", [])
        return []
    except Exception as e:
        print(f"获取任务列表失败: {e}")
        return []

def create_training_task():
    """创建训练任务以访问数据"""
    training_path = Path("training_dynamic").absolute()
    
    payload = {
        "dataset_path": str(training_path),
        "training_mode": "proxy",
        "config": {
            "epochs": 1,
            "training_mode": "proxy"
        }
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/v1/training/start",
            json=payload
        )
        
        if response.status_code == 200:
            result = response.json()
            return result.get("task_id")
        else:
            print(f"创建任务失败: {response.status_code}")
            print(f"响应: {response.text}")
            return None
    except Exception as e:
        print(f"创建任务出错: {e}")
        return None

def main():
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                          快速查看训练可视化                                    ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    # 检查后端
    print("检查后端服务...")
    if not check_backend():
        print("❌ 后端服务未运行")
        print("\n请先启动后端:")
        print("  cd web-timevis/backend")
        print("  python -m uvicorn app.main:app --reload --port 8001")
        return
    
    print("✅ 后端服务正常\n")
    
    # 检查现有任务
    print("检查训练任务...")
    tasks = get_training_tasks()
    
    if tasks:
        print(f"✅ 找到 {len(tasks)} 个训练任务\n")
        for i, task in enumerate(tasks, 1):
            task_id = task.get("task_id", "")
            status = task.get("status", "")
            mode = task.get("mode", "")
            print(f"{i}. 任务ID: {task_id[:8]}...")
            print(f"   状态: {status}")
            print(f"   模式: {mode}")
            print(f"   访问: {FRONTEND_URL}/visualization?task={task_id}")
            print()
        
        # 使用第一个任务
        first_task = tasks[0]
        task_id = first_task.get("task_id")
        
        print("="*80)
        print("\n🎯 推荐访问地址:")
        print(f"\n   {FRONTEND_URL}/visualization?task={task_id}")
        print("\n或者在前端界面:")
        print("   1. 进入'可视化'页面")
        print("   2. 从任务列表选择一个任务")
        print("   3. 查看可视化结果")
        print("\n" + "="*80)
        
    else:
        print("⚠️  没有找到训练任务\n")
        print("正在创建新任务...")
        
        task_id = create_training_task()
        
        if task_id:
            print(f"\n✅ 任务创建成功！")
            print(f"   任务ID: {task_id}")
            print("\n" + "="*80)
            print("\n🎯 访问地址:")
            print(f"\n   {FRONTEND_URL}/visualization?task={task_id}")
            print("\n或者在前端界面:")
            print("   1. 进入'训练'页面")
            print("   2. 查看任务列表")
            print("   3. 点击'详情'或'查看'按钮")
            print("\n" + "="*80)
        else:
            print("\n❌ 创建任务失败")
            print("\n你也可以直接在前端:")
            print("   1. 进入'上传'页面")
            print("   2. 上传 training_dynamic 文件夹")
            print("   3. 然后在'可视化'页面查看")

if __name__ == "__main__":
    main()
