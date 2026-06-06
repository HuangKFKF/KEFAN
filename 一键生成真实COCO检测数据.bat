@echo off
chcp 65001 >nul
echo ========================================
echo 一键生成真实 COCO 检测数据
echo ========================================
echo.

echo 此脚本将：
echo 1. 下载 10 张真实 COCO 图像
echo 2. 使用预训练 Faster R-CNN 提取特征
echo 3. 生成 TimeVis 可视化数据
echo.
echo 优点：
echo - 无需下载完整数据集
echo - 使用真实 COCO 图像
echo - 预训练模型，质量高
echo.
echo 预计时间：5-15 分钟
echo.

set /p confirm="确认开始？(Y/N): "
if /i not "%confirm%"=="Y" (
    echo 已取消
    pause
    exit /b
)

echo.
echo ========================================
echo 开始生成检测数据...
echo ========================================
echo.

python 使用预训练模型生成检测数据.py ^
    --output-dir ./training_dynamic_detection ^
    --num-images 10 ^
    --num-epochs 3 ^
    --device cuda

if errorlevel 1 (
    echo.
    echo ⚠️  GPU 模式失败，尝试 CPU 模式...
    echo.
    
    python 使用预训练模型生成检测数据.py ^
        --output-dir ./training_dynamic_detection ^
        --num-images 10 ^
        --num-epochs 3 ^
        --device cpu
    
    if errorlevel 1 (
        echo.
        echo ❌ 生成失败
        echo.
        echo 可能的原因：
        echo 1. 缺少依赖包：pip install torch torchvision pillow matplotlib
        echo 2. 网络连接问题（无法下载图像）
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
echo 真实 COCO 检测数据已生成！
echo.
echo 数据统计:
echo - 图像数: 10 张真实 COCO 图像
echo - 检测实例: 约 50-150 个
echo - Epochs: 3 个
echo - 模型: Faster R-CNN (COCO 预训练)
echo.
echo 下一步:
echo 1. 启动服务: 一键启动.bat
echo 2. 访问: http://localhost:3000
echo 3. 选择数据集: training_dynamic_detection
echo 4. 查看真实 COCO 检测可视化！
echo.
pause
