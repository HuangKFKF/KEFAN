@echo off
chcp 65001 >nul
echo ========================================
echo 快速生成真实 COCO 检测数据（简化版）
echo ========================================
echo.

echo 此脚本将：
echo 1. 使用预训练 Faster R-CNN 模型
echo 2. 直接从 COCO API 加载数据
echo 3. 提取实例特征并生成可视化
echo.
echo 注意：此方法使用 torchvision 内置的 COCO 数据集
echo 无需手动下载，但首次运行会自动下载数据
echo.
echo 预计时间：20-60 分钟（首次运行，包含下载）
echo.

set /p confirm="确认开始？(Y/N): "
if /i not "%confirm%"=="Y" (
    echo 已取消
    pause
    exit /b
)

echo.
echo ========================================
echo 开始训练和特征提取
echo ========================================
echo.
echo 使用预训练 Faster R-CNN 模型...
echo 数据将自动下载到 torchvision 缓存目录
echo.

python scripts/train_detection_timevis.py ^
    --content_path ./training_dynamic_detection ^
    --start_epoch 1 ^
    --end_epoch 3 ^
    --device cuda ^
    --max_images 100

if errorlevel 1 (
    echo.
    echo ⚠️  GPU 模式失败，尝试 CPU 模式...
    echo 注意：CPU 模式会比较慢，请耐心等待
    echo.
    
    python scripts/train_detection_timevis.py ^
        --content_path ./training_dynamic_detection ^
        --start_epoch 1 ^
        --end_epoch 3 ^
        --device cpu ^
        --max_images 100
    
    if errorlevel 1 (
        echo.
        echo ❌ 训练失败
        echo.
        echo 可能的原因：
        echo 1. 缺少依赖包（pycocotools, torchvision）
        echo 2. 网络连接问题（无法下载数据）
        echo 3. 内存不足
        echo.
        echo 请检查错误信息并重试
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
echo - 使用模型: Faster R-CNN (预训练)
echo.
echo 下一步:
echo 1. 启动服务: 一键启动.bat
echo 2. 访问: http://localhost:3000
echo 3. 选择数据集: training_dynamic_detection
echo 4. 查看真实 COCO 检测可视化！
echo.
pause
