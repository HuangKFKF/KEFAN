#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键：下载 VOC2007（清华源）-> 转换 YOLO 4 类 -> 训练 YOLO + TimeVis
"""

import sys
import argparse
import subprocess
from pathlib import Path


def run_command(cmd, title):
    print(f"\n==> {title}")
    print("   " + " ".join(cmd))
    try:
        subprocess.run(cmd, check=True)
        print(f"   OK: {title}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"   FAILED: {title}")
        print(f"   Error: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="一键生成 VOC 检测可视化（下载 + 训练 + TimeVis）"
    )
    parser.add_argument("--output-dir", type=str, default="./data/voc_4class",
                        help="输出目录（默认 ./data/voc_4class）")
    parser.add_argument("--epochs", type=int, default=100,
                        help="训练 epochs（默认 30）")
    parser.add_argument("--device", type=str, default="cuda",
                        choices=["cuda", "cpu"],
                        help="设备（默认 cuda）")
    parser.add_argument("--batch-size", type=int, default=4,
                        help="训练 batch size（默认 8）")
    parser.add_argument("--score-threshold", type=float, default=0.25,
                        help="检测置信度阈值（默认 0.25）")
    parser.add_argument("--skip-download", action="store_true",
                        help="跳过下载/转换（若数据已准备好）")
    parser.add_argument("--skip-train", action="store_true",
                        help="跳过训练/TimeVis（只做下载/转换）")
    parser.add_argument("--yolo-workers", type=int, default=0,
                        help="YOLO dataloader workers")
    parser.add_argument("--yolo-imgsz", type=int, default=512,
                        help="YOLO input image size")
    parser.add_argument("--yolo-pretrained", action="store_true",
                        help="train YOLO from pretrained yolov8n.pt instead of yolov8n.yaml")
    parser.add_argument("--reuse-yolo-checkpoints", action="store_true",
                        help="reuse existing epoch checkpoints and only re-extract GT-anchored features")
    parser.add_argument("--render-only", action="store_true",
                        help="load existing TimeVis model and only export embeddings/preview images")
    parser.add_argument("--no-background", action="store_true",
                        help="skip background generation and export scatter previews only")
    parser.add_argument("--diagnose-projections", action="store_true",
                        help="export direct PCA/UMAP vs TimeVis diagnostic plots")
    parser.add_argument("--feature-source", type=str, default="neck_p4",
                        choices=["neck_p4", "cls_head", "cls_head_p3", "cls_head_p4", "cls_head_p5"],
                        help="feature source for GT-anchored extraction")
    parser.add_argument("--roi-shrink", type=float, default=1.0,
                        help="shrink GT boxes before ROIAlign")
    parser.add_argument("--undetected-origin", action="store_true",
                        help="set undetected GT-anchored instances to (0,0) in the exported 2D embedding")
    parser.add_argument("--experiment-tag", type=str, default="",
                        help="custom subfolder name under Model/experiments")
    parser.add_argument("--force-reextract", action="store_true",
                        help="force rebuilding GT-anchored features even if matching metadata exists")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    output_dir = args.output_dir

    if not args.skip_download:
        cmd = [
            sys.executable,
            str(repo_root / "scripts" / "download_and_prepare_detection.py"),
            "--output-dir", output_dir
        ]
        if not run_command(cmd, "下载并转换 VOC2007 -> YOLO 4 类"):
            return 1

    if not args.skip_train:
        cmd = [
            sys.executable,
            str(repo_root / "scripts" / "train_yolo_detection_timevis.py"),
            "--data-dir", output_dir,
            "--epochs", str(args.epochs),
            "--batch-size", str(args.batch_size),
            "--device", args.device,
            "--score-threshold", str(args.score_threshold),
            "--yolo-workers", str(args.yolo_workers),
            "--yolo-imgsz", str(args.yolo_imgsz),
            "--feature-source", str(args.feature_source),
            "--roi-shrink", str(args.roi_shrink),
            # Offline-safe defaults: avoid AMP check and pretrained downloads
        ]
        if args.experiment_tag:
            cmd.extend(["--experiment-tag", str(args.experiment_tag)])
        if args.reuse_yolo_checkpoints:
            cmd.append("--reuse-yolo-checkpoints")
        if args.yolo_pretrained:
            cmd.append("--yolo-pretrained")
        if args.force_reextract:
            cmd.append("--force-reextract")
        if args.render_only:
            cmd.append("--render-only")
        if args.no_background:
            cmd.append("--no-background")
        if args.undetected_origin:
            cmd.append("--undetected-origin")
        if args.diagnose_projections:
            cmd.append("--diagnose-projections")
        if not run_command(cmd, "训练 YOLO 并生成 TimeVis 可视化"):
            return 1

    print("\n完成！可视化数据在：")
    print(f"  {Path(output_dir).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
