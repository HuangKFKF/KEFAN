# 数据库 Schema 修复指南

## 错误信息
```
sqlite3.OperationalError: no such column: training_tasks.task_type
```

## 问题原因

数据库表 `training_tasks` 缺少 `task_type` 列。这是因为：
1. 数据库是在添加检测功能之前创建的
2. 模型定义已更新，但数据库 schema 没有更新

## 解决方案

### 方案 1: 迁移脚本（推荐，保留数据）

运行迁移脚本添加缺失的列，不会删除现有数据。

**步骤**：

1. **停止后端服务**（如果正在运行）
   - 在后端终端按 Ctrl+C

2. **运行迁移脚本**
   ```bash
   # 方法 1: 使用批处理文件
   修复数据库-添加列.bat
   
   # 方法 2: 手动运行 Python 脚本
   cd web-timevis/backend
   python migrate_add_task_type.py
   ```

3. **重启后端服务**
   ```bash
   cd web-timevis/backend
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

4. **刷新浏览器**
   - 按 Ctrl+F5 强制刷新

---

### 方案 2: 重新创建数据库（简单，但会丢失数据）

删除旧数据库，让系统重新创建。

**警告**：此操作会删除所有训练任务记录（但训练结果文件不受影响）

**步骤**：

1. **停止后端服务**（如果正在运行）

2. **备份旧数据库**（可选）
   ```bash
   cd web-timevis/backend
   copy timevis_dev.db timevis_dev.db.backup
   ```

3. **删除旧数据库**
   ```bash
   del timevis_dev.db
   ```

4. **重启后端服务**
   - 系统会自动创建新数据库
   ```bash
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

5. **刷新浏览器**

---

### 方案 3: 使用批处理文件（方案 2 的自动化版本）

运行 `修复数据库schema.bat`，它会：
1. 备份旧数据库
2. 删除旧数据库
3. 重新创建数据库

**步骤**：
```bash
修复数据库schema.bat
```

---

## 迁移脚本详情

### migrate_add_task_type.py

此脚本会：
1. 检查 `training_tasks` 表是否存在 `task_type` 列
2. 如果不存在，添加该列（默认值：'classification'）
3. 同时检查并添加 `num_instances` 列（检测任务需要）

**执行的 SQL**：
```sql
ALTER TABLE training_tasks 
ADD COLUMN task_type VARCHAR(50) DEFAULT 'classification';

ALTER TABLE training_tasks 
ADD COLUMN num_instances INTEGER;
```

---

## 验证修复

修复后，验证以下功能：

1. ✅ 后端启动无错误
2. ✅ 前端可以加载任务列表
3. ✅ 可以选择分类任务查看可视化
4. ✅ 可以选择检测任务查看可视化
5. ✅ Active Learning 功能正常

---

## 常见问题

### Q1: 迁移脚本报错 "数据库文件不存在"

**A**: 这是正常的，说明数据库还没有创建。直接启动后端服务，系统会自动创建数据库。

### Q2: 迁移后仍然报错

**A**: 
1. 确认后端服务已重启
2. 检查数据库文件是否正确更新：
   ```bash
   cd web-timevis/backend
   sqlite3 timevis_dev.db
   .schema training_tasks
   .quit
   ```
3. 如果仍有问题，使用方案 2 重新创建数据库

### Q3: 重新创建数据库后，之前的训练任务不见了

**A**: 
- 数据库中的任务记录被删除了，但训练结果文件仍然存在
- 可以通过 "Datasets" 列表访问训练结果
- 或者从备份恢复数据库：
  ```bash
  cd web-timevis/backend
  copy timevis_dev.db.backup timevis_dev.db
  ```
  然后运行迁移脚本

### Q4: 如何避免以后再次出现这个问题？

**A**: 
- 使用数据库迁移工具（如 Alembic）
- 或者在模型更新时同时更新数据库
- 项目应该添加自动迁移脚本

---

## 技术细节

### 数据库位置
```
web-timevis/backend/timevis_dev.db
```

### 模型定义
```python
# web-timevis/backend/app/models/training_task.py
class TrainingTask(Base):
    __tablename__ = "training_tasks"
    
    # ... 其他列 ...
    
    task_type = Column(String(50), default="classification")  # 新增
    num_instances = Column(Integer, nullable=True)  # 新增
```

### 受影响的 API
- `GET /api/v1/training/` - 获取训练任务列表
- `GET /api/v1/training/{task_id}` - 获取单个任务详情
- `POST /api/v1/training/start` - 启动训练任务

---

## 相关文件

### 迁移脚本
- `web-timevis/backend/migrate_add_task_type.py` - Python 迁移脚本
- `修复数据库-添加列.bat` - 批处理文件（方案 1）
- `修复数据库schema.bat` - 批处理文件（方案 2）

### 模型定义
- `web-timevis/backend/app/models/training_task.py` - TrainingTask 模型

### 数据库配置
- `web-timevis/backend/app/core/database.py` - 数据库连接配置

---

## 推荐方案

**推荐使用方案 1（迁移脚本）**，因为：
1. ✅ 保留现有数据
2. ✅ 安全可靠
3. ✅ 可以回滚（如果有备份）
4. ✅ 符合最佳实践

**步骤总结**：
```bash
# 1. 停止后端服务（Ctrl+C）

# 2. 运行迁移
修复数据库-添加列.bat

# 3. 重启后端
cd web-timevis/backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 4. 刷新浏览器（Ctrl+F5）
```

完成！
