@echo off
chcp 65001 >nul
echo ╔══════════════════════════════════════════════════════════════════════════════╗
echo ║                     训练可视化系统 - 快速启动验证                              ║
echo ╚══════════════════════════════════════════════════════════════════════════════╝
echo.

echo [1/4] 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python未安装或未添加到PATH
    pause
    exit /b 1
)
echo ✅ Python环境正常

echo.
echo [2/4] 检查Node.js环境...
node --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Node.js未安装或未添加到PATH
    pause
    exit /b 1
)
echo ✅ Node.js环境正常

echo.
echo [3/4] 启动后端服务...
echo 正在后台启动后端服务（端口8001）...
start "后端服务" cmd /k "cd web-timevis\backend && python -m uvicorn app.main:app --reload --port 8001"
timeout /t 5 /nobreak >nul
echo ✅ 后端服务已启动

echo.
echo [4/4] 启动前端服务...
echo 正在后台启动前端服务（端口3002）...
start "前端服务" cmd /k "cd web-timevis\frontend && npm start"
timeout /t 3 /nobreak >nul
echo ✅ 前端服务已启动

echo.
echo ════════════════════════════════════════════════════════════════════════════════
echo.
echo 🎉 服务启动完成！等待10秒后开始验证...
echo.
timeout /t 10 /nobreak

echo.
echo 开始运行验证脚本...
echo.
python 快速验证系统.py

echo.
echo ════════════════════════════════════════════════════════════════════════════════
echo.
echo 📱 访问地址:
echo    前端: http://localhost:3002
echo    后端API文档: http://localhost:8001/docs
echo.
echo 💡 提示:
echo    - 前端和后端服务在独立窗口运行
echo    - 关闭对应窗口即可停止服务
echo    - 可以重新运行此脚本进行验证
echo.
pause
