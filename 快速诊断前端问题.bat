@echo off
chcp 65001 >nul
echo ========================================
echo 前端问题快速诊断
echo ========================================
echo.

echo 1. 检查文件是否存在...
echo.

set "FRONTEND_DIR=web-timevis\frontend\src"

if exist "%FRONTEND_DIR%\pages\RecommendationPage.tsx" (
    echo ✓ RecommendationPage.tsx 存在
) else (
    echo ✗ RecommendationPage.tsx 不存在
)

if exist "%FRONTEND_DIR%\pages\RecommendationPage.css" (
    echo ✓ RecommendationPage.css 存在
) else (
    echo ✗ RecommendationPage.css 不存在
)

if exist "%FRONTEND_DIR%\components\FunctionPanel\FunctionPanel.tsx" (
    echo ✓ FunctionPanel.tsx 存在
) else (
    echo ✗ FunctionPanel.tsx 不存在
)

echo.
echo 2. 检查关键代码是否存在...
echo.

findstr /C:"hoveredIndex" "%FRONTEND_DIR%\pages\RecommendationPage.tsx" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ 找到 hoveredIndex 状态
) else (
    echo ✗ 未找到 hoveredIndex 状态
)

findstr /C:"deepdebugger-controls" "%FRONTEND_DIR%\pages\RecommendationPage.tsx" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ 找到 deepdebugger-controls 类名
) else (
    echo ✗ 未找到 deepdebugger-controls 类名
)

findstr /C:"hover-tooltip" "%FRONTEND_DIR%\pages\RecommendationPage.tsx" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ 找到 hover-tooltip 类名
) else (
    echo ✗ 未找到 hover-tooltip 类名
)

findstr /C:".deepdebugger-controls" "%FRONTEND_DIR%\pages\RecommendationPage.css" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ 找到 deepdebugger-controls 样式
) else (
    echo ✗ 未找到 deepdebugger-controls 样式
)

findstr /C:".hover-tooltip" "%FRONTEND_DIR%\pages\RecommendationPage.css" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ 找到 hover-tooltip 样式
) else (
    echo ✗ 未找到 hover-tooltip 样式
)

echo.
echo 3. 检查缓存目录...
echo.

if exist "web-timevis\frontend\node_modules\.cache" (
    echo ⚠ 发现缓存目录，建议清理
    echo   运行: cd web-timevis\frontend ^&^& rmdir /s /q node_modules\.cache
) else (
    echo ✓ 没有缓存目录
)

echo.
echo 4. 检查进程...
echo.

tasklist /FI "IMAGENAME eq node.exe" 2>NUL | find /I /N "node.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo ✓ Node.js 进程正在运行
    echo.
    echo   如果前端服务没有响应，可能需要重启:
    echo   1. 找到运行 npm start 的终端
    echo   2. 按 Ctrl+C 停止
    echo   3. 重新运行 npm start
) else (
    echo ✗ Node.js 进程未运行
    echo.
    echo   请启动前端服务:
    echo   cd web-timevis\frontend
    echo   npm start
)

echo.
echo ========================================
echo 诊断完成
echo ========================================
echo.
echo 建议的操作步骤:
echo 1. 如果有缓存目录，先清理缓存
echo 2. 停止前端服务 (Ctrl+C)
echo 3. 重新启动前端服务 (npm start)
echo 4. 等待编译完成
echo 5. 在浏览器中硬刷新 (Ctrl+Shift+R)
echo.
pause
