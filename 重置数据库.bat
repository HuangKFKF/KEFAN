@echo off
chcp 65001 >nul

echo ========================================
echo 重置数据库
echo ========================================
echo.
echo 此脚本将删除旧数据库并重新创建
echo.
echo 请确保已关闭后端服务！
echo.
pause

echo.
echo 正在删除旧数据库...
if exist web-timevis\backend\timevis_dev.db (
    del /F web-timevis\backend\timevis_dev.db
    echo ✓ 数据库已删除
) else (
    echo ✓ 数据库文件不存在
)

echo.
echo ========================================
echo 完成！
echo ========================================
echo.
echo 现在请运行: 启动后端.bat
echo 后端启动时会自动创建新数据库
echo.
pause
