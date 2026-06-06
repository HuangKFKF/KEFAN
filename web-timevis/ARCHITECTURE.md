# DeepDebugger 系统架构文档

**版本**: v1.0.0  
**日期**: 2026-02-07  
**适用人群**: 开发者、架构师、技术负责人

---

## 📋 目录

1. [系统概述](#系统概述)
2. [架构设计](#架构设计)
3. [核心组件](#核心组件)
4. [数据流](#数据流)
5. [技术栈](#技术栈)
6. [部署架构](#部署架构)

---

## 系统概述

### 项目背景

DeepDebugger 是一个智能的深度学习训练辅助工具，集成到 Time-Travelling Visualization Web Platform 中。

### 核心功能

- 🎯 智能样本推荐（Active Learning）
- 🔍 异常样本检测（Anomaly Detection）
- 📊 可视化分析（Visualization）
- 🔄 用户反馈学习（Feedback Learning）

### 设计原则

1. **代码复用**：100% 复用原版 DeepDebugger 算法
2. **模块化**：前后端分离，组件解耦
3. **可扩展**：易于添加新策略和功能
4. **高性能**：缓存优化，响应时间 < 3s
5. **用户友好**：直观的界面，清晰的反馈

---

## 架构设计

### 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户界面层                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Function     │  │ Query        │  │ Visualization│      │
│  │ Panel        │  │ Results      │  │ Canvas       │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ HTTP/WebSocket
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                        API 网关层                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Recommend    │  │ Feedback     │  │ Anomaly      │      │
│  │ Endpoint     │  │ Endpoint     │  │ Endpoint     │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ Service Call
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                        业务逻辑层                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Recommend    │  │ Anomaly      │  │ Data         │      │
│  │ Service      │  │ Detection    │  │ Generator    │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ Algorithm Call
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                        算法层（原版）                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Recommender  │  │ Trajectory   │  │ Active       │      │
│  │ (Vis)        │  │ Manager      │  │ Sampling     │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ Data Access
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                        数据层                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ SQLite       │  │ File         │  │ Cache        │      │
│  │ Database     │  │ Storage      │  │ (TTL/LRU)    │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
```


### 分层架构

#### 1. 用户界面层（Frontend）

**职责**：
- 用户交互
- 数据展示
- 状态管理

**技术栈**：
- React 18
- TypeScript
- Redux Toolkit
- Ant Design

**核心组件**：
- FunctionPanel：功能面板
- QueryResultsPanel：查询结果面板
- VisualizationCanvas：可视化画布
- InspectorPanel：样本详情面板

#### 2. API 网关层（Backend API）

**职责**：
- 请求路由
- 参数验证
- 错误处理
- 响应格式化

**技术栈**：
- FastAPI
- Pydantic
- OpenAPI

**核心端点**：
- `/recommendation/suggest`：推荐样本
- `/recommendation/feedback`：提交反馈
- `/recommendation/anomaly/detect`：检测异常

#### 3. 业务逻辑层（Services）

**职责**：
- 业务逻辑处理
- 算法调用
- 数据转换
- 缓存管理

**核心服务**：
- RecommendationService：推荐服务
- AnomalyDetectionService：异常检测服务
- DataGenerator：数据生成服务
- DataCache：数据缓存服务

#### 4. 算法层（Vis Module）

**职责**：
- 推荐算法
- 异常检测算法
- 轨迹分析

**原版模块**：
- `singleVis.active_sampling.Recommender`
- `singleVis.trajectory_manager.TrajectoryManager`
- `singleVis.active_sampling.TBSampling`

#### 5. 数据层（Data Storage）

**职责**：
- 数据持久化
- 数据缓存
- 文件存储

**存储方案**：
- SQLite：反馈记录、会话信息
- File System：训练数据、模型文件
- Memory Cache：trajectory、uncertainty 数据

---

## 核心组件

### 后端组件

#### 1. RecommendationService

**文件**：`backend/app/services/recommendation_service.py`

**职责**：
- 管理 Recommender 实例
- 执行推荐算法
- 记录用户反馈

**核心方法**：

```python
class RecommendationService:
    def get_or_create_recommender(
        task_id: int, 
        epoch: int
    ) -> Recommender
    
    def suggest_samples(
        task_id: int,
        epoch: int,
        strategy: str,
        budget: int,
        accepted_indices: List[int],
        rejected_indices: List[int]
    ) -> Dict
    
    def record_feedback(
        task_id: int,
        epoch: int,
        accepted_indices: List[int],
        rejected_indices: List[int],
        session_id: str
    ) -> Dict
```

**推荐策略**：
- `interest_potential`：兴趣潜力策略
- `random`：随机采样策略
- `uncertainty`：不确定性策略

**缓存机制**：
- Recommender 实例缓存（TTLCache）
- 缓存大小：100
- 缓存过期时间：30 分钟

#### 2. AnomalyDetectionService

**文件**：`backend/app/services/anomaly_detection_service.py`

**职责**：
- 管理 TrajectoryManager 实例
- 执行异常检测算法
- 返回异常样本和干净样本

**核心方法**：

```python
class AnomalyDetectionService:
    def get_or_create_manager(
        task_id: int,
        epoch: int
    ) -> TrajectoryManager
    
    def detect_anomalies(
        task_id: int,
        epoch: int,
        strategy: str,
        budget: int,
        accepted_indices: List[int],
        rejected_indices: List[int]
    ) -> Dict
```

**检测策略**：
- `tb_sampling`：轨迹采样（无记忆）
- `feedback`：反馈采样（有记忆）

#### 3. DataGenerator

**文件**：`backend/app/services/data_generator.py`

**职责**：
- 生成 trajectory embeddings
- 生成 uncertainty 数据
- 数据预处理

**核心方法**：

```python
def generate_trajectory_embeddings(
    task_id: int,
    epochs: List[int]
) -> np.ndarray

def generate_uncertainties(
    task_id: int,
    epoch: int
) -> np.ndarray
```

**数据格式**：
- Trajectory：(n_samples, n_epochs, 2)
- Uncertainty：(n_samples,)

#### 4. DataCache

**文件**：`backend/app/services/data_cache.py`

**职责**：
- 缓存 trajectory 和 uncertainty 数据
- 管理缓存生命周期
- 提供缓存统计

**缓存策略**：
- TTLCache：时间过期缓存
- LRU：最近最少使用淘汰
- 缓存大小：100
- 缓存过期时间：30 分钟

**性能提升**：
- Trajectory 缓存：2500x 加速
- Uncertainty 缓存：35000x 加速

### 前端组件

#### 1. FunctionPanel

**文件**：`frontend/src/components/FunctionPanel/`

**职责**：
- 策略选择
- Budget 设置
- 触发推荐和检测

**子组件**：
- ActiveLearningTab：主动学习标签
- AnomalyDetectionTab：异常检测标签

**状态管理**：
- Redux：strategy, budget, loading

#### 2. QueryResultsPanel

**文件**：`frontend/src/components/QueryResultsPanel/`

**职责**：
- 显示推荐结果
- 用户反馈交互
- 批量操作

**核心功能**：
- 表格显示（Ant Design Table）
- Accept/Reject 交互
- 批量操作按钮

**性能优化**：
- 虚拟滚动（react-window）
- 增量更新

#### 3. VisualizationCanvas

**文件**：`frontend/src/components/EnhancedVisualization/`

**职责**：
- 2D 嵌入空间可视化
- 样本高亮
- 交互操作

**高亮规则**：
1. 已接受样本：绿色圆形
2. 已拒绝样本：红色圆形
3. 推荐样本：橙色星形
4. 异常样本：红色菱形
5. 干净样本：绿色方形
6. 普通样本：按标签着色

**性能优化**：
- 节流（throttle）
- 增量更新
- useMemo/useCallback

#### 4. InspectorPanel

**文件**：`frontend/src/components/EnhancedInspector/`

**职责**：
- 显示样本详情
- 显示推荐信息
- 显示反馈状态

**显示内容**：
- 样本图片
- 样本索引
- 真实标签
- 模型预测
- 预测置信度
- 推荐分数
- 反馈状态

---

## 数据流

### 推荐流程

```
用户操作
  │
  ├─ 选择策略（Interest Potential / Random / Uncertainty）
  ├─ 设置 Budget（10-100）
  └─ 点击 "Recommend Samples"
  │
  ▼
前端 Redux
  │
  ├─ dispatch(fetchRecommendations)
  └─ 更新 loading 状态
  │
  ▼
API 请求
  │
  ├─ POST /api/v1/recommendation/suggest
  ├─ 请求体：{ task_id, epoch, strategy, budget, ... }
  └─ 超时：10 秒
  │
  ▼
后端 API 端点
  │
  ├─ 参数验证（Pydantic）
  ├─ 错误处理
  └─ 调用 RecommendationService
  │
  ▼
RecommendationService
  │
  ├─ 获取或创建 Recommender 实例
  ├─ 加载 trajectory 和 uncertainty 数据（缓存）
  ├─ 调用原版算法
  │   ├─ interest_potential: sample_batch_init() + sample_batch()
  │   ├─ random: random_sampling()
  │   └─ uncertainty: uncertainty_sampling()
  └─ 返回推荐结果
  │
  ▼
API 响应
  │
  ├─ 响应体：{ suggested_indices, scores, labels, ... }
  └─ 状态码：200
  │
  ▼
前端 Redux
  │
  ├─ 更新 recommendedSamples 状态
  ├─ 更新 loading 状态
  └─ 显示成功通知
  │
  ▼
UI 更新
  │
  ├─ QueryResultsPanel：显示推荐结果表格
  ├─ VisualizationCanvas：高亮推荐样本（橙色星形）
  └─ InspectorPanel：显示样本详情
```

### 反馈流程

```
用户操作
  │
  ├─ 选择 Accept / Reject
  └─ 点击 "Submit Feedback" 或批量操作按钮
  │
  ▼
前端 Redux
  │
  ├─ dispatch(submitFeedback)
  └─ 更新 loading 状态
  │
  ▼
API 请求
  │
  ├─ POST /api/v1/recommendation/feedback
  ├─ 请求体：{ task_id, epoch, accepted_indices, rejected_indices, ... }
  └─ 超时：10 秒
  │
  ▼
后端 API 端点
  │
  ├─ 参数验证（Pydantic）
  ├─ 错误处理
  └─ 调用 RecommendationService
  │
  ▼
RecommendationService
  │
  ├─ 保存反馈到数据库（FeedbackRecord）
  ├─ 更新 FeedbackHistory 内存结构
  └─ 返回反馈统计
  │
  ▼
API 响应
  │
  ├─ 响应体：{ status, message, feedback_count }
  └─ 状态码：200
  │
  ▼
前端 Redux
  │
  ├─ 更新 feedbackHistory 状态
  ├─ 更新 loading 状态
  └─ 显示成功通知
  │
  ▼
UI 更新
  │
  ├─ QueryResultsPanel：更新反馈状态列
  ├─ VisualizationCanvas：更新样本颜色（绿色/红色）
  └─ InspectorPanel：显示反馈状态标签
```

### 异常检测流程

```
用户操作
  │
  ├─ 切换到 "Anomaly Detection" 标签
  ├─ 选择策略（TBSampling / Feedback）
  ├─ 设置 Budget（10-100）
  └─ 点击 "Detect"
  │
  ▼
前端 Redux
  │
  ├─ dispatch(detectAnomalies)
  └─ 更新 loading 状态
  │
  ▼
API 请求
  │
  ├─ POST /api/v1/recommendation/anomaly/detect
  ├─ 请求体：{ task_id, epoch, strategy, budget, ... }
  └─ 超时：10 秒
  │
  ▼
后端 API 端点
  │
  ├─ 参数验证（Pydantic）
  ├─ 错误处理
  └─ 调用 AnomalyDetectionService
  │
  ▼
AnomalyDetectionService
  │
  ├─ 获取或创建 TrajectoryManager 实例
  ├─ 加载 trajectory 数据（缓存）
  ├─ 调用原版算法
  │   ├─ tb_sampling: TBSampling.sample_batch()
  │   └─ feedback: FeedbackSampling.sample_batch()
  └─ 返回异常样本和干净样本
  │
  ▼
API 响应
  │
  ├─ 响应体：{ anomaly_indices, clean_indices, scores, ... }
  └─ 状态码：200
  │
  ▼
前端 Redux
  │
  ├─ 更新 anomalySamples 和 cleanSamples 状态
  ├─ 更新 loading 状态
  └─ 显示成功通知
  │
  ▼
UI 更新
  │
  ├─ QueryResultsPanel：显示异常样本表格
  ├─ VisualizationCanvas：高亮异常样本（红色菱形）和干净样本（绿色方形）
  └─ InspectorPanel：显示异常标记
```

---

## 技术栈

### 后端技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| Python | 3.8+ | 编程语言 |
| FastAPI | 0.100+ | Web 框架 |
| Pydantic | 2.0+ | 数据验证 |
| SQLAlchemy | 2.0+ | ORM |
| NumPy | 1.24+ | 数值计算 |
| scikit-learn | 1.3+ | 机器学习 |
| PyTorch | 2.0+ | 深度学习 |
| cachetools | 5.3+ | 缓存管理 |

### 前端技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| React | 18.2+ | UI 框架 |
| TypeScript | 5.0+ | 类型安全 |
| Redux Toolkit | 1.9+ | 状态管理 |
| Ant Design | 5.0+ | UI 组件库 |
| Plotly.js | 2.26+ | 数据可视化 |
| react-window | 1.8+ | 虚拟滚动 |
| axios | 1.6+ | HTTP 客户端 |

### 原版算法模块

| 模块 | 文件 | 用途 |
|------|------|------|
| Recommender | `Vis/singleVis/active_sampling.py` | 推荐算法 |
| TrajectoryManager | `Vis/singleVis/trajectory_manager.py` | 轨迹管理 |
| TBSampling | `Vis/singleVis/active_sampling.py` | 轨迹采样 |
| FeedbackSampling | `Vis/singleVis/active_sampling.py` | 反馈采样 |

---

## 部署架构

### 开发环境

```
┌─────────────────────────────────────────────────────────────┐
│                        开发机器                              │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    前端开发服务器                     │  │
│  │  - React Dev Server (http://localhost:3000)         │  │
│  │  - Hot Module Replacement                           │  │
│  │  - Source Maps                                      │  │
│  └──────────────────────────────────────────────────────┘  │
│                            │                                │
│                            │ HTTP/WebSocket                 │
│                            ▼                                │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    后端开发服务器                     │  │
│  │  - FastAPI (http://localhost:8001)                  │  │
│  │  - Uvicorn (--reload)                               │  │
│  │  - SQLite Database                                  │  │
│  └──────────────────────────────────────────────────────┘  │
│                            │                                │
│                            │ File System                    │
│                            ▼                                │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    数据存储                           │  │
│  │  - training_dynamic/ (训练数据)                      │  │
│  │  - uploads/ (上传文件)                               │  │
│  │  - logs/ (日志文件)                                  │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 生产环境（Docker）

```
┌─────────────────────────────────────────────────────────────┐
│                        Docker Host                           │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    Nginx 容器                         │  │
│  │  - 反向代理                                           │  │
│  │  - 静态文件服务                                       │  │
│  │  - SSL 终止                                          │  │
│  │  - 负载均衡                                           │  │
│  └──────────────────────────────────────────────────────┘  │
│                            │                                │
│                            │ HTTP                           │
│                            ▼                                │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    前端容器                           │  │
│  │  - React 生产构建                                     │  │
│  │  - Nginx 静态服务器                                   │  │
│  └──────────────────────────────────────────────────────┘  │
│                            │                                │
│                            │ HTTP/WebSocket                 │
│                            ▼                                │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    后端容器                           │  │
│  │  - FastAPI 应用                                       │  │
│  │  - Gunicorn + Uvicorn Workers                        │  │
│  │  - 多进程部署                                         │  │
│  └──────────────────────────────────────────────────────┘  │
│                            │                                │
│                            │ Volume Mount                   │
│                            ▼                                │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    数据卷                             │  │
│  │  - SQLite Database                                   │  │
│  │  - 训练数据                                           │  │
│  │  - 上传文件                                           │  │
│  │  - 日志文件                                           │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 部署配置

#### Docker Compose

```yaml
version: '3.8'

services:
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./frontend/build:/usr/share/nginx/html
    depends_on:
      - backend

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8001:8001"
    environment:
      - DATABASE_URL=sqlite:///./timevis_dev.db
      - VIS_PATH=/app/Vis
    volumes:
      - ./training_dynamic:/app/training_dynamic
      - ./uploads:/app/uploads
      - ./logs:/app/logs
      - ./backend/timevis_dev.db:/app/timevis_dev.db

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "3000:80"
```

---

## 总结

本文档详细介绍了 DeepDebugger 的系统架构。

**关键要点**：

1. **分层架构**：
   - 用户界面层（React）
   - API 网关层（FastAPI）
   - 业务逻辑层（Services）
   - 算法层（Vis Module）
   - 数据层（SQLite + Cache）

2. **核心组件**：
   - 后端：RecommendationService, AnomalyDetectionService
   - 前端：FunctionPanel, QueryResultsPanel, VisualizationCanvas

3. **数据流**：
   - 推荐流程：用户操作 → API 请求 → 算法调用 → UI 更新
   - 反馈流程：用户反馈 → 数据库保存 → 状态更新
   - 异常检测流程：用户操作 → 算法调用 → 结果展示

4. **技术栈**：
   - 后端：Python + FastAPI + NumPy + PyTorch
   - 前端：React + TypeScript + Redux + Ant Design
   - 算法：原版 Vis 模块（100% 复用）

5. **部署架构**：
   - 开发环境：本地开发服务器
   - 生产环境：Docker + Nginx + Gunicorn

**下一步**：

- 📖 阅读 [扩展指南](EXTENSION_GUIDE.md)
- 🔧 查看 [API 使用指南](API_GUIDE.md)
- 🧪 运行 [集成测试](INTEGRATION_TEST_GUIDE.md)

---

**版本**: v1.0.0  
**最后更新**: 2026-02-07  
**维护者**: DeepDebugger Team
