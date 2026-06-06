#!/usr/bin/env python3
"""
对 extract_gt_features_yolov8.py 输出的特征运行 TimeVis 可视化
（空间边 + 时间边，与分类任务完全相同的流程）

用法：
  python scripts/run_timevis_on_gt_features.py \
      --features-dir /data/voc_4class/features \
      --device cuda
"""

import sys
import os
import json
import argparse
import time
import platform
from pathlib import Path
from typing import Dict, List
import numpy as np
import torch
import torch.nn as nn
import logging

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

VIS_PATH = Path(__file__).parent.parent / 'Vis'
sys.path.insert(0, str(VIS_PATH))

try:
    from singleVis.SingleVisualizationModel import VisModel
    from singleVis.losses import UmapLoss, ReconstructionLoss, SingleVisLoss
    from singleVis.edge_dataset import DataHandler
    from singleVis.trainer import SingleVisTrainer
    from singleVis.custom_weighted_random_sampler import CustomWeightedRandomSampler
    from singleVis.data import NormalDataProvider
    from singleVis.spatial_edge_constructor import kcSpatialEdgeConstructor
    from singleVis.temporal_edge_constructor import GlobalTemporalEdgeConstructor
    from umap.umap_ import find_ab_params
    from torch.utils.data import DataLoader, WeightedRandomSampler
except ImportError as e:
    logger.error(f"TimeVis 模块导入失败: {e}")
    sys.exit(1)


PROJ_DIM = 512
CLASS_NAMES = ['person', 'dog', 'cat', 'chair']


class GTProxyModel(nn.Module):
    """代理模型：feature() 直接返回输入，prediction() 用线性层输出 logits"""
    def __init__(self, feature_dim: int, num_classes: int):
        super().__init__()
        self.feature_dim = feature_dim
        self.fc = nn.Linear(feature_dim, num_classes)

    def feature(self, x):
        if x.dim() == 4:
            x = x.view(x.size(0), -1)
        return x

    def prediction(self, x):
        return self.fc(self.feature(x))

    def forward(self, x):
        return self.prediction(x)


def build_config(features_dir: Path, epochs: List[int], num_classes: int) -> Dict:
    cfg = {
        "TASK_TYPE": "detection",
        "DATASET": "voc_4class_gt",
        "CLASSES": CLASS_NAMES[:num_classes],
        "NUM_CLASSES": num_classes,
        "EPOCH_START": min(epochs),
        "EPOCH_END":   max(epochs),
        "EPOCH_PERIOD": 1,
        "GPU": 0,
        "TRAINING": {"train_num": 0, "test_num": 0},
        "DETECTION": {"FEATURE_DIM": PROJ_DIM},
        "VISUALIZATION": {
            "ENCODER_DIMS": [PROJ_DIM, 256, 256, 256, 2],
            "DECODER_DIMS": [2, 256, 256, 256, PROJ_DIM],
            "N_NEIGHBORS": 15,
            "S_N_EPOCHS": 5,
            "T_N_EPOCHS": 100,
            "MAX_EPOCH": 20,
            "PATIENT": 3,
            "RESOLUTION": 200,
        }
    }
    cfg_path = features_dir / 'config.json'
    with open(cfg_path, 'w') as f:
        json.dump(cfg, f, indent=4, ensure_ascii=False)
    return cfg


