# DeepDebugger 集成 - 性能优化指南

**日期**: 2026-02-07  
**版本**: v1.0.0

---

## 📊 性能测试结果

### 当前性能指标

根据集成测试结果，当前系统性能如下：

| 操作 | 目标 | 实际 | 状态 |
|------|------|------|------|
| 推荐（budget=10） | < 3s | 1.57-1.93s | ✅ 超出预期 |
| 推荐（budget=50） | < 3s | 1.76-1.98s | ✅ 超出预期 |
| 推荐（budget=100） | < 3s | 1.94-1.95s | ✅ 超出预期 |
| 反馈（10 个样本） | < 1s | < 0.5s | ✅ 超出预期 |
| 反馈（50 个样本） | < 1s | 0.04s | ✅ 超出预期 |
| 异常检测（budget=10） | < 3s | 1.87-1.93s | ✅ 超出预期 |
| 异常检测（budget=50） | < 3s | 1.68s | ✅ 超出预期 |
| 异常检测（budget=100） | < 5s | 1.64s | ✅ 超出预期 |

### 缓存性能

| 缓存类型 | 加速比 | 状态 |
|----------|--------|------|
| Trajectory Embeddings | 2124.9x | ✅ 优秀 |
| Uncertainties | 33567.5x | ✅ 优秀 |

---

## 🎯 优化目标

### 短期目标（Phase 3）

1. **响应时间优化**
   - 推荐响应时间 < 1.5s（当前 1.57-1.93s）
   - 异常检测时间 < 1.5s（当前 1.64-1.93s）

2. **并发性能优化**
   - 支持 10+ 并发请求
   - 并发成功率 > 95%

3. **内存优化**
   - 缓存内存占用 < 1GB
   - 服务总内存占用 < 2GB

### 长期目标（Phase 4+）

1. **可扩展性**
   - 支持 100+ 并发请求
   - 支持 1M+ 样本数据集

2. **高可用性**
   - 服务可用性 > 99.9%
   - 故障恢复时间 < 1 分钟

---

## 🔧 优化策略

### 1. 缓存优化

#### 1.1 缓存大小调整

**当前配置**:
```python
trajectory_cache = TTLCache(maxsize=128, ttl=1800)
uncertainty_cache = TTLCache(maxsize=128, ttl=1800)
```

**优化建议**:

根据实际任务数量调整缓存大小：

```python
# 小规模（< 10 个任务）
trajectory_cache = TTLCache(maxsize=32, ttl=1800)
uncertainty_cache = TTLCache(maxsize=32, ttl=1800)

# 中规模（10-50 个任务）
trajectory_cache = TTLCache(maxsize=64, ttl=1800)
uncertainty_cache = TTLCache(maxsize=64, ttl=1800)

# 大规模（> 50 个任务）
trajectory_cache = TTLCache(maxsize=128, ttl=1800)
uncertainty_cache = TTLCache(maxsize=128, ttl=1800)
```

#### 1.2 TTL 优化

**当前配置**: TTL = 1800 秒（30 分钟）

**优化建议**:

根据数据更新频率调整 TTL：

```python
# 数据频繁更新（训练中）
ttl = 300  # 5 分钟

# 数据稳定（训练完成）
ttl = 3600  # 1 小时

# 数据不变（历史数据）
ttl = None  # 永不过期
```

#### 1.3 缓存预热

在系统启动时预加载常用数据：

```python
def warmup_cache():
    """缓存预热"""
    cache = DataCache()
    
    # 获取所有活跃任务
    active_tasks = get_active_tasks()
    
    for task in active_tasks:
        for epoch in task.epochs:
            # 预加载 trajectory 和 uncertainty
            cache.get_trajectory_embeddings(task.id, epoch)
            cache.get_uncertainties(task.id, epoch)
    
    print(f"✓ 缓存预热完成: {len(active_tasks)} 个任务")
```

#### 1.4 缓存监控

添加缓存监控指标：

```python
def get_cache_stats():
    """获取缓存统计"""
    cache = DataCache()
    
    return {
        "trajectory_cache": {
            "size": cache.trajectory_cache.currsize,
            "maxsize": cache.trajectory_cache.maxsize,
            "usage": cache.trajectory_cache.currsize / cache.trajectory_cache.maxsize
        },
        "uncertainty_cache": {
            "size": cache.uncertainty_cache.currsize,
            "maxsize": cache.uncertainty_cache.maxsize,
            "usage": cache.uncertainty_cache.currsize / cache.uncertainty_cache.maxsize
        }
    }
```

