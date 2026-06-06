"""
Recommendation and Anomaly Detection API endpoints
"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
import numpy as np
import time
import logging
import os
import json

from app.core.database import get_db
from app.schemas.recommendation import (
    SuggestRequest,
    SuggestResponse,
    FeedbackRequest,
    FeedbackResponse,
    AnomalyDetectRequest,
    AnomalyDetectResponse
)
from app.services.recommendation_service import get_recommendation_service
from app.services.anomaly_detection_service import get_anomaly_detection_service
from app.models.training_task import TrainingTask

logger = logging.getLogger(__name__)

router = APIRouter()


def get_training_path(task_id: str, db: Session) -> tuple:
    """
    获取训练任务的数据路径和任务类型
    
    Args:
        task_id: 训练任务 ID 或数据集名称
        db: 数据库会话
        
    Returns:
        tuple: (训练数据路径, 任务类型)
        
    Raises:
        HTTPException: 如果任务不存在
    """
    # First try to get from database
    task = db.query(TrainingTask).filter(TrainingTask.task_id == task_id).first()
    
    if task:
        # Get training path from task (use result_path as the data directory)
        training_path = task.result_path
        task_type = task.task_type or "classification"
        
        if not training_path:
            raise HTTPException(
                status_code=404,
                detail=f"Training task {task_id} has no result path configured"
            )
    else:
        # Try to find dataset by name in project root
        from pathlib import Path
        current_file = Path(__file__)
        # Go up from: endpoints -> v1 -> api -> app -> backend -> web-timevis -> project_root
        project_root = current_file.parent.parent.parent.parent.parent.parent.parent
        
        dataset_path = project_root / task_id
        logger.info(f"Looking for dataset '{task_id}' at: {dataset_path}")
        
        if dataset_path.exists() and (dataset_path / "config.json").exists():
            training_path = str(dataset_path)
            # Read config to get task type
            import json
            with open(dataset_path / "config.json", 'r') as f:
                config = json.load(f)
                task_type = config.get("TASK_TYPE", "classification")
            logger.info(f"Found dataset at: {training_path}, task_type: {task_type}")
        else:
            raise HTTPException(
                status_code=404,
                detail=f"Training task or dataset '{task_id}' not found"
            )
    
    # Convert WSL path to Windows path if needed (for Windows compatibility)
    import platform
    if platform.system() == "Windows" and training_path.startswith("/mnt/"):
        # Convert /mnt/d/... to D:/...
        drive_letter = training_path[5].upper()  # Get drive letter from /mnt/X/
        training_path = f"{drive_letter}:/{training_path[7:]}"
        training_path = training_path.replace("/", "\\")
        logger.info(f"Converted WSL path to Windows path: {training_path}")
    
    if not os.path.exists(training_path):
        raise HTTPException(
            status_code=404,
            detail=f"Training data path not found: {training_path}"
        )
    
    return training_path, task_type


def load_sample_metadata(training_path: str, epoch: int, indices: np.ndarray) -> dict:
    """
    加载样本的元数据（标签、预测、置信度）
    
    Args:
        training_path: 训练数据路径
        epoch: epoch 编号
        indices: 样本索引
        
    Returns:
        dict: 包含 labels, predictions, confidences 的字典
    """
    try:
        # Load labels
        label_path = os.path.join(training_path, "Training_data", "training_dataset_label.pth")
        import torch
        labels_tensor = torch.load(label_path, map_location='cpu')
        if isinstance(labels_tensor, torch.Tensor):
            labels = labels_tensor.numpy()
        else:
            labels = np.array(labels_tensor)
        
        # Load predictions and confidences without depending on Model/model.py.
        model_path = os.path.join(training_path, "Model", f"Epoch_{epoch}")
        train_pred_path = os.path.join(model_path, "train_pred.npy")
        test_pred_path = os.path.join(model_path, "test_pred.npy")
        train_num = len(np.load(os.path.join(model_path, "train_labels.npy"))) if os.path.exists(os.path.join(model_path, "train_labels.npy")) else 0

        if os.path.exists(train_pred_path):
            train_logits = np.load(train_pred_path)
            test_logits = np.load(test_pred_path) if os.path.exists(test_pred_path) else None

            def _decode_logits(logits: np.ndarray):
                if logits.ndim == 1:
                    logits = logits[:, None]
                tensor = torch.from_numpy(logits).float()
                probs = torch.softmax(tensor, dim=1)
                conf, pred = torch.max(probs, dim=1)
                return pred.numpy(), conf.numpy()

            train_pred, train_conf = _decode_logits(train_logits)
            if test_logits is not None:
                test_pred, test_conf = _decode_logits(test_logits)
            else:
                test_pred, test_conf = np.array([], dtype=np.int64), np.array([], dtype=np.float32)

            all_predictions = np.concatenate([train_pred, test_pred], axis=0)
            all_confidences = np.concatenate([train_conf, test_conf], axis=0)
            predictions = all_predictions[indices]
            confidences = all_confidences[indices]
        else:
            # Fallback: use labels as predictions
            predictions = labels[indices]
            confidences = np.ones(len(indices))
        
        return {
            'labels': labels[indices].tolist(),
            'predictions': predictions.tolist(),
            'confidences': confidences.tolist()
        }
        
    except Exception as e:
        logger.error(f"Error loading sample metadata: {e}")
        # Return dummy data
        return {
            'labels': [0] * len(indices),
            'predictions': [0] * len(indices),
            'confidences': [1.0] * len(indices)
        }


def load_detection_sample_metadata(training_path: str, epoch: int, indices: np.ndarray) -> dict:
    """
    加载检测任务样本的元数据（标签、置信度、边界框、图像ID）
    
    Args:
        training_path: 训练数据路径
        epoch: epoch 编号
        indices: 样本索引（实例索引）
        
    Returns:
        dict: 包含 labels, predictions, confidences, bounding_boxes, image_ids 的字典
    """
    try:
        model_path = os.path.join(training_path, "Model", f"Epoch_{epoch}")
        
        config_path = os.path.join(training_path, "config.json")
        classes = []
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                classes = json.load(f).get("CLASSES", [])

        def _label_name(label_id: int) -> str:
            if label_id < 0:
                return "no match"
            if 0 <= label_id < len(classes):
                return classes[label_id]
            return str(label_id)

        # Load detection-specific data
        labels = np.load(os.path.join(model_path, "instance_labels.npy"))
        scores = np.load(os.path.join(model_path, "detection_scores.npy"))
        boxes = np.load(os.path.join(model_path, "bounding_boxes.npy"))
        image_ids = np.load(os.path.join(model_path, "image_ids.npy"))
        pred_path = os.path.join(model_path, "matched_pred_labels.npy")
        iou_path = os.path.join(model_path, "matched_ious.npy")
        status_path = os.path.join(model_path, "detection_status.npy")
        pred_labels = np.load(pred_path) if os.path.exists(pred_path) else labels
        matched_ious = np.load(iou_path) if os.path.exists(iou_path) else np.zeros_like(scores)
        detection_status = np.load(status_path) if os.path.exists(status_path) else np.zeros_like(labels)

        true_ids = labels[indices].astype(int)
        pred_ids = pred_labels[indices].astype(int)

        return {
            'labels': [_label_name(int(x)) for x in true_ids],
            'predictions': [_label_name(int(x)) for x in pred_ids],
            'confidences': scores[indices].tolist(),
            'bounding_boxes': boxes[indices].tolist(),
            'image_ids': image_ids[indices].tolist(),
            'matched_ious': matched_ious[indices].tolist(),
            'detection_status': detection_status[indices].tolist(),
            'classes': classes
        }
        
    except Exception as e:
        logger.error(f"Error loading detection sample metadata: {e}")
        import traceback
        traceback.print_exc()
        # Return dummy data
        return {
            'labels': [0] * len(indices),
            'predictions': [0] * len(indices),
            'confidences': [1.0] * len(indices),
            'bounding_boxes': [[0, 0, 0, 0]] * len(indices),
            'image_ids': [0] * len(indices),
            'matched_ious': [0.0] * len(indices),
            'detection_status': [0] * len(indices)
        }


@router.post(
    "/suggest",
    response_model=SuggestResponse,
    summary="推荐样本",
    description="根据指定策略推荐样本供用户标注",
    response_description="返回推荐的样本索引、分数和元数据",
    responses={
        200: {
            "description": "成功返回推荐样本",
            "content": {
                "application/json": {
                    "example": {
                        "suggested_indices": [27344, 8053, 48393],
                        "scores": [0.714, 0.675, 0.686],
                        "labels": [3, 7, 2],
                        "predictions": [3, 7, 2],
                        "confidences": [0.95, 0.89, 0.92],
                        "metadata": {
                            "strategy": "interest_potential",
                            "total_samples": 3,
                            "computation_time": 1.234
                        },
                        "session_id": "9cd75c6f-1234-5678-90ab-cdef12345678"
                    }
                }
            }
        },
        404: {
            "description": "训练任务不存在或数据路径未找到",
            "content": {
                "application/json": {
                    "example": {"detail": "Training task 1 not found"}
                }
            }
        },
        422: {
            "description": "请求参数验证失败",
            "content": {
                "application/json": {
                    "example": {
                        "detail": [
                            {
                                "loc": ["body", "budget"],
                                "msg": "ensure this value is greater than 0",
                                "type": "value_error.number.not_gt"
                            }
                        ]
                    }
                }
            }
        },
        500: {"description": "服务器内部错误"}
    },
    tags=["推荐系统"]
)
async def suggest_samples(
    request: SuggestRequest,
    db: Session = Depends(get_db)
):
    """
    # 推荐样本 API
    
    根据指定的推荐策略，为用户推荐最有价值的样本进行标注。
    
    ## 推荐策略
    
    ### Interest Potential（兴趣潜力）
    - 基于样本的兴趣潜力进行推荐
    - 结合 uncertainty 和 trajectory 特征
    - 适用于主动学习场景
    - 支持基于用户反馈的增量推荐
    
    ### Random（随机采样）
    - 随机选择样本
    - 不考虑样本特征
    - 适用于基准测试
    - 性能最快
    
    ### Uncertainty（不确定性）
    - 基于模型预测的不确定性
    - 选择模型最不确定的样本
    - 适用于提升模型性能
    - 计算简单高效
    
    ## 参数说明
    
    - **task_id** (int): 训练任务 ID，必须是已存在的任务
    - **epoch** (int): 当前 epoch，必须 >= 1
    - **strategy** (str): 推荐策略，可选值：
      - `interest_potential`: 兴趣潜力策略（推荐）
      - `random`: 随机采样策略
      - `uncertainty`: 不确定性策略
    - **budget** (int): 推荐数量，范围 1-100
    - **accepted_indices** (list[int], 可选): 已接受的样本索引
    - **rejected_indices** (list[int], 可选): 已拒绝的样本索引
    
    ## 返回值
    
    - **suggested_indices**: 推荐的样本索引列表
    - **scores**: 每个样本的推荐分数（越高越重要）
    - **labels**: 样本的真实标签
    - **predictions**: 模型的预测标签
    - **confidences**: 模型的预测置信度
    - **metadata**: 元数据（策略、样本数、计算时间）
    - **session_id**: 会话 ID，用于后续反馈
    
    ## 使用示例
    
    ### 初始推荐（无反馈）
    ```python
    import requests
    
    response = requests.post(
        "http://localhost:8001/api/v1/recommendation/suggest",
        json={
            "task_id": 1,
            "epoch": 3,
            "strategy": "interest_potential",
            "budget": 10
        }
    )
    
    data = response.json()
    print(f"推荐了 {len(data['suggested_indices'])} 个样本")
    ```
    
    ### 基于反馈的推荐
    ```python
    response = requests.post(
        "http://localhost:8001/api/v1/recommendation/suggest",
        json={
            "task_id": 1,
            "epoch": 3,
            "strategy": "interest_potential",
            "budget": 10,
            "accepted_indices": [100, 200, 300],
            "rejected_indices": [150, 250]
        }
    )
    ```
    
    ## 性能指标
    
    - 响应时间: < 2s (budget=10)
    - 缓存命中率: > 80%
    - 并发支持: 10+ 请求/秒
    
    ## 注意事项
    
    1. 推荐结果不会包含已反馈的样本
    2. 如果可用样本不足 budget，返回所有可用样本
    3. session_id 用于关联推荐和反馈，建议保存
    4. 首次推荐会进行聚类，耗时较长（~2-3s）
    5. 后续推荐会使用缓存，速度更快（~1s）
    """
    start_time = time.time()
    
    try:
        # Get training path and task type
        training_path, task_type = get_training_path(request.task_id, db)
        logger.info(f"Task {request.task_id}: path={training_path}, type={task_type}")
        
        # Get recommendation service
        service = get_recommendation_service()
        service.db_session = db  # Set database session
        
        # Convert indices to numpy arrays
        acc_idxs = np.array(request.accepted_indices or [], dtype=np.int32)
        rej_idxs = np.array(request.rejected_indices or [], dtype=np.int32)
        
        # Get recommendations
        logger.info(f"Suggesting {request.budget} samples for task {request.task_id}, epoch {request.epoch}")
        indices, scores = service.suggest_samples(
            task_id=request.task_id,
            epoch=request.epoch,
            strategy=request.strategy,
            budget=request.budget,
            acc_idxs=acc_idxs,
            rej_idxs=rej_idxs,
            training_path=training_path,
            task_type=task_type  # Pass task type to service
        )
        
        # Load sample metadata based on task type
        if task_type == "detection":
            metadata_dict = load_detection_sample_metadata(training_path, request.epoch, indices)
        else:
            metadata_dict = load_sample_metadata(training_path, request.epoch, indices)
        
        # Save recommendation session
        session_id = service.save_recommendation_session(
            task_id=request.task_id,
            epoch=request.epoch,
            strategy=request.strategy,
            budget=request.budget,
            suggested_indices=indices,
            scores=scores
        )
        
        computation_time = time.time() - start_time
        
        # Build response based on task type
        response_data = {
            'suggested_indices': indices.tolist(),
            'scores': scores.tolist(),
            'labels': metadata_dict['labels'],
            'predictions': metadata_dict['predictions'],
            'confidences': metadata_dict['confidences'],
            'metadata': {
                'strategy': request.strategy,
                'total_samples': len(indices),
                'computation_time': round(computation_time, 3),
                'task_type': task_type,
                'classes': metadata_dict.get('classes', [])
            },
            'session_id': session_id
        }
        
        # Add detection-specific fields
        if task_type == "detection":
            response_data['bounding_boxes'] = metadata_dict.get('bounding_boxes', [])
            response_data['image_ids'] = metadata_dict.get('image_ids', [])
            response_data['matched_ious'] = metadata_dict.get('matched_ious', [])
            response_data['detection_status'] = metadata_dict.get('detection_status', [])
        
        return SuggestResponse(**response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in suggest_samples: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    summary="提交用户反馈",
    description="记录用户对推荐样本的反馈（接受或拒绝）",
    response_description="返回反馈记录状态",
    responses={
        200: {
            "description": "成功记录反馈",
            "content": {
                "application/json": {
                    "example": {
                        "status": "success",
                        "message": "Feedback recorded successfully",
                        "feedback_count": {
                            "accepted": 5,
                            "rejected": 3,
                            "total": 8
                        }
                    }
                }
            }
        },
        500: {"description": "服务器内部错误"}
    },
    tags=["推荐系统"]
)
async def submit_feedback(
    request: FeedbackRequest,
    db: Session = Depends(get_db)
):
    """
    # 提交用户反馈 API
    
    记录用户对推荐样本的反馈，用于改进后续推荐质量。
    
    ## 功能说明
    
    - 记录用户接受（Accept）或拒绝（Reject）的样本
    - 保存反馈到数据库，支持历史追溯
    - 更新推荐器状态，影响后续推荐
    - 支持批量反馈，提升效率
    
    ## 参数说明
    
    - **task_id** (int): 训练任务 ID
    - **epoch** (int): 当前 epoch
    - **accepted_indices** (list[int], 可选): 接受的样本索引列表
    - **rejected_indices** (list[int], 可选): 拒绝的样本索引列表
    - **session_id** (str, 可选): 会话 ID，关联推荐请求
    
    ## 返回值
    
    - **status**: 操作状态（success/error）
    - **message**: 操作消息
    - **feedback_count**: 反馈统计
      - accepted: 接受的样本数
      - rejected: 拒绝的样本数
      - total: 总反馈数
    
    ## 使用示例
    
    ### 单次反馈
    ```python
    import requests
    
    response = requests.post(
        "http://localhost:8001/api/v1/recommendation/feedback",
        json={
            "task_id": 1,
            "epoch": 3,
            "accepted_indices": [100, 200],
            "rejected_indices": [150],
            "session_id": "9cd75c6f-1234-5678-90ab-cdef12345678"
        }
    )
    
    data = response.json()
    print(f"记录了 {data['feedback_count']['total']} 个反馈")
    ```
    
    ### 批量反馈
    ```python
    # 接受所有推荐样本
    response = requests.post(
        "http://localhost:8001/api/v1/recommendation/feedback",
        json={
            "task_id": 1,
            "epoch": 3,
            "accepted_indices": list(range(100, 150)),  # 50 个样本
            "rejected_indices": []
        }
    )
    ```
    
    ## 反馈策略建议
    
    ### Accept（接受）
    - 样本对模型训练有价值
    - 样本具有代表性
    - 样本标注清晰准确
    
    ### Reject（拒绝）
    - 样本质量差（模糊、遮挡等）
    - 样本标注错误
    - 样本重复或冗余
    - 样本不具代表性
    
    ## 性能指标
    
    - 响应时间: < 0.5s (10 个样本)
    - 批量性能: < 1s (50 个样本)
    - 数据库写入: 异步处理
    
    ## 注意事项
    
    1. 反馈会立即影响后续推荐
    2. 已反馈的样本不会再次推荐
    3. 支持状态变更（从接受变为拒绝，或反之）
    4. 重复反馈会被自动过滤
    5. 冲突反馈（同时接受和拒绝）会优先保留接受
    """
    try:
        # Get recommendation service
        service = get_recommendation_service()
        service.db_session = db  # Set database session
        
        # Convert indices to numpy arrays
        acc_idxs = np.array(request.accepted_indices or [], dtype=np.int32)
        rej_idxs = np.array(request.rejected_indices or [], dtype=np.int32)
        
        # Record feedback
        logger.info(f"Recording feedback for task {request.task_id}, epoch {request.epoch}")
        service.record_feedback(
            task_id=request.task_id,
            epoch=request.epoch,
            acc_idxs=acc_idxs,
            rej_idxs=rej_idxs,
            session_id=request.session_id,
            save_to_db=True
        )
        
        return FeedbackResponse(
            status="success",
            message="Feedback recorded successfully",
            feedback_count={
                'accepted': len(acc_idxs),
                'rejected': len(rej_idxs),
                'total': len(acc_idxs) + len(rej_idxs)
            }
        )
        
    except Exception as e:
        logger.error(f"Error in submit_feedback: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/anomaly/detect",
    response_model=AnomalyDetectResponse,
    summary="检测异常样本",
    description="使用轨迹分析检测训练数据中的异常样本",
    response_description="返回异常样本和干净样本的索引",
    responses={
        200: {
            "description": "成功检测异常样本",
            "content": {
                "application/json": {
                    "example": {
                        "anomaly_indices": [31058, 8896, 43898],
                        "clean_indices": [12149, 33596, 899],
                        "scores": [1.0, 1.0, 1.0],
                        "labels": [3, 7, 2],
                        "metadata": {
                            "strategy": "tb_sampling",
                            "total_anomalies": 3,
                            "computation_time": 1.876
                        }
                    }
                }
            }
        },
        404: {"description": "训练任务不存在或数据路径未找到"},
        500: {"description": "服务器内部错误"}
    },
    tags=["异常检测"]
)
async def detect_anomalies(
    request: AnomalyDetectRequest,
    db: Session = Depends(get_db)
):
    """
    # 检测异常样本 API
    
    使用轨迹分析技术检测训练数据中的异常样本，帮助提升数据质量。
    
    ## 检测策略
    
    ### TB Sampling（轨迹采样，无记忆）
    - 基于样本轨迹的聚类分析
    - 识别轨迹异常的样本
    - 不考虑用户反馈
    - 适用于初始数据清洗
    
    ### Feedback Sampling（反馈采样，有记忆）
    - 结合用户反馈的轨迹分析
    - 学习用户对异常的判断标准
    - 排除已反馈的样本
    - 适用于迭代式数据清洗
    
    ## 参数说明
    
    - **task_id** (int): 训练任务 ID
    - **epoch** (int): 当前 epoch
    - **strategy** (str): 检测策略，可选值：
      - `tb_sampling`: 轨迹采样策略（推荐）
      - `feedback`: 反馈采样策略
    - **budget** (int): 检测数量，范围 1-100
    - **accepted_indices** (list[int], 可选): 已接受的样本索引
    - **rejected_indices** (list[int], 可选): 已拒绝的样本索引
    
    ## 返回值
    
    - **anomaly_indices**: 异常样本索引列表
    - **clean_indices**: 干净样本索引列表（对比参考）
    - **scores**: 每个异常样本的异常分数（越高越异常）
    - **labels**: 异常样本的真实标签
    - **metadata**: 元数据（策略、异常数、计算时间）
    
    ## 使用示例
    
    ### 初始异常检测
    ```python
    import requests
    
    response = requests.post(
        "http://localhost:8001/api/v1/recommendation/anomaly/detect",
        json={
            "task_id": 1,
            "epoch": 3,
            "strategy": "tb_sampling",
            "budget": 10
        }
    )
    
    data = response.json()
    print(f"检测到 {len(data['anomaly_indices'])} 个异常样本")
    print(f"异常样本: {data['anomaly_indices']}")
    print(f"干净样本: {data['clean_indices']}")
    ```
    
    ### 基于反馈的异常检测
    ```python
    # 先检测异常
    response1 = requests.post(
        "http://localhost:8001/api/v1/recommendation/anomaly/detect",
        json={
            "task_id": 1,
            "epoch": 3,
            "strategy": "feedback",
            "budget": 10
        }
    )
    
    anomalies = response1.json()['anomaly_indices']
    
    # 提交反馈（确认异常）
    requests.post(
        "http://localhost:8001/api/v1/recommendation/feedback",
        json={
            "task_id": 1,
            "epoch": 3,
            "rejected_indices": anomalies[:5]  # 拒绝前 5 个异常样本
        }
    )
    
    # 再次检测（会排除已反馈的样本）
    response2 = requests.post(
        "http://localhost:8001/api/v1/recommendation/anomaly/detect",
        json={
            "task_id": 1,
            "epoch": 3,
            "strategy": "feedback",
            "budget": 10,
            "rejected_indices": anomalies[:5]
        }
    )
    ```
    
    ## 异常类型
    
    ### 标注错误
    - 样本标签与特征不匹配
    - 轨迹与同类样本差异大
    
    ### 数据质量问题
    - 图像模糊、遮挡
    - 数据损坏或缺失
    
    ### 边界样本
    - 位于类别边界的样本
    - 难以分类的样本
    
    ### 离群点
    - 与其他样本差异显著
    - 可能是罕见类别
    
    ## 性能指标
    
    - 响应时间: < 2s (budget=10)
    - 聚类时间: < 3s (首次)
    - 缓存命中: < 1s (后续)
    
    ## 注意事项
    
    1. 异常检测基于轨迹聚类，首次运行较慢
    2. 返回的 clean_indices 用于对比参考
    3. 异常分数越高，样本越可能是异常
    4. 建议人工审核异常样本，避免误删
    5. 可以结合推荐系统，优先标注异常样本
    """
    start_time = time.time()
    
    try:
        # Get training path and task type
        training_path, task_type = get_training_path(request.task_id, db)
        logger.info(f"Task {request.task_id}: path={training_path}, type={task_type}")
        
        # Get anomaly detection service
        service = get_anomaly_detection_service()
        
        # Convert indices to numpy arrays
        acc_idxs = np.array(request.accepted_indices or [], dtype=np.int32)
        rej_idxs = np.array(request.rejected_indices or [], dtype=np.int32)
        
        # Detect anomalies
        logger.info(f"Detecting {request.budget} anomalies for task {request.task_id}, epoch {request.epoch}")
        anomaly_indices, clean_indices, scores = service.detect_anomalies(
            task_id=request.task_id,
            epoch=request.epoch,
            strategy=request.strategy,
            budget=request.budget,
            acc_idxs=acc_idxs,
            rej_idxs=rej_idxs,
            training_path=training_path,
            task_type=task_type  # Pass task type to service
        )
        
        # Load sample metadata for anomalies based on task type
        if task_type == "detection":
            metadata_dict = load_detection_sample_metadata(training_path, request.epoch, anomaly_indices)
        else:
            metadata_dict = load_sample_metadata(training_path, request.epoch, anomaly_indices)
        
        computation_time = time.time() - start_time
        
        # Build response
        response_data = {
            'anomaly_indices': anomaly_indices.tolist(),
            'clean_indices': clean_indices.tolist(),
            'scores': scores.tolist(),
            'labels': metadata_dict['labels'],
            'metadata': {
                'strategy': request.strategy,
                'total_anomalies': len(anomaly_indices),
                'computation_time': round(computation_time, 3),
                'task_type': task_type
            }
        }
        
        # Add detection-specific fields
        if task_type == "detection":
            response_data['bounding_boxes'] = metadata_dict.get('bounding_boxes', [])
            response_data['image_ids'] = metadata_dict.get('image_ids', [])
        
        return AnomalyDetectResponse(**response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in detect_anomalies: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
