# 测试训练进度 API

## 当前训练任务

根据日志，当前有一个正在运行的训练任务：
- **任务 ID**: 33efa817-f08f-4f74-b1bc-53a9eef9971e
- **进度**: 37% (1869/5000 iterations)
- **状态**: 正在生成对抗样本
- **PID**: 24228

## 测试步骤

### 1. 测试 API 端点

在浏览器中访问：
```
http://localhost:8000/api/v1/training/33efa817-f08f-4f74-b1bc-53a9eef9971e
```

应该返回类似：
```json
{
  "status": "running",
  "progress": 37,
  "current_epoch": 0,
  "total_epochs": 1,
  "mode": "proxy"
}
```

### 2. 测试所有任务列表

访问：
```
http://localhost:8000/api/v1/training/
```

应该看到所有训练任务的列表。

### 3. 检查前端轮询

打开浏览器开发者工具（F12），查看 Network 标签：
- 应该每 3 秒看到一个 GET 请求到 `/api/v1/training/`
- 检查响应内容，看进度是否更新

## 问题诊断

### 如果 API 返回正确的进度但前端不更新

**原因**: 前端状态管理问题

**解决**: 
1. 清除浏览器缓存（Ctrl+Shift+Delete）
2. 强制刷新（Ctrl+F5）
3. 检查浏览器控制台是否有 JavaScript 错误

### 如果 API 返回的进度一直是 5%

**原因**: 后端进度解析问题

**解决**:
1. 检查任务是否在 active_tasks 中
2. 检查日志文件路径是否正确
3. 检查进度解析正则表达式是否匹配

### 如果 API 返回 404

**原因**: 任务不在数据库或 active_tasks 中

**解决**:
1. 后端重启导致 active_tasks 丢失
2. 需要重新创建训练任务

## 当前问题分析

根据日志分析：

1. **旧任务（99f3b00a）**:
   - 最后更新：14:05:29
   - 可能已经完成或失败
   - 不在 active_tasks 中（后端重启丢失）

2. **新任务（33efa817）**:
   - 正在运行
   - 进度 37%
   - 应该能正常显示进度

## 建议操作

1. **刷新浏览器**，查看是否显示新任务（33efa817）
2. **检查新任务的进度**是否正常更新
3. **如果新任务进度正常**，说明系统工作正常，旧任务可能已完成
4. **如果新任务进度也卡在 5%**，说明进度解析有问题

## 快速验证命令

```bash
# 检查训练进程
tasklist | findstr python

# 查看最新日志
powershell "Get-Content web-timevis\backend\logs\training_33efa817-f08f-4f74-b1bc-53a9eef9971e.log -Tail 5"

# 测试 API
curl http://localhost:8000/api/v1/training/33efa817-f08f-4f74-b1bc-53a9eef9971e
```

## 预期结果

如果一切正常：
- API 返回进度 37% 左右
- 前端每 3 秒更新一次进度
- 进度条从 37% 逐渐增加到 100%
- 训练完成后状态变为 "completed"
