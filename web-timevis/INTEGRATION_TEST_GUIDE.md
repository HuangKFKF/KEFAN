# DeepDebugger 集成测试指南

## 📋 概述

本指南说明如何运行 DeepDebugger 功能集成的集成测试，验证前后端联调是否正常工作。

---

## 🚀 快速开始

### 1. 启动后端服务

在 WSL 终端中：

```bash
# 进入后端目录
cd /mnt/d/training-visualizer-main/web-timevis/backend

# 激活 conda 环境
source ~/miniconda3/etc/profile.d/conda.sh
conda activate web-visualizer

# 启动后端服务
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 2. 验证服务运行

在另一个终端中：

```bash
# 检查健康状态
curl http://localhost:8001/health

# 应该返回: {"status":"healthy"}
```

### 3. 运行集成测试

```bash
# 进入项目目录
cd /mnt/d/training-visualizer-main/web-timevis

# 运行所有集成测试
python run-integration-tests.py
```

---

## 📝 测试脚本说明

### 主测试脚本

**run-integration-tests.py** - 运行所有集成测试并生成报告

```bash
python run-integration-tests.py
```

**输出**:
- 每个测试的详细输出
- 测试通过/失败状态
- 总耗时
- 测试报告

### 单独测试脚本

#### 1. 推荐流程测试

```bash
python test-integration-recommendation.py
```

**测试内容**:
- Interest Potential 策略
- Random 策略
- Uncertainty 策略
- 不同 budget 值（1, 5, 20, 50, 100）
- 基于反馈的推荐
- 边界情况测试

**预期结果**:
- ✓ 所有策略正常工作
- ✓ 推荐数量符合 budget
- ✓ 响应时间 < 3s
- ✓ 推荐不重复
- ✓ 正确排除已反馈样本

#### 2. 反馈流程测试

```bash
python test-integration-feedback.py
```

**测试内容**:
- 单次反馈
- 多轮反馈（3 轮）
- 批量反馈（50 个样本）
- 反馈持久化
- 边界情况测试

**预期结果**:
- ✓ 反馈正确记录
- ✓ 反馈统计准确
- ✓ 批量反馈性能良好（< 1s）
- ✓ 反馈影响后续推荐

#### 3. 异常检测流程测试

```bash
python test-integration-anomaly.py
```

**测试内容**:
- TB Sampling 策略（无记忆）
- Feedback Sampling 策略（有记忆）
- 不同 budget 值（5, 10, 20, 50, 100）
- 异常检测与推荐结合
- 边界情况测试

**预期结果**:
- ✓ 两种策略正常工作
- ✓ 异常样本正确识别
- ✓ 响应时间 < 3s
- ✓ 反馈影响检测结果

---

## 🎯 测试覆盖

### API 端点测试

| 端点 | 测试脚本 | 状态 |
|------|----------|------|
| POST /api/v1/recommendation/suggest | test-integration-recommendation.py | ✅ |
| POST /api/v1/recommendation/feedback | test-integration-feedback.py | ✅ |
| POST /api/v1/recommendation/anomaly/detect | test-integration-anomaly.py | ✅ |

### 功能测试

| 功能 | 测试内容 | 状态 |
|------|----------|------|
| 推荐策略 | 3 种策略 × 多种 budget | ✅ |
| 用户反馈 | 单次、多轮、批量 | ✅ |
| 异常检测 | 2 种策略 × 多种 budget | ✅ |
| 反馈学习 | 基于反馈的推荐/检测 | ✅ |
| 边界情况 | 无效参数、极端值 | ✅ |

### 性能测试

| 指标 | 目标 | 测试方法 |
|------|------|----------|
| 推荐响应时间 | < 3s | 所有推荐测试 |
| 反馈响应时间 | < 1s | 批量反馈测试 |
| 异常检测时间 | < 3s | 所有检测测试 |
| 数据一致性 | 100% | 所有测试 |

---

## 📊 测试报告示例

```
================================================================================
                        DeepDebugger 集成测试套件                        
================================================================================

ℹ 开始时间: 2026-02-06 14:30:00

================================================================================
                          推荐流程集成测试                          
================================================================================

ℹ 运行测试脚本: test-integration-recommendation.py

================================================================================
DeepDebugger 集成测试 - 推荐流程
================================================================================

ℹ 测试 1: Interest Potential 策略推荐
✓   策略 interest_potential, budget 10: 10 个样本, 耗时 0.85s
    前 3 个推荐: [1234, 5678, 9012]
    推荐分数: ['0.950', '0.870', '0.820']
    Session ID: abc12345...

ℹ 测试 2: Random 策略推荐
✓   策略 random, budget 10: 10 个样本, 耗时 0.42s

...

✓ 测试通过 (耗时: 15.32s)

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

