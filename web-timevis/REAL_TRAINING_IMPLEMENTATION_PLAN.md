# 真实训练流程实现方案

## 📋 当前状态分析

### ✅ 已有的基础设施
1. **后端服务** (`training_service.py`)
   - `start_proxy_training()` - Proxy模式训练
   - `start_timevis_training()` - TimeVis模式训练  
   - `start_active_learning_training()` - Active Learning模式训练
   - 已集成原始训练脚本（proxy.py, timevis_main.py, active_learning.py）

2. **API端点** (`/api/v1/training/`)
   - `POST /start` - 启动训练任务
   - `GET /{task_id}` - 获取训练状态
   - `GET /` - 列出所有训练任务
   - `DELETE /{task_id}` - 取消训练任务

3. **前端页面** (`TrainingPage.tsx`)
   - 训练任务列表
   - 启动训练界面
   - 进度监控

4. **数据库模型** (`TrainingTask`)
   - 任务状态跟踪
   - 进度记录
   - 结果存储

### ⚠️ 当前问题
1. **使用模拟数据**: 前端显示的是静态的 `training_dynamic` 数据
2. **训练未触发**: 用户无法启动新的训练任务
3. **数据未关联**: 训练结果和可视化数据未正确关联

## 🎯 实现目标

让用户能够：
1. 上传数据集（CIFAR-10格式）
2. 配置训练参数（epochs, learning rate等）
3. 启动真实的训练过程
4. 实时监控训练进度
5. 训练完成后自动生成可视化数据
6. 在可视化页面查看训练结果

## 🔧 实现步骤

### 步骤 1: 修复训练服务 - 使用真实训练脚本

**问题**: 当前 `_run_timevis_training()` 调用真实脚本，但可能有路径或配置问题

**解决方案**:

```python
# web-timevis/backend/app/services/training_service.py

def _run_timevis_training(
    self, 
    task_id: str, 
    training_dynamic_path: str, 
    config: Dict[str, Any],
    progress_callback: Optional[Callable] = None
) -> Dict[str, Any]:
    """Run TimeVis training using original timevis_main.py"""
    logger.info(f"Running TimeVis training for task {task_id}")
    
    # 1. 验证训练路径
    training_path = Path(training_dynamic_path)
    if not training_path.exists():
        raise FileNotFoundError(f"Training path not found: {training_dynamic_path}")
    
    # 2. 验证必需文件
    required_files = {
        'config.json': training_path / 'config.json',
        'Training_data': training_path / 'Training_data',
        'Testing_data': training_path / 'Testing_data',
        'Model': training_path / 'Model'
    }
    
    for name, path in required_files.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing required: {name}")
    
    # 3. 更新config.json中的epoch设置
    config_path = training_path / 'config.json'
    with open(config_path, 'r') as f:
        training_config = json.load(f)
    
    # 更新TimeVis配置
    epochs = config.get("epochs", 3)
    training_config['TimeVis']['EPOCH_END'] = epochs
    training_config['TimeVis']['EPOCH_PERIOD'] = 1
    
    # 保存更新后的配置
    with open(config_path, 'w') as f:
        json.dump(training_config, f, indent=4)
    
    # 4. 准备训练脚本路径
    timevis_script = self.vistool_path / "timevis_main.py"
    if not timevis_script.exists():
        raise FileNotFoundError(f"TimeVis script not found: {timevis_script}")
    
    # 5. 添加必要的路径到sys.path
    if str(self.vistool_path) not in sys.path:
        sys.path.insert(0, str(self.vistool_path))
    
    # 6. 运行训练脚本
    cmd = [
        sys.executable, 
        str(timevis_script),
        "--content_path", str(training_dynamic_path)
    ]
    
    logger.info(f"Running command: {' '.join(cmd)}")
    logger.info(f"Working directory: {self.vistool_path}")
    
    try:
        # 启动训练进程
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True,
            cwd=str(self.vistool_path),
            env={**os.environ, 'PYTHONPATH': str(self.vistool_path)}
        )
        
        # 监控训练进度
        current_epoch = 0
        for line in process.stdout:
            logger.info(f"TimeVis: {line.strip()}")
            
            # 解析进度信息
            if "complex-construct" in line.lower():
                current_epoch += 1
                progress = int((current_epoch / (epochs * 2)) * 100)
                self.active_tasks[task_id]["progress"] = min(progress, 99)
                self.active_tasks[task_id]["current_epoch"] = (current_epoch + 1) // 2
                
                # 发送进度回调
                if progress_callback:
                    asyncio.create_task(progress_callback(task_id, {
                        "epoch": (current_epoch + 1) // 2,
                        "total_epochs": epochs,
                        "progress": min(progress, 99),
                        "status": "training",
                        "mode": "timevis",
                        "message": f"Constructing spatial complex for epoch {(current_epoch + 1) // 2}"
                    }))
            
            elif "training:" in line.lower():
                progress = int((current_epoch / (epochs * 2)) * 100)
                self.active_tasks[task_id]["progress"] = min(progress, 99)
                
                if progress_callback:
                    asyncio.create_task(progress_callback(task_id, {
                        "epoch": (current_epoch + 1) // 2,
                        "total_epochs": epochs,
                        "progress": min(progress, 99),
                        "status": "training",
                        "mode": "timevis",
                        "message": f"Training visualization model for epoch {(current_epoch + 1) // 2}"
                    }))
        
        # 等待进程完成
        return_code = process.wait()
        
        if return_code != 0:
            raise RuntimeError(f"TimeVis training failed with code {return_code}")
        
        # 7. 加载训练结果
        logger.info("TimeVis training completed, loading results...")
        results = self._load_training_results(training_dynamic_path, epochs)
        
        # 8. 保存到数据库
        self._save_task_to_database(task_id, training_dynamic_path, results, config)
        
        return results
        
    except Exception as e:
        logger.error(f"TimeVis training failed: {e}", exc_info=True)
        raise
```

