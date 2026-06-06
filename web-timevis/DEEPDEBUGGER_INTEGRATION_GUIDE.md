# DeepDebugger 功能集成 - 使用指南

## 📋 目录

1. [概述](#概述)
2. [快速开始](#快速开始)
3. [后端 API](#后端-api)
4. [前端组件](#前端组件)
5. [完整示例](#完整示例)
6. [故障排除](#故障排除)

---

## 概述

DeepDebugger 功能集成为 web-timevis 系统提供了智能样本推荐（Active Learning）和异常检测能力。

### 核心功能

- **样本推荐**: 基于 uncertainty 和 trajectory 特征的智能推荐
- **用户反馈**: 支持 accept/reject 反馈学习
- **异常检测**: 基于轨迹分析的异常样本识别
- **可视化增强**: 推荐样本高亮显示和交互

### 技术栈

- **后端**: FastAPI + PyTorch + NumPy + scikit-learn
- **前端**: React 18 + TypeScript + Redux Toolkit + Ant Design
- **算法**: 100% 复用原版 DeepDebugger 代码

---

## 快速开始

### 1. 启动后端服务

```bash
# 在 WSL 环境中
cd /mnt/d/training-visualizer-main/web-timevis/backend

# 激活 conda 环境
source ~/miniconda3/etc/profile.d/conda.sh
conda activate web-visualizer

# 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 2. 启动前端服务

```bash
cd /mnt/d/training-visualizer-main/web-timevis/frontend

# 安装依赖（首次）
npm install

# 启动开发服务器
npm start
```

### 3. 访问应用

打开浏览器访问: `http://localhost:3000`

---

## 后端 API

### 1. 推荐 API

**端点**: `POST /api/v1/recommendation/suggest`

**请求示例**:
```json
{
  "task_id": "training_dynamic",
  "epoch": 3,
  "strategy": "interest_potential",
  "budget": 10,
  "accepted_indices": [],
  "rejected_indices": []
}
```

**响应示例**:
```json
{
  "suggested_indices": [1234, 5678, 9012],
  "scores": [0.95, 0.87, 0.82],
  "labels": [3, 7, 2],
  "predictions": [3, 7, 2],
  "confidences": [0.92, 0.85, 0.78],
  "metadata": {
    "strategy": "interest_potential",
    "total_samples": 10,
    "computation_time": 0.856
  },
  "session_id": "uuid-string"
}
```

**策略说明**:
- `interest_potential`: 综合 uncertainty + trajectory 特征（推荐）
- `random`: 随机采样
- `uncertainty`: 基于不确定性采样

### 2. 反馈 API

**端点**: `POST /api/v1/recommendation/feedback`

**请求示例**:
```json
{
  "task_id": "training_dynamic",
  "epoch": 3,
  "accepted_indices": [100, 200, 300],
  "rejected_indices": [400, 500],
  "session_id": "uuid-string"
}
```

**响应示例**:
```json
{
  "status": "success",
  "message": "Feedback recorded successfully",
  "feedback_count": {
    "accepted": 3,
    "rejected": 2,
    "total": 5
  }
}
```

### 3. 异常检测 API

**端点**: `POST /api/v1/recommendation/anomaly/detect`

**请求示例**:
```json
{
  "task_id": "training_dynamic",
  "epoch": 3,
  "strategy": "tb_sampling",
  "budget": 10
}
```

**响应示例**:
```json
{
  "anomaly_indices": [1234, 5678],
  "clean_indices": [111, 222],
  "scores": [0.95, 0.87],
  "labels": [3, 7],
  "metadata": {
    "strategy": "tb_sampling",
    "total_anomalies": 10,
    "computation_time": 0.923
  }
}
```

**策略说明**:
- `tb_sampling`: 基于轨迹的无记忆采样
- `feedback`: 基于反馈的有记忆采样

---

## 前端组件

### 1. FunctionPanel

功能面板，提供推荐和异常检测入口。

```tsx
import FunctionPanel from './components/FunctionPanel';

<FunctionPanel
  taskId="training_dynamic"
  currentEpoch={3}
/>
```

**功能**:
- 策略选择（3 种推荐策略，2 种异常检测策略）
- Budget 设置（1-100）
- 实时反馈统计

### 2. QueryResultsPanel

查询结果面板，显示推荐样本和反馈操作。

```tsx
import QueryResultsPanel from './components/QueryResultsPanel';

<QueryResultsPanel
  taskId="training_dynamic"
  currentEpoch={3}
  onShowSelection={() => console.log('Show selection')}
/>
```

**功能**:
- 表格显示推荐结果
- Accept/Reject 单个样本
- 批量操作（Accept All, Reject All, More Recommend）
- 反馈统计

### 3. VisualizationCanvas

增强的可视化画布，支持样本高亮。

```tsx
import { VisualizationCanvas } from './components/EnhancedVisualization';

<VisualizationCanvas
  embedding={embeddingData}
  labels={labels}
  predictions={predictions}
  onPointClick={(index) => setSelectedIndex(index)}
  onPointHover={(index) => console.log('Hovered:', index)}
  width={800}
  height={600}
/>
```

**高亮规则**:
- 推荐样本：橙色星形
- 已接受样本：绿色圆形，深绿色边框
- 已拒绝样本：红色圆形，深红色边框
- 异常样本：红色菱形
- 干净样本：绿色方形
- 普通样本：按标签着色

### 4. InspectorPanel

增强的检查面板，显示样本详情和推荐信息。

```tsx
import { InspectorPanel } from './components/EnhancedInspector';

<InspectorPanel
  selectedIndex={selectedIndex}
  taskId="training_dynamic"
  labels={labels}
  predictions={predictions}
  confidences={confidences}
/>
```

**显示信息**:
- 样本基本信息（Index, Label, Prediction, Confidence）
- 推荐信息（Score, Strategy）
- 反馈状态（Accept/Reject/Pending）
- 异常标记
- 样本图片（懒加载）

### 5. ErrorBoundary

错误边界组件，捕获组件树错误。

```tsx
import ErrorBoundary from './components/ErrorBoundary';

<ErrorBoundary>
  <YourComponent />
</ErrorBoundary>
```

### 6. LoadingOverlay

全屏加载指示器。

```tsx
import LoadingOverlay from './components/LoadingOverlay';

<LoadingOverlay loading={isLoading} tip="Processing...">
  <YourContent />
</LoadingOverlay>
```

---

## 完整示例

### 集成页面示例

```tsx
import React, { useState } from 'react';
import { Layout, Row, Col, Card } from 'antd';
import { useAppDispatch, useAppSelector } from '../hooks/redux';

// Components
import FunctionPanel from '../components/FunctionPanel';
import QueryResultsPanel from '../components/QueryResultsPanel';
import { VisualizationCanvas } from '../components/EnhancedVisualization';
import { InspectorPanel } from '../components/EnhancedInspector';
import ErrorBoundary from '../components/ErrorBoundary';

const RecommendationPage: React.FC = () => {
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const { loading } = useAppSelector(state => state.recommendation);

  return (
    <ErrorBoundary>
      <Layout>
        {/* Left Sidebar */}
        <Layout.Sider width={320}>
          <FunctionPanel
            taskId="training_dynamic"
            currentEpoch={3}
          />
        </Layout.Sider>

        {/* Main Content */}
        <Layout.Content>
          <Row gutter={16}>
            {/* Visualization */}
            <Col span={16}>
              <Card title="Visualization">
                <VisualizationCanvas
                  embedding={embeddingData}
                  labels={labels}
                  predictions={predictions}
                  onPointClick={setSelectedIndex}
                />
              </Card>
            </Col>

            {/* Inspector */}
            <Col span={8}>
              <InspectorPanel
                selectedIndex={selectedIndex}
                taskId="training_dynamic"
                labels={labels}
                predictions={predictions}
                confidences={confidences}
              />
            </Col>

            {/* Query Results */}
            <Col span={24}>
              <QueryResultsPanel
                taskId="training_dynamic"
                currentEpoch={3}
              />
            </Col>
          </Row>
        </Layout.Content>
      </Layout>
    </ErrorBoundary>
  );
};

export default RecommendationPage;
```

### Redux 使用示例

```tsx
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import {
  fetchRecommendations,
  submitFeedback,
  detectAnomalies,
  addFeedback,
  clearFeedback
} from '../store/slices/recommendationSlice';

// 获取推荐
const handleRecommend = () => {
  dispatch(fetchRecommendations({
    task_id: 'training_dynamic',
    epoch: 3,
    strategy: 'interest_potential',
    budget: 10,
    accepted_indices: acceptedIndices,
    rejected_indices: rejectedIndices
  }));
};

// 提交反馈
const handleSubmitFeedback = () => {
  dispatch(submitFeedback({
    task_id: 'training_dynamic',
    epoch: 3,
    accepted_indices: acceptedIndices,
    rejected_indices: rejectedIndices
  }));
};

// 检测异常
const handleDetectAnomalies = () => {
  dispatch(detectAnomalies({
    task_id: 'training_dynamic',
    epoch: 3,
    strategy: 'tb_sampling',
    budget: 10
  }));
};

// 添加单个反馈
const handleFeedback = (index: number, type: 'accept' | 'reject') => {
  dispatch(addFeedback({ index, type }));
};

// 清除反馈
const handleClearFeedback = () => {
  dispatch(clearFeedback());
};
```

### 通知使用示例

```tsx
import {
  notifyRecommendationSuccess,
  notifyFeedbackSuccess,
  notifyAnomalySuccess,
  notifyAPIError,
  showSuccess,
  showError
} from '../utils/notification';

// 推荐成功
notifyRecommendationSuccess(10, 'interest_potential');

// 反馈成功
notifyFeedbackSuccess(5, 3);

// 异常检测成功
notifyAnomalySuccess(8, 2);

// API 错误
notifyAPIError({ message: 'Failed to fetch data' });

// 简单消息
showSuccess('Operation completed successfully');
showError('An error occurred');
```

---

## 故障排除

### 1. 后端服务无法启动

**问题**: `ModuleNotFoundError: No module named 'singleVis'`

**解决方案**:
```bash
# 检查 Vis 模块路径配置
cat web-timevis/backend/app/core/paths.py

# 确保路径正确
VIS_PATH = "/mnt/d/training-visualizer-main/Vis"
```

### 2. 推荐 API 返回错误

**问题**: `DataNotFoundError: Trajectory data not found`

**解决方案**:
```bash
# 生成 trajectory embeddings
cd web-timevis/backend
python test_trajectory_generation.py

# 生成 uncertainties
python test_uncertainty_generation.py
```

### 3. 前端组件无法显示

**问题**: Redux store 未正确配置

**解决方案**:
```tsx
// 检查 store.ts
import recommendationReducer from './slices/recommendationSlice';

export const store = configureStore({
  reducer: {
    // ...
    recommendation: recommendationReducer,
  },
});
```

### 4. 样本图片无法加载

**问题**: 404 错误

**解决方案**:
```bash
# 检查 sprite 图片路径
ls training_dynamic/sprites/

# 确保 API 端点正确
# GET /api/v1/visualization/{task_id}/sprite/{index}
```

### 5. 性能问题

**问题**: 推荐响应时间过长

**解决方案**:
```python
# 检查缓存配置
# web-timevis/backend/app/services/data_cache.py

# 调整缓存大小和 TTL
cache = TTLCache(maxsize=10, ttl=1800)  # 30 minutes
```

### 6. 内存不足

**问题**: 大数据集导致内存溢出

**解决方案**:
```python
# 减少 period 参数
recommender = Recommender(
    uncertainty=uncertainty,
    embeddings_2d=embeddings_2d,
    cls_num=30,
    period=50  # 从 80 减少到 50
)
```

---

## 性能优化建议

### 后端优化

1. **启用缓存**: 确保 data_cache 正常工作
2. **并行计算**: 使用 ThreadPoolExecutor 并行聚类
3. **减少数据加载**: 只加载必要的 epoch 数据
4. **优化聚类参数**: 调整 cls_num 和 period

### 前端优化

1. **虚拟滚动**: Table 组件已内置
2. **懒加载**: 图片使用 Ant Design Image 组件
3. **Memo 优化**: 使用 useMemo 和 useCallback
4. **按需加载**: 只在需要时加载组件

---

## 最佳实践

### 1. 推荐策略选择

- **初始推荐**: 使用 `interest_potential` 策略
- **快速探索**: 使用 `random` 策略
- **精确标注**: 使用 `uncertainty` 策略

### 2. Budget 设置

- **小数据集** (< 1000): budget = 10-20
- **中数据集** (1000-10000): budget = 20-50
- **大数据集** (> 10000): budget = 50-100

### 3. 反馈频率

- 每推荐 10-20 个样本后提交一次反馈
- 避免频繁提交（影响性能）
- 批量操作优于单个操作

### 4. 异常检测

- 先使用 `tb_sampling` 快速识别
- 再使用 `feedback` 策略精确定位
- 结合可视化人工验证

---

## 联系和支持

如有问题或建议，请联系开发团队或查看项目文档。

**相关文档**:
- [Phase 1 完成总结](web-timevis/backend/PHASE1_COMPLETE.md)
- [Phase 2 完成总结](web-timevis/backend/PHASE2_COMPLETE.md)
- [设计文档](.kiro/specs/deepdebugger-integration/design.md)
- [任务列表](.kiro/specs/deepdebugger-integration/tasks.md)
