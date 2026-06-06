#!/usr/bin/env python3
"""
DeepDebugger 集成测试 - 主测试脚本
运行所有集成测试并生成报告
"""

import subprocess
import sys
import time
from datetime import datetime

class Colors:
    """终端颜色"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'

def print_header(msg: str):
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.CYAN}{msg:^80}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.END}\n")

def print_success(msg: str):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg: str):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_info(msg: str):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.END}")

def run_test_script(script_name: str, description: str) -> bool:
    """运行单个测试脚本"""
    print_header(description)
    print_info(f"运行测试脚本: {script_name}")
    
    start_time = time.time()
    
    try:
        result = subprocess.run(
            [sys.executable, script_name],
            capture_output=True,
            text=True,
            timeout=120  # 2 分钟超时
        )
        
        elapsed_time = time.time() - start_time
        
        # 显示输出
        if result.stdout:
            print(result.stdout)
        
        if result.stderr:
            print(f"{Colors.YELLOW}警告/错误输出:{Colors.END}")
            print(result.stderr)
        
        # 检查返回码
        if result.returncode == 0:
            print_success(f"测试通过 (耗时: {elapsed_time:.2f}s)")
            return True
        else:
            print_error(f"测试失败 (返回码: {result.returncode}, 耗时: {elapsed_time:.2f}s)")
            return False
            
    except subprocess.TimeoutExpired:
        print_error(f"测试超时 (> 120s)")
        return False
    except Exception as e:
        print_error(f"测试执行失败: {str(e)}")
        return False

def main():
    """主测试流程"""
    print_header("DeepDebugger 集成测试套件")
    print_info(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 测试列表
    tests = [
        ("test-integration-recommendation.py", "推荐流程集成测试"),
        ("test-integration-feedback.py", "反馈流程集成测试"),
        ("test-integration-anomaly.py", "异常检测流程集成测试"),
    ]
    
    results = {}
    total_start_time = time.time()
    
    # 运行所有测试
    for script, description in tests:
        success = run_test_script(script, description)
        results[description] = success
        
        # 测试之间暂停 2 秒
        if script != tests[-1][0]:
            time.sleep(2)
    
    total_elapsed_time = time.time() - total_start_time
    
    # 生成测试报告
    print_header("测试报告")
    
    passed = sum(1 for v in results.values() if v)
    failed = len(results) - passed
    
    print(f"总测试数: {len(results)}")
    print(f"通过: {Colors.GREEN}{passed}{Colors.END}")
    print(f"失败: {Colors.RED}{failed}{Colors.END}")
    print(f"总耗时: {total_elapsed_time:.2f}s")
    print()
    
    # 详细结果
    print("详细结果:")
    for test_name, success in results.items():
        status = f"{Colors.GREEN}✓ PASS{Colors.END}" if success else f"{Colors.RED}✗ FAIL{Colors.END}"
        print(f"  {status} - {test_name}")
    
    print()
    print_info(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 返回退出码
    if failed > 0:
        print_error(f"\n{failed} 个测试失败")
        sys.exit(1)
    else:
        print_success("\n所有测试通过！")
        sys.exit(0)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print_error("\n\n测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print_error(f"\n\n测试执行出错: {str(e)}")
        sys.exit(1)
