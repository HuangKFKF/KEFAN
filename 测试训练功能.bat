@echo off
chcp 65001 >nul

echo ========================================
echo 测试训练功能
echo ========================================
echo.

echo 此脚本将测试训练功能的各个组件
echo.
pause

echo.
echo [1/5] 检查训练脚本...
if exist "Vis\proxy.py" (
    echo ✅ proxy.py 存在
) else (
    echo ❌ proxy.py 不存在
    echo    路径: Vis\proxy.py
)

if exist "Vis\active_learning.py" (
    echo ✅ active_learning.py 存在
) else (
    echo ❌ active_learning.py 不存在
    echo    路径: Vis\active_learning.py
)

echo.
echo [2/5] 检查示例数据集...
if exist "training_dynamic\config.json" (
    echo ✅ training_dynamic 数据集存在
    echo    检查必需文件...
    
    if exist "training_dynamic\clean_label.json" (
        echo    ✅ clean_label.json
    ) else (
        echo    ❌ clean_label.json 缺失
    )
    
    if exist "training_dynamic\noisy_label.json" (
        echo    ✅ noisy_label.json
    ) else (
        echo    ❌ noisy_label.json 缺失
    )
    
    if exist "training_dynamic\Training_data" (
        echo    ✅ Training_data/
    ) else (
        echo    ❌ Training_data/ 缺失
    )
    
    if exist "training_dynamic\Testing_data" (
        echo    ✅ Testing_data/
    ) else (
        echo    ❌ Testing_data/ 缺失
    )
) else (
    echo ❌ training_dynamic 数据集不存在
    echo    路径: training_dynamic\
)

echo.
echo [3/5] 检查 Python 环境...
python --version
if %ERRORLEVEL% EQU 0 (
    echo ✅ Python 可用
) else (
    echo ❌ Python 不可用
)

echo.
echo [4/5] 检查后端服务...
curl -s http://localhost:8000/docs > nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo ✅ 后端服务运行中 (http://localhost:8000)
) else (
    echo ❌ 后端服务未运行
    echo    请先启动后端服务
)

echo.
echo [5/5] 检查前端服务...
curl -s http://localhost:3000 > nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo ✅ 前端服务运行中 (http://localhost:3000)
) else (
    echo ❌ 前端服务未运行
    echo    请先启动前端服务
)

echo.
echo ========================================
echo 测试完成
echo ========================================
echo.
echo 下一步：
echo 1. 如果所有检查都通过，可以在 Web 界面创建训练任务
echo 2. 访问 http://localhost:3000
echo 3. 点击 "Training" 页面
echo 4. 点击 "创建训练任务"
echo.
echo 如果有检查失败：
echo - 参考 "训练功能使用指南.md"
echo - 检查错误信息并修复
echo.

pause
