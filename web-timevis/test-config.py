#!/usr/bin/env python3
"""
测试配置加载
"""
import sys
import os

# 添加backend目录到路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from app.core.config import settings

print("🔧 配置测试")
print("=" * 40)
print(f"DEBUG: {settings.DEBUG}")
print(f"SECRET_KEY: {settings.SECRET_KEY[:10]}...")
print(f"DATABASE_URL: {settings.DATABASE_URL}")
print(f"LOG_LEVEL: {settings.LOG_LEVEL}")
print(f"UPLOAD_DIR: {settings.UPLOAD_DIR}")

if settings.DEBUG:
    print("✅ DEBUG模式已启用，API文档应该可用")
else:
    print("❌ DEBUG模式未启用，API文档不可用")