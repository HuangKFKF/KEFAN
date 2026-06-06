# 🚀 DeepDebugger 集成测试 - 快速开始

## 📋 概述

本指南帮助你快速开始运行 DeepDebugger 功能集成的测试。

---

## ⚡ 5 分钟快速测试

### 步骤 1: 启动后端服务（终端 1）

```bash
cd /mnt/d/training-visualizer-main/web-timevis/backend
source ~/miniconda3/etc/profile.d/conda.sh
conda activate web-visualizer
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 步骤 2: 运行后端测试（终端 2）

```bash
cd /mnt/d/training-visualizer-main/web-timevis
python run-integration-tests.py
```

**预期输出**:
```
================================================================================
                            测试报告                            
================================================================================

总测试数: 3
通过: 3
失败: 0
总耗时: 45.67s

详细结果:
  ✓ PASS - 推荐流程集成测试
  ✓ PASS - 反馈流程集成测试
  ✓ PASS - 异常检测流程集成测试

✓ 所有测试通过！
```

### 步骤 3: 启动前端应用（终端 3）

```bash
cd /mnt/d/training-visualizer-main/web-timevis/frontend
npm start
```

### 步骤 4: 打开浏览器测试

1. 访问: http://localhost:3000
2. 导航到 DeepDebugger 功能页面
3. 测试推荐功能：
   - 选择策略：Interest Potential
   - 设置 Budget：10
   - 点击 "Recommend Samples"
   - 验证：显示 10 个推荐样本，可视化中样本高亮为橙色星形

---

## 📝 详细测试指南

### 后端测试

详细指南: [INTEGRATION_TEST_GUIDE.md](INTEGRATION_TEST_GUIDE.md)

**测试内容**:
- ✅ 推荐流程（3 种策略）
- ✅ 反馈流程（单次、多轮、批量）
- ✅ 异常检测流程（2 种策略）
- ✅ 边界情况测试

**运行单个测试**:
```bash
python test-integration-recommendation.py  # 推荐流程
python test-integration-feedback.py        # 反馈流程
python test-integration-anomaly.py         # 异常检测
```

### 前端测试

详细指南: [FRONTEND_INTEGRATION_TEST_GUIDE.md](FRONTEND_INTEGRATION_TEST_GUIDE.md)

**测试内容**:
- ✅ 推荐流程（6 步）
- ✅ 反馈流程（6 步）
- ✅ 异常检测流程（3 步）
- ✅ 批量操作（4 步）
- ✅ 可视化验证（6 种样本类型）

---

## ✅ 快速检查清单

### 后端测试
- [ ] 后端服务启动成功
- [ ] 推荐流程测试通过
- [ ] 反馈流程测试通过
- [ ] 异常检测流程测试通过
- [ ] 所有测试用例通过（28+）

### 前端测试
- [ ] 前端应用启动成功
- [ ] 推荐功能正常工作
- [ ] 反馈功能正常工作
- [ ] 异常检测功能正常工作
- [ ] 批量操作正常工作
- [ ] 可视化高亮正确显示

---

## 🐛 常见问题

### 问题 1: 后端服务无法启动

**解决**:
```bash
# 检查 conda 环境
conda env list

# 激活环境
conda activate web-visualizer

# 检查依赖
pip list | grep fastapi
```

### 问题 2: 测试失败

**解决**:
```bash
# 查看详细错误
python test-integration-recommendation.py

# 查看后端日志
tail -f backend/logs/app.log
```

### 问题 3: 前端无法连接后端

**解决**:
1. 确保后端运行在 http://localhost:8001
2. 检查 CORS 配置
3. 查看浏览器控制台错误

---

## 📊 预期性能

| 操作 | 预期时间 |
|------|----------|
| 推荐（budget=10） | < 1s |
| 反馈（10 个样本） | < 0.5s |
| 异常检测（budget=10） | < 1s |
| 前端首次渲染 | < 2s |
| 批量操作 | < 1s |

---

## 📚 更多资源

- [项目状态总结](PROJECT_STATUS_SUMMARY.md)
- [Phase 3 完成总结](backend/PHASE3_COMPLETE.md)
- [完整使用指南](DEEPDEBUGGER_INTEGRATION_GUIDE.md)
- [设计文档](../.kiro/specs/deepdebugger-integration/design.md)

---

## 🎯 下一步

测试通过后：

1. **性能测试**: 测试不同数据集大小和并发请求
2. **Bug 修复**: 修复发现的问题
3. **文档完善**: 完善 API 文档和用户文档
4. **部署准备**: 创建 Docker 镜像，配置生产环境

---

**快速开始，立即测试！** 🚀