def run_timevis(features_dir: Path, device: str,
                n_neighbors: int = 15, s_n_epochs: int = 5,
                t_n_epochs: int = 100, max_vis_epoch: int = 20,
                patient: int = 3, resolution: int = 200):

    # 找出有 train_data.npy 的 epoch
    available_epochs = sorted([
        int(d.name.split('_')[1])
        for d in features_dir.iterdir()
        if d.is_dir() and d.name.startswith('Epoch_')
        and (d / 'train_data.npy').exists()
    ])
    if not available_epochs:
        logger.error("没有找到 train_data.npy，请先运行 extract_gt_features_yolov8.py")
        sys.exit(1)

    logger.info(f"可用 epochs: {available_epochs}")

    # 读取实例元数据
    meta_path = features_dir / 'instance_meta.npy'
    num_classes = 4
    if meta_path.exists():
        meta = np.load(meta_path, allow_pickle=True).item()
        num_classes = len(set(meta.get('cls_ids', [])))
        num_classes = max(num_classes, 1)

    cfg = build_config(features_dir, available_epochs, num_classes)
    vis_cfg = cfg['VISUALIZATION']

    proxy = GTProxyModel(PROJ_DIM, num_classes).to(device)

    # ── 空间复形 ──────────────────────────────────────────────────────────────
    logger.info("[1/4] 构建空间复形...")
    t0 = time.time()

    data_provider = NormalDataProvider(
        content_path=str(features_dir),
        model=proxy,
        epoch_start=available_epochs[0],
        epoch_end=available_epochs[-1],
        epoch_period=1,
        device=device,
        classes=CLASS_NAMES[:num_classes],
        epoch_name='Epoch',
        verbose=1,
    )

    train_num = data_provider.train_num
    init_num  = min(300, train_num)
    logger.info(f"  每 epoch 实例数: {train_num}, INIT_NUM: {init_num}")

    spatial_cons = kcSpatialEdgeConstructor(
        data_provider=data_provider,
        init_num=init_num,
        s_n_epochs=s_n_epochs,
        b_n_epochs=0,
        n_neighbors=n_neighbors,
        MAX_HAUSDORFF=None,
        ALPHA=0, BETA=0.1,
    )
    (s_edge_to, s_edge_from, s_probs,
     feature_vectors, time_step_nums, _,
     knn_indices, sigmas, rhos, attention) = spatial_cons.construct()
    logger.info(f"  ✓ 空间边: {len(s_edge_to)}  ({time.time()-t0:.1f}s)")

    # ── 时间复形 ──────────────────────────────────────────────────────────────
    logger.info("[2/4] 构建时间复形...")
    t1 = time.time()
    temporal_cons = GlobalTemporalEdgeConstructor(
        X=feature_vectors, time_step_nums=time_step_nums,
        sigmas=sigmas, rhos=rhos,
        n_neighbors=n_neighbors, n_epochs=t_n_epochs,
    )
    t_edge_to, t_edge_from, t_probs = temporal_cons.construct()
    logger.info(f"  ✓ 时间边: {len(t_edge_to)}  ({time.time()-t1:.1f}s)")

    # ── 合并 & 训练 ───────────────────────────────────────────────────────────
    edge_to   = np.concatenate([s_edge_to,   t_edge_to])
    edge_from = np.concatenate([s_edge_from, t_edge_from])
    probs     = np.concatenate([s_probs,     t_probs])
    probs     = probs / (probs.max() + 1e-3)
    keep      = probs > 1e-3
    edge_to, edge_from, probs = edge_to[keep], edge_from[keep], probs[keep]
    logger.info(f"  合并后总边数: {len(edge_to)}")

    logger.info("[3/4] 训练 VisModel...")
    t2 = time.time()

    encoder_dims = vis_cfg['ENCODER_DIMS']
    decoder_dims = vis_cfg['DECODER_DIMS']
    dataset  = DataHandler(edge_to, edge_from, feature_vectors, attention)
    n_samples = int(np.sum(s_n_epochs * probs) // 1)
    sampler = (CustomWeightedRandomSampler(probs, n_samples, replacement=True)
               if len(edge_to) > pow(2, 24)
               else WeightedRandomSampler(probs, n_samples, replacement=True))
    nw = 0 if platform.system() == 'Windows' else 4
    edge_loader = DataLoader(dataset, batch_size=1000, sampler=sampler, num_workers=nw)

    vis_model = VisModel(encoder_dims, decoder_dims).to(device)
    optimizer    = torch.optim.Adam(vis_model.parameters(), lr=0.01, weight_decay=1e-5)
    lr_scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=4, gamma=0.1)
    _a, _b = find_ab_params(1.0, 0.1)
    criterion = SingleVisLoss(
        UmapLoss(5, device, _a, _b, repulsion_strength=1.0),
        ReconstructionLoss(beta=1.0),
        lambd=1.0
    )
    trainer = SingleVisTrainer(vis_model, criterion, optimizer, lr_scheduler, edge_loader, device)
    trainer.train(patient, max_vis_epoch)
    logger.info(f"  ✓ VisModel 训练完成 ({time.time()-t2:.1f}s)")

    torch.save({'state_dict': vis_model.state_dict()},
               features_dir / 'timevis_gt.pth')

    # ── 生成嵌入 & 背景图 ─────────────────────────────────────────────────────
    logger.info("[4/4] 生成各 epoch 嵌入和背景图...")
    vis_model.eval()

    for ep in available_epochs:
        ep_dir = features_dir / f'Epoch_{ep}'
        train_data = np.load(ep_dir / 'train_data.npy')

        # 批量投影
        embs = []
        for i in range(0, len(train_data), 1000):
            batch = torch.FloatTensor(train_data[i:i+1000]).to(device)
            with torch.no_grad():
                embs.append(vis_model.encoder(batch).cpu().numpy())
        embeddings = np.concatenate(embs, axis=0)

        np.save(ep_dir / 'embedding.npy', embeddings)
        x_min, x_max = embeddings[:, 0].min(), embeddings[:, 0].max()
        y_min, y_max = embeddings[:, 1].min(), embeddings[:, 1].max()
        np.save(ep_dir / 'scale.npy', np.array([x_min, y_min, x_max, y_max]))

        # 背景图（决策边界）
        _gen_background(ep_dir, embeddings, vis_model, proxy, device,
                        num_classes, resolution)
        logger.info(f"  ✓ Epoch {ep}: {len(embeddings)} 实例")

    logger.info(f"\n✓ TimeVis 完成！结果保存在: {features_dir}")


