@echo off
chcp 65001 >nul

echo ========================================
echo 快速测试训练功能
echo ========================================
echo.

echo 此脚本将：
echo 1. 创建快速测试数据集（1000 训练样本 + 200 测试样本）
echo 2. 打包数据集为 ZIP
echo 3. 提供上传和训练指导
echo.
echo 预计训练时间：5-10 分钟
echo.
pause

echo.
echo [1/3] 创建快速测试数据集...
python 创建快速测试数据集.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ❌ 创建数据集失败
    echo 请检查错误信息
    pause
    exit /b 1
)

echo.
echo [2/3] 打包数据集...
if exist training_dynamic_quick_test.zip (
    del training_dynamic_quick_test.zip
)

powershell -Command "Compress-Archive -Path training_dynamic_quick_test -DestinationPath training_dynamic_quick_test.zip -Force"

if %ERRORLEVEL% EQU 0 (
    echo ✅ 数据集已打包: training_dynamic_quick_test.zip
) else (
    echo ❌ 打包失败
    pause
    exit /b 1
)

echo.
echo [3/3] 检查服务状态...
curl -s http://localhost:8000/docs > nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo ✅ 后端服务运行中
) else (
    echo ❌ 后端服务未运行
    echo    请先启动后端服务
)

curl -s http://localhost:3000 > nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo ✅ 前端服务运行中
) else (
    echo ❌ 前端服务未运行
    echo    请先启动前端服务
)

echo.
echo ========================================
echo ✅ 准备完成！
echo ========================================
echo.
echo 📦 数据集文件: training_dynamic_quick_test.zip
echo 📊 数据量: 1000 训练样本 + 200 测试样本
echo ⏱️  预计训练时间: 5-10 分钟
echo.
echo 下一步操作：
echo.
echo 1. 打开浏览器访问 http://localhost:3000
echo.
echo 2. 上传数据集：
echo    - 点击 "Training" 或 "Datasets" 页面
echo    - 点击 "Upload Dataset" 按钮
echo    - 选择 training_dynamic_quick_test.zip
echo    - 等待上传完成
echo.
echo 3. 创建训练任务：
echo    - 点击 "创建训练任务"
echo    - 选择数据集: training_dynamic_quick_test
echo    - 训练模式: Proxy模式
echo    - 训练轮数: 2 （已自动设置）
echo    - 点击 "开始训练"
echo.
echo 4. 监控训练进度：
echo    - 在任务列表中查看进度
echo    - 等待训练完成（5-10 分钟）
echo.
echo 5. 查看结果：
echo    - 训练完成后，点击 "Visualization" 页面
echo    - 选择 training_dynamic_quick_test
echo    - 查看可视化结果
echo.
echo 提示：
echo - 如果服务未运行，请先运行 "一键启动.bat"
echo - 训练过程中可以在任务列表查看实时进度
echo - 训练日志保存在 web-timevis/backend/logs/
echo.

pause
