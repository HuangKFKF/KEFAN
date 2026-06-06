@echo off
chcp 65001 >nul
echo ========================================
echo 重启前端服务以查看布局更改
echo ========================================
echo.

echo 1. 停止当前运行的前端服务...
echo    请手动按 Ctrl+C 停止正在运行的 npm start
echo.
pause

echo.
echo 2. 清理缓存并重新启动...
cd web-timevis\frontend

echo 清理 node_modules/.cache...
if exist node_modules\.cache (
    rmdir /s /q node_modules\.cache
    echo 缓存已清理
) else (
    echo 没有找到缓存目录
)

echo.
echo 3. 重新启动前端服务...
echo.
start cmd /k "npm start"

echo.
echo ========================================
echo 前端服务正在启动...
echo 请等待编译完成后在浏览器中访问：
echo http://localhost:3000
echo ========================================
echo.
echo 主要更改：
echo - DeepDebugger 控制面板移到左上角（浮动）
echo - Recommended Samples 在右侧面板
echo - 鼠标悬停样本点时显示详情提示框
echo - Reset 按钮在右上角
echo ========================================
pause
