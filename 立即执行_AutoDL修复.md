# 🚀 立即执行 - AutoDL 修复步骤

## 当前状态
- ✅ 检测模型训练完成
- ❌ 可视化模型训练失败（缺少 scipy）

## 🎯 立即在 AutoDL 上执行

### 步骤 1: 安装缺失依赖（1分钟）

```bash
pip install scipy scikit-learn umap-learn
```

### 步骤 2: 验证安装（10秒）

```bash
python -c "import scipy; import sklearn; import umap; print('✓ 依赖安装成功')"
```

### 步骤 3: 继续训练可视化模型（5-10分钟）

```bash
python scripts/train_detection_visualization.py \
    --content_path /root/autodl-tmp/training_detection \
    --device cuda
```

### 步骤 4: 生成可视化图片（1-2分钟）

```bash
python scripts/generate_visualization_plots.py \
    --content_path /root/autodl-tmp/training_detection \
    --dpi 150
```

### 步骤 5: 查看结果

```bash
ls /root/autodl-tmp/training_detection/visualizations/
```

应该看到：
```
epoch_001.png
epoch_002.png
epoch_003.png
...
```

### 步骤 6: 下载结果

```bash
cd /root/autodl-tmp
tar -czf training_results.tar.gz training_detection/visualizations/
```

然后使用 AutoDL 网页界面下载 `training_results.tar.gz`

---

## 🔄 或者重新完整训练

如果想重新开始（包含依赖安装）：

```bash
# 1. 安装依赖
pip install scipy scikit-learn umap-learn pycocotools

# 2. 重新训练（快速测试）
python autodl_train_detection.py \
    --coco-root /root/autodl-tmp/coco \
    --output-dir /root/autodl-tmp/test_100 \
    --num-images 100 \
    --end-epoch 3 \
    --device cuda

# 3. 生成可视化
python scripts/generate_visualization_plots.py \
    --content_path /root/autodl-tmp/test_100 \
    --dpi 150

# 4. 下载结果
cd /root/autodl-tmp
tar -czf test_results.tar.gz test_100/visualizations/
```

---

## 📦 下次上传代码

在本地 Windows 上运行：

```cmd
pack_simple.bat
```

这会生成 `autodl_training.zip`，包含更新的 `requirements_autodl.txt`（已包含 scipy）

上传到 AutoDL 后：

```bash
cd /root
unzip autodl_training.zip
pip install -r requirements_autodl.txt
```

就不会再遇到依赖问题了！

---

## ⏱️ 预计时间

- 安装依赖: 1-2 分钟
- 训练可视化模型: 5-10 分钟
- 生成图片: 1-2 分钟
- **总计: 约 10-15 分钟**

---

## 💡 提示

如果 pip 安装慢，使用清华镜像：

```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple scipy scikit-learn umap-learn
```
