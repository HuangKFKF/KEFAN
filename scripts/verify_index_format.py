#!/usr/bin/env python3
"""
验证 index.json 格式是否正确
"""

import json
import sys
from pathlib import Path

def verify_index_file(index_path):
    """验证 index.json 格式"""
    try:
        with open(index_path, 'r') as f:
            data = json.load(f)
        
        # 检查是否是数组
        if not isinstance(data, list):
            print(f"❌ {index_path}: 错误格式（应该是数组，实际是 {type(data).__name__}）")
            print(f"   内容: {data}")
            return False
        
        # 检查是否是连续的整数序列
        if len(data) > 0:
            expected = list(range(len(data)))
            if data != expected:
                print(f"⚠️  {index_path}: 数组内容不是连续序列")
                print(f"   长度: {len(data)}, 前10个: {data[:10]}")
                return False
        
        print(f"✓ {index_path}: 格式正确（{len(data)} 个样本）")
        return True
        
    except Exception as e:
        print(f"❌ {index_path}: 读取失败 - {e}")
        return False


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python verify_index_format.py <model_dir>")
        sys.exit(1)
    
    model_dir = Path(sys.argv[1])
    
    if not model_dir.exists():
        print(f"❌ 目录不存在: {model_dir}")
        sys.exit(1)
    
    print("="*70)
    print("验证 index.json 文件格式")
    print("="*70)
    
    # 查找所有 index.json 文件
    index_files = list(model_dir.glob("Epoch_*/index.json"))
    
    if not index_files:
        print(f"⚠️  未找到任何 index.json 文件")
        sys.exit(1)
    
    print(f"找到 {len(index_files)} 个 index.json 文件\n")
    
    success = 0
    failed = 0
    
    for index_file in sorted(index_files):
        if verify_index_file(index_file):
            success += 1
        else:
            failed += 1
    
    print("\n" + "="*70)
    print(f"验证完成: ✓ {success} 个正确, ❌ {failed} 个错误")
    print("="*70)
    
    sys.exit(0 if failed == 0 else 1)
