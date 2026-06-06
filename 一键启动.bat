@echo off
chcp 65001 >nul

echo ========================================
echo TimeVis 本地测试 - 一键启动
echo ========================================
echo.

echo 正在启动后端服务...
start "TimeVis 后端" cmd /k "cd /d %~dp0 & 启动后端.bat"

echo 等待后端启动...
timeout /t 5 /nobreak >nul

echo.
echo 正在启动前端服务...
start "TimeVis 前端" cmd /k "cd /d %~dp0 & 启动前端.bat"

echo 等待前端启动...
timeout /t 30 /nobreak >nul

echo.
echo 正在打开浏览器...
start http://localhost:3000

echo.
echo ========================================
echo ✅ 服务已启动！
echo ========================================
echo.
echo 📍 访问地址:
echo   前端: http://localhost:3000
echo   后端: http://localhost:8000
echo   API文档: http://localhost:8000/docs
echo.
echo 📋 测试步骤:
echo   1. 在浏览器中访问 http://localhost:3000
echo   2. 点击 "Training" 页面
echo   3. 上传 cifar10_quick_test.zip
echo   4. 点击 "Start Training"
echo   5. 等待训练完成（15-20分钟）
echo.
echo 🛑 停止服务:
echo   关闭"TimeVis 后端"和"TimeVis 前端"窗口
echo.
echo 按任意键关闭此窗口...
pause >nul
