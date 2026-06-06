@echo off
chcp 65001 >nul
echo ========================================
echo 目标检测快速测试 (使用 100 张图像)
echo ========================================
echo.
echo 这个脚本将使用 100 张图像进行快速测试
echo 预计时间: 5-10 分钟
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python
    pause
    exit /b 1
)

echo [1/4] 下载 COCO 数据集 (如果需要)...
if not exist "data\coco\val2017" (
    python scripts/download_coco.py --output-dir ./data/coco
    if errorlevel 1 (
        echo [错误] 下载失败
        pause
        exit /b 1
    )
) else (
    echo [跳过] COCO 数据集已存在
)

echo.
echo [2/4] 预处理数据 (100 张图像)...
python scripts/prepare_detection_data.py --coco-root ./data/coco --output-dir ./training_dynamic_detection_test --max-images 100
if errorlevel 1 (
    echo [错误] 预处理失败
    pause
    exit /b 1
)

echo.
echo [3/4] 生成 Sprites...
python scripts/generate_detection_sprites.py --coco-root ./data/coco --output-dir ./training_dynamic_detection_test
if errorlevel 1 (
    echo [错误] Sprites 生成失败
    pause
    exit /b 1
)

echo.
echo [4/4] 训练 TimeVis (1 epoch)...
python scripts/train_detection_timevis.py --content_path ./training_dynamic_detection_test --start_epoch 1 --end_epoch 1 --use_ground_truth
if errorlevel 1 (
    echo [错误] 训练失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo [✓] 快速测试完成！
echo ========================================
echo.
echo 测试数据集: training_dynamic_detection_test/
echo.
echo 下一步:
echo 1. 运行 "一键启动.bat"
echo 2. 在浏览器中查看 "training_dynamic_detection_test" 任务
echo.
pause
