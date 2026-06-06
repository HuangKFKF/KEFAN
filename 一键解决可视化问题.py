#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
一键解决可视化问题
方案：直接使用路径访问，不依赖任务ID
"""

import requests
from pathlib import Path

BASE_URL = "http://localhost:8001"
FRONTEND_URL = "http://localhost:3001"

def test_direct_path_access():
    """测试直接路径访问"""
    training_path = Path("training_dynamic").absolute()
    
    print("测试直接路径访问API...\n")
    
    # 尝试不同的API端点
    endpoints = [
        f"/api/v1/visualization/data?path={training_path}&epoch=1",
        f"/api/v1/datasets/visualization?path={training_path}&epoch=1",
    ]
    
    for endpoint in endpoints:
        try:
            url = f"{BASE_URL}{endpoint}"
            print(f"尝试: {url}")
            response = requests.get(url)
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ 成功！数据点数: {len(data.get('embeddings', []))}")
                return endpoint
            else:
                print(f"失败: {response.text[:100]}")
        except Exception as e:
            print(f"错误: {e}")
        print()
    
    return None

def provide_solution():
    """提供解决方案"""
    training_path = Path("training_dynamic").absolute()
    
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                          可视化访问方案                                        ║
╚══════════════════════════════════════════════════════════════════════════════╝

当前问题：训练任务状态为"running"，API拒绝返回可视化数据

解决方案有3个：

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
方案1：使用上传功能（推荐，最简单）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. 打开前端: http://localhost:3001
2. 进入"上传"页面
3. 点击"选择文件夹"或拖拽文件夹
4. 选择: D:\\training-visualizer-main\\training_dynamic
5. 上传完成后，在"可视化"页面就能看到数据了

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
方案2：直接输入路径（如果前端支持）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. 打开前端: http://localhost:3001
2. 进入"可视化"页面
3. 如果有路径输入框，输入: {training_path}
4. 选择 Epoch 1, 2, 或 3
5. 点击"加载"或"查看"

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
方案3：查看生成的PNG图片（最快）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

训练已经生成了可视化图片，可以直接查看：

📁 位置: {training_path}\\Proxy\\

包含的图片:
  - cifar10_1_DVI_2026-02-24-05_10_15.png
  - cifar10_1_DVI_2026-02-25-14_59_55.png (刚刚训练生成的)

用任何图片查看器打开即可看到可视化效果！

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

💡 推荐顺序：
   1. 先查看PNG图片（最快，立即可见）
   2. 然后使用上传功能（完整交互体验）
   3. 如果需要更多功能，使用路径输入

    """)

def main():
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                      一键解决可视化问题                                        ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """)
    
    # 测试API
    # endpoint = test_direct_path_access()
    
    # 提供解决方案
    provide_solution()

if __name__ == "__main__":
    main()
