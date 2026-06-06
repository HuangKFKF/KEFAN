# DeepDebugger API 使用指南

**版本**: v1.0.0  
**日期**: 2026-02-07

---

## 📋 目录

1. [快速开始](#快速开始)
2. [API 概览](#api-概览)
3. [认证和授权](#认证和授权)
4. [API 端点详解](#api-端点详解)
5. [使用示例](#使用示例)
6. [错误处理](#错误处理)
7. [最佳实践](#最佳实践)
8. [性能优化](#性能优化)

---

## 快速开始

### 环境要求

- Python 3.8+
- requests 库

### 安装依赖

```bash
pip install requests
```

### 第一个请求

```python
import requests

# API 基础 URL
BASE_URL = "http://localhost:8001/api/v1"

# 推荐样本
response = requests.post(
    f"{BASE_URL}/recommendation/suggest",
    json={
        "task_id": 1,
        "epoch": 3,
        "strategy": "interest_potential",
        "budget": 10
    }
)

data = response.json()
print(f"推荐了 {len(data['suggested_indices'])} 个样本")
```

---

## API 概览

### 基础信息

- **Base URL**: `http://localhost:8001/api/v1`
- **Content-Type**: `application/json`
- **响应格式**: JSON

### 可用端点

| 端点 | 方法 | 描述 |
|------|------|------|
| `/recommendation/suggest` | POST | 推荐样本 |
| `/recommendation/feedback` | POST | 提交反馈 |
| `/recommendation/anomaly/detect` | POST | 检测异常 |

### API 文档

- **Swagger UI**: http://localhost:8001/docs
- **ReDoc**: http://localhost:8001/redoc

---

## 认证和授权

当前版本不需要认证。未来版本可能会添加 API Key 或 OAuth 2.0 认证。

---

## API 端点详解

### 1. 推荐样本

**端点**: `POST /recommendation/suggest`

**描述**: 根据指定策略推荐最有价值的样本供用户标注。

#### 请求参数

```json
{
  "task_id": 1,              // 训练任务 ID（必需）
  "epoch": 3,                // 当前 epoch（必需）
  "strategy": "interest_potential",  // 推荐策略（必需）
  "budget": 10,              // 推荐数量（必需，1-100）
  "accepted_indices": [],    // 已接受的样本索引（可选）
  "rejected_indices": []     // 已拒绝的样本索引（可选）
}
```

#### 推荐策略

| 策略 | 说明 | 适用场景 |
|------|------|----------|
| `interest_potential` | 兴趣潜力策略 | 主动学习，推荐最有价值的样本 |
| `random` | 随机采样策略 | 基准测试，无偏采样 |
| `uncertainty` | 不确定性策略 | 提升模型性能，选择最不确定的样本 |

#### 响应示例

```json
{
  "suggested_indices": [27344, 8053, 48393],
  "scores": [0.714, 0.675, 0.686],
  "labels": [3, 7, 2],
  "predictions": [3, 7, 2],
  "confidences": [0.95, 0.89, 0.92],
  "metadata": {
    "strategy": "interest_potential",
    "total_samples": 3,
    "computation_time": 1.234
  },
  "session_id": "9cd75c6f-1234-5678-90ab-cdef12345678"
}
```

#### 字段说明

- **suggested_indices**: 推荐的样本索引列表
- **scores**: 推荐分数（越高越重要）
- **labels**: 样本的真实标签
- **predictions**: 模型的预测标签
- **confidences**: 模型的预测置信度
- **metadata**: 元数据信息
- **session_id**: 会话 ID，用于关联反馈

---

### 2. 提交反馈

**端点**: `POST /recommendation/feedback`

**描述**: 记录用户对推荐样本的反馈（接受或拒绝）。

#### 请求参数

```json
{
  "task_id": 1,              // 训练任务 ID（必需）
  "epoch": 3,                // 当前 epoch（必需）
  "accepted_indices": [100, 200],  // 接受的样本索引（可选）
  "rejected_indices": [150],       // 拒绝的样本索引（可选）
  "session_id": "9cd75c6f-..."     // 会话 ID（可选）
}
```

#### 响应示例

```json
{
  "status": "success",
  "message": "Feedback recorded successfully",
  "feedback_count": {
    "accepted": 2,
    "rejected": 1,
    "total": 3
  }
}
```

---

### 3. 检测异常

**端点**: `POST /recommendation/anomaly/detect`

**描述**: 使用轨迹分析检测训练数据中的异常样本。

#### 请求参数

```json
{
  "task_id": 1,              // 训练任务 ID（必需）
  "epoch": 3,                // 当前 epoch（必需）
  "strategy": "tb_sampling", // 检测策略（必需）
  "budget": 10,              // 检测数量（必需，1-100）
  "accepted_indices": [],    // 已接受的样本索引（可选）
  "rejected_indices": []     // 已拒绝的样本索引（可选）
}
```

#### 检测策略

| 策略 | 说明 | 适用场景 |
|------|------|----------|
| `tb_sampling` | 轨迹采样（无记忆） | 初始数据清洗 |
| `feedback` | 反馈采样（有记忆） | 迭代式数据清洗 |

#### 响应示例

```json
{
  "anomaly_indices": [31058, 8896, 43898],
  "clean_indices": [12149, 33596, 899],
  "scores": [1.0, 1.0, 1.0],
  "labels": [3, 7, 2],
  "metadata": {
    "strategy": "tb_sampling",
    "total_anomalies": 3,
    "computation_time": 1.876
  }
}
```

---

## 使用示例

### 示例 1: 完整的推荐工作流

```python
import requests

BASE_URL = "http://localhost:8001/api/v1"

# 步骤 1: 获取推荐
response = requests.post(
    f"{BASE_URL}/recommendation/suggest",
    json={
        "task_id": 1,
        "epoch": 3,
        "strategy": "interest_potential",
        "budget": 10
    }
)

data = response.json()
samples = data['suggested_indices']
session_id = data['session_id']

print(f"推荐了 {len(samples)} 个样本: {samples}")

# 步骤 2: 用户标注（模拟）
# 假设用户接受前 5 个，拒绝后 5 个
accepted = samples[:5]
rejected = samples[5:]

# 步骤 3: 提交反馈
response = requests.post(
    f"{BASE_URL}/recommendation/feedback",
    json={
        "task_id": 1,
        "epoch": 3,
        "accepted_indices": accepted,
        "rejected_indices": rejected,
        "session_id": session_id
    }
)

print(f"反馈记录成功: {response.json()}")

# 步骤 4: 获取新推荐（基于反馈）
response = requests.post(
    f"{BASE_URL}/recommendation/suggest",
    json={
        "task_id": 1,
        "epoch": 3,
        "strategy": "interest_potential",
        "budget": 10,
        "accepted_indices": accepted,
        "rejected_indices": rejected
    }
)

new_samples = response.json()['suggested_indices']
print(f"新推荐了 {len(new_samples)} 个样本: {new_samples}")

# 验证：新推荐不包含已反馈的样本
assert set(new_samples).isdisjoint(set(samples))
print("✓ 验证通过：新推荐不包含已反馈样本")
```

### 示例 2: 异常检测工作流

```python
import requests

BASE_URL = "http://localhost:8001/api/v1"

# 步骤 1: 检测异常
response = requests.post(
    f"{BASE_URL}/recommendation/anomaly/detect",
    json={
        "task_id": 1,
        "epoch": 3,
        "strategy": "tb_sampling",
        "budget": 10
    }
)

data = response.json()
anomalies = data['anomaly_indices']
clean = data['clean_indices']

print(f"检测到 {len(anomalies)} 个异常样本: {anomalies}")
print(f"对比 {len(clean)} 个干净样本: {clean}")

# 步骤 2: 人工审核异常样本（模拟）
# 假设确认前 5 个是真正的异常
confirmed_anomalies = anomalies[:5]

# 步骤 3: 提交反馈（拒绝异常样本）
response = requests.post(
    f"{BASE_URL}/recommendation/feedback",
    json={
        "task_id": 1,
        "epoch": 3,
        "rejected_indices": confirmed_anomalies
    }
)

print(f"已拒绝 {len(confirmed_anomalies)} 个异常样本")

# 步骤 4: 再次检测（排除已反馈的样本）
response = requests.post(
    f"{BASE_URL}/recommendation/anomaly/detect",
    json={
        "task_id": 1,
        "epoch": 3,
        "strategy": "feedback",
        "budget": 10,
        "rejected_indices": confirmed_anomalies
    }
)

new_anomalies = response.json()['anomaly_indices']
print(f"新检测到 {len(new_anomalies)} 个异常样本: {new_anomalies}")

# 验证：新检测不包含已拒绝的样本
assert set(new_anomalies).isdisjoint(set(confirmed_anomalies))
print("✓ 验证通过：新检测不包含已拒绝样本")
```

### 示例 3: 批量操作

```python
import requests

BASE_URL = "http://localhost:8001/api/v1"

# 批量推荐
response = requests.post(
    f"{BASE_URL}/recommendation/suggest",
    json={
        "task_id": 1,
        "epoch": 3,
        "strategy": "random",
        "budget": 50  # 一次推荐 50 个样本
    }
)

samples = response.json()['suggested_indices']
print(f"批量推荐了 {len(samples)} 个样本")

# 批量接受所有样本
response = requests.post(
    f"{BASE_URL}/recommendation/feedback",
    json={
        "task_id": 1,
        "epoch": 3,
        "accepted_indices": samples,
        "rejected_indices": []
    }
)

print(f"批量接受了 {len(samples)} 个样本")
print(f"响应时间: {response.elapsed.total_seconds():.3f}s")
```

### 示例 4: 策略对比

```python
import requests
import time

BASE_URL = "http://localhost:8001/api/v1"

strategies = ["interest_potential", "random", "uncertainty"]
results = {}

for strategy in strategies:
    start = time.time()
    
    response = requests.post(
        f"{BASE_URL}/recommendation/suggest",
        json={
            "task_id": 1,
            "epoch": 3,
            "strategy": strategy,
            "budget": 10
        }
    )
    
    elapsed = time.time() - start
    data = response.json()
    
    results[strategy] = {
        "samples": len(data['suggested_indices']),
        "avg_score": sum(data['scores']) / len(data['scores']),
        "time": elapsed
    }

# 打印对比结果
print("策略对比:")
print(f"{'策略':<20} {'样本数':<10} {'平均分数':<12} {'响应时间':<12}")
print("-" * 60)

for strategy, result in results.items():
    print(f"{strategy:<20} {result['samples']:<10} "
          f"{result['avg_score']:.3f}        {result['time']:.3f}s")
```

---

## 错误处理

### 错误响应格式

```json
{
  "detail": "错误描述信息"
}
```

### 常见错误码

| 状态码 | 说明 | 解决方案 |
|--------|------|----------|
| 400 | 请求参数错误 | 检查请求参数格式和类型 |
| 404 | 资源不存在 | 确认 task_id 和 epoch 正确 |
| 422 | 参数验证失败 | 检查参数范围和必需字段 |
| 500 | 服务器内部错误 | 查看服务器日志，联系管理员 |

### 错误处理示例

```python
import requests

try:
    response = requests.post(
        f"{BASE_URL}/recommendation/suggest",
        json={
            "task_id": 999,  # 不存在的任务
            "epoch": 3,
            "strategy": "interest_potential",
            "budget": 10
        }
    )
    
    response.raise_for_status()  # 抛出 HTTP 错误
    data = response.json()
    
except requests.exceptions.HTTPError as e:
    if response.status_code == 404:
        print(f"任务不存在: {response.json()['detail']}")
    elif response.status_code == 422:
        print(f"参数验证失败: {response.json()['detail']}")
    else:
        print(f"HTTP 错误: {e}")
        
except requests.exceptions.RequestException as e:
    print(f"请求失败: {e}")
```

---

## 最佳实践

### 1. 保存 Session ID

```python
# 推荐时保存 session_id
response = requests.post(...)
session_id = response.json()['session_id']

# 反馈时使用相同的 session_id
requests.post(..., json={"session_id": session_id, ...})
```

### 2. 增量反馈

```python
# 维护已反馈的样本列表
accepted_samples = []
rejected_samples = []

# 每次推荐后更新
accepted_samples.extend(new_accepted)
rejected_samples.extend(new_rejected)

# 下次推荐时传入
response = requests.post(..., json={
    "accepted_indices": accepted_samples,
    "rejected_indices": rejected_samples,
    ...
})
```

### 3. 错误重试

```python
import time

def request_with_retry(url, json_data, max_retries=3):
    for i in range(max_retries):
        try:
            response = requests.post(url, json=json_data, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            if i == max_retries - 1:
                raise
            print(f"请求失败，重试 {i+1}/{max_retries}...")
            time.sleep(2 ** i)  # 指数退避
```

### 4. 批量处理

```python
# 分批处理大量样本
def process_in_batches(samples, batch_size=50):
    for i in range(0, len(samples), batch_size):
        batch = samples[i:i+batch_size]
        
        response = requests.post(
            f"{BASE_URL}/recommendation/feedback",
            json={
                "task_id": 1,
                "epoch": 3,
                "accepted_indices": batch
            }
        )
        
        print(f"处理了 {len(batch)} 个样本")
```

---

## 性能优化

### 1. 使用缓存

- 相同的 task_id 和 epoch 会使用缓存
- 首次请求较慢（~2-3s），后续请求更快（~1s）

### 2. 并发请求

```python
import concurrent.futures

def make_request(strategy):
    response = requests.post(...)
    return response.json()

# 并发测试多个策略
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    futures = [executor.submit(make_request, s) for s in strategies]
    results = [f.result() for f in concurrent.futures.as_completed(futures)]
```

### 3. 连接复用

```python
# 使用 Session 复用连接
session = requests.Session()

for i in range(10):
    response = session.post(...)  # 复用连接
```

### 4. 超时设置

```python
# 设置合理的超时时间
response = requests.post(..., timeout=5)  # 5 秒超时
```

---

## 附录

### A. 完整的 Python 客户端

```python
import requests
from typing import List, Optional, Dict, Any

class DeepDebuggerClient:
    """DeepDebugger API 客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8001/api/v1"):
        self.base_url = base_url
        self.session = requests.Session()
    
    def suggest_samples(
        self,
        task_id: int,
        epoch: int,
        strategy: str,
        budget: int,
        accepted_indices: Optional[List[int]] = None,
        rejected_indices: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """推荐样本"""
        response = self.session.post(
            f"{self.base_url}/recommendation/suggest",
            json={
                "task_id": task_id,
                "epoch": epoch,
                "strategy": strategy,
                "budget": budget,
                "accepted_indices": accepted_indices or [],
                "rejected_indices": rejected_indices or []
            }
        )
        response.raise_for_status()
        return response.json()
    
    def submit_feedback(
        self,
        task_id: int,
        epoch: int,
        accepted_indices: Optional[List[int]] = None,
        rejected_indices: Optional[List[int]] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """提交反馈"""
        response = self.session.post(
            f"{self.base_url}/recommendation/feedback",
            json={
                "task_id": task_id,
                "epoch": epoch,
                "accepted_indices": accepted_indices or [],
                "rejected_indices": rejected_indices or [],
                "session_id": session_id
            }
        )
        response.raise_for_status()
        return response.json()
    
    def detect_anomalies(
        self,
        task_id: int,
        epoch: int,
        strategy: str,
        budget: int,
        accepted_indices: Optional[List[int]] = None,
        rejected_indices: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """检测异常"""
        response = self.session.post(
            f"{self.base_url}/recommendation/anomaly/detect",
            json={
                "task_id": task_id,
                "epoch": epoch,
                "strategy": strategy,
                "budget": budget,
                "accepted_indices": accepted_indices or [],
                "rejected_indices": rejected_indices or []
            }
        )
        response.raise_for_status()
        return response.json()

# 使用示例
client = DeepDebuggerClient()

# 推荐样本
result = client.suggest_samples(
    task_id=1,
    epoch=3,
    strategy="interest_potential",
    budget=10
)

print(f"推荐了 {len(result['suggested_indices'])} 个样本")
```

### B. curl 示例

```bash
# 推荐样本
curl -X POST "http://localhost:8001/api/v1/recommendation/suggest" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": 1,
    "epoch": 3,
    "strategy": "interest_potential",
    "budget": 10
  }'

# 提交反馈
curl -X POST "http://localhost:8001/api/v1/recommendation/feedback" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": 1,
    "epoch": 3,
    "accepted_indices": [100, 200],
    "rejected_indices": [150]
  }'

# 检测异常
curl -X POST "http://localhost:8001/api/v1/recommendation/anomaly/detect" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": 1,
    "epoch": 3,
    "strategy": "tb_sampling",
    "budget": 10
  }'
```

---

## 相关资源

- [OpenAPI 文档](http://localhost:8001/docs) - 交互式 API 文档
- [ReDoc 文档](http://localhost:8001/redoc) - 美观的 API 文档
- [集成测试指南](INTEGRATION_TEST_GUIDE.md) - 测试示例
- [性能优化指南](PERFORMANCE_OPTIMIZATION.md) - 性能优化建议

---

**版本**: v1.0.0  
**最后更新**: 2026-02-07  
**维护者**: DeepDebugger Team

