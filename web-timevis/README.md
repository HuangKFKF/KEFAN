# Time-Travelling Visualization Web Platform

一个强大的时间旅行可视化Web平台，支持深度学习模型训练过程的动态可视化。

## ✨ 主要特性

- 🚀 **现代化Web界面** - React + TypeScript + Ant Design
- 📊 **实时可视化** - 动态嵌入空间可视化和训练指标
- 🔄 **时间旅行动画** - 观察模型训练过程的演化
- 📡 **实时通信** - WebSocket实时进度更新
- 🎯 **多训练模式** - 支持Proxy和Active Learning模式
- 📁 **文件管理** - 拖拽上传和数据集管理
- ⚙️ **灵活配置** - 可配置的训练参数和可视化设置
- 🤖 **DeepDebugger集成** - 智能样本推荐和异常检测（NEW!）

## 🏗️ 系统架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   React前端     │    │   FastAPI后端   │    │   训练服务      │
│                 │    │                 │    │                 │
│ • 用户界面      │◄──►│ • RESTful API   │◄──►│ • Proxy模式     │
│ • 状态管理      │    │ • WebSocket     │    │ • Active Learning│
│ • 实时更新      │    │ • 任务管理      │    │ • 进度回调      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   浏览器通知    │    │   SQLite数据库  │    │   文件存储      │
│                 │    │                 │    │                 │
│ • 训练完成      │    │ • 任务状态      │    │ • 数据集文件    │
│ • 系统通知      │    │ • 可视化数据    │    │ • 训练结果      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🚀 快速开始

### 环境要求

- Python 3.8+
- Node.js 16+
- npm 或 yarn

### 安装和启动

#### 方法1: 一键启动（推荐）

```bash
# 克隆项目
git clone <repository-url>
cd web-timevis

# 启动完整开发环境（前端+后端）
python start-full-dev.py
```

#### 方法2: 分别启动

```bash
# 启动后端API服务器
python start-dev-server.py

# 在另一个终端启动前端
python start-frontend.py
```

#### 方法3: 手动启动

```bash
# 后端
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001

# 前端
cd frontend
npm install
npm start
```

### 访问地址

- **前端应用**: http://localhost:3000
- **后端API**: http://localhost:8001
- **API文档**: http://localhost:8001/docs
- **健康检查**: http://localhost:8001/health

### DeepDebugger 功能演示

```bash
# 快速演示 DeepDebugger 功能
python demo-deepdebugger.py

# 运行集成测试
python run-integration-tests.py

# 运行性能测试
python test-performance.py

# 运行缓存优化测试
python test-cache-optimization.py
```

演示内容：
- ✅ 智能样本推荐（3种策略）
- ✅ 用户反馈学习
- ✅ 基于反馈的增量推荐
- ✅ 异常样本检测
- ✅ 策略对比
- ✅ 性能测试

测试结果：
- ✅ 28+ 测试用例全部通过
- ✅ 推荐响应时间 < 2s（目标 < 3s）
- ✅ 缓存加速比 > 2000x
- ✅ 100% 功能覆盖

详细文档：[DeepDebugger 集成指南](DEEPDEBUGGER_README.md)

## 📖 使用指南

### 1. 上传数据集

1. 访问"数据上传"页面
2. 拖拽或点击上传数据集文件（支持ZIP、TAR、7Z格式）
3. 等待上传完成

### 2. 创建训练任务

1. 访问"训练任务"页面
2. 点击"创建训练任务"
3. 选择数据集和训练模式（Proxy或Active Learning）
4. 配置训练参数（轮数、学习率等）
5. 点击"开始训练"

### 3. 监控训练进度

1. 在训练任务列表中查看实时进度
2. 观察实时指标更新（Loss、准确率等）
3. 接收浏览器通知（训练完成/失败）

### 4. 查看可视化

1. 访问"可视化"页面
2. 选择已完成的训练任务
3. 使用动画控制器观察时间旅行可视化
4. 查看训练指标图表

### 5. 系统设置

1. 访问"设置"页面
2. 配置可视化参数、通知设置等
3. 保存设置

### 6. DeepDebugger 功能（NEW!）

#### 智能样本推荐
1. 访问 DeepDebugger 功能页面
2. 选择推荐策略（Interest Potential / Random / Uncertainty）
3. 设置推荐数量（Budget）
4. 点击"Recommend Samples"获取推荐
5. 在可视化中查看推荐样本（橙色星形高亮）

#### 用户反馈学习
1. 对推荐样本进行反馈（Accept / Reject）
2. 点击"More Recommend"获取基于反馈的新推荐
3. 系统自动学习用户偏好，优化后续推荐

#### 异常检测
1. 切换到"Anomaly Detection"标签
2. 选择检测策略（TBSampling / Feedback）
3. 点击"Detect"执行异常检测
4. 查看异常样本（红色菱形）和干净样本（绿色方形）

#### 批量操作
- **Accept All**: 接受所有推荐样本
- **Reject All**: 拒绝所有推荐样本
- **Show Selection**: 在可视化中聚焦已反馈样本

详细使用指南：[DEEPDEBUGGER_INTEGRATION_GUIDE.md](DEEPDEBUGGER_INTEGRATION_GUIDE.md)

## 🔧 开发说明

### 项目结构

