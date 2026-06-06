@echo off
chcp 65001 >nul

echo ========================================
echo 数据库迁移：添加 task_type 列
echo ========================================
echo.

echo 此操作将：
echo 1. 检查数据库中是否缺少 task_type 列
echo 2. 如果缺少，则添加该列
echo 3. 不会删除任何现有数据
echo.
echo 按任意键继续...
pause >nul

echo.
echo 正在执行迁移...
cd web-timevis\backend
python migrate_add_task_type.py

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo ✅ 迁移完成！
    echo ========================================
    echo.
    echo 下一步：
    echo 1. 重启后端服务（如果正在运行）
    echo 2. 刷新浏览器页面
    echo.
) else (
    echo.
    echo ========================================
    echo ❌ 迁移失败
    echo ========================================
    echo.
    echo 请检查错误信息
    echo.
)

cd ..\..
echo 按任意键关闭...
pause >nul