### 步骤 2: 添加数据库保存功能

```python
def _save_task_to_database(
    self, 
    task_id: str, 
    training_path: str, 
    results: Dict[str, Any],
    config: Dict[str, Any]
):
    """Save training task to database"""
    from app.core.database import SessionLocal
    from app.models.training_task import TrainingTask
    from datetime import datetime
    
    db = SessionLocal()
    try:
        # 计算准确率
        final_accuracy = None
        if results.get("predictions") and results.get("labels"):
            last_predictions = results["predictions"][-1]
            last_labels = results["labels"][-1]
            correct = sum(1 for p, l in zip(last_predictions, last_labels) if p == l)
            final_accuracy = correct / len(last_labels)
        
        # 创建任务记录
        task = TrainingTask(
            task_id=task_id,
            dataset_id=task_id,  # 使用task_id作为dataset_id
            training_mode="timevis",
            status="completed",
            progress=100,
            current_epoch=config.get("epochs", 3),
            total_epochs=config.get("epochs", 3),
            result_path=training_path,
            model_path=str(Path(training_path) / "Model"),
            visualization_path=str(Path(training_path) / "Model"),
            final_accuracy=final_accuracy,
            training_time=None,  # TODO: 计算训练时间
            config=config,
            created_at=datetime.utcnow(),
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        db.add(task)
        db.commit()
        logger.info(f"Task {task_id} saved to database")
        
    except Exception as e:
        logger.error(f"Failed to save task to database: {e}")
        db.rollback()
    finally:
        db.close()
```

### 步骤 3: 修复前端训练页面

**文件**: `web-timevis/frontend/src/pages/TrainingPage.tsx`

**需要修改的部分**:

