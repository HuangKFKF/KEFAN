# DeepDebugger 集成 - 下一步操作指南

**日期**: 2026-02-07  
**当前状态**: Phase 3 测试准备完成，需要重启后端服务并运行测试

---

## 📋 当前情况总结

### ✅ 已完成
1. **Phase 1**: 后端算法集成 (100%)
2. **Phase 2**: 前端界面开发 (86%)
3. **Phase 3 准备**: 测试脚本和文档 (100%)
4. **环境配置**: WSL + conda 环境已就绪
5. **数据库配置**: 表结构创建，训练任务记录添加
6. **代码修复**: API 端点字段名修复

### ⚠️ 当前阻塞
- 后端服务需要重启以加载更新的代码
- 测试脚本准备就绪但尚未执行

---

## 🚀 立即执行步骤

### 步骤 1: 重启后端服务

**在 WSL 终端 1 中执行**:

```bash
# 如果后端服务正在运行，先按 Ctrl+C 停止

# 进入后端目录
cd /mnt/d/training-visualizer-main/web-timevis/backend

# 激活 conda 环境
source ~/miniconda3/etc/profile.d/conda.sh
conda activate web-visualizer

# 启动后端服务
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

**预期输出**:
```
INFO:     Started server process [xxxxx]
INFO:     Waiting for application startup.
INFO:     ✓ Vis module loaded from: /mnt/d/training-visualizer-main/Vis
INFO:     Database initialized
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8001
```

### 步骤 2: 验证后端服务

**在 WSL 终端 2 中执行**:

```bash
cd /mnt/d/training-visualizer-main/web-timevis
source ~/miniconda3/etc/profile.d/conda.sh
conda activate web-visualizer

# 测试健康检查
curl http://localhost:8001/health
```

**预期输出**:
```json
{"status":"healthy","service":"timevis-api","version":"1.0.0"}
```

### 步骤 3: 运行功能演示

```bash
python demo-deepdebugger.py
```

**预期结果**: 6 个演示场景全部成功

### 步骤 4: 运行集成测试

```bash
python run-integration-tests.py
```

**预期结果**: 3 个测试套件全部通过（28+ 测试用例）

---

## 📝 测试检查清单

### 后端测试

- [ ] 后端服务启动成功
- [ ] 健康检查通过
- [ ] 功能演示通过（6/6）
  - [ ] 演示 1: 智能样本推荐
  - [ ] 演示 2: 用户反馈学习
  - [ ] 演示 3: 基于反馈的新推荐
  - [ ] 演示 4: 异常样本检测
  - [ ] 演示 5: 推荐策略对比
  - [ ] 演示 6: 性能测试
- [ ] 集成测试通过（3/3）
  - [ ] 推荐流程集成测试
  - [ ] 反馈流程集成测试
  - [ ] 异常检测流程集成测试

### 前端测试（可选）

- [ ] 前端应用启动成功
- [ ] 推荐流程测试完成
- [ ] 反馈流程测试完成
- [ ] 异常检测流程测试完成
- [ ] 批量操作测试完成
- [ ] 可视化验证完成
- [ ] Inspector 验证完成

---

## 🔍 故障排除

### 问题 1: 后端服务无法启动

**症状**: 端口被占用或模块导入错误

**解决方案**:
```bash
# 检查端口占用
lsof -i :8001

# 如果有进程占用，杀死进程
kill -9 <PID>

# 重新启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 问题 2: API 返回 404

**症状**: 测试脚本显示 404 错误

**可能原因**:
1. 后端服务未重启
2. 数据库中没有训练任务记录

**解决方案**:
```bash
# 检查训练任务
python show-training-task.py

# 如果没有 training_dynamic 任务，重新添加
python add-task-direct.py
```

### 问题 3: 测试超时

**症状**: 测试脚本显示超时错误

**可能原因**:
1. 后端服务响应慢
2. 数据加载时间长

**解决方案**:
- 等待后端服务完全启动（约 10-20 秒）
- 检查后端日志查看详细错误信息

---

