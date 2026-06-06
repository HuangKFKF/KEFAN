@echo off
chcp 65001 >nul
title TimeVis 后端服务

echo ========================================
echo TimeVis 后端服务
echo ========================================
echo.
echo 正在启动后端...
echo 地址: http://localhost:8000
echo API文档: http://localhost:8000/docs
echo.
echo 按 Ctrl+C 停止服务
echo ========================================
echo.

set "ROOT_DIR=%~dp0"
cd /d "%ROOT_DIR%web-timevis\backend"
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

pause
