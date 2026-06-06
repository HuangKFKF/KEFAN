# VisTool 状态检查脚本
# 使用方法: .\check-vistool.ps1

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  VisTool 系统状态检查" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查进程
Write-Host "[1] 检查运行进程..." -ForegroundColor Green
$processes = wsl -d Ubuntu bash -c "ps aux | grep -E 'python server.py|bazel.*tensorboard' | grep -v grep"
if ($processes) {
    Write-Host $processes -ForegroundColor White
} else {
    Write-Host "    ⚠ 未发现运行中的服务" -ForegroundColor Yellow
}
Write-Host ""

# 检查端口
Write-Host "[2] 检查监听端口..." -ForegroundColor Green
$ports = wsl -d Ubuntu bash -c "ss -tlnp 2>/dev/null | grep -E '5000|6006'"
if ($ports) {
    Write-Host $ports -ForegroundColor White
} else {
    Write-Host "    ⚠ 端口 5000 和 6006 未监听" -ForegroundColor Yellow
}
Write-Host ""

# 测试 Backend API
Write-Host "[3] 测试 Backend API..." -ForegroundColor Green
$backendTest = wsl -d Ubuntu bash -c "curl -s -X POST http://127.0.1.1:5000/login -H 'Content-Type: application/json' -d '{\"content_path\": \"/mnt/d/training-visualizer-main/training_dynamic\"}' 2>&1"
if ($backendTest -match "normal_content_path") {
    Write-Host "    ✓ Backend API 正常响应" -ForegroundColor Green
} else {
    Write-Host "    ✗ Backend API 无响应" -ForegroundColor Red
    Write-Host "    响应: $backendTest" -ForegroundColor Gray
}
Write-Host ""

# 检查 Frontend
Write-Host "[4] 检查 Frontend 状态..." -ForegroundColor Green
$frontendPort = wsl -d Ubuntu bash -c "ss -tlnp 2>/dev/null | grep 6006"
if ($frontendPort) {
    Write-Host "    ✓ Frontend 正在监听端口 6006" -ForegroundColor Green
    Write-Host "    访问: http://localhost:6006" -ForegroundColor Cyan
} else {
    Write-Host "    ⚠ Frontend 未启动或正在构建中" -ForegroundColor Yellow
    Write-Host "    提示: 首次启动需要 5-15 分钟" -ForegroundColor Gray
}
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "检查完成" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
