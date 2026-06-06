# 监控和日志指南

本指南介绍如何配置和使用 Time-Travelling Visualization Platform 的监控和日志系统。

## 📊 监控架构

```
┌─────────────────────────────────────────────────────────────┐
│                     Monitoring Stack                         │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐             │
│  │ Services │───▶│Prometheus│───▶│ Grafana  │             │
│  │          │    │          │    │          │             │
│  │ • API    │    │ Metrics  │    │Dashboard │             │
│  │ • Worker │    │ Storage  │    │          │             │
│  │ • DB     │    │ Alerts   │    │          │             │
│  └──────────┘    └──────────┘    └──────────┘             │
│       │                                                      │
│       ▼                                                      │
│  ┌──────────┐                                               │
│  │ Exporters│                                               │
│  │          │                                               │
│  │ • Node   │                                               │
│  │ • Redis  │                                               │
│  │ • Postgres                                               │
│  │ • cAdvisor                                               │
│  └──────────┘                                               │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 启动监控服务

```bash
# 启动所有服务（包括监控）
docker compose --profile monitoring up -d

# 或者只启动监控服务
docker compose --profile monitoring up -d prometheus grafana node-exporter cadvisor redis-exporter postgres-exporter
```

### 访问监控界面

- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3001
  - 默认用户名: `admin`
  - 默认密码: `admin`
- **cAdvisor**: http://localhost:8080

### 停止监控服务

```bash
docker compose --profile monitoring down
```

## 📈 Prometheus 配置

### 指标收集

Prometheus 配置文件: `prometheus.yml`

**收集的指标**:
- API 服务指标 (端口 9090)
- Worker 服务指标 (端口 9091)
- PostgreSQL 指标 (端口 9187)
- Redis 指标 (端口 9121)
- 系统指标 (端口 9100)
- 容器指标 (端口 8080)

**收集间隔**:
- API/Worker: 10-30秒
- 数据库/Redis: 30秒
- 系统/容器: 30秒

### 告警规则

告警配置文件: `alerts.yml`

**告警类别**:

1. **服务健康告警**
   - API 服务宕机
   - Worker 服务宕机
   - 数据库宕机
   - Redis 宕机

2. **性能告警**
   - API 响应时间过慢 (>3秒)
   - API 错误率过高 (>5%)
   - 数据库查询慢
   - 推荐服务慢 (>3秒)

3. **资源告警**
   - CPU 使用率过高 (>80%)
   - 内存使用率过高 (>85%)
   - 磁盘空间不足 (<15%)
   - 数据库连接数过高 (>80%)
   - Redis 内存使用过高 (>90%)

4. **业务告警**
   - 训练任务失败
   - 训练队列积压
   - 推荐错误率高
   - 异常检测失败

### 查看告警

访问 Prometheus 告警页面:
```
http://localhost:9090/alerts
```

## 📊 Grafana 仪表板

### 首次登录

1. 访问 http://localhost:3001
2. 使用默认凭证登录:
   - 用户名: `admin`
   - 密码: `admin`
3. 首次登录后会要求修改密码

### 数据源配置

Prometheus 数据源已自动配置:
- 名称: Prometheus
- URL: http://prometheus:9090
- 刷新间隔: 15秒

### 创建仪表板

#### 1. API 性能仪表板

**指标**:
- 请求速率: `rate(http_requests_total[5m])`
- 错误率: `rate(http_requests_total{status=~"5.."}[5m])`
- 响应时间 (P95): `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))`
- 活跃连接数: `http_connections_active`

**面板类型**: 时间序列图、仪表盘

#### 2. 训练任务仪表板

**指标**:
- 运行中的任务: `training_tasks_running`
- 完成的任务: `training_tasks_completed_total`
- 失败的任务: `training_tasks_failed_total`
- 队列长度: `celery_queue_length`
- 平均训练时间: `avg(training_duration_seconds)`

**面板类型**: 统计面板、时间序列图

#### 3. 系统资源仪表板

**指标**:
- CPU 使用率: `100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)`
- 内存使用率: `(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100`
- 磁盘使用率: `(1 - (node_filesystem_avail_bytes / node_filesystem_size_bytes)) * 100`
- 网络流量: `rate(node_network_receive_bytes_total[5m])`

**面板类型**: 仪表盘、时间序列图

#### 4. DeepDebugger 仪表板

**指标**:
- 推荐请求数: `recommendation_requests_total`
- 推荐响应时间: `histogram_quantile(0.95, rate(recommendation_duration_seconds_bucket[5m]))`
- 反馈记录数: `feedback_records_total`
- 异常检测数: `anomaly_detection_total`
- 缓存命中率: `recommendation_cache_hits / (recommendation_cache_hits + recommendation_cache_misses)`

**面板类型**: 统计面板、时间序列图

### 导入预制仪表板

```bash
# 从 Grafana 官方库导入
# 1. 访问 https://grafana.com/grafana/dashboards/
# 2. 搜索相关仪表板 (如 "Docker", "PostgreSQL", "Redis")
# 3. 复制仪表板 ID
# 4. 在 Grafana 中: Dashboards → Import → 输入 ID
```

**推荐仪表板**:
- Docker Container & Host Metrics (ID: 179)
- PostgreSQL Database (ID: 9628)
- Redis Dashboard (ID: 11835)
- Node Exporter Full (ID: 1860)

## 📝 日志系统

### 日志配置

日志配置在 `.env` 文件中:

```bash
# 日志级别
LOG_LEVEL=INFO

# 日志格式
LOG_FORMAT=json

# 日志文件
LOG_FILE=./logs/app.log

# 日志轮转
LOG_MAX_SIZE=100  # MB
LOG_BACKUP_COUNT=10
```

### 日志级别

- **DEBUG**: 详细的调试信息
- **INFO**: 一般信息（默认）
- **WARNING**: 警告信息
- **ERROR**: 错误信息
- **CRITICAL**: 严重错误

**建议**:
- 开发环境: `DEBUG`
- 测试环境: `INFO`
- 生产环境: `WARNING`

### 查看日志

#### Docker Compose 日志

```bash
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f api
docker compose logs -f worker

# 查看最近 100 行
docker compose logs --tail=100 api

# 查看特定时间范围
docker compose logs --since 2024-01-01T00:00:00 api
```

#### 容器内日志文件

```bash
# 进入容器
docker compose exec api bash

# 查看日志文件
tail -f /app/logs/app.log

# 搜索错误
grep ERROR /app/logs/app.log

# 查看最近的错误
tail -n 100 /app/logs/app.log | grep ERROR
```

### 日志格式

#### JSON 格式 (推荐)

```json
{
  "timestamp": "2024-01-01T12:00:00.000Z",
  "level": "INFO",
  "logger": "app.api.recommendation",
  "message": "Recommendation request received",
  "task_id": "training_dynamic",
  "strategy": "interest_potential",
  "budget": 10,
  "duration_ms": 1234
}
```

#### 文本格式

```
2024-01-01 12:00:00,000 - INFO - app.api.recommendation - Recommendation request received - task_id=training_dynamic strategy=interest_potential budget=10
```

### 日志聚合 (可选)

#### 使用 ELK Stack

```yaml
# docker-compose.yml 添加
elasticsearch:
  image: docker.elastic.co/elasticsearch/elasticsearch:8.11.0
  environment:
    - discovery.type=single-node
  ports:
    - "9200:9200"

logstash:
  image: docker.elastic.co/logstash/logstash:8.11.0
  volumes:
    - ./logstash.conf:/usr/share/logstash/pipeline/logstash.conf
  depends_on:
    - elasticsearch

kibana:
  image: docker.elastic.co/kibana/kibana:8.11.0
  ports:
    - "5601:5601"
  depends_on:
    - elasticsearch
```

#### 使用 Loki + Grafana

```yaml
# docker-compose.yml 添加
loki:
  image: grafana/loki:latest
  ports:
    - "3100:3100"
  command: -config.file=/etc/loki/local-config.yaml

promtail:
  image: grafana/promtail:latest
  volumes:
    - /var/log:/var/log
    - ./promtail-config.yml:/etc/promtail/config.yml
  command: -config.file=/etc/promtail/config.yml
  depends_on:
    - loki
```

## 🔔 告警通知

### 配置 Alertmanager

创建 `alertmanager.yml`:

```yaml
global:
  resolve_timeout: 5m

route:
  group_by: ['alertname', 'cluster', 'service']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 12h
  receiver: 'default'

receivers:
  - name: 'default'
    email_configs:
      - to: 'admin@example.com'
        from: 'alertmanager@example.com'
        smarthost: 'smtp.example.com:587'
        auth_username: 'alertmanager@example.com'
        auth_password: 'password'
    
    webhook_configs:
      - url: 'http://webhook-receiver:5000/alerts'
    
    slack_configs:
      - api_url: 'https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK'
        channel: '#alerts'
        title: 'TimeVis Alert'
```

### 添加到 Docker Compose

```yaml
alertmanager:
  image: prom/alertmanager:latest
  volumes:
    - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml
  command:
    - '--config.file=/etc/alertmanager/alertmanager.yml'
  ports:
    - "9093:9093"
  profiles:
    - monitoring
```

## 📊 性能监控

### 关键指标

#### API 性能
- **响应时间**: P50, P95, P99
- **吞吐量**: 请求/秒
- **错误率**: 错误请求/总请求
- **并发连接**: 活跃连接数

#### 训练性能
- **训练时间**: 平均、最大、最小
- **任务成功率**: 成功/总数
- **队列长度**: 待处理任务数
- **Worker 利用率**: 忙碌/空闲时间

#### 系统资源
- **CPU**: 使用率、负载
- **内存**: 使用率、可用内存
- **磁盘**: 使用率、I/O
- **网络**: 带宽、延迟

#### DeepDebugger
- **推荐性能**: 响应时间、成功率
- **缓存效率**: 命中率、大小
- **反馈数量**: 接受/拒绝比例
- **异常检测**: 检测数量、准确率

### 性能基准

| 指标 | 目标 | 警告阈值 | 严重阈值 |
|------|------|----------|----------|
| API 响应时间 (P95) | < 1s | > 2s | > 3s |
| API 错误率 | < 1% | > 3% | > 5% |
| 推荐响应时间 | < 2s | > 2.5s | > 3s |
| CPU 使用率 | < 60% | > 75% | > 85% |
| 内存使用率 | < 70% | > 80% | > 90% |
| 磁盘使用率 | < 70% | > 85% | > 95% |

## 🐛 故障排除

### Prometheus 无法收集指标

```bash
# 检查 Prometheus 配置
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml

# 检查目标状态
# 访问 http://localhost:9090/targets

# 检查服务是否暴露指标端点
curl http://localhost:8000/metrics
```

### Grafana 无法连接 Prometheus

```bash
# 检查 Prometheus 是否运行
docker compose ps prometheus

# 检查网络连接
docker compose exec grafana ping prometheus

# 检查数据源配置
# Grafana → Configuration → Data Sources → Prometheus
```

### 日志文件过大

```bash
# 手动清理旧日志
find ./logs -name "*.log.*" -mtime +30 -delete

# 配置日志轮转
# 在 .env 中设置:
LOG_MAX_SIZE=50
LOG_BACKUP_COUNT=5
```

### 告警未触发

```bash
# 检查告警规则
docker compose exec prometheus promtool check rules /etc/prometheus/alerts.yml

# 查看告警状态
# 访问 http://localhost:9090/alerts

# 检查 Alertmanager 配置
docker compose logs alertmanager
```

## 📚 相关文档

- [Prometheus 文档](https://prometheus.io/docs/)
- [Grafana 文档](https://grafana.com/docs/)
- [Docker 监控最佳实践](https://docs.docker.com/config/daemon/prometheus/)
- [项目 README](README.md)
- [Docker 部署指南](DOCKER_DEPLOYMENT_GUIDE.md)

## 🆘 获取帮助

如果遇到监控问题：

1. 检查服务状态: `docker compose ps`
2. 查看服务日志: `docker compose logs -f prometheus grafana`
3. 验证配置文件: `promtool check config prometheus.yml`
4. 查看本文档的故障排除部分
5. 创建 Issue 并附上日志信息

---

**最后更新**: 2026-02-07  
**版本**: 1.0.0