1. **添加训练配置表单**:
```tsx
const [trainingConfig, setTrainingConfig] = useState({
  epochs: 3,
  training_mode: 'timevis',
  learning_rate: 0.01,
  batch_size: 128
});

// 在Modal中添加配置表单
<Modal
  title="Start Training"
  visible={isModalVisible}
  onOk={handleStartTraining}
  onCancel={() => setIsModalVisible(false)}
>
  <Form layout="vertical">
    <Form.Item label="Training Mode">
      <Select
        value={trainingConfig.training_mode}
        onChange={(value) => setTrainingConfig({...trainingConfig, training_mode: value})}
      >
        <Option value="timevis">TimeVis</Option>
        <Option value="proxy">Proxy</Option>
        <Option value="active_learning">Active Learning</Option>
      </Select>
    </Form.Item>
    
    <Form.Item label="Epochs">
      <InputNumber
        min={1}
        max={10}
        value={trainingConfig.epochs}
        onChange={(value) => setTrainingConfig({...trainingConfig, epochs: value})}
      />
    </Form.Item>
    
    <Form.Item label="Learning Rate">
      <InputNumber
        min={0.001}
        max={1}
        step={0.001}
        value={trainingConfig.learning_rate}
        onChange={(value) => setTrainingConfig({...trainingConfig, learning_rate: value})}
      />
    </Form.Item>
  </Form>
</Modal>
```

2. **实现启动训练功能**:
```tsx
const handleStartTraining = async () => {
  try {
    setLoading(true);
    
    // 调用训练API
    const response = await axios.post('/api/v1/training/start', {
      dataset_path: selectedDatasetPath,  // 需要从数据集选择中获取
      training_mode: trainingConfig.training_mode,
      config: {
        epochs: trainingConfig.epochs,
        learning_rate: trainingConfig.learning_rate,
        batch_size: trainingConfig.batch_size
      }
    });
    
    message.success(`Training task ${response.data.task_id} started!`);
    setIsModalVisible(false);
    
    // 刷新任务列表
    dispatch(fetchTrainingTasks());
    
  } catch (error) {
    message.error('Failed to start training');
    console.error(error);
  } finally {
    setLoading(false);
  }
};
```

3. **添加WebSocket进度监控**:
```tsx
useEffect(() => {
  // 连接WebSocket监听训练进度
  const ws = new WebSocket('ws://localhost:8001/ws/training');
  
  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    // 更新任务进度
    dispatch(updateTaskProgress({
      task_id: data.task_id,
      progress: data.progress,
      current_epoch: data.epoch,
      status: data.status
    }));
  };
  
  return () => ws.close();
}, []);
```

### 步骤 4: 连接训练结果和可视化

**修改**: `web-timevis/backend/app/api/v1/endpoints/visualization.py`

```python
@router.get("/{task_id}/epochs")
async def get_task_epochs(task_id: str):
    """Get all available epochs for a training task"""
    from app.core.database import SessionLocal
    from app.models.training_task import TrainingTask
    
    db = SessionLocal()
    try:
        # 从数据库获取任务
        task = db.query(TrainingTask).filter(TrainingTask.task_id == task_id).first()
        
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        # 获取Model目录下的所有Epoch
        model_path = Path(task.model_path)
        epochs = []
        
        for epoch_dir in sorted(model_path.glob("Epoch_*")):
            epoch_num = int(epoch_dir.name.split("_")[1])
            epochs.append({
                "epoch": epoch_num,
                "path": str(epoch_dir)
            })
        
        return {"epochs": epochs}
        
    finally:
        db.close()
```

### 步骤 5: 测试流程

**测试脚本**: `test_real_training.py`

```python
import requests
import time

BASE_URL = "http://localhost:8001"

def test_real_training():
    """Test real training workflow"""
    
    # 1. 启动训练
    print("Starting training...")
    response = requests.post(f"{BASE_URL}/api/v1/training/start", json={
        "dataset_path": "D:/training-visualizer-main/training_dynamic",
        "training_mode": "timevis",
        "config": {
            "epochs": 3
        }
    })
    
    assert response.status_code == 200
    task_id = response.json()["task_id"]
    print(f"Training started: {task_id}")
    
    # 2. 监控进度
    print("Monitoring progress...")
    while True:
        response = requests.get(f"{BASE_URL}/api/v1/training/{task_id}")
        status = response.json()
        
        print(f"Status: {status['status']}, Progress: {status['progress']}%, Epoch: {status['current_epoch']}/{status['total_epochs']}")
        
        if status["status"] in ["completed", "failed"]:
            break
        
        time.sleep(5)
    
    # 3. 获取可视化数据
    if status["status"] == "completed":
        print("Training completed! Loading visualization...")
        response = requests.get(f"{BASE_URL}/api/v1/visualization/{task_id}/epoch/1")
        viz_data = response.json()
        
        print(f"Visualization data loaded:")
        print(f"  - Points: {len(viz_data['embedding_2d'])}")
        print(f"  - Classes: {len(viz_data['classes'])}")
        print(f"  - Train Accuracy: {viz_data['train_accuracy']:.4f}")
        print(f"  - Test Accuracy: {viz_data['test_accuracy']:.4f}")
    else:
        print(f"Training failed: {status.get('error')}")

if __name__ == "__main__":
    test_real_training()
```

