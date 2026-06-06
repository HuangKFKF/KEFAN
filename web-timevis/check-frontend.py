#!/usr/bin/env python3
"""
检查前端应用状态
"""
import requests
import time

def check_frontend():
    """检查前端应用是否启动"""
    print("🔍 检查前端应用状态...")
    
    for i in range(10):  # 尝试10次
        try:
            response = requests.get("http://localhost:3000", timeout=5)
            if response.status_code == 200:
                print("✅ 前端应用已启动！")
                print("🌐 访问地址: http://localhost:3000")
                return True
        except requests.exceptions.RequestException:
            pass
        
        print(f"⏳ 等待前端启动... ({i+1}/10)")
        time.sleep(3)
    
    print("❌ 前端应用启动超时")
    return False

if __name__ == "__main__":
    check_frontend()