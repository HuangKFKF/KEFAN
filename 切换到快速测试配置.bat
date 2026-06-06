@echo off
chcp 65001 >nul
echo ========================================
echo 切换到快速测试配置
echo ========================================
echo.
echo 此脚本将修改训练配置为快速测试参数：
echo - Epochs: 3 → 2
echo - Batch Size: 128 → 256
echo - Max Epoch: 20 → 10
echo - Patience: 3 → 2
echo.
echo 适用场景：
echo - 功能验证
echo - 开发测试
echo - 演示展示
echo - 快速调试
echo.
echo 预计训练时间：5-10 分钟
echo.
echo 按任意键继续，或 Ctrl+C 取消...
pause >nul
echo.

REM 备份原文件
echo [步骤 1/4] 备份配置文件...
echo.

if not exist backups mkdir backups

copy web-timevis\backend\app\core\config.py backups\config.py.backup >nul 2>&1
if errorlevel 1 (
    echo ⚠️  后端配置备份失败
) else (
    echo ✅ 后端配置已备份
)

copy web-timevis\frontend\src\pages\TrainingPage.tsx backups\TrainingPage.tsx.backup >nul 2>&1
if errorlevel 1 (
    echo ⚠️  前端配置备份失败
) else (
    echo ✅ 前端配置已备份
)

echo.

REM 修改后端配置
echo [步骤 2/4] 修改后端配置...
echo.

powershell -Command "(Get-Content web-timevis\backend\app\core\config.py) -replace '\"epochs\": 3,', '\"epochs\": 2,' | Set-Content web-timevis\backend\app\core\config.py"
powershell -Command "(Get-Content web-timevis\backend\app\core\config.py) -replace '\"batch_size\": 128,', '\"batch_size\": 256,' | Set-Content web-timevis\backend\app\core\config.py"
powershell -Command "(Get-Content web-timevis\backend\app\core\config.py) -replace '\"max_epoch\": 20,', '\"max_epoch\": 10,' | Set-Content web-timevis\backend\app\core\config.py"
powershell -Command "(Get-Content web-timevis\backend\app\core\config.py) -replace '\"patience\": 3', '\"patience\": 2' | Set-Content web-timevis\backend\app\core\config.py"

echo ✅ 后端配置已更新
echo.

REM 修改前端配置
echo [步骤 3/4] 修改前端配置...
echo.

powershell -Command "(Get-Content web-timevis\frontend\src\pages\TrainingPage.tsx) -replace 'epochs: 3,  // 生产配置：3 个 epochs', 'epochs: 2,  // 快速测试：2 个 epochs' | Set-Content web-timevis\frontend\src\pages\TrainingPage.tsx"
powershell -Command "(Get-Content web-timevis\frontend\src\pages\TrainingPage.tsx) -replace 'max_epoch: 20,  // 生产配置：20 个 max_epoch', 'max_epoch: 10,  // 快速测试：减少到 10' | Set-Content web-timevis\frontend\src\pages\TrainingPage.tsx"
powershell -Command "(Get-Content web-timevis\frontend\src\pages\TrainingPage.tsx) -replace 'patience: 3,  // 生产配置：3 个 patience', 'patience: 2,  // 快速测试：减少到 2' | Set-Content web-timevis\frontend\src\pages\TrainingPage.tsx"

echo ✅ 前端配置已更新
echo.

REM 提示重启
echo [步骤 4/4] 完成
echo.
echo ========================================
echo ✅ 配置已切换到快速测试模式！
echo ========================================
echo.
echo 配置详情：
echo - Epochs: 2
echo - Batch Size: 256
echo - Max Epoch: 10
echo - Patience: 2
echo - 预计训练时间: 5-10 分钟
echo.
echo 下一步：
echo 1. 重启服务（Ctrl+C 停止，然后运行 一键启动.bat）
echo 2. 运行 快速测试训练.bat 创建测试数据集
echo 3. 上传测试数据集（training_dynamic_quick_test.zip）
echo 4. 创建训练任务
echo 5. 等待训练完成（5-10 分钟）
echo.
echo 备份文件位置：
echo - backups\config.py.backup
echo - backups\TrainingPage.tsx.backup
echo.
echo 如需切换到生产配置，运行：
echo   切换到生产配置.bat
echo.
pause