## 📊 完整工作流程

```
用户操作                后端处理                     数据生成
────────────────────────────────────────────────────────────────
1. 上传数据集
   training_dynamic.zip
                    → 解压到uploads/
                    → 验证文件完整性
                                            → training_dynamic/
                                              ├── config.json
                                              ├── Training_data/
                                              └── Testing_data/

2. 配置训练参数
   - Mode: TimeVis
   - Epochs: 3
   - LR: 0.01
                    → 更新config.json
                    → 创建训练任务

3. 启动训练
   POST /training/start
                    → 调用timevis_main.py
                    → 监控训练进度
                    → WebSocket推送进度
                                            → Model/Epoch_1/
                                              ├── embedding.npy
                                              ├── bgimg.png
                                              ├── scale.npy
                                              └── subject_model.pth
                                            
                                            → Model/Epoch_2/
                                              └── ...
                                            
                                            → Model/Epoch_3/
                                              └── ...

4. 训练完成
                    → 保存到数据库
                    → 状态: completed
                                            → evaluation_timevis.json
                                              {
                                                "train_accuracy": 0.9997,
                                                "test_accuracy": 0.9312
                                              }

5. 查看可视化
   GET /visualization/{task_id}/epoch/1
                    → 读取embedding.npy
                    → 读取bgimg.png
                    → 读取labels
                    → 返回JSON
                                            → 前端Plotly渲染
                                              - 50000个点
                                              - 决策边界背景
                                              - 交互功能
```

## 🎯 关键改进点

### 1. 真实训练执行
- ✅ 调用原始训练脚本（timevis_main.py）
- ✅ 实时监控训练进度
- ✅ 捕获训练输出日志

### 2. 进度监控
- ✅ WebSocket实时推送
- ✅ 解析训练日志获取进度
- ✅ 前端实时更新UI

### 3. 数据持久化
- ✅ 保存到数据库（TrainingTask表）
- ✅ 记录训练配置
- ✅ 记录训练结果路径

### 4. 结果关联
- ✅ 训练任务ID = 可视化任务ID
- ✅ 自动关联训练结果和可视化数据
- ✅ 无缝切换查看不同Epoch

## 🚀 实施优先级

### P0 - 核心功能（必须）
1. ✅ 修复 `_run_timevis_training()` 方法
2. ✅ 添加 `_save_task_to_database()` 方法
3. ✅ 修复前端训练启动功能
4. ✅ 连接训练结果和可视化

### P1 - 用户体验（重要）
1. WebSocket进度监控
2. 训练日志查看
3. 错误处理和重试

### P2 - 高级功能（可选）
1. 训练参数预设
2. 训练历史对比
3. 模型导出功能

## 📝 注意事项

### 1. 路径处理
- Windows路径需要正确转换
- 使用 `Path` 对象处理路径
- 确保所有路径都是绝对路径

### 2. 进程管理
- 使用 `subprocess.Popen` 启动训练
- 正确处理进程输出
- 实现进程超时和取消机制

### 3. 错误处理
- 捕获所有可能的异常
- 提供清晰的错误信息
- 实现训练失败后的清理

### 4. 性能优化
- 训练过程在后台运行
- 不阻塞API响应
- 使用异步任务队列

## 🎉 预期效果

完成后，用户可以：
1. ✅ 上传自己的数据集
2. ✅ 配置训练参数
3. ✅ 启动真实的训练过程
4. ✅ 实时查看训练进度
5. ✅ 训练完成后立即查看可视化
6. ✅ 对比不同Epoch的可视化效果
7. ✅ 使用DeepDebugger功能分析训练结果

**不再依赖预先生成的 `training_dynamic` 数据！**