### 2. 算法优化

#### 2.1 Random 策略优化

**问题**: Random 策略偶尔响应时间超过 3 秒

**原因**: 随机采样可能触发不必要的计算

**优化方案**:

```python
def random_sampling_optimized(self, budget: int) -> np.ndarray:
    """优化的随机采样"""
    # 使用 numpy 的高效随机采样
    available_indices = np.setdiff1d(
        np.arange(len(self.train_data)),
        self.feedback_history.get_all_indices()
    )
    
    # 直接使用 numpy.random.choice（更快）
    if len(available_indices) <= budget:
        return available_indices
    
    return np.random.choice(
        available_indices,
        size=budget,
        replace=False
    )
```

#### 2.2 聚类优化

**问题**: 聚类计算可能成为瓶颈

**优化方案**:

1. **使用增量聚类**:
```python
# 只在数据变化时重新聚类
if self.clusters is None or self.data_changed:
    self.clusters = self.trajectory_manager.clustered()
    self.data_changed = False
```

2. **并行聚类**:
```python
from concurrent.futures import ThreadPoolExecutor

def parallel_clustering(trajectories, n_clusters=30):
    """并行聚类"""
    with ThreadPoolExecutor(max_workers=4) as executor:
        # 分块聚类
        chunks = np.array_split(trajectories, 4)
        results = executor.map(cluster_chunk, chunks)
    
    # 合并结果
    return merge_clusters(results)
```

### 3. 数据库优化

#### 3.1 索引优化

为常用查询添加索引：

```python
# 在 FeedbackRecord 模型中添加索引
class FeedbackRecord(Base):
    __tablename__ = "feedback_records"
    
    # 添加复合索引
    __table_args__ = (
        Index('idx_session_sample', 'session_id', 'sample_index'),
        Index('idx_task_epoch', 'task_id', 'epoch'),
    )
```

#### 3.2 批量操作优化

使用批量插入代替单条插入：

```python
def record_feedback_batch(feedbacks: List[FeedbackRecord]):
    """批量记录反馈"""
    db.bulk_insert_mappings(FeedbackRecord, [
        {
            "session_id": f.session_id,
            "sample_index": f.sample_index,
            "feedback": f.feedback,
            # ...
        }
        for f in feedbacks
    ])
    db.commit()
```

### 4. 并发优化

#### 4.1 异步处理

使用异步处理提升并发性能：

```python
from fastapi import BackgroundTasks

@router.post("/suggest")
async def suggest_samples(
    request: SuggestRequest,
    background_tasks: BackgroundTasks
):
    """异步推荐"""
    # 同步返回结果
    result = await recommendation_service.suggest_samples_async(request)
    
    # 异步记录日志
    background_tasks.add_task(log_recommendation, result)
    
    return result
```

#### 4.2 连接池优化

配置数据库连接池：

```python
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,        # 连接池大小
    max_overflow=10,     # 最大溢出连接
    pool_timeout=30,     # 连接超时
    pool_recycle=3600    # 连接回收时间
)
```

### 5. 前端优化

#### 5.1 虚拟滚动

对大量推荐结果使用虚拟滚动：

```typescript
import { FixedSizeList } from 'react-window';

const VirtualizedTable = ({ data }) => {
  const Row = ({ index, style }) => (
    <div style={style}>
      {/* 渲染单行 */}
    </div>
  );
  
  return (
    <FixedSizeList
      height={600}
      itemCount={data.length}
      itemSize={50}
      width="100%"
    >
      {Row}
    </FixedSizeList>
  );
};
```

#### 5.2 防抖和节流

对频繁操作使用防抖和节流：

```typescript
import { debounce, throttle } from 'lodash';

// 防抖：搜索输入
const handleSearch = debounce((value: string) => {
  // 搜索逻辑
}, 300);

// 节流：可视化更新
const handleVisualizationUpdate = throttle(() => {
  // 更新逻辑
}, 100);
```

#### 5.3 懒加载

对图片使用懒加载：

```typescript
import { LazyLoadImage } from 'react-lazy-load-image-component';

<LazyLoadImage
  src={imageUrl}
  alt="Sample"
  effect="blur"
  threshold={100}
/>
```

---

## 📈 性能监控

### 1. 后端监控

#### 1.1 性能指标

添加性能监控装饰器：

