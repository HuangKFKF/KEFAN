# 🎯 真实 COCO 数据集训练指南

## 📋 概述

本指南将帮助你使用真实的 COCO 数据集训练目标检测模型，并生成可视化数据。

**目标**：
- 下载 COCO 2017 验证集
- 使用预训练的 Faster R-CNN 提取实例特征
- 生成 TimeVis 可视化数据
- 在 Web 界面查看结果

---

## 🚀 快速开始

### 方式一：使用预训练模型（推荐，快速）

使用 torchvision 的预训练 Faster R-CNN 模型，直接在 COCO 验证集上提取特征。

**优点**：
- 无需训练，直接使用
- 速度快（几分钟到几十分钟）
- 模型质量高（COCO 预训练）

**步骤**：
1. 下载 COCO 数据集（约 1GB）
2. 运行特征提取脚本
3. 查看可视化结果

### 方式二：从头训练（完整，耗时）

从头训练 Faster R-CNN 模型。

**优点**：
- 完整的训练过程
- 可以观察训练动态

**缺点**：
- 需要 GPU
- 耗时长（数小时到数天）
- 需要更多存储空间

---

## 📦 准备工作

### 1. 环境要求

**必需**：
- Python 3.8+
- PyTorch 1.10+
- torchvision 0.11+
- 至少 10GB 磁盘空间

**推荐**：
- NVIDIA GPU（用于加速）
- CUDA 11.0+

### 2. 安装依赖

```bash
# 安装 COCO API
pip install pycocotools

# 安装其他依赖
pip install pillow tqdm numpy
```

### 3. 检查环境

```bash
python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}')"
python -c "import torchvision; print(f'torchvision: {torchvision.__version__}')"
python -c "from pycocotools.coco import COCO; print('COCO API: OK')"
```

---

## 📥 方式一：使用预训练模型（推荐）

### 步骤 1: 下载 COCO 数据集

**选项 A：下载完整验证集（推荐）**

```bash
# 创建数据目录
mkdir -p coco_data
cd coco_data

# 下载验证集图像（约 1GB）
wget http://images.cocodataset.org/zips/val2017.zip
unzip val2017.zip

# 下载标注文件（约 25MB）
wget http://images.cocodataset.org/annotations/annotations_trainval2017.zip
unzip annotations_trainval2017.zip

cd ..
```

**选项 B：下载子集（快速测试）**

使用脚本下载前 100 张图像：

```bash
python scripts/setup_detection_data.py --max-images 100 --output-dir ./training_dynamic_detection
```

### 步骤 2: 准备数据

运行数据准备脚本：

```bash
python scripts/prepare_detection_data.py \
    --coco-root ./coco_data \
    --output-dir ./training_dynamic_detection \
    --max-images 500 \
    --classes person car dog cat bicycle bus truck bird
```

**参数说明**：
- `--coco-root`: COCO 数据集根目录
- `--output-dir`: 输出目录
- `--max-images`: 最大图像数（建议 100-1000）
- `--classes`: 要包含的类别（可选，默认所有类别）

**输出**：
```
training_dynamic_detection/
├── config.json
├── Detection_data/
│   ├── train_data.pth
│   └── test_data.pth
├── images/
│   ├── 0.jpg
│   ├── 1.jpg
│   └── ...
└── annotations.json
```

### 步骤 3: 提取特征并生成可视化

运行训练脚本（实际上是特征提取）：

```bash
python scripts/train_detection_timevis.py \
    --content_path ./training_dynamic_detection \
    --start_epoch 1 \
    --end_epoch 3 \
    --device cuda
```

**参数说明**：
- `--content_path`: 数据目录
- `--start_epoch`: 起始 epoch（通常为 1）
- `--end_epoch`: 结束 epoch（建议 1-5）
- `--device`: 计算设备（cuda 或 cpu）

**注意**：
- 使用预训练模型时，"epoch" 实际上是对同一模型的多次采样
- 每个 epoch 会生成略有不同的可视化（由于随机性）
- 建议 1-3 个 epochs 即可

**预期输出**：
```
training_dynamic_detection/
└── Model/
    ├── Epoch_1/
    │   ├── embedding.npy
    │   ├── bounding_boxes.npy
    │   ├── instance_labels.npy
    │   ├── detection_scores.npy
    │   ├── image_ids.npy
    │   ├── instance_features.npy
    │   ├── bgimg.png
    │   └── scale.npy
    ├── Epoch_2/
    └── Epoch_3/
```

