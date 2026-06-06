@echo off
chcp 65001 >nul
echo ========================================
echo 快速生成真实 COCO 检测数据
echo ========================================
echo.

echo 此脚本将：
echo 1. 下载 COCO 数据集子集（100 张图像）
echo 2. 使用预训练 Faster R-CNN 提取特征
echo 3. 生成 TimeVis 可视化数据
echo 4. 生成 sprites 缩略图
echo.
echo 预计时间：10-30 分钟（取决于网速和硬件）
echo.

set /p confirm="确认开始？(Y/N): "
if /i not "%confirm%"=="Y" (
    echo 已取消
    pause
    exit /b
)

echo.
echo ========================================
echo 步骤 1/3: 下载 COCO 数据集子集
echo ========================================
python scripts/download_coco.py --output-dir ./coco_data --max-images 100

if errorlevel 1 (
    echo.
    echo ❌ 数据下载失败
    echo 请检查网络连接或手动下载 COCO 数据集
    pause
    exit /b 1
)

echo.
echo ========================================
echo 步骤 2/3: 准备数据并提取特征
echo ========================================
python scripts/prepare_detection_data.py --coco-root ./coco_data --output-dir ./training_dynamic_detection --max-images 100

if errorlevel 1 (
    echo.
    echo ❌ 数据准备失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo 步骤 3/3: 提取特征并生成可视化
echo ========================================
python scripts/train_detection_timevis.py --content_path ./training_dynamic_detection --start_epoch 1 --end_epoch 3 --device cuda

if errorlevel 1 (
    echo.
    echo ⚠️  GPU 模式失败，尝试 CPU 模式...
    python scripts/train_detection_timevis.py --content_path ./training_dynamic_detection --start_epoch 1 --end_epoch 3 --device cpu
    
    if errorlevel 1 (
        echo.
        echo ❌ 特征提取失败
        pause
        exit /b 1
    )
)

echo.
echo ========================================
echo ✅ 完成！
echo ========================================
echo.
echo 真实 COCO 检测数据已生成到: training_dynamic_detection
echo.
echo 数据统计:
echo - 图像数: 100 张
echo - 检测实例: 约 400-800 个
echo - Epochs: 3 个
echo.
echo 下一步:
echo 1. 启动服务: 一键启动.bat
echo 2. 访问: http://localhost:3000
echo 3. 选择数据集: training_dynamic_detection
echo 4. 查看真实 COCO 检测可视化！
echo.
pause
