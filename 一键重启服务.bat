@echo off
chcp 65001 >nul
echo ╔══════════════════════════════════════════════════════════════════════════════╗
echo ║                          一键重启前后端服务                                    ║
echo ╚══════════════════════════════════════════════════════════════════════════════╝
echo.

echo [1/3] 停止旧的服务进程...
echo.

REM 停止占用8001端口的进程（后端）
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8001" ^| findstr "LISTENING"') do (
    echo 停止后端进程 %%a
    taskkill /PID %%a /F >nul 2>&1
)

REM 停止占用3000-3002端口的进程（前端）
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3000" ^| findstr "LISTENING"') do (
    echo 停止前端进程 %%a
    taskkill /PID %%a /F >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3001" ^| findstr "LISTENING"') do (
    echo 停止前端进程 %%a
    taskkill /PID %%a /F >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3002" ^| findstr "LISTENING"') do (
    echo 停止前端进程 %%a
    taskkill /PID %%a /F >nul 2>&1
)

timeout /t 2 /nobreak >nul
echo ✅ 旧进程已停止
echo.

echo [2/3] 启动后端服务（端口8001）...
start "后端服务 - 端口8001" cmd /k "cd web-timevis\backend && python -m uvicorn app.main:app --reload --port 8001"
timeout /t 3 /nobreak >nul
echo ✅ 后端服务已启动
echo.

echo [3/3] 启动前端服务...
start "前端服务" cmd /k "cd web-timevis\frontend && set PORT=3001 && npm start"
timeout /t 3 /nobreak >nul
echo ✅ 前端服务已启动
echo.

echo ════════════════════════════════════════════════════════════════════════════════
echo.
echo 🎉 服务启动完成！
echo.
echo 等待10秒让服务完全启动...
timeout /t 10 /nobreak
echo.
echo 📱 访问地址:
echo    前端: http://localhost:3001
echo    后端API: http://localhost:8001/docs
echo.
echo 💡 提示:
echo    - 前端和后端在独立窗口运行
echo    - 关闭对应窗口即可停止服务
echo    - 如果端口被占用，请手动停止占用进程
echo.
echo ════════════════════════════════════════════════════════════════════════════════
echo.
pause
