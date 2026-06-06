# 跳过分类训练，直接 TimeVis

## 更新内容

已修改 `autodl_train_mnist.py` 和 `autodl_train_fmnist.py`，现在会：
1. **跳过分类模型训练**（假设已完成）
2. **直接训练 TimeVis 可视化模型**
3. 生成可视化图片
4. 计算评价指标

## 新的训练流程

### MNIST (20 epochs)
```bash
python3 autodl_train_mnist.py
```

**前提条件：**
- 分类模型已训练完成
- 存在目录：`/root/autodl-tmp/training_mnist/Model/`
- 包含 Epoch_1 到 Epoch_20 的目录

**执行步骤：**
1. ✓ 检查分类模型目录是否存在
2. ✓ 训练 TimeVis 可视化模型（20-40 分钟）
3. ✓ 生成可视化图片（3-5 分钟）
4. ✓ 计算评价指标（10-20 分钟）

### Fashion-MNIST (50 epochs)
```bash
python3 autodl_train_fmnist.py
```

**前提条件：**
- 分类模型已训练完成
- 存在目录：`/root/autodl-tmp/training_fmnist/Model/`
- 包含 Epoch_1 到 Epoch_50 的目录

**执行步骤：**
1. ✓ 检查分类模型目录是否存在
2. ✓ 训练 TimeVis 可视化模型（30-60 分钟）
3. ✓ 生成可视化图片（5-10 分钟）
4. ✓ 计算评价指标（20-40 分钟）

## 错误处理

如果分类模型目录不存在，脚本会：
```
❌ 错误: 找不到分类模型目录: /root/autodl-tmp/training_mnist/Model
请先运行分类模型训练，或确保目录路径正确
```

如果没有 Epoch 目录，脚本会：
```
❌ 错误: 在 /root/autodl-tmp/training_mnist/Model 中找不到任何 Epoch_* 目录
请先运行分类模型训练
```

## 配置文件处理

脚本会自动：
- 如果 `config.json` 已存在 → 使用现有配置
- 如果 `config.json` 不存在 → 创建默认配置

## 完整打包文件

**文件名：** `autodl_mnist_fmnist_package.zip`
**大小：** 116.15 KB
**文件数：** 40 个

包含：
- ✓ 所有 26 个 Vis 模块（完整）
- ✓ 修改后的训练脚本（跳过分类训练）
- ✓ 所有文档

## 使用步骤

### 1. 重新上传打包文件
```bash
# 在 AutoDL 上
rm -rf autodl_mnist_fmnist_package.zip
rm -rf autodl_train_mnist.py autodl_train_fmnist.py
rm -rf scripts/ Vis/

# 上传新的 autodl_mnist_fmnist_package.zip
```

### 2. 解压
```bash
unzip autodl_mnist_fmnist_package.zip
```

### 3. 运行 MNIST TimeVis 训练
```bash
python3 autodl_train_mnist.py
```

**预期输出：**
```
======================================================================
MNIST TimeVis 训练流程（跳过分类模型训练）
======================================================================
1. 训练 TimeVis 可视化模型
2. 生成可视化图片
3. 计算评价指标
======================================================================

✓ 找到分类模型目录: /root/autodl-tmp/training_mnist/Model
✓ 找到 20 个 epoch 目录

步骤 0: 创建/更新配置文件...
✓ 配置文件已存在: /root/autodl-tmp/training_mnist/config.json
✓ 使用现有配置

======================================================================
步骤 1: 训练 TimeVis 可视化模型
======================================================================
预计时间: 20-40 分钟
...
```

## 优势

1. **节省时间** - 不需要重新训练分类模型
2. **灵活性** - 可以单独重新训练 TimeVis
3. **错误恢复** - 如果 TimeVis 训练失败，可以直接重试
4. **模块化** - 分类训练和可视化训练完全分离

## 如果需要完整训练

如果你需要从头开始训练分类模型，可以使用：
```bash
python3 scripts/train_classification_generic.py --dataset mnist --epochs 20 --output_dir /root/autodl-tmp/training_mnist --device cuda
```

然后再运行：
```bash
python3 autodl_train_mnist.py
```
