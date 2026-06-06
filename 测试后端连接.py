"""
测试后端连接
"""
import requests

BASE_URL = "http://localhost:8001"

print("测试后端连接...")
print(f"URL: {BASE_URL}")

try:
    response = requests.get(f"{BASE_URL}/", timeout=5)
    print(f"✅ 后端正常运行！状态码: {response.status_code}")
    print(f"响应: {response.text[:200]}")
except Exception as e:
    print(f"❌ 后端连接失败: {e}")

print("\n测试 API 文档...")
try:
    response = requests.get(f"{BASE_URL}/docs", timeout=5)
    print(f"✅ API 文档可访问！状态码: {response.status_code}")
except Exception as e:
    print(f"❌ API 文档访问失败: {e}")

print("\n测试健康检查...")
try:
    response = requests.get(f"{BASE_URL}/health", timeout=5)
    print(f"✅ 健康检查通过！状态码: {response.status_code}")
    print(f"响应: {response.json()}")
except Exception as e:
    print(f"❌ 健康检查失败: {e}")