## 📊 预期性能指标

### 后端性能

| 操作 | 预期时间 | 验证方法 |
|------|----------|----------|
| 推荐（budget=10） | < 1s | 功能演示 |
| 推荐（budget=50） | < 1.5s | 性能测试 |
| 推荐（budget=100） | < 2s | 性能测试 |
| 反馈（10 个样本） | < 0.5s | 集成测试 |
| 反馈（50 个样本） | < 0.8s | 集成测试 |
| 异常检测（budget=10） | < 1s | 功能演示 |
| 异常检测（budget=50） | < 2s | 性能测试 |

### 测试覆盖

| 测试类型 | 数量 | 状态 |
|----------|------|------|
| 后端单元测试 | 21 | ✅ 已通过 |
| 后端集成测试 | 28+ | 📝 准备就绪 |
| 前端组件测试 | 手动 | 📝 指南完成 |

---

## 📚 相关文档

### 测试文档
- [测试快速开始](TESTING_QUICKSTART.md) - 5 分钟快速测试指南
- [后端集成测试指南](INTEGRATION_TEST_GUIDE.md) - 详细的后端测试说明
- [前端集成测试指南](FRONTEND_INTEGRATION_TEST_GUIDE.md) - 详细的前端测试说明

### 状态文档
- [当前状态](CURRENT_STATUS.md) - 详细的当前状态说明
- [项目状态总结](PROJECT_STATUS_SUMMARY.md) - 完整的项目进度
- [Phase 3 完成总结](backend/PHASE3_COMPLETE.md) - Phase 3 准备工作总结

### 设计文档
- [需求文档](../.kiro/specs/deepdebugger-integration/requirements.md)
- [设计文档](../.kiro/specs/deepdebugger-integration/design.md)
- [任务列表](../.kiro/specs/deepdebugger-integration/tasks.md)

---

## 🎯 完成后的下一步

### Phase 3 剩余任务

1. **性能测试和优化** (16.1-16.4)
   - 测试不同数据集大小
   - 测试并发请求
   - 优化缓存策略
   - 实现并行计算优化

2. **Bug 修复和调优** (17.1-17.3)
   - 修复测试中发现的问题
   - 优化用户体验
   - 代码审查和重构

### Phase 4: 文档和部署

1. **API 文档** (18.1-18.2)
   - 完善 OpenAPI 文档
   - 编写 API 使用指南

2. **用户文档** (19.1-19.3)
   - 编写快速开始指南
   - 编写高级功能文档
   - 创建视频教程（可选）

3. **部署准备** (21.1-21.4)
   - 创建 Docker 镜像
   - 配置环境变量
   - 配置监控和日志
   - 安全配置

---

## ⏱️ 预计时间

- **重启后端服务**: 1 分钟
- **运行功能演示**: 2-3 分钟
- **运行集成测试**: 3-5 分钟
- **前端测试**（可选）: 10-15 分钟

**总计**: 约 15-25 分钟完成所有测试

---

## ✅ 成功标准

### 后端测试成功
- ✅ 所有功能演示通过（6/6）
- ✅ 所有集成测试通过（3/3）
- ✅ 性能指标达标
- ✅ 无错误或警告

### 前端测试成功（可选）
- ✅ 所有 UI 组件正常渲染
- ✅ 所有用户交互流程正常
- ✅ 可视化高亮正确显示
- ✅ Inspector 信息正确显示

---

## 🎉 完成后

测试全部通过后，你将拥有：

1. ✅ 完全功能的 DeepDebugger 集成系统
2. ✅ 100% 代码复用的算法实现
3. ✅ 2000x+ 性能提升的缓存系统
4. ✅ 完整的测试覆盖（28+ 测试用例）
5. ✅ 详细的文档和指南

**下一步**: 继续 Phase 3 的性能优化和 Bug 修复，然后进入 Phase 4 的文档和部署准备。

---

**准备好了吗？开始执行步骤 1！** 🚀

---

**最后更新**: 2026-02-07 15:55  
**状态**: 准备就绪，等待执行