def _gen_background(ep_dir, embedding, vis_model, proxy, device,
                    num_classes, resolution):
    try:
        import matplotlib; matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from PIL import Image

        x_min, x_max = embedding[:, 0].min(), embedding[:, 0].max()
        y_min, y_max = embedding[:, 1].min(), embedding[:, 1].max()
        pad_x = (x_max - x_min) * 0.1; pad_y = (y_max - y_min) * 0.1
        x_min -= pad_x; x_max += pad_x; y_min -= pad_y; y_max += pad_y

        xx, yy = np.meshgrid(np.linspace(x_min, x_max, resolution),
                              np.linspace(y_min, y_max, resolution))
        grid = torch.FloatTensor(np.c_[xx.ravel(), yy.ravel()]).to(device)

        preds = []
        for i in range(0, len(grid), 1000):
            with torch.no_grad():
                feat = vis_model.decoder(grid[i:i+1000])
                preds.append(proxy.prediction(feat).argmax(1).cpu().numpy())
        preds = np.concatenate(preds).reshape(resolution, resolution)

        cmap = plt.cm.get_cmap('tab10', num_classes)
        bg = np.zeros((resolution, resolution, 3), dtype=np.uint8)
        for c in range(num_classes):
            bg[preds == c] = (np.array(cmap(c)[:3]) * 255).astype(np.uint8)
        Image.fromarray(bg, 'RGB').save(ep_dir / 'bgimg.png')
    except Exception as e:
        logger.warning(f"  背景图生成失败: {e}")


def main():
    parser = argparse.ArgumentParser(description='对 GT 特征运行 TimeVis 可视化')
    parser.add_argument('--features-dir', type=str, required=True,
                        help='extract_gt_features_yolov8.py 的输出目录')
    parser.add_argument('--device', type=str,
                        default='cuda' if torch.cuda.is_available() else 'cpu')
    parser.add_argument('--n-neighbors', type=int, default=15)
    parser.add_argument('--s-n-epochs',  type=int, default=5)
    parser.add_argument('--t-n-epochs',  type=int, default=100)
    parser.add_argument('--max-vis-epoch', type=int, default=20)
    parser.add_argument('--resolution',  type=int, default=200)
    args = parser.parse_args()

    run_timevis(
        features_dir=Path(args.features_dir),
        device=args.device,
        n_neighbors=args.n_neighbors,
        s_n_epochs=args.s_n_epochs,
        t_n_epochs=args.t_n_epochs,
        max_vis_epoch=args.max_vis_epoch,
        patient=3,
        resolution=args.resolution,
    )


if __name__ == '__main__':
    main()
