#!/usr/bin/env python3
"""
COCO 数据集下载脚本
下载 COCO 2017 验证集图像和标注文件
支持断点续传和数据完整性验证
"""

import os
import sys
import json
import hashlib
import argparse
from pathlib import Path
from typing import Optional
import urllib.request
import zipfile
from tqdm import tqdm


class COCODownloader:
    """COCO 数据集下载器"""
    
    # COCO 2017 验证集 URLs
    URLS = {
        'val_images': 'http://images.cocodataset.org/zips/val2017.zip',
        'annotations': 'http://images.cocodataset.org/annotations/annotations_trainval2017.zip'
    }
    
    # 文件大小 (用于验证)
    FILE_SIZES = {
        'val_images': 778_000_000,  # ~778 MB
        'annotations': 252_000_000   # ~252 MB
    }
    
    def __init__(self, output_dir: str = './data/coco'):
        """
        初始化下载器
        
        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.download_dir = self.output_dir / 'downloads'
        self.download_dir.mkdir(exist_ok=True)
    
    def download_file(
        self, 
        url: str, 
        output_path: Path,
        resume: bool = True
    ) -> bool:
        """
        下载文件，支持断点续传
        
        Args:
            url: 下载 URL
            output_path: 输出文件路径
            resume: 是否支持断点续传
        
        Returns:
            是否下载成功
        """
        # 检查文件是否已存在
        if output_path.exists() and resume:
            existing_size = output_path.stat().st_size
            print(f"Found existing file: {output_path.name} ({existing_size} bytes)")
        else:
            existing_size = 0
        
        try:
            # 创建请求
            req = urllib.request.Request(url)
            if resume and existing_size > 0:
                req.add_header('Range', f'bytes={existing_size}-')
            
            # 打开连接
            with urllib.request.urlopen(req) as response:
                total_size = int(response.headers.get('Content-Length', 0))
                if resume and existing_size > 0:
                    total_size += existing_size
                
                # 打开文件 (追加模式如果断点续传)
                mode = 'ab' if (resume and existing_size > 0) else 'wb'
                with open(output_path, mode) as f:
                    # 使用 tqdm 显示进度
                    with tqdm(
                        total=total_size,
                        initial=existing_size,
                        unit='B',
                        unit_scale=True,
                        desc=output_path.name
                    ) as pbar:
                        chunk_size = 8192
                        while True:
                            chunk = response.read(chunk_size)
                            if not chunk:
                                break
                            f.write(chunk)
                            pbar.update(len(chunk))
            
            print(f"✓ Downloaded: {output_path.name}")
            return True
            
        except Exception as e:
            print(f"✗ Download failed: {e}")
            return False
    
    def verify_file(self, file_path: Path, expected_size: Optional[int] = None) -> bool:
        """
        验证文件完整性
        
        Args:
            file_path: 文件路径
            expected_size: 期望的文件大小 (字节)
        
        Returns:
            是否验证通过
        """
        if not file_path.exists():
            print(f"✗ File not found: {file_path}")
            return False
        
        actual_size = file_path.stat().st_size
        
        if expected_size:
            if abs(actual_size - expected_size) > 1000:  # 允许 1KB 误差
                print(f"✗ Size mismatch: {file_path.name}")
                print(f"  Expected: {expected_size} bytes")
                print(f"  Actual: {actual_size} bytes")
                return False
        
        print(f"✓ Verified: {file_path.name} ({actual_size} bytes)")
        return True
    
    def extract_zip(self, zip_path: Path, extract_to: Path) -> bool:
        """
        解压 ZIP 文件
        
        Args:
            zip_path: ZIP 文件路径
            extract_to: 解压目标目录
        
        Returns:
            是否解压成功
        """
        try:
            print(f"Extracting {zip_path.name}...")
            extract_to.mkdir(parents=True, exist_ok=True)
            
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                # 获取文件列表
                file_list = zip_ref.namelist()
                
                # 使用 tqdm 显示进度
                with tqdm(total=len(file_list), desc="Extracting") as pbar:
                    for file in file_list:
                        zip_ref.extract(file, extract_to)
                        pbar.update(1)
            
            print(f"✓ Extracted to: {extract_to}")
            return True
            
        except Exception as e:
            print(f"✗ Extraction failed: {e}")
            return False
    
    def download_coco_val(self) -> bool:
        """
        下载 COCO 2017 验证集
        
        Returns:
            是否下载成功
        """
        print("=" * 60)
        print("COCO 2017 Validation Set Downloader")
        print("=" * 60)
        
        # 1. 下载验证集图像
        print("\n[1/4] Downloading validation images...")
        val_images_zip = self.download_dir / 'val2017.zip'
        if not self.download_file(
            self.URLS['val_images'],
            val_images_zip,
            resume=True
        ):
            return False
        
        # 验证图像文件
        if not self.verify_file(val_images_zip, self.FILE_SIZES['val_images']):
            print("Warning: Image file size mismatch, but continuing...")
        
        # 2. 下载标注文件
        print("\n[2/4] Downloading annotations...")
        annotations_zip = self.download_dir / 'annotations_trainval2017.zip'
        if not self.download_file(
            self.URLS['annotations'],
            annotations_zip,
            resume=True
        ):
            return False
        
        # 验证标注文件
        if not self.verify_file(annotations_zip, self.FILE_SIZES['annotations']):
            print("Warning: Annotation file size mismatch, but continuing...")
        
        # 3. 解压图像
        print("\n[3/4] Extracting validation images...")
        if not self.extract_zip(val_images_zip, self.output_dir):
            return False
        
        # 4. 解压标注
        print("\n[4/4] Extracting annotations...")
        if not self.extract_zip(annotations_zip, self.output_dir):
            return False
        
        print("\n" + "=" * 60)
        print("✓ COCO 2017 validation set downloaded successfully!")
        print("=" * 60)
        print(f"\nData location: {self.output_dir.absolute()}")
        print(f"  - Images: {self.output_dir / 'val2017'}")
        print(f"  - Annotations: {self.output_dir / 'annotations' / 'instances_val2017.json'}")
        
        return True
    
    def get_dataset_info(self) -> dict:
        """
        获取数据集信息
        
        Returns:
            数据集统计信息
        """
        ann_file = self.output_dir / 'annotations' / 'instances_val2017.json'
        
        if not ann_file.exists():
            return {}
        
        with open(ann_file, 'r') as f:
            data = json.load(f)
        
        info = {
            'num_images': len(data['images']),
            'num_annotations': len(data['annotations']),
            'num_categories': len(data['categories']),
            'categories': [cat['name'] for cat in data['categories']]
        }
        
        return info


def main():
    parser = argparse.ArgumentParser(
        description='Download COCO 2017 validation dataset'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='./data/coco',
        help='Output directory (default: ./data/coco)'
    )
    parser.add_argument(
        '--info',
        action='store_true',
        help='Show dataset info after download'
    )
    
    args = parser.parse_args()
    
    # 创建下载器
    downloader = COCODownloader(output_dir=args.output_dir)
    
    # 下载数据集
    success = downloader.download_coco_val()
    
    if not success:
        print("\n✗ Download failed!")
        sys.exit(1)
    
    # 显示数据集信息
    if args.info:
        print("\n" + "=" * 60)
        print("Dataset Information")
        print("=" * 60)
        info = downloader.get_dataset_info()
        if info:
            print(f"Number of images: {info['num_images']}")
            print(f"Number of annotations: {info['num_annotations']}")
            print(f"Number of categories: {info['num_categories']}")
            print(f"\nCategories: {', '.join(info['categories'][:10])}...")
        else:
            print("Could not load dataset info")
    
    print("\n✓ All done!")


if __name__ == '__main__':
    main()
