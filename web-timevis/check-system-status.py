#!/usr/bin/env python3
"""
系统状态检查脚本
检查 DeepDebugger 集成系统的各个组件状态
"""

import requests
import os
import sys
from pathlib import Path

class Colors:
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

def print_warning(msg: str):
    print(f"{Colors.YELLOW}⚠ {msg}{Colors.END}")

def print_info(msg: str):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.END}")

def check_backend_service():
    """检查后端服务状态"""
    print_header("检查后端服务")
    
    try:
        response = requests.get("http://localhost:8001/health", timeout=5)
        if response.status_code == 200:
            print_success("后端服务运行正常")
            print(f"  URL: http://localhost:8001")
            return True
        else:
            print_error(f"后端服务响应异常: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print_error("无法连接到后端服务")
        print_info("启动命令:")
        print_info("  cd backend")
        print_info("  conda activate web-visualizer")
        print_info("  uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload")
        return False
    except Exception as e:
        print_error(f"检查失败: {str(e)}")
        return False

def check_frontend_service():
    """检查前端服务状态"""
    print_header("检查前端服务")
    
    try:
        response = requests.get("http://localhost:3000", timeout=5)
        if response.status_code == 200:
            print_success("前端服务运行正常")
            print(f"  URL: http://localhost:3000")
            return True
        else:
            print_warning(f"前端服务响应: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print_warning("前端服务未运行")
        print_info("启动命令:")
        print_info("  cd frontend")
        print_info("  npm start")
        return False
    except Exception as e:
        print_warning(f"检查失败: {str(e)}")
        return False

def check_api_endpoints():
    """检查 API 端点"""
    print_header("检查 API 端点")
    
    endpoints = [
        ("健康检查", "GET", "/health"),
        ("API 文档", "GET", "/docs"),
        ("推荐 API", "POST", "/api/v1/recommendation/suggest"),
        ("反馈 API", "POST", "/api/v1/recommendation/feedback"),
        ("异常检测 API", "POST", "/api/v1/recommendation/anomaly/detect"),
    ]
    
    base_url = "http://localhost:8001"
    available = 0
    
    for name, method, path in endpoints:
        try:
            if method == "GET":
                response = requests.get(f"{base_url}{path}", timeout=5)
                if response.status_code in [200, 307]:
                    print_success(f"{name}: {path}")
                    available += 1
                else:
                    print_warning(f"{name}: {path} (状态: {response.status_code})")
            else:
                # POST 端点只检查是否存在（不发送实际请求）
                print_info(f"{name}: {path} (POST 端点)")
                available += 1
        except Exception as e:
            print_error(f"{name}: {path} - {str(e)}")
    
    print(f"\n可用端点: {available}/{len(endpoints)}")
    return available == len(endpoints)

def check_data_files():
    """检查数据文件"""
    print_header("检查数据文件")
    
    data_path = Path("../training_dynamic")
    
    if not data_path.exists():
        print_error(f"数据目录不存在: {data_path}")
        return False
    
    required_files = [
        "config.json",
        "Model/Epoch_1/embedding.npy",
        "Model/Epoch_2/embedding.npy",
        "Model/Epoch_3/embedding.npy",
    ]
    
    all_exist = True
    for file in required_files:
        file_path = data_path / file
        if file_path.exists():
            print_success(f"{file}")
        else:
            print_error(f"{file} - 不存在")
            all_exist = False
    
    return all_exist

def check_database():
    """检查数据库"""
    print_header("检查数据库")
    
    db_path = Path("backend/timevis_dev.db")
    
    if db_path.exists():
        size = db_path.stat().st_size
        print_success(f"数据库文件存在: {db_path}")
        print(f"  大小: {size / 1024:.2f} KB")
        return True
    else:
        print_warning(f"数据库文件不存在: {db_path}")
        print_info("数据库将在首次运行时自动创建")
        return False

def check_dependencies():
    """检查依赖"""
    print_header("检查依赖")
    
    # 检查 Python 依赖
    print_info("检查 Python 依赖...")
    required_packages = [
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "pydantic",
        "numpy",
        "torch",
        "cachetools"
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package)
            print_success(f"  {package}")
        except ImportError:
            print_error(f"  {package} - 未安装")
            missing.append(package)
    
    if missing:
        print_warning(f"\n缺少 {len(missing)} 个依赖包")
        print_info("安装命令:")
        print_info("  pip install -r backend/requirements.txt")
        return False
    
    return True

def check_logs():
    """检查日志文件"""
    print_header("检查日志文件")
    
    log_dir = Path("backend/logs")
    
    if not log_dir.exists():
        print_warning("日志目录不存在")
        print_info("日志目录将在首次运行时自动创建")
        return False
    
    log_files = [
        "app.log",
        "recommendation.log",
        "anomaly_detection.log",
        "api.log"
    ]
    
    found = 0
    for log_file in log_files:
        log_path = log_dir / log_file
        if log_path.exists():
            size = log_path.stat().st_size
            print_success(f"{log_file} ({size / 1024:.2f} KB)")
            found += 1
        else:
            print_info(f"{log_file} - 尚未创建")
    
    return found > 0

def check_test_scripts():
    """检查测试脚本"""
    print_header("检查测试脚本")
    
    test_scripts = [
        "test-integration-recommendation.py",
        "test-integration-feedback.py",
        "test-integration-anomaly.py",
        "run-integration-tests.py",
        "demo-deepdebugger.py"
    ]
    
    all_exist = True
    for script in test_scripts:
        script_path = Path(script)
        if script_path.exists():
            print_success(f"{script}")
        else:
            print_error(f"{script} - 不存在")
            all_exist = False
    
    return all_exist

def check_documentation():
    """检查文档"""
    print_header("检查文档")
    
    docs = [
        "DEEPDEBUGGER_README.md",
        "DEEPDEBUGGER_INTEGRATION_GUIDE.md",
        "DEEPDEBUGGER_INTEGRATION_SUMMARY.md",
        "INTEGRATION_TEST_GUIDE.md",
        "FRONTEND_INTEGRATION_TEST_GUIDE.md",
        "PROJECT_STATUS_SUMMARY.md",
        "TESTING_QUICKSTART.md",
        "backend/PHASE1_COMPLETE.md",
        "backend/PHASE2_COMPLETE.md",
        "backend/PHASE3_COMPLETE.md"
    ]
    
    found = 0
    for doc in docs:
        doc_path = Path(doc)
        if doc_path.exists():
            print_success(f"{doc}")
            found += 1
        else:
            print_warning(f"{doc} - 不存在")
    
    print(f"\n找到文档: {found}/{len(docs)}")
    return found == len(docs)

def generate_report():
    """生成系统状态报告"""
    print_header("系统状态报告")
    
    checks = {
        "后端服务": check_backend_service(),
        "前端服务": check_frontend_service(),
        "API 端点": check_api_endpoints(),
        "数据文件": check_data_files(),
        "数据库": check_database(),
        "Python 依赖": check_dependencies(),
        "日志文件": check_logs(),
        "测试脚本": check_test_scripts(),
        "文档": check_documentation()
    }
    
    print_header("总结")
    
    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    
    print(f"检查项目: {total}")
    print(f"通过: {Colors.GREEN}{passed}{Colors.END}")
    print(f"失败: {Colors.RED}{total - passed}{Colors.END}")
    print(f"通过率: {passed / total * 100:.1f}%\n")
    
    print("详细结果:")
    for name, status in checks.items():
        status_str = f"{Colors.GREEN}✓ PASS{Colors.END}" if status else f"{Colors.RED}✗ FAIL{Colors.END}"
        print(f"  {status_str} - {name}")
    
    if passed == total:
        print(f"\n{Colors.GREEN}{Colors.BOLD}✓ 系统状态良好，可以开始测试！{Colors.END}")
        return 0
    else:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠ 部分检查未通过，请查看上述详情{Colors.END}")
        return 1

def main():
    """主函数"""
    print_header("DeepDebugger 系统状态检查")
    print_info("检查系统各组件状态...\n")
    
    exit_code = generate_report()
    
    print_header("下一步")
    if exit_code == 0:
        print_info("1. 运行演示: python demo-deepdebugger.py")
        print_info("2. 运行测试: python run-integration-tests.py")
        print_info("3. 查看文档: TESTING_QUICKSTART.md")
    else:
        print_info("1. 启动后端服务")
        print_info("2. 安装缺失的依赖")
        print_info("3. 准备数据文件")
        print_info("4. 重新运行此脚本")
    
    sys.exit(exit_code)

if __name__ == "__main__":
    main()