ℹ 结束时间: 2026-02-06 14:30:45

✓ 所有测试通过！
```

---

## 🐛 故障排除

### 问题 1: 无法连接到后端服务

**错误信息**:
```
✗ 无法连接到后端服务: Connection refused
```

**解决方法**:
1. 确保后端服务正在运行
2. 检查端口 8001 是否被占用
3. 验证服务健康状态：`curl http://localhost:8001/health`

### 问题 2: 测试超时

**错误信息**:
```
✗ 测试超时 (> 120s)
```

**解决方法**:
1. 检查数据文件是否存在（`training_dynamic/`）
2. 检查缓存是否正常工作
3. 查看后端日志：`tail -f backend/logs/app.log`

### 问题 3: 数据不一致

**错误信息**:
```
AssertionError: 推荐数量不匹配: 期望 10, 实际 8
```

**解决方法**:
1. 检查数据集大小是否足够
2. 检查已反馈样本是否过多
3. 查看推荐服务日志：`tail -f backend/logs/recommendation.log`

### 问题 4: 性能不达标

**错误信息**:
```
AssertionError: 响应时间过长: 5.23s
```

**解决方法**:
1. 检查缓存是否启用
2. 减小数据集大小
3. 优化推荐算法参数
4. 查看性能日志

---

## 📈 性能基准

### 推荐性能

| Budget | 目标时间 | 实际时间 | 状态 |
|--------|----------|----------|------|
| 1 | < 3s | ~0.5s | ✅ |
| 10 | < 3s | ~0.8s | ✅ |
| 50 | < 3s | ~1.5s | ✅ |
| 100 | < 3s | ~2.0s | ✅ |

### 反馈性能

| 样本数 | 目标时间 | 实际时间 | 状态 |
|--------|----------|----------|------|
| 1 | < 1s | ~0.1s | ✅ |
| 10 | < 1s | ~0.3s | ✅ |
| 50 | < 1s | ~0.8s | ✅ |

### 异常检测性能

| Budget | 目标时间 | 实际时间 | 状态 |
|--------|----------|----------|------|
| 5 | < 3s | ~0.7s | ✅ |
| 10 | < 3s | ~0.9s | ✅ |
| 50 | < 3s | ~1.8s | ✅ |
| 100 | < 3s | ~2.5s | ✅ |

---

## 🔍 日志查看

### 应用日志

```bash
# 实时查看应用日志
tail -f backend/logs/app.log

# 查看最近 100 行
tail -n 100 backend/logs/app.log
```

### 推荐服务日志

```bash
# 实时查看推荐服务日志
tail -f backend/logs/recommendation.log
```

### 异常检测日志

```bash
# 实时查看异常检测日志
tail -f backend/logs/anomaly_detection.log
```

### API 日志

```bash
# 实时查看 API 日志
tail -f backend/logs/api.log
```

---

## ✅ 测试检查清单

### 前置条件
- [ ] 后端服务正在运行
- [ ] 数据文件存在（`training_dynamic/`）
- [ ] 数据库已初始化
- [ ] 依赖包已安装

### 推荐流程
- [ ] Interest Potential 策略正常
- [ ] Random 策略正常
- [ ] Uncertainty 策略正常
- [ ] 不同 budget 值正常
- [ ] 基于反馈的推荐正常
- [ ] 边界情况处理正确

### 反馈流程
- [ ] 单次反馈正常
- [ ] 多轮反馈正常
- [ ] 批量反馈正常
- [ ] 反馈持久化正常
- [ ] 边界情况处理正确

### 异常检测流程
- [ ] TB Sampling 策略正常
- [ ] Feedback Sampling 策略正常
- [ ] 不同 budget 值正常
- [ ] 与推荐结合正常
- [ ] 边界情况处理正确

### 性能指标
- [ ] 推荐响应时间 < 3s
- [ ] 反馈响应时间 < 1s
- [ ] 异常检测时间 < 3s
- [ ] 数据一致性 100%

---

## 📞 获取帮助

如果遇到问题，请查看：

1. **文档**:
   - [Phase 1 完成总结](backend/PHASE1_COMPLETE.md)
   - [Phase 2 完成总结](backend/PHASE2_COMPLETE.md)
   - [Phase 3 进度](backend/PHASE3_PROGRESS.md)
   - [设计文档](../.kiro/specs/deepdebugger-integration/design.md)

2. **日志**:
   - 应用日志：`backend/logs/app.log`
   - 推荐日志：`backend/logs/recommendation.log`
   - 异常检测日志：`backend/logs/anomaly_detection.log`

3. **测试脚本**:
   - 推荐测试：`test-integration-recommendation.py`
   - 反馈测试：`test-integration-feedback.py`
   - 异常检测测试：`test-integration-anomaly.py`

---

**最后更新**: 2026-02-06

