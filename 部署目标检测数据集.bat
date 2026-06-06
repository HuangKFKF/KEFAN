@echo off
chcp 65001 >nul
echo ========================================
echo 目标检测数据集一键部署
echo ========================================
echo.

REM 检查 Python 是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.8+
    pause
    exit /b 1
)

echo [1/5] 检查依赖包...
python -c "import torch, torchvision, PIL, tqdm, numpy" >nul 2>&1
if errorlevel 1 (
    echo [警告] 缺少依赖包，正在安装...
    pip install torch torchvision pillow tqdm numpy pycocotools
    if errorlevel 1 (
        echo [错误] 依赖包安装失败
        pause
        exit /b 1
    )
)
echo [✓] 依赖包检查完成

echo.
echo [2/5] 下载 COCO 数据集...
echo 这可能需要 10-30 分钟，取决于网络速度
echo 数据集大小: ~1GB
echo.
set /p SKIP_DOWNLOAD="是否跳过下载 (如果已下载)? (y/N): "
if /i "%SKIP_DOWNLOAD%"=="y" (
    echo [跳过] COCO 数据集下载
    set SKIP_FLAG=--skip-download
) else (
    python scripts/download_coco.py --output-dir ./data/coco --info
    if errorlevel 1 (
        echo [错误] COCO 数据集下载失败
        pause
        exit /b 1
    )
    set SKIP_FLAG=
)

echo.
echo [3/5] 预处理检测数据...
set /p MAX_IMAGES="使用多少张图像? (默认 1000, 最大 5000): "
if "%MAX_IMAGES%"=="" set MAX_IMAGES=1000
python scripts/prepare_detection_data.py --coco-root ./data/coco --output-dir ./training_dynamic_detection --max-images %MAX_IMAGES%
if errorlevel 1 (
    echo [错误] 数据预处理失败
    pause
    exit /b 1
)

echo.
echo [4/5] 生成 Sprites 图像...
python scripts/generate_detection_sprites.py --coco-root ./data/coco --output-dir ./training_dynamic_detection
if errorlevel 1 (
    echo [错误] Sprites 生成失败
    pause
    exit /b 1
)

echo.
echo [5/5] 训练 TimeVis 模型...
echo 这可能需要 5-60 分钟，取决于硬件配置
echo.
set /p NUM_EPOCHS="训练多少个 epochs? (默认 3): "
if "%NUM_EPOCHS%"=="" set NUM_EPOCHS=3

python scripts/train_detection_timevis.py --content_path ./training_dynamic_detection --start_epoch 1 --end_epoch %NUM_EPOCHS% --use_ground_truth
if errorlevel 1 (
    echo [错误] TimeVis 训练失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo [✓] 部署完成！
echo ========================================
echo.
echo 数据集位置: training_dynamic_detection/
echo 训练结果: training_dynamic_detection/Model/
echo.
echo 下一步:
echo 1. 运行 "一键启动.bat" 启动 Web 服务
echo 2. 在浏览器中访问 http://localhost:5173
echo 3. 选择 "training_dynamic_detection" 任务查看结果
echo.
pause
