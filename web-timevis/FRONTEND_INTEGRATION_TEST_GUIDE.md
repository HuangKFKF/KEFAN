# DeepDebugger 前端集成测试指南

## 📋 概述

本指南说明如何进行 DeepDebugger 功能的前端集成测试，验证 UI 组件、用户交互和可视化功能是否正常工作。

---

## 🚀 快速开始

### 1. 启动后端服务

在 WSL 终端中：

```bash
cd /mnt/d/training-visualizer-main/web-timevis/backend
source ~/miniconda3/etc/profile.d/conda.sh
conda activate web-visualizer
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 2. 启动前端应用

在另一个终端中：

```bash
cd /mnt/d/training-visualizer-main/web-timevis/frontend
npm start
```

前端应用将在 http://localhost:3000 启动

### 3. 打开浏览器

访问: http://localhost:3000

---

## 📝 测试清单

### Phase 3 - Task 14.2: 测试反馈流程

#### 测试步骤

**步骤 1: 获取推荐样本**

1. 打开 DeepDebugger 功能页面
2. 在 "Active Learning" 标签页中：
   - 选择策略：Interest Potential
   - 设置 Budget：10
   - 点击 "Recommend Samples" 按钮
3. 验证：
   - [ ] 显示 Loading 状态
   - [ ] 成功通知显示："Successfully recommended 10 samples"
   - [ ] QueryResultsPanel 显示 10 个推荐样本
   - [ ] 表格包含列：Index, Label, Prediction, Confidence, Score, Feedback
   - [ ] 可视化中推荐样本高亮为橙色星形

**步骤 2: 单个样本反馈**

1. 在 QueryResultsPanel 中：
   - 对第 1 个样本选择 "Accept"
   - 对第 2 个样本选择 "Reject"
   - 对第 3 个样本选择 "Accept"
2. 验证：
   - [ ] Radio 按钮状态正确更新
   - [ ] 反馈统计更新：Accepted: 2, Rejected: 1, Pending: 7
   - [ ] 可视化中：
     - 已接受样本变为绿色圆形（深绿边框）
     - 已拒绝样本变为红色圆形（深红边框）

**步骤 3: 批量接受操作**

1. 点击 "Accept All" 按钮
2. 验证：
   - [ ] 所有样本的 Feedback 列显示 "Accept"
   - [ ] 反馈统计：Accepted: 10, Rejected: 0, Pending: 0
   - [ ] 可视化中所有推荐样本变为绿色圆形

**步骤 4: 批量拒绝操作**

1. 点击 "Recommend Samples" 获取新推荐
2. 点击 "Reject All" 按钮
3. 验证：
   - [ ] 所有样本的 Feedback 列显示 "Reject"
   - [ ] 反馈统计：Accepted: 0, Rejected: 10, Pending: 0
   - [ ] 可视化中所有推荐样本变为红色圆形

**步骤 5: 提交反馈并获取新推荐**

1. 点击 "Recommend Samples" 获取推荐
2. 对前 5 个样本选择 "Accept"，后 5 个选择 "Reject"
3. 点击 "More Recommend" 按钮
4. 验证：
   - [ ] 显示成功通知："Feedback submitted successfully"
   - [ ] 获取新的 10 个推荐样本
   - [ ] 新推荐不包含已接受的样本
   - [ ] 新推荐不包含已拒绝的样本
   - [ ] 反馈统计重置：Pending: 10

**步骤 6: 显示选中样本**

1. 对一些样本进行反馈（Accept/Reject）
2. 点击 "Show Selection" 按钮
3. 验证：
   - [ ] 可视化聚焦到已反馈的样本
   - [ ] 已反馈样本高亮显示
   - [ ] 可以清楚看到绿色（Accept）和红色（Reject）样本

---

### Phase 3 - Task 14.3: 测试异常检测流程

#### 测试步骤

**步骤 1: TB Sampling 异常检测**

1. 切换到 "Anomaly Detection" 标签页
2. 选择策略：TBSampling
3. 设置 Budget：10
4. 点击 "Detect" 按钮
5. 验证：
   - [ ] 显示 Loading 状态
   - [ ] 成功通知显示："Detected 10 anomalies"
   - [ ] QueryResultsPanel 显示异常样本
   - [ ] 可视化中异常样本显示为红色菱形
   - [ ] 干净样本显示为绿色方形

**步骤 2: Feedback Sampling 异常检测**

1. 选择策略：Feedback
2. 设置 Budget：10
3. 点击 "Detect" 按钮
4. 对检测到的异常样本进行反馈：
   - 接受前 3 个异常样本
   - 拒绝前 3 个干净样本
5. 再次点击 "Detect" 按钮
6. 验证：
   - [ ] 新检测结果基于反馈调整
   - [ ] 新异常不包含已接受的样本
   - [ ] 新干净样本不包含已拒绝的样本

**步骤 3: 异常检测与推荐结合**

1. 执行异常检测（TBSampling, budget=10）
2. 对异常样本进行反馈（接受 3 个，拒绝 3 个）
3. 切换到 "Active Learning" 标签页
4. 点击 "More Recommend" 获取推荐
5. 验证：
   - [ ] 推荐考虑了异常检测的反馈
   - [ ] 推荐不包含已反馈的样本

---

### Phase 3 - Task 14.4: 测试批量操作

#### 测试步骤

**测试 1: Accept All 功能**

1. 获取 20 个推荐样本
2. 点击 "Accept All" 按钮
3. 验证：
   - [ ] 所有 20 个样本标记为 Accept
   - [ ] 反馈统计：Accepted: 20
   - [ ] 可视化中所有样本变为绿色圆形
   - [ ] 操作响应快速（< 1s）

**测试 2: Reject All 功能**

1. 获取 20 个推荐样本
2. 点击 "Reject All" 按钮
3. 验证：
   - [ ] 所有 20 个样本标记为 Reject
   - [ ] 反馈统计：Rejected: 20
   - [ ] 可视化中所有样本变为红色圆形
   - [ ] 操作响应快速（< 1s）

**测试 3: Show Selection 功能**

1. 获取推荐样本
2. 对部分样本进行反馈（混合 Accept/Reject）
3. 点击 "Show Selection" 按钮
4. 验证：
   - [ ] 可视化聚焦到已反馈样本
   - [ ] 已反馈样本清晰可见
   - [ ] 可以区分 Accept（绿色）和 Reject（红色）

**测试 4: 大量样本批量操作**

1. 获取 100 个推荐样本
2. 点击 "Accept All"
3. 验证：
   - [ ] 所有样本正确标记
   - [ ] 表格正确显示（分页）
   - [ ] 可视化正确更新
   - [ ] 性能良好（< 2s）

---

## 🎨 可视化验证

### 样本高亮规则（优先级从高到低）

1. **已接受样本**
   - 颜色：绿色圆形
   - 边框：深绿色
   - 大小：10
   - 验证：点击样本，Inspector 显示 "Accept" 标签

2. **已拒绝样本**
   - 颜色：红色圆形
   - 边框：深红色
   - 大小：10
   - 验证：点击样本，Inspector 显示 "Reject" 标签

3. **推荐样本**
   - 颜色：橙色星形
   - 边框：深橙色
   - 大小：12
   - 验证：点击样本，Inspector 显示推荐分数

4. **异常样本**
   - 颜色：红色菱形
   - 边框：深红色
   - 大小：10
   - 验证：点击样本，Inspector 显示 "Anomaly" 标记

5. **干净样本**
   - 颜色：绿色方形
   - 边框：深绿色
   - 大小：8
   - 验证：点击样本，Inspector 显示 "Clean" 标记

6. **普通样本**
   - 颜色：按标签着色
   - 形状：圆形
   - 大小：5

### 可视化交互测试

**点击交互**:
1. 点击推荐样本
2. 验证：
   - [ ] Inspector 显示样本详情
   - [ ] 显示推荐分数
   - [ ] 显示推荐策略
   - [ ] 显示反馈状态

**悬停交互**:
1. 鼠标悬停在样本上
2. 验证：
   - [ ] 显示 Tooltip
   - [ ] 包含 Index, Label, Prediction
   - [ ] 如果是推荐样本，显示分数

**缩放和平移**:
1. 使用鼠标滚轮缩放
2. 拖动画布平移
3. 验证：
   - [ ] 缩放流畅
   - [ ] 平移流畅
   - [ ] 样本高亮保持正确

---

## 🔍 Inspector Panel 验证

### 推荐样本 Inspector

点击推荐样本，验证 Inspector 显示：

- [ ] 样本索引（Index）
- [ ] 真实标签（Label）
- [ ] 预测标签（Prediction）
- [ ] 置信度（Confidence）
- [ ] 推荐分数（Score）
- [ ] 推荐策略（Strategy）
- [ ] 反馈状态标签（Accept/Reject/Pending）
- [ ] 样本图片（如果有）

### 异常样本 Inspector

点击异常样本，验证 Inspector 显示：

- [ ] 样本索引
- [ ] 真实标签
- [ ] 预测标签
- [ ] 异常标记（红色 "Anomaly" 标签）
- [ ] 样本图片

### 干净样本 Inspector

点击干净样本，验证 Inspector 显示：

- [ ] 样本索引
- [ ] 真实标签
- [ ] 预测标签
- [ ] 干净标记（绿色 "Clean" 标签）
- [ ] 样本图片

---

## 📊 性能验证

### 前端性能指标

| 操作 | 目标 | 验证方法 |
|------|------|----------|
| 首次渲染 | < 2s | 打开页面计时 |
| 推荐请求 | < 3s | 点击按钮到显示结果 |
| 反馈更新 | < 100ms | 选择 Radio 到 UI 更新 |
| 批量操作 | < 1s | Accept All/Reject All |
| 可视化更新 | < 500ms | 反馈后可视化更新 |
| 表格渲染 | < 1s | 100 个样本渲染 |

### 性能测试步骤

1. **首次渲染性能**
   - 打开浏览器开发者工具（F12）
   - 切换到 Performance 标签
   - 刷新页面
   - 验证首次渲染 < 2s

2. **交互响应性能**
   - 点击 "Recommend Samples"
   - 观察 Loading 状态
   - 验证响应时间 < 3s

3. **批量操作性能**
   - 获取 100 个推荐样本
   - 点击 "Accept All"
   - 验证操作完成 < 1s

4. **可视化性能**
   - 打开 Performance 标签
   - 记录可视化更新
   - 验证帧率 > 30 FPS

---

## 🐛 常见问题

### 问题 1: 推荐样本不显示

**症状**: 点击 "Recommend Samples" 后没有结果

**检查**:
1. 打开浏览器控制台（F12）
2. 查看是否有错误信息
3. 检查 Network 标签，查看 API 请求状态
4. 验证后端服务是否运行

**解决**:
- 确保后端服务运行在 http://localhost:8001
- 检查 CORS 配置
- 查看后端日志

### 问题 2: 可视化不更新

**症状**: 反馈后可视化没有变化

**检查**:
1. 打开 Redux DevTools
2. 查看 recommendationSlice 状态
3. 验证 feedback 数组是否更新

**解决**:
- 刷新页面
- 清除浏览器缓存
- 检查 Redux 状态更新逻辑

### 问题 3: 样本高亮不正确

**症状**: 样本颜色或形状不符合预期

**检查**:
1. 打开 React DevTools
2. 查看 VisualizationCanvas 组件 props
3. 验证 recommendedIndices, acceptedIndices, rejectedIndices

**解决**:
- 检查样本高亮优先级逻辑
- 验证 Redux 状态
- 查看 getPointStyle 函数

### 问题 4: 批量操作失败

**症状**: Accept All/Reject All 不工作

**检查**:
1. 打开控制台查看错误
2. 验证 Redux action 是否触发
3. 检查 API 请求是否成功

**解决**:
- 检查 Redux thunk 逻辑
- 验证 API 端点
- 查看后端日志

---

## ✅ 测试检查清单

### 基础功能
- [ ] FunctionPanel 正常渲染
- [ ] QueryResultsPanel 正常渲染
- [ ] VisualizationCanvas 正常渲染
- [ ] InspectorPanel 正常渲染
- [ ] Tab 切换正常工作

### 推荐功能
- [ ] Interest Potential 策略正常
- [ ] Random 策略正常
- [ ] Uncertainty 策略正常
- [ ] 不同 budget 值正常
- [ ] 推荐结果正确显示

### 反馈功能
- [ ] 单个样本反馈正常
- [ ] 批量 Accept 正常
- [ ] 批量 Reject 正常
- [ ] More Recommend 正常
- [ ] Show Selection 正常
- [ ] 反馈统计正确

### 异常检测功能
- [ ] TBSampling 策略正常
- [ ] Feedback 策略正常
- [ ] 异常样本正确显示
- [ ] 干净样本正确显示

### 可视化功能
- [ ] 推荐样本高亮（橙色星形）
- [ ] 已接受样本高亮（绿色圆形）
- [ ] 已拒绝样本高亮（红色圆形）
- [ ] 异常样本高亮（红色菱形）
- [ ] 干净样本高亮（绿色方形）
- [ ] 点击交互正常
- [ ] 悬停交互正常

### Inspector 功能
- [ ] 推荐信息显示
- [ ] 反馈状态显示
- [ ] 异常标记显示
- [ ] 样本图片显示

### 错误处理
- [ ] Loading 状态显示
- [ ] 成功通知显示
- [ ] 错误通知显示
- [ ] ErrorBoundary 正常工作

### 性能指标
- [ ] 首次渲染 < 2s
- [ ] 推荐响应 < 3s
- [ ] 反馈更新 < 100ms
- [ ] 批量操作 < 1s
- [ ] 可视化流畅 > 30 FPS

---

## 📝 测试报告模板

### 测试信息

- **测试日期**: ___________
- **测试人员**: ___________
- **浏览器**: ___________
- **前端版本**: ___________
- **后端版本**: ___________

### 测试结果

| 测试项 | 状态 | 备注 |
|--------|------|------|
| 推荐流程 | ☐ Pass ☐ Fail | |
| 反馈流程 | ☐ Pass ☐ Fail | |
| 异常检测流程 | ☐ Pass ☐ Fail | |
| 批量操作 | ☐ Pass ☐ Fail | |
| 可视化功能 | ☐ Pass ☐ Fail | |
| Inspector 功能 | ☐ Pass ☐ Fail | |
| 性能指标 | ☐ Pass ☐ Fail | |

### 发现的问题

1. ___________
2. ___________
3. ___________

### 总体评价

☐ 所有测试通过  
☐ 部分测试失败  
☐ 需要修复后重测

---

## 📚 相关文档

- [集成测试指南](INTEGRATION_TEST_GUIDE.md) - 后端集成测试
- [Phase 2 完成总结](backend/PHASE2_COMPLETE.md) - 前端实现总结
- [Phase 3 进度](backend/PHASE3_PROGRESS.md) - Phase 3 进度追踪
- [设计文档](../.kiro/specs/deepdebugger-integration/design.md) - 系统设计

---

**最后更新**: 2026-02-06

