# Training Visualizer

> A portfolio project for training-process visualization in deep learning, covering both image classification and object detection workflows.

## Project Overview

`Training Visualizer` is a project I built around **deep learning training dynamics visualization**.  
Its goal is to make model behavior during training easier to inspect and explain by showing:

- feature evolution across epochs
- decision boundary changes during optimization
- sample-level structure in representation space
- training dynamics for both classification and detection tasks

This repository combines **computer vision**, **representation learning**, **visual analytics**, and **engineering implementation** into one end-to-end project.

## Why This Project Matters

Most model training pipelines focus only on final task metrics such as accuracy or mAP.  
This project focuses on a harder and more research-oriented question:

**What is happening inside the model during training, and how can we visualize it in a reliable and interpretable way?**

To answer that, I implemented workflows for:

- extracting intermediate features from trained models
- building temporal visualization pipelines across epochs
- comparing projection methods such as TimeVis, UMAP, PCA, and t-SNE
- evaluating visualization quality with both projection metrics and task metrics
- supporting classification and detection tasks under a unified project structure

## What This Repository Demonstrates

As a portfolio project, this repository is intended to show capability in the following areas:

### 1. Machine Learning / Deep Learning Engineering

- classification and detection training workflows
- feature extraction and embedding generation
- support for both **Faster R-CNN** and **YOLO-style** detection pipelines
- metric evaluation for classification and detection tasks

### 2. Computer Vision

- training visualization for image classification
- training visualization for object detection
- handling class-level, sample-level, and temporal behavior in visual tasks

### 3. Visualization & Interpretability

- TimeVis-style temporal embedding workflows
- projection comparison across multiple methods
- visualization quality evaluation
- boundary-oriented and sample-structure-oriented analysis

### 4. Full-Stack / Tooling Ability

- Python-based backend and workflow scripts
- web-based visualization system in `web-timevis/`
- data processing, experiment orchestration, rendering, and reporting scripts
- repository cleanup and organization for maintainable delivery

## Tech Stack

### Core Languages

- Python
- TypeScript / JavaScript
- HTML / CSS

### ML / CV Related

- PyTorch
- feature extraction workflows
- TimeVis-related visualization pipeline
- classification and detection evaluation scripts

### Web / Engineering

- React-based frontend in `web-timevis/frontend`
- backend services in `web-timevis/backend`
- Docker / Compose deployment files

## Repository Structure

- `Vis/`  
  Core visualization algorithms, evaluation logic, and training-dynamics-related implementation.

- `VisTool/`  
  Additional visualization tooling and legacy/extended implementations.

- `scripts/`  
  Main training, evaluation, data preparation, and visualization generation scripts.

- `web-timevis/`  
  Web-based visualization system with frontend and backend components.

## Representative Workflows

Examples of core scripts kept in this repository:

- `scripts/train_classification_generic.py`  
  classification training entry

- `scripts/train_classification_visualization_timevis.py`  
  classification visualization workflow with TimeVis

- `scripts/train_detection_model.py`  
  detection training entry

- `scripts/train_frcnn_detection_timevis.py`  
  Faster R-CNN based detection visualization workflow

- `scripts/train_yolo_detection_timevis.py`  
  YOLO-based detection visualization workflow

- `scripts/calculate_classification_baseline_metrics.py`  
  classification metric evaluation

- `scripts/calculate_detection_baseline_metrics.py`  
  detection metric evaluation

## Engineering Notes

This repository has been intentionally cleaned up to serve as a **code portfolio project** rather than a raw experiment dump.

To keep the project readable and recruiter-friendly, I removed:

- large generated data artifacts
- model weights and caches
- temporary packaging files
- most one-off helper scripts
- excessive process documentation

What remains is the part most useful for code review:

- core source code
- main training and evaluation workflows
- main visualization system
- essential project configuration

## Roles This Project Supports

This project is especially relevant for applications in roles such as:

- Machine Learning Engineer
- Computer Vision Engineer
- AI Engineer
- Applied Research Engineer
- Visualization / ML Tooling Engineer

## Notes

This repository does **not** include large datasets, model checkpoints, or local runtime artifacts.  
If full reproduction is needed, the corresponding datasets and training environment should be prepared separately.

## Contact / Portfolio Use

This repository is intended to be presented as a portfolio project showcasing:

- end-to-end ML engineering ability
- computer vision project experience
- visualization and interpretability work
- practical repository organization and delivery quality
