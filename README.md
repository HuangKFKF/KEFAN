# Training Visualizer

## 项目简介

`Training Visualizer` 是一个面向深度学习训练过程分析的可视化项目，重点关注模型在训练过程中的表征演化、决策边界变化与样本关系变化。

本仓库同时覆盖两类任务：

- 图像分类任务的训练可视化
- 目标检测任务的训练可视化

项目整体围绕 TimeVis 及相关可视化方法展开，支持训练、特征提取、降维投影、可视化渲染与指标评估等流程。

## 核心能力

- 支持分类任务训练动态可视化
- 支持检测任务训练动态可视化
- 支持 TimeVis 时序可视化流程
- 支持多种投影方法的对比评估
- 支持可视化质量指标与传统任务指标的计算
- 提供 Web 端可视化系统 `web-timevis`

## 目录结构

- `Vis/`
  核心可视化算法、评估逻辑与训练动态分析代码

- `VisTool/`
  扩展的可视化工具代码，包含前后端相关实现

- `scripts/`
  主要训练、数据准备、可视化生成与评估脚本

- `web-timevis/`
  Web 端可视化系统，包含前端、后端与部署相关代码

## 环境说明

本仓库仅保留源码、配置文件与必要说明，以下内容未随仓库一并提供：

- 数据集原始文件
- 训练生成的中间结果
- 模型权重与缓存文件
- 本地测试脚本和一次性辅助文件

如需完整运行项目，需要自行准备对应数据集与训练环境。

## 快速开始

1. 安装 Python 依赖  
   依赖文件可参考：
   - `Vis/requirements.txt`
   - `VisTool/Backend/requirements.txt`
   - `web-timevis/backend/requirements.txt`

2. 准备数据集  
   根据任务类型准备分类或检测数据集，并按照脚本约定放置到对应目录。

3. 运行核心脚本  
   常用入口位于 `scripts/` 目录，例如：
   - 分类训练：`train_classification_generic.py`
   - 分类可视化：`train_classification_visualization_timevis.py`
   - 检测训练：`train_detection_model.py`
   - Faster R-CNN 检测可视化：`train_frcnn_detection_timevis.py`
   - YOLO 检测可视化：`train_yolo_detection_timevis.py`
   - 指标评估：`calculate_classification_baseline_metrics.py`
   - 指标评估：`calculate_detection_baseline_metrics.py`

4. 使用 Web 系统  
   如需通过网页界面查看结果，可进入 `web-timevis/` 目录使用前后端系统。

## 适用场景

本项目适合以下用途：

- 研究模型训练过程中的表征变化
- 对比不同降维或可视化方法的效果
- 分析分类与检测任务中的样本结构演化
- 进行训练过程可解释性展示

## 说明

当前仓库已经做过一次精简，优先保留了核心源码、主要脚本和必要配置，因此更适合用于：

- 代码阅读
- 项目展示
- 后续维护与二次开发

如果需要完整复现实验，建议结合本地数据、训练结果与实际运行环境一并使用。