### 步骤 4: 生成 Sprites

生成检测框的缩略图：

```bash
python scripts/generate_detection_sprites.py \
    --coco-root ./coco_data \
    --output-dir ./training_dynamic_detection \
    --sprite-size 32
```

### 步骤 5: 查看可视化

1. 启动服务：
   ```bash
   .\一键启动.bat
   ```

2. 访问 http://localhost:3000

3. 选择数据集：`training_dynamic_detection`

4. 查看可视化结果！

---

## 🏋️ 方式二：从头训练（可选）

### 步骤 1: 准备训练数据

下载完整的 COCO 2017 训练集：

```bash
mkdir -p coco_data
cd coco_data

# 下载训练集图像（约 18GB）
wget http://images.cocodataset.org/zips/train2017.zip
unzip train2017.zip

# 下载验证集图像（约 1GB）
wget http://images.cocodataset.org/zips/val2017.zip
unzip val2017.zip

# 下载标注文件
wget http://images.cocodataset.org/annotations/annotations_trainval2017.zip
unzip annotations_trainval2017.zip

cd ..
```

### 步骤 2: 训练模型

**注意**：这需要强大的 GPU 和较长时间（数小时到数天）

创建训练脚本 `train_faster_rcnn.py`：

```python
#!/usr/bin/env python3
"""
训练 Faster R-CNN 模型
"""
import torch
import torchvision
from torchvision.models.detection import fasterrcnn_resnet50_fpn
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torch.utils.data import DataLoader
from pycocotools.coco import COCO
import sys
from pathlib import Path

# 添加路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'Vis'))
from detection.data_loader import COCODetectionDataset

def train_one_epoch(model, optimizer, data_loader, device, epoch):
    model.train()
    for images, targets in data_loader:
        images = [img.to(device) for img in images]
        targets = [{k: v.to(device) for k, v in t.items()} for t in targets]
        
        loss_dict = model(images, targets)
        losses = sum(loss for loss in loss_dict.values())
        
        optimizer.zero_grad()
        losses.backward()
        optimizer.step()
        
        print(f"Epoch {epoch}, Loss: {losses.item():.4f}")

def main():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    
    # 加载数据集
    dataset = COCODetectionDataset(
        root='./coco_data/train2017',
        ann_file='./coco_data/annotations/instances_train2017.json'
    )
    
    data_loader = DataLoader(
        dataset,
        batch_size=2,
        shuffle=True,
        num_workers=4,
        collate_fn=lambda x: tuple(zip(*x))
    )
    
    # 创建模型
    model = fasterrcnn_resnet50_fpn(pretrained=True)
    num_classes = 91  # COCO 有 80 个类别 + 背景
    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(in_features, num_classes)
    model.to(device)
    
    # 优化器
    optimizer = torch.optim.SGD(
        model.parameters(),
        lr=0.005,
        momentum=0.9,
        weight_decay=0.0005
    )
    
    # 训练
    num_epochs = 10
    for epoch in range(num_epochs):
        train_one_epoch(model, optimizer, data_loader, device, epoch)
        
        # 保存检查点
        torch.save({
            'epoch': epoch,
            'model_state_dict': model.state_dict(),
            'optimizer_state_dict': optimizer.state_dict(),
        }, f'checkpoint_epoch_{epoch}.pth')

if __name__ == '__main__':
    main()
```

运行训练：

```bash
python train_faster_rcnn.py
```

### 步骤 3: 使用训练好的模型

训练完成后，使用自定义权重提取特征：

```bash
python scripts/train_detection_timevis.py \
    --content_path ./training_dynamic_detection \
    --model_path ./checkpoint_epoch_9.pth \
    --start_epoch 1 \
    --end_epoch 10 \
    --device cuda
```

---

## 📊 预期结果

### 数据统计

使用 500 张 COCO 图像，预期：
- 检测实例数：约 2000-5000 个
- 类别数：8-80 个（取决于筛选）
- 每张图像平均实例数：4-10 个

### 可视化效果

- **散点图**：每个点代表一个检测实例
- **颜色**：不同颜色代表不同类别
- **聚类**：相似的实例会聚集在一起
- **交互**：悬停查看详细信息（类别、置信度、边界框）

### 示例悬停信息

