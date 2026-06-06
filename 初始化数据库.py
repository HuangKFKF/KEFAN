#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
初始化数据库表
"""

import sys
sys.path.append('web-timevis/backend')

from app.core.database import engine, Base
from app.models.training_task import TrainingTask
from app.models.dataset import Dataset

print("正在初始化数据库...")

try:
    # 创建所有表
    Base.metadata.create_all(bind=engine)
    print("✅ 数据库表创建成功！")
    
    # 列出创建的表
    print("\n创建的表:")
    for table in Base.metadata.sorted_tables:
        print(f"  - {table.name}")
        
except Exception as e:
    print(f"❌ 数据库初始化失败: {e}")