```
web-timevis/
├── backend/                    # 后端代码
│   ├── app/
│   │   ├── api/               # API路由
│   │   │   └── v1/
│   │   │       └── endpoints/ # API端点
│   │   ├── core/              # 核心配置
│   │   ├── models/            # 数据模型
│   │   ├── services/          # 业务服务
│   │   └── main.py           # 应用入口
│   └── requirements.txt       # Python依赖
├── frontend/                   # 前端代码
│   ├── src/
│   │   ├── components/        # React组件
│   │   ├── pages/            # 页面组件
│   │   ├── store/            # Redux状态管理
│   │   ├── services/         # 服务层
│   │   └── App.tsx           # 应用入口
│   └── package.json          # Node.js依赖
├── docker-compose.yml         # Docker编排
├── .env                       # 环境配置
└── start-full-dev.py         # 开发启动脚本
```

### 技术栈

**后端**:
- FastAPI - Web API框架
- SQLAlchemy - ORM
- WebSocket - 实时通信
- Pydantic - 数据验证

**前端**:
- React 18 - UI框架
- TypeScript - 类型安全
- Ant Design - UI组件库
- Redux Toolkit - 状态管理
- Plotly.js - 数据可视化

### API端点

#### 数据集管理
- `POST /api/v1/datasets/upload` - 上传数据集
- `GET /api/v1/datasets/list` - 获取数据集列表
- `DELETE /api/v1/datasets/{filename}` - 删除数据集

#### 训练任务
- `POST /api/v1/training/start` - 启动训练任务
- `GET /api/v1/training/{task_id}` - 获取任务状态
- `GET /api/v1/training/` - 获取任务列表
- `DELETE /api/v1/training/{task_id}` - 取消任务

#### 可视化
- `GET /api/v1/visualization/{task_id}/embedding` - 获取嵌入数据
- `GET /api/v1/visualization/{task_id}/animation` - 获取动画数据
- `GET /api/v1/visualization/{task_id}/metrics` - 获取训练指标

#### WebSocket
- `WS /api/v1/ws/connect` - 通用WebSocket连接
- `WS /api/v1/ws/training/{task_id}` - 训练任务专用连接

#### DeepDebugger（NEW!）
- `POST /api/v1/recommendation/suggest` - 智能样本推荐
- `POST /api/v1/recommendation/feedback` - 用户反馈记录
- `POST /api/v1/recommendation/anomaly/detect` - 异常样本检测

详细API文档：http://localhost:8001/docs

## 🐛 故障排除

### 常见问题

1. **端口冲突**
   ```bash
   # 检查端口占用
   netstat -ano | findstr :8001
   netstat -ano | findstr :3000
   ```

2. **依赖安装失败**
   ```bash
   # Python依赖
   pip install --upgrade pip
   pip install -r backend/requirements.txt
   
   # Node.js依赖
   cd frontend
   npm install --legacy-peer-deps
   ```

3. **WebSocket连接失败**
   - 检查后端服务器是否正常运行
   - 确认防火墙设置
   - 查看浏览器控制台错误信息

4. **数据库错误**
   ```bash
   # 删除数据库文件重新初始化
   rm backend/timevis_dev.db
   ```

### 日志查看

- 后端日志：控制台输出
- 前端日志：浏览器开发者工具控制台
- WebSocket消息：浏览器网络面板

## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 📚 相关文档

### DeepDebugger 集成
- [快速开始](DEEPDEBUGGER_README.md) - DeepDebugger 功能快速开始
- [完整使用指南](DEEPDEBUGGER_INTEGRATION_GUIDE.md) - 详细的使用指南
- [项目总结](DEEPDEBUGGER_INTEGRATION_SUMMARY.md) - 项目实现总结
- [集成测试指南](INTEGRATION_TEST_GUIDE.md) - 后端集成测试
- [前端测试指南](FRONTEND_INTEGRATION_TEST_GUIDE.md) - 前端集成测试
- [测试结果总结](TEST_RESULTS_SUMMARY.md) - 集成测试结果
- [性能优化指南](PERFORMANCE_OPTIMIZATION.md) - 性能测试和优化（NEW!）
- [项目状态](PROJECT_STATUS_SUMMARY.md) - 当前项目状态

### 开发文档
- [Phase 1 完成总结](backend/PHASE1_COMPLETE.md) - 后端算法集成
- [Phase 2 完成总结](backend/PHASE2_COMPLETE.md) - 前端界面开发
- [Phase 3 完成总结](backend/PHASE3_COMPLETE.md) - 集成测试准备
- [Phase 3 最终总结](PHASE3_FINAL_SUMMARY.md) - Phase 3 完整总结（NEW!）
- [设计文档](../.kiro/specs/deepdebugger-integration/design.md) - 系统设计
- [任务列表](../.kiro/specs/deepdebugger-integration/tasks.md) - 完整任务列表

## 🙏 致谢

- [FastAPI](https://fastapi.tiangolo.com/) - 现代化的Python Web框架
- [React](https://reactjs.org/) - 用户界面库
- [Ant Design](https://ant.design/) - 企业级UI设计语言
- [Plotly.js](https://plotly.com/javascript/) - 交互式图表库

## 📞 支持

如果您遇到问题或有建议，请：

1. 查看[故障排除](#-故障排除)部分
2. 搜索现有的[Issues](../../issues)
3. 创建新的Issue描述问题

---

**Time-Travelling Visualization Platform** - 让深度学习训练过程可视化变得简单而强大！