@echo off
chcp 65001 >nul
echo ========================================
echo 重建数据库（会删除所有数据）
echo ========================================
echo.
echo ⚠️  警告：此操作将删除所有训练任务记录！
echo.
echo 训练结果文件不会被删除，但数据库中的任务记录会丢失。
echo.
echo 按任意键继续，或 Ctrl+C 取消...
pause >nul
echo.

REM 步骤 1: 停止后端服务
echo [步骤 1/4] 停止后端服务...
echo.

for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo 找到后端进程 PID: %%a
    taskkill /F /PID %%a >nul 2>&1
    if errorlevel 1 (
        echo ⚠️  无法终止进程
    ) else (
        echo ✅ 后端服务已停止
    )
)

echo.
echo 等待 3 秒...
timeout /t 3 /nobreak >nul
echo.

REM 步骤 2: 备份数据库
echo [步骤 2/4] 备份旧数据库...
echo.

cd web-timevis\backend

if exist timevis_dev.db (
    set BACKUP_NAME=timevis_dev.db.backup_%date:~0,4%%date:~5,2%%date:~8,2%_%time:~0,2%%time:~3,2%%time:~6,2%
    set BACKUP_NAME=%BACKUP_NAME: =0%
    copy timevis_dev.db "%BACKUP_NAME%" >nul 2>&1
    if errorlevel 1 (
        echo ⚠️  备份失败，但继续执行
    ) else (
        echo ✅ 已备份到: %BACKUP_NAME%
    )
) else (
    echo ℹ️  数据库文件不存在，无需备份
)

echo.

REM 步骤 3: 删除数据库
echo [步骤 3/4] 删除旧数据库...
echo.

if exist timevis_dev.db (
    del /F /Q timevis_dev.db >nul 2>&1
    if errorlevel 1 (
        echo ❌ 删除失败！数据库文件可能仍被占用
        echo.
        echo 请尝试：
        echo 1. 手动停止所有 Python 进程
        echo 2. 重启电脑
        echo 3. 手动删除文件: web-timevis\backend\timevis_dev.db
        echo.
        cd ..\..
        pause
        exit /b 1
    ) else (
        echo ✅ 旧数据库已删除
    )
) else (
    echo ℹ️  数据库文件不存在
)

cd ..\..
echo.

REM 步骤 4: 提示重启
echo [步骤 4/4] 完成
echo.
echo ========================================
echo ✅ 数据库已重建！
echo ========================================
echo.
echo 下一步：
echo 1. 运行 "一键启动.bat" 启动服务
echo    （系统会自动创建新数据库）
echo 2. 刷新浏览器页面（Ctrl+F5）
echo 3. 重新上传数据集并创建训练任务
echo.
pause