```
Class: person
Score: 0.95
BBox: [120.5, 85.3, 245.8, 310.2]
Image ID: 42
```

---

## ⏱️ 时间估算

### 使用预训练模型

| 步骤 | 时间（GPU） | 时间（CPU） |
|------|------------|------------|
| 下载数据集 | 5-10 分钟 | 5-10 分钟 |
| 准备数据 | 2-5 分钟 | 5-10 分钟 |
| 提取特征（100 图像） | 2-5 分钟 | 10-20 分钟 |
| 提取特征（500 图像） | 10-20 分钟 | 50-100 分钟 |
| 生成 sprites | 1-2 分钟 | 2-5 分钟 |
| **总计（100 图像）** | **10-20 分钟** | **20-45 分钟** |
| **总计（500 图像）** | **20-40 分钟** | **1-2 小时** |

### 从头训练

| 步骤 | 时间（单 GPU） |
|------|---------------|
| 下载完整数据集 | 1-2 小时 |
| 训练 10 epochs | 8-24 小时 |
| 提取特征 | 20-40 分钟 |
| **总计** | **10-26 小时** |

---

## 🔧 故障排除

### 问题 1: CUDA out of memory

**症状**：训练时出现 CUDA 内存不足错误

**解决**：
```bash
# 减少 batch size
python scripts/train_detection_timevis.py --batch_size 1

# 或使用 CPU
python scripts/train_detection_timevis.py --device cpu
```

### 问题 2: 下载速度慢

**症状**：COCO 数据集下载很慢

**解决**：
- 使用镜像源（如清华镜像）
- 使用下载工具（如 aria2c）
- 从其他来源获取数据集

### 问题 3: pycocotools 安装失败

**症状**：Windows 上安装 pycocotools 失败

**解决**：
```bash
# 使用预编译版本
pip install pycocotools-windows
```

### 问题 4: 特征提取很慢

**症状**：CPU 模式下特征提取非常慢

**解决**：
- 减少图像数量（--max-images 100）
- 使用 GPU
- 增加 num_workers

---

## 📝 完整命令示例

### 快速测试（100 张图像，CPU）

```bash
# 1. 下载数据
python scripts/setup_detection_data.py --max-images 100 --output-dir ./training_dynamic_detection

# 2. 提取特征
python scripts/train_detection_timevis.py \
    --content_path ./training_dynamic_detection \
    --start_epoch 1 \
    --end_epoch 1 \
    --device cpu

# 3. 生成 sprites
python scripts/generate_detection_sprites.py \
    --output-dir ./training_dynamic_detection

# 4. 启动服务
.\一键启动.bat
```

### 完整流程（500 张图像，GPU）

```bash
# 1. 下载 COCO 数据集
mkdir -p coco_data && cd coco_data
wget http://images.cocodataset.org/zips/val2017.zip
wget http://images.cocodataset.org/annotations/annotations_trainval2017.zip
unzip val2017.zip && unzip annotations_trainval2017.zip
cd ..

# 2. 准备数据
python scripts/prepare_detection_data.py \
    --coco-root ./coco_data \
    --output-dir ./training_dynamic_detection \
    --max-images 500

# 3. 提取特征
python scripts/train_detection_timevis.py \
    --content_path ./training_dynamic_detection \
    --start_epoch 1 \
    --end_epoch 3 \
    --device cuda

# 4. 生成 sprites
python scripts/generate_detection_sprites.py \
    --coco-root ./coco_data \
    --output-dir ./training_dynamic_detection

# 5. 启动服务
.\一键启动.bat
```

---

## 🎯 下一步

完成上述步骤后，你将拥有：

1. ✅ 真实的 COCO 数据集
2. ✅ 使用 Faster R-CNN 提取的实例特征
3. ✅ TimeVis 2D 嵌入可视化
4. ✅ 完整的 Web 界面展示

你可以：
- 调整参数（图像数量、类别、epochs）
- 尝试不同的模型
- 分析检测结果
- 导出可视化数据

---

## 📚 参考资料

- [COCO 数据集官网](https://cocodataset.org/)
- [Faster R-CNN 论文](https://arxiv.org/abs/1506.01497)
- [torchvision 检测模型](https://pytorch.org/vision/stable/models.html#object-detection)
- [pycocotools 文档](https://github.com/cocodataset/cocoapi)

---

**准备好了吗？开始使用真实数据集吧！** 🚀
