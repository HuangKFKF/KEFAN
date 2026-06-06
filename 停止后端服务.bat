@echo off
chcp 65001 >nul
echo ========================================
echo 停止后端服务
echo ========================================
echo.

echo 正在查找后端进程...
echo.

REM 查找占用 8000 端口的进程
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo 找到进程 PID: %%a
    echo 正在终止进程...
    taskkill /F /PID %%a
    if errorlevel 1 (
        echo ❌ 终止失败
    ) else (
        echo ✅ 进程已终止
    )
)

echo.
echo 等待 2 秒...
timeout /t 2 /nobreak >nul

echo.
echo ========================================
echo 完成
echo ========================================
echo.
echo 现在可以删除数据库文件或运行迁移脚本了
echo.
pause
