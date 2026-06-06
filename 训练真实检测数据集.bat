@echo off
chcp 65001 >nul
echo ========================================
echo 🎯 真实 COCO 检测数据集训练
echo ========================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 错误: 未找到 Python
    echo    请先安装 Python 3.8+
    pause
    exit /b 1
)

echo ✅ Python 已安装
echo.

REM 提示用户选择配置
echo 请选择训练配置:
echo.
echo [1] 快速测试 (100 张图像, 1 epoch, ~5 分钟)
echo [2] 中等规模 (500 张图像, 3 epochs, ~20 分钟)
echo [3] 完整训练 (1000 张图像, 10 epochs, ~60 分钟)
echo [4] 自定义配置
echo.

set /p choice="请输入选择 (1-4): "

if "%choice%"=="1" (
    set NUM_IMAGES=100
    set EPOCHS=1
    echo.
    echo ✅ 已选择: 快速测试
) else if "%choice%"=="2" (
    set NUM_IMAGES=500
    set EPOCHS=3
    echo.
    echo ✅ 已选择: 中等规模
) else if "%choice%"=="3" (
    set NUM_IMAGES=1000
    set EPOCHS=10
    echo.
    echo ✅ 已选择: 完整训练
) else if "%choice%"=="4" (
    echo.
    set /p NUM_IMAGES="请输入图像数量 (推荐 100-1000): "
    set /p EPOCHS="请输入 epochs 数量 (推荐 1-10): "
    echo.
    echo ✅ 自定义配置: %NUM_IMAGES% 张图像, %EPOCHS% epochs
) else (
    echo.
    echo ❌ 无效选择，使用默认配置 (100 张图像, 1 epoch)
    set NUM_IMAGES=100
    set EPOCHS=1
)

echo.
echo ========================================
echo 开始训练...
echo ========================================
echo.

REM 运行训练脚本
python 训练真实检测数据集.py --num-images %NUM_IMAGES% --epochs %EPOCHS%

if errorlevel 1 (
    echo.
    echo ❌ 训练失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo ✅ 训练完成!
echo ========================================
echo.
echo 按任意键启动 Web 服务查看结果...
pause >nul

REM 启动 Web 服务
call 一键启动.bat

exit /b 0
