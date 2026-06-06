@echo off
chcp 65001 >nul
echo ========================================
echo 一键修复数据库 Schema
echo ========================================
echo.
echo 此脚本将：
echo 1. 停止后端服务
echo 2. 运行数据库迁移（添加 task_type 列）
echo 3. 提示重启服务
echo.
echo 按任意键继续，或 Ctrl+C 取消...
pause >nul
echo.

REM 步骤 1: 停止后端服务
echo [步骤 1/3] 停止后端服务...
echo.

for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo 找到后端进程 PID: %%a
    taskkill /F /PID %%a >nul 2>&1
    if errorlevel 1 (
        echo ⚠️  无法终止进程，可能需要手动停止
    ) else (
        echo ✅ 后端服务已停止
    )
)

echo.
echo 等待 2 秒...
timeout /t 2 /nobreak >nul
echo.

REM 步骤 2: 运行迁移脚本
echo [步骤 2/3] 运行数据库迁移...
echo.

cd web-timevis\backend
python migrate_add_task_type.py

if errorlevel 1 (
    echo.
    echo ❌ 迁移失败！
    echo.
    echo 可能的原因：
    echo 1. Python 未安装或不在 PATH 中
    echo 2. 数据库文件仍被占用
    echo 3. 数据库文件损坏
    echo.
    echo 请尝试：
    echo 1. 手动停止所有 Python 进程
    echo 2. 重启电脑
    echo 3. 使用"重建数据库.bat"重新创建数据库
    echo.
    cd ..\..
    pause
    exit /b 1
)

cd ..\..
echo.

REM 步骤 3: 提示重启
echo [步骤 3/3] 迁移完成
echo.
echo ========================================
echo ✅ 数据库修复成功！
echo ========================================
echo.
echo 下一步：
echo 1. 运行 "一键启动.bat" 重启服务
echo 2. 刷新浏览器页面（Ctrl+F5）
echo 3. 测试训练功能
echo.
pause
