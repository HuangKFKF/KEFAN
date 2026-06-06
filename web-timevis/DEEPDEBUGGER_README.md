# DeepDebugger 功能集成

## 🎯 快速开始

### 1. 启动后端

```bash
cd web-timevis/backend
conda activate web-visualizer
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 2. 启动前端

```bash
cd web-timevis/frontend
npm start
```

### 3. 使用功能

访问 `http://localhost:3000` 并导航到推荐页面。

---

## 📚 核心功能

### 样本推荐
- **3 种策略**: Interest Potential, Random, Uncertainty
- **智能学习**: 基于用户反馈调整推荐
- **高性能**: < 1 秒响应时间

### 异常检测
- **2 种策略**: TB Sampling, Feedback Sampling
- **轨迹分析**: 基于速度和加速度聚类
- **可视化**: 异常样本高亮显示

### 用户反馈
- **单个操作**: Accept/Reject 单个样本
- **批量操作**: Accept All, Reject All
- **实时统计**: 显示反馈数量

---

## 🎨 可视化高亮

- 🟠 **推荐样本**: 橙色星形
- 🟢 **已接受**: 绿色圆形 + 深绿边框
- 🔴 **已拒绝**: 红色圆形 + 深红边框
- 💎 **异常样本**: 红色菱形
- 🟩 **干净样本**: 绿色方形

---

## 📖 文档

- [完整使用指南](DEEPDEBUGGER_INTEGRATION_GUIDE.md)
- [项目总结](DEEPDEBUGGER_INTEGRATION_SUMMARY.md)
- [Phase 1 总结](backend/PHASE1_COMPLETE.md)
- [Phase 2 总结](backend/PHASE2_COMPLETE.md)

---

## 🚀 API 示例

### 推荐样本

```bash
curl -X POST http://localhost:8001/api/v1/recommendation/suggest \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "training_dynamic",
    "epoch": 3,
    "strategy": "interest_potential",
    "budget": 10
  }'
```

### 提交反馈

```bash
curl -X POST http://localhost:8001/api/v1/recommendation/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "training_dynamic",
    "epoch": 3,
    "accepted_indices": [100, 200],
    "rejected_indices": [300, 400]
  }'
```

### 检测异常

```bash
curl -X POST http://localhost:8001/api/v1/recommendation/anomaly/detect \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "training_dynamic",
    "epoch": 3,
    "strategy": "tb_sampling",
    "budget": 10
  }'
```

---

## ✅ 完成状态

- ✅ Phase 1: 后端算法集成（14/14 任务）
- ✅ Phase 2: 前端界面开发（19/22 任务）
- ⏳ Phase 3: 集成测试（待开始）
- ⏳ Phase 4: 文档和部署（待开始）

---

## 🎓 技术栈

**后端**: FastAPI + PyTorch + NumPy + scikit-learn

**前端**: React 18 + TypeScript + Redux Toolkit + Ant Design

**算法**: 100% 复用原版 DeepDebugger 代码

---

## 📊 性能指标

- ⚡ 推荐响应: < 1 秒
- 🚀 缓存提升: 2000x+
- 🎯 帧率: > 60 FPS
- 💾 内存: < 1 GB

---

## 🔧 故障排除

### 后端无法启动

```bash
# 检查 Vis 模块路径
cat backend/app/core/paths.py

# 生成必要数据
python backend/test_trajectory_generation.py
python backend/test_uncertainty_generation.py
```

### 前端组件无法显示

```bash
# 检查 Redux store 配置
cat frontend/src/store/store.ts

# 确保 recommendationReducer 已注册
```

---

## 📞 支持

查看完整文档或联系开发团队获取帮助。
