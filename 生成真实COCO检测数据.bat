@echo off
chcp 65001 >nul
echo ========================================
echo 生成真实 COCO 检测数据
echo ========================================
echo.

echo 此脚本将：
echo 1. 下载 5 张真实 COCO 图像
echo 2. 使用预训练 Faster R-CNN 检测对象
echo 3. 生成可视化数据
echo.
echo 预计时间：3-10 分钟
echo.

set /p confirm="确认开始？(Y/N): "
if /i not "%confirm%"=="Y" (
    echo 已取消
    pause
    exit /b
)

echo.
echo 开始生成...
echo.

python 生成真实COCO检测数据-简化版.py

if errorlevel 1 (
    echo.
    echo ❌ 生成失败
    echo.
    echo 请检查：
    echo 1. 是否安装了必需的包：
    echo    pip install torch torchvision pillow matplotlib scikit-learn tqdm
    echo 2. 网络连接是否正常
    echo 3. 是否有足够的磁盘空间
    echo.
    pause
    exit /b 1
)

echo.
echo ========================================
echo ✅ 完成！
echo ========================================
echo.
pause
