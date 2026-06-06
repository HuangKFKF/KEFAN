@echo off
chcp 65001 >nul

echo ========================================
echo 修复数据库 Schema
echo ========================================
echo.

echo 警告：此操作将删除现有数据库并重新创建
echo 所有训练任务记录将丢失（但训练结果文件不受影响）
echo.
echo 按任意键继续，或关闭窗口取消...
pause >nul

echo.
echo 正在停止后端服务...
echo 请手动停止后端服务（如果正在运行）
echo 按任意键继续...
pause >nul

echo.
echo 正在备份旧数据库...
cd web-timevis\backend
if exist timevis_dev.db (
    copy timevis_dev.db timevis_dev.db.backup
    echo ✅ 已备份到 timevis_dev.db.backup
) else (
    echo ℹ️ 未找到旧数据库文件
)

echo.
echo 正在删除旧数据库...
if exist timevis_dev.db (
    del timevis_dev.db
    echo ✅ 已删除旧数据库
)

echo.
echo 正在重新创建数据库...
python -c "from app.core.database import engine, Base; from app.models import training_task, dataset, recommendation; Base.metadata.create_all(bind=engine); print('✅ 数据库创建成功')"

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo ✅ 数据库 Schema 修复完成！
    echo ========================================
    echo.
    echo 下一步：
    echo 1. 重新启动后端服务
    echo 2. 刷新浏览器页面
    echo.
) else (
    echo.
    echo ========================================
    echo ❌ 数据库创建失败
    echo ========================================
    echo.
    echo 请检查：
    echo 1. Python 环境是否正确
    echo 2. 依赖包是否已安装
    echo 3. 查看上面的错误信息
    echo.
)

cd ..\..
echo 按任意键关闭...
pause >nul