```python
import time
from functools import wraps

def monitor_performance(func):
    """性能监控装饰器"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        
        # 记录性能指标
        logger.info(f"{func.__name__} took {elapsed:.3f}s")
        
        # 如果超过阈值，发出警告
        if elapsed > 3.0:
            logger.warning(f"{func.__name__} is slow: {elapsed:.3f}s")
        
        return result
    return wrapper
```

#### 1.2 Prometheus 集成

添加 Prometheus 指标：

```python
from prometheus_client import Counter, Histogram

# 请求计数器
request_counter = Counter(
    'recommendation_requests_total',
    'Total recommendation requests',
    ['strategy', 'status']
)

# 响应时间直方图
response_time = Histogram(
    'recommendation_response_seconds',
    'Recommendation response time',
    ['strategy']
)

@response_time.labels(strategy='interest_potential').time()
def suggest_samples(request):
    # 推荐逻辑
    pass
```

### 2. 前端监控

#### 2.1 性能 API

使用 Performance API 监控前端性能：

```typescript
const measurePerformance = (name: string, fn: () => void) => {
  const start = performance.now();
  fn();
  const end = performance.now();
  
  console.log(`${name} took ${end - start}ms`);
  
  // 发送到监控服务
  sendMetric({
    name,
    duration: end - start,
    timestamp: Date.now()
  });
};
```

#### 2.2 错误监控

添加错误监控：

```typescript
window.addEventListener('error', (event) => {
  // 发送错误到监控服务
  sendError({
    message: event.message,
    stack: event.error?.stack,
    timestamp: Date.now()
  });
});
```

---

## 🧪 性能测试

### 运行性能测试

```bash
# 1. 启动后端服务
cd web-timevis/backend
uvicorn app.main:app --host 0.0.0.0 --port 8001

# 2. 运行性能测试（在另一个终端）
cd web-timevis
python test-performance.py

# 3. 运行缓存优化测试
python test-cache-optimization.py
```

### 测试内容

1. **推荐性能测试**
   - 不同 budget 值（1, 5, 10, 20, 50, 100）
   - 不同策略（interest_potential, random, uncertainty）
   - 响应时间、标准差

2. **并发性能测试**
   - 不同并发数（1, 2, 5, 10）
   - 成功率、请求/秒

3. **缓存性能测试**
   - 冷启动 vs 缓存命中
   - 加速比

4. **内存测试**
   - 缓存内存占用
   - 总内存占用

---

## 📊 性能基准

### 推荐性能基准

| Budget | 目标时间 | 优秀 | 良好 | 需优化 |
|--------|----------|------|------|--------|
| 1-10 | < 1s | < 0.5s | 0.5-1s | > 1s |
| 11-50 | < 2s | < 1s | 1-2s | > 2s |
| 51-100 | < 3s | < 1.5s | 1.5-3s | > 3s |

### 并发性能基准

| 并发数 | 目标成功率 | 目标 RPS |
|--------|------------|----------|
| 1-5 | 100% | > 5 |
| 6-10 | > 95% | > 8 |
| 11-20 | > 90% | > 10 |

### 内存基准

| 组件 | 目标内存 |
|------|----------|
| 单个缓存项 | < 10 MB |
| 总缓存 | < 1 GB |
| 服务总内存 | < 2 GB |

---

## ✅ 优化检查清单

### Phase 3 优化任务

- [ ] 运行性能测试脚本
- [ ] 分析性能瓶颈
- [ ] 优化 Random 策略
- [ ] 优化缓存配置
- [ ] 测试并发性能
- [ ] 优化数据库查询
- [ ] 添加性能监控
- [ ] 文档化优化结果

### Phase 4 优化任务

- [ ] 实现缓存预热
- [ ] 添加 Prometheus 监控
- [ ] 实现异步处理
- [ ] 优化前端渲染
- [ ] 添加性能告警
- [ ] 编写性能测试文档
- [ ] 制定性能 SLA

---

## 📚 参考资料

### 性能优化

- [FastAPI Performance](https://fastapi.tiangolo.com/deployment/concepts/)
- [SQLAlchemy Performance](https://docs.sqlalchemy.org/en/14/faq/performance.html)
- [React Performance](https://react.dev/learn/render-and-commit)
- [Caching Strategies](https://aws.amazon.com/caching/best-practices/)

### 监控工具

- [Prometheus](https://prometheus.io/)
- [Grafana](https://grafana.com/)
- [New Relic](https://newrelic.com/)
- [Datadog](https://www.datadoghq.com/)

---

**最后更新**: 2026-02-07  
**版本**: v1.0.0  
**状态**: Phase 3 优化进行中

