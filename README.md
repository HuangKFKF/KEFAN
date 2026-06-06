# Training Visualizer

这是一个用于展示深度学习模型训练过程的可视化项目，主要关注模型在不同训练轮次中的特征分布变化、决策边界变化以及样本关系变化。

项目同时支持两类任务：

- 图像分类任务
- 目标检测任务

整体思路是将训练过程中的高维特征提取出来，结合 TimeVis 等降维可视化方法，把训练动态以二维可视化方式展示出来，并配合传统任务指标与可视化评估指标进行分析。

## 项目整体思路

下面这张图对应项目的整体功能结构，包括训练过程可视化、交互式样本分析与推荐、以及异常检测等模块。

![项目整体流程](assets/readme/workflow-overview.png)

## 项目界面示例

### 1. 分类任务可视化

该界面展示了分类任务在某一训练轮次下的二维投影结果。左侧是指标面板，中间是样本分布与背景决策区域，右侧是选中样本的详细信息。

![分类任务可视化界面](assets/readme/classification-demo.png)

### 2. 检测任务可视化

检测任务界面在二维嵌入分布基础上，进一步展示目标框、类别、得分与图像样本信息，可用于观察检测任务训练过程中的样本结构演化。

![检测任务可视化界面](assets/readme/detection-demo.png)

## 主要功能

- 支持分类任务训练过程可视化
- 支持检测任务训练过程可视化
- 支持 TimeVis 时序可视化流程
- 支持 PCA、UMAP、t-SNE 等投影方法对比
- 支持可视化质量评估与传统任务指标评估
- 提供 Web 端交互式可视化系统

## 仓库结构

- `Vis/`  
  核心可视化算法、评估逻辑与训练动态分析代码

- `VisTool/`  
  扩展的可视化工具代码，包含部分前后端相关实现

- `scripts/`  
  主要训练、数据准备、特征处理、可视化生成与评估脚本

- `web-timevis/`  
  Web 端可视化系统，包含前端、后端与部署相关代码

## 常用脚本

### 分类任务

- `scripts/train_classification_generic.py`  
  分类模型训练入口

- `scripts/train_classification_visualization_timevis.py`  
  分类任务的 TimeVis 可视化流程

- `scripts/calculate_classification_baseline_metrics.py`  
  分类任务传统指标评估

### 检测任务

- `scripts/train_detection_model.py`  
  检测模型训练入口

- `scripts/train_frcnn_detection_timevis.py`  
  Faster R-CNN 检测任务可视化流程

- `scripts/train_yolo_detection_timevis.py`  
  YOLO 检测任务可视化流程

- `scripts/calculate_detection_baseline_metrics.py`  
  检测任务传统指标评估

## 运行说明

本仓库当前保留的是适合阅读与展示的核心源码，不包含以下内容：

- 大型数据集原始文件
- 训练过程中生成的缓存与中间结果
- 模型权重文件
- 本地实验环境中的临时辅助文件

如果需要完整复现实验，需要自行准备数据、训练环境以及对应的模型输出结果。

## 适用方向

这个项目适合用于展示以下方面的能力：

- 深度学习训练流程实现
- 计算机视觉项目开发
- 可视化与可解释性分析
- 分类与检测任务的工程化整合
- Web 可视化系统实现

## 说明

当前仓库已经做过精简，重点保留了：

- 核心源码
- 主要训练与评估脚本
- 主要可视化系统
- 必要配置文件

因此它更适合作为代码展示仓库，而不是原始实验数据仓库。
