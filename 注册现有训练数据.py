#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
将现有的训练数据注册到系统中
"""

import requests
import json
from pathlib import Path

BASE_URL = "http://localhost:8001"

def register_existing_training():
    """注册现有的training_dynamic数据"""
    
    training_path = Path("training_dynamic").absolute()
    
    print("正在注册现有训练数据...")
    print(f"训练路径: {training_path}")
    
    # 创建训练任务
    payload = {
        "dataset_path": str(training_path),
        "training_mode": "proxy",
        "config": {
            "epochs": 3,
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
            task_id = result.get("task_id")
            print(f"\n✅ 训练数据注册成功！")
            print(f"   任务ID: {task_id}")
            print(f"\n📱 访问可视化:")
            print(f"   http://localhost:3001/visualization?task={task_id}")
            print(f"\n🔍 测试API:")
            print(f"   curl http://localhost:8001/api/v1/visualization/{task_id}/epoch/1")
            return task_id
        else:
            print(f"\n❌ 注册失败: {response.status_code}")
            print(f"   响应: {response.text}")
            return None
            
    except Exception as e:
        print(f"\n❌ 注册出错: {e}")
        return None

if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                        注册现有训练数据到系统                                  ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    task_id = register_existing_training()
    
    if task_id:
        print("\n" + "="*80)
        print("✅ 完成！现在你可以:")
        print(f"   1. 访问前端: http://localhost:3001")
        print(f"   2. 在可视化页面查看 Epoch 1-3 的数据")
        print(f"   3. 测试 DeepDebugger 功能")
        print("="*80)
