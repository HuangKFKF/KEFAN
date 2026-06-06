"""
File management service
"""
import os
import shutil
import aiofiles
from fastapi import UploadFile
from typing import Optional
import uuid
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


class FileService:
    """Service for handling file operations"""
    
    def __init__(self):
        self.upload_dir = settings.UPLOAD_DIR
        os.makedirs(self.upload_dir, exist_ok=True)
    
    async def save_uploaded_file(self, file: UploadFile) -> str:
        """Save uploaded file to disk"""
        try:
            # Generate unique filename
            file_id = str(uuid.uuid4())
            file_ext = os.path.splitext(file.filename)[1] if file.filename else ""
            filename = f"{file_id}{file_ext}"
            file_path = os.path.join(self.upload_dir, filename)
            
            # Save file
            async with aiofiles.open(file_path, 'wb') as f:
                content = await file.read()
                await f.write(content)
            
            logger.info(f"File saved: {file_path}")
            return file_path
            
        except Exception as e:
            logger.error(f"Failed to save file: {e}")
            raise
    
    async def delete_file(self, file_path: str) -> bool:
        """Delete file from disk"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"File deleted: {file_path}")
                return True
            return False
        except Exception as e:
            logger.error(f"Failed to delete file {file_path}: {e}")
            return False
    
    async def get_file_info(self, file_path: str) -> Optional[dict]:
        """Get file information"""
        try:
            if not os.path.exists(file_path):
                return None
            
            stat = os.stat(file_path)
            return {
                "path": file_path,
                "size": stat.st_size,
                "created": stat.st_ctime,
                "modified": stat.st_mtime
            }
        except Exception as e:
            logger.error(f"Failed to get file info for {file_path}: {e}")
            return None
    
    def create_directory(self, dir_path: str) -> bool:
        """Create directory if it doesn't exist"""
        try:
            os.makedirs(dir_path, exist_ok=True)
            return True
        except Exception as e:
            logger.error(f"Failed to create directory {dir_path}: {e}")
            return False
    
    async def copy_file(self, src_path: str, dst_path: str) -> bool:
        """Copy file from source to destination"""
        try:
            # Ensure destination directory exists
            dst_dir = os.path.dirname(dst_path)
            self.create_directory(dst_dir)
            
            shutil.copy2(src_path, dst_path)
            logger.info(f"File copied from {src_path} to {dst_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to copy file from {src_path} to {dst_path}: {e}")
            return False
    
    async def move_file(self, src_path: str, dst_path: str) -> bool:
        """Move file from source to destination"""
        try:
            # Ensure destination directory exists
            dst_dir = os.path.dirname(dst_path)
            self.create_directory(dst_dir)
            
            shutil.move(src_path, dst_path)
            logger.info(f"File moved from {src_path} to {dst_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to move file from {src_path} to {dst_path}: {e}")
            return False