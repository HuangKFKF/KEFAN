"""
Training service for integrating original training logic with Web API
Based on original VisTool Backend API architecture
"""
import os
import sys
import json
import time
import torch
import numpy as np
import logging
import subprocess
import shutil
import base64
from pathlib import Path
from typing import Dict, Any, Optional, Callable
from datetime import datetime

from app.core.config import settings

logger = logging.getLogger(__name__)

# Import original VisTool utilities
# These will be added to sys.path dynamically when needed


class TrainingService:
    """Service for managing training tasks"""
    
    def __init__(self):
        self.active_tasks: Dict[str, Dict[str, Any]] = {}
        self.device = torch.device("cuda" if torch.cuda.is_available() and settings.USE_GPU else "cpu")
        logger.info(f"Training service initialized with device: {self.device}")
        
        # Setup paths to original training code
        # Current file: web-timevis/backend/app/services/training_service.py
        # Project root: training-visualizer-main/
        current_file = Path(__file__)  # training_service.py
        backend_dir = current_file.parent.parent.parent  # web-timevis/backend/
        web_timevis_dir = backend_dir.parent  # web-timevis/
        project_root = web_timevis_dir.parent  # training-visualizer-main/
        
        self.vis_path = project_root / "Vis"
        self.vistool_path = project_root / "VisTool" / "Backend"
        self.backend_dir = backend_dir
        
        logger.info(f"Vis path: {self.vis_path}")
        logger.info(f"VisTool path: {self.vistool_path}")
        
        # Recover running tasks on startup
        self._recover_running_tasks()
    
    def _recover_running_tasks(self):
        """Recover running training tasks after backend restart"""
        try:
            import psutil
            import re
            
            logs_dir = self.backend_dir / "logs"
            if not logs_dir.exists():
                return
            
            # Find all training log files
            log_files = list(logs_dir.glob("training_*.log"))
            logger.info(f"Found {len(log_files)} training log files")
            
            recovered_count = 0
            for log_file in log_files:
                # Extract task_id from filename: training_{task_id}.log
                match = re.match(r'training_(.+)\.log', log_file.name)
                if not match:
                    continue
                
                task_id = match.group(1)
                
                # Check if there's a running process for this task
                # Look for python processes running proxy.py
                found_process = None
                for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                    try:
                        if proc.info['name'] and 'python' in proc.info['name'].lower():
                            cmdline = proc.info.get('cmdline', [])
                            if cmdline and any('proxy.py' in str(arg) for arg in cmdline):
                                # Check if this process is writing to our log file
                                # We can't directly check, but we can assume it's the right one
                                # if there's only one proxy.py process running
                                found_process = proc
                                break
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                
                if found_process:
                    # Parse the log file to get configuration
                    try:
                        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                            first_lines = f.read(1000)  # Read first 1000 chars
                        
                        # Try to extract epoch count from command line
                        total_epochs = 1  # Default
                        if '--epoch' in first_lines:
                            epoch_match = re.search(r'--epoch\s+(\d+)', first_lines)
                            if epoch_match:
                                total_epochs = int(epoch_match.group(1))
                        
                        # Get current progress, epoch, and updated total_epochs from log
                        progress, current_epoch, total_epochs = self._parse_training_progress(str(log_file), total_epochs)
                        
                        # Recover the task
                        self.active_tasks[task_id] = {
                            "status": "running",
                            "progress": progress,
                            "current_epoch": current_epoch,
                            "total_epochs": total_epochs,
                            "mode": "proxy",
                            "started_at": datetime.fromtimestamp(log_file.stat().st_ctime).isoformat(),
                            "config": {"epochs": total_epochs},
                            "process": found_process,
                            "log_file": str(log_file),
                            "pid": found_process.pid,
                            "training_path": "D:\\training-visualizer-main\\training_dynamic",  # Default path
                            "recovered": True
                        }
                        
                        recovered_count += 1
                        logger.info(f"✅ Recovered running task {task_id} (PID: {found_process.pid}, Progress: {progress}%)")
                        
                    except Exception as e:
                        logger.warning(f"Failed to recover task {task_id}: {e}")
            
            if recovered_count > 0:
                logger.info(f"🔄 Recovered {recovered_count} running training task(s)")
            else:
                logger.info("No running training tasks to recover")
                
        except ImportError:
            logger.warning("psutil not available, cannot recover running tasks")
        except Exception as e:
            logger.error(f"Error recovering running tasks: {e}", exc_info=True)
    
    def start_proxy_training(
        self, 
        task_id: str, 
        dataset_path: str, 
        config: Dict[str, Any],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Start Proxy mode training task using original proxy.py (non-blocking)
        """
        try:
            logger.info(f"Starting Proxy training task {task_id}")
            
            # Initialize task record
            self.active_tasks[task_id] = {
                "status": "starting",
                "progress": 0,
                "current_epoch": 0,
                "total_epochs": config.get("epochs", 3),
                "mode": "proxy",
                "started_at": datetime.utcnow().isoformat(),
                "config": config
            }
            
            # Setup training paths
            training_dynamic_path = self._setup_training_paths(task_id, dataset_path)
            
            # Start training in background (non-blocking)
            result = self._run_proxy_training(
                task_id, training_dynamic_path, config, progress_callback
            )
            
            # Update task status
            self.active_tasks[task_id].update({
                "status": "running",
                "progress": 5,
                "pid": result.get("pid"),
                "log_file": result.get("log_file"),
                "training_path": training_dynamic_path
            })
            
            logger.info(f"Proxy training task {task_id} started successfully")
            return self.active_tasks[task_id]
            
        except Exception as e:
            logger.error(f"Proxy training task {task_id} failed to start: {e}")
            self.active_tasks[task_id].update({
                "status": "failed",
                "error": str(e),
                "failed_at": datetime.utcnow().isoformat()
            })
            raise
    
    def start_active_learning_training(
        self, 
        task_id: str, 
        dataset_path: str, 
        config: Dict[str, Any],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Start Active Learning mode training task using original active_learning.py
        """
        try:
            logger.info(f"Starting Active Learning training task {task_id}")
            
            # Initialize task record
            self.active_tasks[task_id] = {
                "status": "running",
                "progress": 0,
                "current_epoch": 0,
                "total_epochs": config.get("epochs", 3),
                "mode": "active_learning",
                "started_at": datetime.utcnow().isoformat(),
                "config": config
            }
            
            # Setup training paths
            training_dynamic_path = self._setup_training_paths(task_id, dataset_path)
            
            # Run active learning training
            result = self._run_active_learning_training(
                task_id, training_dynamic_path, config, progress_callback
            )
            
            # Save results
            result_path = self._save_training_results(task_id, result)
            
            # Update task status
            self.active_tasks[task_id].update({
                "status": "completed",
                "progress": 100,
                "completed_at": datetime.utcnow().isoformat(),
                "result_path": result_path
            })
            
            logger.info(f"Active Learning training task {task_id} completed successfully")
            return self.active_tasks[task_id]
            
        except Exception as e:
            logger.error(f"Active Learning training task {task_id} failed: {e}")
            self.active_tasks[task_id].update({
                "status": "failed",
                "error": str(e),
                "failed_at": datetime.utcnow().isoformat()
            })
            raise
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get training task status"""
        return self.active_tasks.get(task_id)
    
    def get_all_active_tasks(self) -> Dict[str, Dict[str, Any]]:
        """Get all active training tasks"""
        return self.active_tasks
    
    def cancel_task(self, task_id: str) -> bool:
        """Cancel a training task"""
        if task_id in self.active_tasks:
            task = self.active_tasks[task_id]
            if task["status"] == "running":
                task["status"] = "cancelled"
                task["cancelled_at"] = datetime.utcnow().isoformat()
                logger.info(f"Training task {task_id} cancelled")
                return True
        return False
    
    def _setup_training_paths(self, task_id: str, dataset_path: str) -> str:
        """Setup training paths and find training_dynamic folder"""
        # First, try to use the project root training_dynamic folder (for testing)
        project_root = Path(__file__).parent.parent.parent.parent.parent
        root_training_dynamic = project_root / "training_dynamic"
        
        if root_training_dynamic.exists() and self._is_training_dynamic_folder(root_training_dynamic):
            logger.info(f"Using project root training_dynamic path: {root_training_dynamic}")
            return str(root_training_dynamic)
        
        # Otherwise, find the extracted training_dynamic folder in uploads
        upload_dir = Path(settings.UPLOAD_DIR)
        training_dynamic_uploads = upload_dir / "training_dynamic_uploads"
        
        if not training_dynamic_uploads.exists():
            raise ValueError("No training_dynamic_uploads folder found")
        
        # Look for the training_dynamic folder
        training_dynamic_path = None
        candidates = []
        
        for item in training_dynamic_uploads.iterdir():
            if item.is_dir():
                # Check if this directory directly contains training_dynamic structure
                if self._is_training_dynamic_folder(item):
                    # Check if it has actual data (not just config files)
                    model_dir = item / "Model"
                    if model_dir.exists():
                        epoch_dirs = list(model_dir.glob("Epoch_*"))
                        if epoch_dirs and len(list(epoch_dirs[0].iterdir())) > 1:  # More than just index.json
                            candidates.append((item, 0))  # Priority 0 (highest)
                    
                # Check if there's a training_dynamic subfolder
                training_dynamic_subfolder = item / "training_dynamic"
                if training_dynamic_subfolder.exists() and self._is_training_dynamic_folder(training_dynamic_subfolder):
                    model_dir = training_dynamic_subfolder / "Model"
                    if model_dir.exists():
                        epoch_dirs = list(model_dir.glob("Epoch_*"))
                        if epoch_dirs and len(list(epoch_dirs[0].iterdir())) > 1:
                            candidates.append((training_dynamic_subfolder, 1))  # Priority 1 (lower)
        
        # Sort by priority and choose the best candidate
        if candidates:
            candidates.sort(key=lambda x: x[1])
            training_dynamic_path = candidates[0][0]
        
        if not training_dynamic_path:
            raise ValueError("No valid training_dynamic folder with complete data found")
        
        logger.info(f"Using training_dynamic path: {training_dynamic_path}")
        return str(training_dynamic_path)
    
    def _is_training_dynamic_folder(self, path: Path) -> bool:
        """Check if a path contains training_dynamic structure"""
        required_files = ['config.json', 'clean_label.json', 'noisy_label.json']
        return all((path / f).exists() for f in required_files)
    
    def _run_proxy_training(
        self, 
        task_id: str, 
        training_dynamic_path: str, 
        config: Dict[str, Any],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """Run proxy training using original proxy.py in background"""
        logger.info(f"Running proxy training for task {task_id}")
        
        # 1. Validate training path
        training_path = Path(training_dynamic_path)
        if not training_path.exists():
            raise FileNotFoundError(f"Training path not found: {training_dynamic_path}")
        
        # 2. Validate required files
        required_files = ['config.json', 'clean_label.json', 'noisy_label.json']
        for file_name in required_files:
            if not (training_path / file_name).exists():
                raise FileNotFoundError(f"Missing required file: {file_name}")
        
        # 3. Prepare command arguments
        epochs = config.get("epochs", 3)
        
        # Use the original proxy.py script
        proxy_script = self.vis_path / "proxy.py"
        
        if not proxy_script.exists():
            raise FileNotFoundError(f"Proxy script not found at {proxy_script}")
        
        # 4. Add Vis path to sys.path for imports
        if str(self.vis_path) not in sys.path:
            sys.path.insert(0, str(self.vis_path))
        
        cmd = [
            sys.executable, str(proxy_script),
            "--content_path", str(training_dynamic_path),
            "--epoch", str(epochs),
            "--epoch_period", "1",
            "--preprocess", "1"
        ]
        
        logger.info(f"Running command: {' '.join(cmd)}")
        
        try:
            # 5. Run the training script in background (non-blocking)
            # Create log file for this training task
            log_file = Path(f"logs/training_{task_id}.log")
            log_file.parent.mkdir(exist_ok=True)
            
            with open(log_file, 'w') as f:
                process = subprocess.Popen(
                    cmd,
                    stdout=f,
                    stderr=subprocess.STDOUT,
                    cwd=str(self.vis_path),
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == 'win32' else 0
                )
            
            # Store process info
            self.active_tasks[task_id]["process"] = process
            self.active_tasks[task_id]["log_file"] = str(log_file)
            
            logger.info(f"Training process started with PID: {process.pid}")
            logger.info(f"Training logs: {log_file}")
            
            # Return immediately - training runs in background
            return {
                "status": "started",
                "pid": process.pid,
                "log_file": str(log_file),
                "message": "Training started in background"
            }
            
        except Exception as e:
            logger.error(f"Error running training script: {e}", exc_info=True)
            raise
    
    def check_training_progress(self, task_id: str) -> Dict[str, Any]:
        """Check the progress of a running training task"""
        if task_id not in self.active_tasks:
            return {"status": "not_found"}
        
        task = self.active_tasks[task_id]
        
        # Check if process is still running
        if "process" in task:
            process = task["process"]
            
            # Check if process is running (handle both subprocess.Popen and psutil.Process)
            is_running = False
            return_code = None
            
            try:
                import psutil
                if isinstance(process, psutil.Process):
                    # psutil.Process object (from recovery)
                    is_running = process.is_running()
                    if not is_running:
                        return_code = process.returncode if hasattr(process, 'returncode') else -1
                else:
                    # subprocess.Popen object (from normal start)
                    return_code = process.poll()
                    is_running = (return_code is None)
            except ImportError:
                # Fallback if psutil not available
                return_code = process.poll()
                is_running = (return_code is None)
            except Exception as e:
                logger.warning(f"Error checking process status: {e}")
                is_running = False
            
            if is_running:
                # Process still running
                # Try to parse progress from log file
                if "log_file" in task:
                    try:
                        progress, current_epoch, total_epochs = self._parse_training_progress(
                            task["log_file"], task.get("total_epochs", 1)
                        )
                        task["progress"] = progress
                        task["current_epoch"] = current_epoch
                        task["total_epochs"] = total_epochs  # Update total_epochs if it changed
                        logger.info(f"Task {task_id}: Updated progress to {progress}%, epoch {current_epoch}/{total_epochs}")
                    except Exception as e:
                        logger.warning(f"Task {task_id}: Failed to parse progress: {e}")
                
                # Return current progress
                current_progress = task.get("progress", 0)
                current_epoch = task.get("current_epoch", 0)
                total_epochs = task.get("total_epochs", 0)
                logger.info(f"Task {task_id}: Returning progress {current_progress}%, epoch {current_epoch}/{total_epochs}")
                return {
                    "status": "running",
                    "progress": current_progress,
                    "current_epoch": current_epoch,
                    "total_epochs": total_epochs,
                    "mode": task.get("mode", "unknown")
                }
            else:
                # Process finished
                if return_code == 0:
                    task["status"] = "completed"
                    task["progress"] = 100
                    logger.info(f"Task {task_id}: Training completed successfully")
                    return {
                        "status": "completed",
                        "progress": 100
                    }
                else:
                    task["status"] = "failed"
                    logger.error(f"Task {task_id}: Training failed with code {return_code}")
                    return {
                        "status": "failed",
                        "error": f"Training failed with code {return_code}"
                    }
        
        return task
    
    def _parse_training_progress(self, log_file: str, total_epochs: int) -> tuple[int, int, int]:
        """
        Parse training progress from log file
        Returns: (progress_percent, current_epoch, updated_total_epochs)
        """
        try:
            # Read only the last 50KB of the log file for better performance
            with open(log_file, 'rb') as f:
                # Seek to the end
                f.seek(0, 2)
                file_size = f.tell()
                
                # Read last 50KB or entire file if smaller
                read_size = min(50000, file_size)
                f.seek(max(0, file_size - read_size))
                content = f.read().decode('utf-8', errors='ignore')
            
            import re
            
            # Count completed epochs by looking for "epoch:X" markers
            epoch_markers = re.findall(r'^epoch:(\d+)', content, re.MULTILINE)
            current_epoch = 0
            if epoch_markers:
                # Get the highest epoch number found
                current_epoch = max(int(e) for e in epoch_markers)
                
                # If we found more epochs than total_epochs, update total_epochs
                # This handles cases where total_epochs wasn't correctly detected
                if current_epoch > total_epochs:
                    total_epochs = current_epoch
            
            # Try to find the latest progress percentage from tqdm progress bar
            progress_matches = re.findall(r'(\d+)%\|[█▏▎▍▌▋▊▉ ]*\|\s*(\d+)/(\d+)', content)
            if progress_matches:
                # Get the last match (most recent progress)
                last_match = progress_matches[-1]
                percent = int(last_match[0])
                current = int(last_match[1])
                total = int(last_match[2])
                
                logger.info(f"Parsed progress: {percent}% ({current}/{total}), epoch {current_epoch}/{total_epochs}")
                return (min(percent, 99), current_epoch, total_epochs)  # Cap at 99% until we confirm completion
            
            # If no progress found yet, check if training started
            if "Finish initialization" in content or "finished init" in content:
                logger.info("Training initialized: 5%")
                return (5, 0, total_epochs)  # 5% for initialization
            
            if "proxy generation finished" in content:
                logger.info("Proxy generation finished: 10%")
                return (10, 0, total_epochs)  # 10% for proxy generation
            
            logger.info("No progress indicators found yet: 0%")
            return (0, 0, total_epochs)
        except Exception as e:
            logger.warning(f"Error parsing training progress: {e}")
            return (0, 0, total_epochs)
    
    def _run_timevis_training(
        self, 
        task_id: str, 
        training_dynamic_path: str, 
        config: Dict[str, Any],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """Run TimeVis training using original timevis_main.py"""
        logger.info(f"Running TimeVis training for task {task_id}")
        
        # 1. Validate training path
        training_path = Path(training_dynamic_path)
        if not training_path.exists():
            raise FileNotFoundError(f"Training path not found: {training_dynamic_path}")
        
        # 2. Validate required files and directories
        required_items = {
            'config.json': training_path / 'config.json',
            'Training_data': training_path / 'Training_data',
            'Testing_data': training_path / 'Testing_data',
            'Model': training_path / 'Model'
        }
        
        for name, path in required_items.items():
            if not path.exists():
                raise FileNotFoundError(f"Missing required: {name} at {path}")
        
        # 3. Update config.json with epoch settings
        config_path = training_path / 'config.json'
        with open(config_path, 'r') as f:
            training_config = json.load(f)
        
        # Update TimeVis configuration
        epochs = config.get("epochs", 3)
        if 'TimeVis' not in training_config:
            training_config['TimeVis'] = {}
        
        training_config['TimeVis']['EPOCH_START'] = 1
        training_config['TimeVis']['EPOCH_END'] = epochs
        training_config['TimeVis']['EPOCH_PERIOD'] = 1
        
        # Save updated configuration
        with open(config_path, 'w') as f:
            json.dump(training_config, f, indent=4)
        
        logger.info(f"Updated config.json: EPOCH_END={epochs}")
        
        # 4. Prepare training script path
        timevis_script = self.vistool_path / "timevis_main.py"
        if not timevis_script.exists():
            raise FileNotFoundError(f"TimeVis script not found: {timevis_script}")
        
        # 5. Add necessary paths to sys.path
        if str(self.vistool_path) not in sys.path:
            sys.path.insert(0, str(self.vistool_path))
        
        # 6. Prepare command
        cmd = [
            sys.executable, 
            str(timevis_script),
            "--content_path", str(training_dynamic_path)
        ]
        
        logger.info(f"Running command: {' '.join(cmd)}")
        logger.info(f"Working directory: {self.vistool_path}")
        
        try:
            # 7. Start training process
            env = os.environ.copy()
            env['PYTHONPATH'] = str(self.vistool_path)
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                cwd=str(self.vistool_path),
                env=env
            )
            
            # 8. Monitor training progress
            current_epoch = 0
            for line in process.stdout:
                logger.info(f"TimeVis: {line.strip()}")
                
                # Parse progress information
                if "complex-construct" in line.lower():
                    current_epoch += 1
                    progress = int((current_epoch / (epochs * 2)) * 100)
                    self.active_tasks[task_id]["progress"] = min(progress, 99)
                    self.active_tasks[task_id]["current_epoch"] = (current_epoch + 1) // 2
                    
                    # Send progress callback
                    if progress_callback:
                        try:
                            import asyncio
                            asyncio.create_task(progress_callback(task_id, {
                                "epoch": (current_epoch + 1) // 2,
                                "total_epochs": epochs,
                                "progress": min(progress, 99),
                                "status": "training",
                                "mode": "timevis",
                                "message": f"Constructing spatial complex for epoch {(current_epoch + 1) // 2}"
                            }))
                        except Exception as e:
                            logger.warning(f"Failed to send progress callback: {e}")
                
                elif "training:" in line.lower():
                    progress = int((current_epoch / (epochs * 2)) * 100)
                    self.active_tasks[task_id]["progress"] = min(progress, 99)
                    
                    if progress_callback:
                        try:
                            import asyncio
                            asyncio.create_task(progress_callback(task_id, {
                                "epoch": (current_epoch + 1) // 2,
                                "total_epochs": epochs,
                                "progress": min(progress, 99),
                                "status": "training",
                                "mode": "timevis",
                                "message": f"Training visualization model for epoch {(current_epoch + 1) // 2}"
                            }))
                        except Exception as e:
                            logger.warning(f"Failed to send progress callback: {e}")
            
            # 9. Wait for process completion
            return_code = process.wait()
            
            if return_code != 0:
                raise RuntimeError(f"TimeVis training failed with code {return_code}")
            
            # 10. Load training results
            logger.info("TimeVis training completed, loading results...")
            results = self._load_training_results(training_dynamic_path, epochs)
            
            # 11. Save to database
            self._save_task_to_database(task_id, training_dynamic_path, results, config)
            
            return results
            
        except Exception as e:
            logger.error(f"TimeVis training failed: {e}", exc_info=True)
            raise
    
    def _run_active_learning_training(
        self, 
        task_id: str, 
        training_dynamic_path: str, 
        config: Dict[str, Any],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """Run active learning training using original active_learning.py"""
        logger.info(f"Running active learning training for task {task_id}")
        
        # Prepare command arguments
        epochs = config.get("epochs", 3)
        
        # Use the original active_learning.py script
        al_script = self.vis_path / "active_learning.py"
        
        # Check if the script exists
        if not al_script.exists():
            raise FileNotFoundError(f"Active learning script not found at {al_script}")
        
        # Check if training_dynamic_path exists and has required files
        training_path = Path(training_dynamic_path)
        if not training_path.exists():
            raise FileNotFoundError(f"Training dynamic path not found: {training_dynamic_path}")
        
        required_files = ['config.json', 'clean_label.json', 'noisy_label.json']
        missing_files = []
        for file_name in required_files:
            if not (training_path / file_name).exists():
                missing_files.append(file_name)
        
        if missing_files:
            raise FileNotFoundError(f"Missing required files in training_dynamic folder: {missing_files}")
        
        # Add Vis path to sys.path for imports
        if str(self.vis_path) not in sys.path:
            sys.path.insert(0, str(self.vis_path))
        
        cmd = [
            sys.executable, str(al_script),
            "--content_path", training_dynamic_path,
            "--epoch", str(epochs),
            "--base", "proxy",
            "--name", "trustvis"
        ]
        
        logger.info(f"Running command: {' '.join(cmd)}")
        
        try:
            # Run the actual training script
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Monitor progress
            for line in process.stdout:
                logger.info(f"Training output: {line.strip()}")
                # Parse progress from output if possible
                if "Finish epoch" in line:
                    try:
                        epoch_num = int(line.split("epoch")[1].split("...")[0].strip())
                        progress = int((epoch_num / epochs) * 100)
                        self.active_tasks[task_id]["progress"] = progress
                        self.active_tasks[task_id]["current_epoch"] = epoch_num
                        
                        if progress_callback:
                            try:
                                import asyncio
                                asyncio.create_task(progress_callback(task_id, {
                                    "epoch": epoch_num,
                                    "total_epochs": epochs,
                                    "progress": progress,
                                    "status": "training",
                                    "mode": "active_learning"
                                }))
                            except Exception as e:
                                logger.warning(f"Failed to send progress callback: {e}")
                    except:
                        pass
            
            # Wait for completion
            return_code = process.wait()
            
            if return_code != 0:
                stderr_output = process.stderr.read()
                logger.error(f"Training failed with return code {return_code}: {stderr_output}")
                raise RuntimeError(f"Training script failed: {stderr_output}")
            
            # Load results from training_dynamic folder
            return self._load_training_results(training_dynamic_path, epochs)
            
        except Exception as e:
            logger.error(f"Error running training script: {e}")
            # Fall back to simulation if real training fails
            logger.warning("Falling back to simulation mode")
            return self._simulate_training_process(task_id, epochs, "active_learning", progress_callback)
    
    def _simulate_training_process(
        self, 
        task_id: str, 
        epochs: int, 
        mode: str,
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """Simulate training process for testing purposes"""
        logger.info(f"Simulating {mode} training for {epochs} epochs")
        
        results = {
            "epochs": [],
            "embeddings": [],
            "model_paths": [],
            "mode": mode
        }
        
        # Simulate training epochs
        for epoch in range(1, epochs + 1):
            logger.info(f"Simulating epoch {epoch}/{epochs}")
            
            # Update progress
            progress = int((epoch / epochs) * 100)
            self.active_tasks[task_id]["progress"] = progress
            self.active_tasks[task_id]["current_epoch"] = epoch
            
            # Call progress callback
            if progress_callback:
                try:
                    import asyncio
                    epoch_loss = 1.0 - (epoch * 0.1) + np.random.normal(0, 0.05)
                    asyncio.create_task(progress_callback(task_id, {
                        "epoch": epoch,
                        "total_epochs": epochs,
                        "progress": progress,
                        "status": "training",
                        "loss": float(epoch_loss),
                        "mode": mode
                    }))
                except Exception as e:
                    logger.warning(f"Failed to send progress callback: {e}")
            
            # Simulate training work
            time.sleep(2)
            
            # Generate sample results
            results["epochs"].append(epoch)
            
            # Generate sample embedding data
            embedding = np.random.randn(1000, 2)
            results["embeddings"].append(embedding.tolist())
            
            # Simulate model path
            results["model_paths"].append(f"epoch_{epoch}_model.pth")
        
        logger.info(f"Simulated {mode} training completed")
        return results
    
    def _load_training_results(self, training_dynamic_path: str, epochs: int) -> Dict[str, Any]:
        """
        Load training results from the training_dynamic folder
        Directly loads from files since the data already exists
        """
        logger.info(f"Loading training results from: {training_dynamic_path}")
        logger.info("Using direct file loading (data already exists)")
        
        # Use manual file loading directly
        results = self._load_training_results_manual(training_dynamic_path, epochs)
        
        logger.info(f"Loaded results for {len(results['epochs'])} epochs")
        return results
    
    def _load_training_results_manual(
        self,
        training_dynamic_path: str,
        epochs: int,
        selected_epoch: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Fallback method: Load training results manually from files
        Used when the original API fails
        """
        results = {
            "epochs": [],
            "embeddings": [],
            "model_paths": [],
            "background_images": [],
            "scales": [],
            "labels": [],
            "label_colors": [],
            "predictions": []
        }
        
        training_path = Path(training_dynamic_path)
        model_dir = training_path / "Model"
        
        # Load config for class names
        config_path = training_path / "config.json"
        logger.info(f"Loading config from: {config_path}")
        logger.info(f"Config path exists: {config_path.exists()}")
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # Support both flat config (training_fmnist) and nested config (training_dynamic)
        # Flat: top-level CLASSES, TRAINING, DATASET
        # Nested: TimeVis.CLASSES, TimeVis.TRAINING
        if "CLASSES" in config:
            # Flat format (training_fmnist style)
            classes = config.get("CLASSES", [])
            training_config = config.get("TRAINING", {})
        elif "TimeVis" in config:
            # Nested format (training_dynamic style)
            timevis_config = config.get("TimeVis", {})
            classes = timevis_config.get("CLASSES", [])
            training_config = timevis_config.get("TRAINING", {})
        else:
            # Fallback
            timevis_config = config
            classes = timevis_config.get("CLASSES", [])
            training_config = timevis_config.get("TRAINING", {})

        logger.info(f"Classes: {classes}")
        train_num = training_config.get("train_num", 50000)
        test_num = training_config.get("test_num", 10000)
        
        # Load real labels from .pth files (not from clean_label.json)
        train_label_path = training_path / "Training_data" / "training_dataset_label.pth"
        test_label_path = training_path / "Testing_data" / "testing_dataset_label.pth"
        train_labels = None
        test_labels = None
        if train_label_path.exists() and test_label_path.exists():
            train_labels = torch.load(train_label_path, map_location='cpu').numpy()
            test_labels = torch.load(test_label_path, map_location='cpu').numpy()
            logger.info(f"Loaded shared labels: train={train_labels.shape}, test={test_labels.shape}")
        else:
            logger.info(
                "Shared Training_data/Testing_data labels not found; falling back to per-epoch train_labels.npy/test_labels.npy"
            )
        
        epoch_iter = [selected_epoch] if selected_epoch is not None else range(1, epochs + 1)
        for epoch in epoch_iter:
            epoch_dir = model_dir / f"Epoch_{epoch}"
            if epoch_dir.exists():
                results["epochs"].append(epoch)
                
                # Load embedding if available
                embedding_path = epoch_dir / "embedding.npy"
                if embedding_path.exists():
                    embedding = np.load(embedding_path)
                    results["embeddings"].append(embedding.tolist())
                    logger.info(f"Loaded embedding for epoch {epoch}: shape {embedding.shape}")
                else:
                    results["embeddings"].append([])
                    logger.warning(f"No embedding found for epoch {epoch}")
                
                # Load background image if available
                bgimg_path = epoch_dir / "bgimg.png"
                if bgimg_path.exists():
                    with open(bgimg_path, 'rb') as img_f:
                        img_stream = img_f.read()
                        img_base64 = base64.b64encode(img_stream).decode()
                        results["background_images"].append('data:image/png;base64,' + img_base64)
                    logger.info(f"Loaded background image for epoch {epoch}")
                else:
                    results["background_images"].append("")
                    logger.warning(f"No background image found for epoch {epoch}")
                
                # Load scale information if available
                scale_path = epoch_dir / "scale.npy"
                if scale_path.exists():
                    scale = np.load(scale_path)
                    results["scales"].append(scale.tolist())
                    logger.info(f"Loaded scale for epoch {epoch}: {scale}")
                else:
                    results["scales"].append([])
                    logger.warning(f"No scale found for epoch {epoch}")
                
                # Resolve labels for this epoch. Prefer shared labels, otherwise
                # use epoch-local numpy arrays for datasets such as training_mnist.
                if train_labels is not None and test_labels is not None:
                    epoch_train_labels = train_labels
                    epoch_test_labels = test_labels
                else:
                    epoch_train_label_path = epoch_dir / "train_labels.npy"
                    epoch_test_label_path = epoch_dir / "test_labels.npy"

                    if epoch_train_label_path.exists():
                        epoch_train_labels = np.load(epoch_train_label_path)
                        logger.info(f"Loaded epoch training labels for epoch {epoch}: shape {epoch_train_labels.shape}")
                    else:
                        logger.warning(f"Training labels not found for epoch {epoch}, using zeros")
                        epoch_train_labels = np.zeros(train_num, dtype=np.int64)

                    if epoch_test_label_path.exists():
                        epoch_test_labels = np.load(epoch_test_label_path)
                        logger.info(f"Loaded epoch testing labels for epoch {epoch}: shape {epoch_test_labels.shape}")
                    else:
                        logger.warning(f"Testing labels not found for epoch {epoch}, using zeros")
                        epoch_test_labels = np.zeros(test_num, dtype=np.int64)

                all_labels = np.concatenate([epoch_train_labels, epoch_test_labels])
                logger.info(f"Combined labels shape: {all_labels.shape}, unique values: {np.unique(all_labels)}")

                # Convert label indices to class names
                label_list = [classes[int(idx)] if int(idx) < len(classes) else classes[0] for idx in all_labels]
                results["labels"].append(label_list)
                
                # Generate colors (tab10 color scheme)
                color_map = [
                    [31, 119, 180], [255, 127, 14], [44, 160, 44], [214, 39, 40], [148, 103, 189],
                    [140, 86, 75], [227, 119, 194], [127, 127, 127], [188, 189, 34], [23, 190, 207]
                ]
                
                label_colors = []
                for label in label_list:
                    if label in classes:
                        idx = classes.index(label)
                        label_colors.append(color_map[idx % len(color_map)])
                    else:
                        label_colors.append([128, 128, 128])
                
                results["label_colors"].append(label_colors)
                
                # Load predictions with a fast path first.
                train_pred_path = epoch_dir / "train_pred.npy"
                test_pred_path = epoch_dir / "test_pred.npy"
                if train_pred_path.exists() and test_pred_path.exists():
                    try:
                        train_pred = np.load(train_pred_path)
                        test_pred = np.load(test_pred_path)
                        all_pred = np.concatenate([train_pred, test_pred])
                        predictions = [classes[int(idx)] if int(idx) < len(classes) else classes[0] for idx in all_pred]
                        logger.info(f"Loaded cached predictions for epoch {epoch}: {len(predictions)}")
                    except Exception as e:
                        logger.warning(f"Failed to load cached predictions for epoch {epoch}: {e}")
                        predictions = label_list
                else:
                    # Slow fallback: recover predictions from features and classifier layer.
                    train_data_path = epoch_dir / "train_data.npy"
                    test_data_path = epoch_dir / "test_data.npy"
                    if train_data_path.exists() and test_data_path.exists():
                        train_features = np.load(train_data_path)
                        test_features = np.load(test_data_path)
                        train_features = train_features.reshape(train_features.shape[0], -1)
                        test_features = test_features.reshape(test_features.shape[0], -1)
                        all_features = np.vstack([train_features, test_features])
                        try:
                            model_path = epoch_dir / "subject_model.pth"
                            if model_path.exists():
                                state_dict = torch.load(model_path, map_location='cpu')
                                fc_weight = state_dict['fc.weight']
                                fc_bias = state_dict['fc.bias']
                                features_tensor = torch.from_numpy(all_features).float()
                                logits = torch.matmul(features_tensor, fc_weight.t()) + fc_bias
                                pred_indices = logits.argmax(dim=1).numpy()
                                predictions = [classes[idx] if idx < len(classes) else classes[0] for idx in pred_indices]
                                logger.info(f"Generated {len(predictions)} real predictions for epoch {epoch}")
                            else:
                                logger.warning(f"Model file not found for epoch {epoch}, using labels as predictions")
                                predictions = label_list
                        except Exception as e:
                            logger.error(f"Error loading model predictions for epoch {epoch}: {e}")
                            predictions = label_list
                    else:
                        logger.warning(f"Feature files not found for epoch {epoch}, using labels as predictions")
                        predictions = label_list
                
                results["predictions"].append(predictions)
                
                # Record model path
                model_files = list(epoch_dir.glob("*.pth"))
                if model_files:
                    results["model_paths"].append(str(model_files[0]))
                else:
                    results["model_paths"].append("")
        
        logger.info(f"Manually loaded results for {len(results['epochs'])} epochs")
        return results
    
    def _save_training_results(self, task_id: str, results: Dict[str, Any]) -> str:
        """Save training results to disk"""
        task_dir = Path(settings.UPLOAD_DIR) / "tasks" / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        result_path = task_dir / "results.json"
        
        # Convert numpy arrays to lists for JSON serialization
        serializable_results = {}
        for key, value in results.items():
            if isinstance(value, np.ndarray):
                serializable_results[key] = value.tolist()
            elif isinstance(value, list) and len(value) > 0 and isinstance(value[0], np.ndarray):
                serializable_results[key] = [v.tolist() if isinstance(v, np.ndarray) else v for v in value]
            else:
                serializable_results[key] = value
        
        with open(result_path, "w") as f:
            json.dump(serializable_results, f, indent=2)
        
        logger.info(f"Training results saved to {result_path}")
        return str(result_path)
    
    def _save_task_to_database(
        self, 
        task_id: str, 
        training_path: str, 
        results: Dict[str, Any],
        config: Dict[str, Any]
    ):
        """Save training task to database"""
        try:
            from app.core.database import SessionLocal
            from app.models.training_task import TrainingTask
            from datetime import datetime
            
            db = SessionLocal()
            try:
                # Calculate final accuracy
                final_accuracy = None
                if results.get("predictions") and results.get("labels"):
                    last_predictions = results["predictions"][-1]
                    last_labels = results["labels"][-1]
                    if isinstance(last_predictions, list) and isinstance(last_labels, list):
                        correct = sum(1 for p, l in zip(last_predictions, last_labels) if p == l)
                        final_accuracy = correct / len(last_labels) if len(last_labels) > 0 else None
                
                # Check if task already exists
                existing_task = db.query(TrainingTask).filter(TrainingTask.task_id == task_id).first()
                
                if existing_task:
                    # Update existing task
                    existing_task.status = "completed"
                    existing_task.progress = 100
                    existing_task.current_epoch = config.get("epochs", 3)
                    existing_task.total_epochs = config.get("epochs", 3)
                    existing_task.result_path = training_path
                    existing_task.model_path = str(Path(training_path) / "Model")
                    existing_task.visualization_path = str(Path(training_path) / "Model")
                    existing_task.final_accuracy = final_accuracy
                    existing_task.completed_at = datetime.utcnow()
                    existing_task.updated_at = datetime.utcnow()
                    logger.info(f"Updated existing task {task_id} in database")
                else:
                    # Create new task record
                    task = TrainingTask(
                        task_id=task_id,
                        dataset_id=task_id,  # Use task_id as dataset_id
                        training_mode=config.get("training_mode", "timevis"),
                        status="completed",
                        progress=100,
                        current_epoch=config.get("epochs", 3),
                        total_epochs=config.get("epochs", 3),
                        result_path=training_path,
                        model_path=str(Path(training_path) / "Model"),
                        visualization_path=str(Path(training_path) / "Model"),
                        final_accuracy=final_accuracy,
                        training_time=None,  # TODO: Calculate training time
                        config=config,
                        created_at=datetime.utcnow(),
                        started_at=datetime.utcnow(),
                        completed_at=datetime.utcnow(),
                        updated_at=datetime.utcnow()
                    )
                    
                    db.add(task)
                    logger.info(f"Created new task {task_id} in database")
                
                db.commit()
                logger.info(f"Task {task_id} saved to database successfully")
                
            except Exception as e:
                logger.error(f"Failed to save task to database: {e}", exc_info=True)
                db.rollback()
            finally:
                db.close()
                
        except ImportError as e:
            logger.warning(f"Database models not available, skipping database save: {e}")
    
    def _load_detection_results(
        self,
        training_path: str,
        epochs: int,
        selected_epoch: Optional[int] = None
    ) -> Dict[str, Any]:
        """Load detection task visualization data across epochs."""
        results = {
            "epochs": [],
            "embeddings": [],
            "bounding_boxes": [],
            "labels": [],
            "detection_scores": [],
            "image_ids": [],
            "matched_ious": [],
            "matched_pred_labels": [],
            "detection_status": [],
            "label_colors": [],
            "background_images": [],
            "background_flip_y": [],
            "background_source": [],
            "scales": []
        }

        training_path = Path(training_path)
        model_dir = training_path / "Model"

        config_path = training_path / "config.json"
        logger.info(f"Loading detection config from: {config_path}")

        if not config_path.exists():
            logger.error(f"Config file not found: {config_path}")
            return results

        with open(config_path, 'r') as f:
            config = json.load(f)

        classes = config.get("CLASSES", [])
        logger.info(f"Detection classes: {len(classes)} classes")

        epoch_iter = [selected_epoch] if selected_epoch is not None else range(1, epochs + 1)
        for epoch in epoch_iter:
            epoch_dir = model_dir / f"Epoch_{epoch}"
            if not epoch_dir.exists():
                logger.warning(f"Epoch directory not found: {epoch_dir}")
                continue

            results["epochs"].append(epoch)

            try:
                embedding_path = epoch_dir / "embedding.npy"
                train_data_path = epoch_dir / "train_data.npy"
                boxes_path = epoch_dir / "bounding_boxes.npy"
                labels_path = epoch_dir / "instance_labels.npy"
                scores_path = epoch_dir / "detection_scores.npy"
                image_ids_path = epoch_dir / "image_ids.npy"
                matched_ious_path = epoch_dir / "matched_ious.npy"
                matched_pred_labels_path = epoch_dir / "matched_pred_labels.npy"
                detection_status_path = epoch_dir / "detection_status.npy"

                if not all([p.exists() for p in [boxes_path, labels_path, scores_path, image_ids_path]]):
                    logger.warning(f"Missing detection files for epoch {epoch}")
                    results["embeddings"].append([])
                    results["bounding_boxes"].append([])
                    results["labels"].append([])
                    results["detection_scores"].append([])
                    results["image_ids"].append([])
                    results["matched_ious"].append([])
                    results["matched_pred_labels"].append([])
                    results["detection_status"].append([])
                    results["label_colors"].append([])
                    results["background_images"].append("")
                    results["background_flip_y"].append(True)
                    results["background_source"].append("none")
                    results["scales"].append([])
                    continue

                if embedding_path.exists():
                    embedding = np.load(embedding_path)
                elif train_data_path.exists():
                    # Detection datasets may only have high-dim features in train_data.npy.
                    # Build a deterministic 2D projection with PCA via SVD for display.
                    features = np.load(train_data_path).astype(np.float32)
                    if features.ndim == 1:
                        features = features[:, None]
                    if features.shape[1] >= 2:
                        centered = features - np.mean(features, axis=0, keepdims=True)
                        _, _, vt = np.linalg.svd(centered, full_matrices=False)
                        embedding = centered @ vt[:2].T
                    else:
                        embedding = np.pad(features, ((0, 0), (0, 2 - features.shape[1])), mode="constant")
                    logger.info(f"Epoch {epoch}: generated 2D embedding from train_data.npy")
                else:
                    logger.warning(f"Epoch {epoch}: no embedding.npy/train_data.npy found")
                    embedding = np.empty((0, 2), dtype=np.float32)

                boxes = np.load(boxes_path)
                labels = np.load(labels_path)
                scores = np.load(scores_path)
                image_ids = np.load(image_ids_path)
                matched_ious = np.load(matched_ious_path) if matched_ious_path.exists() else np.array([], dtype=np.float32)
                matched_pred_labels = (
                    np.load(matched_pred_labels_path)
                    if matched_pred_labels_path.exists()
                    else np.array([], dtype=np.int64)
                )
                detection_status = (
                    np.load(detection_status_path)
                    if detection_status_path.exists()
                    else np.zeros(len(labels), dtype=np.int64)
                )

                logger.info(f"Loaded epoch {epoch}: {len(embedding)} instances")

                results["embeddings"].append(embedding.tolist())
                results["bounding_boxes"].append(boxes.tolist())
                results["detection_scores"].append(scores.tolist())
                results["image_ids"].append(image_ids.tolist())
                results["matched_ious"].append(matched_ious.tolist())
                results["matched_pred_labels"].append(matched_pred_labels.tolist())
                results["detection_status"].append(detection_status.tolist())

                label_names = []
                for label_idx in labels:
                    if int(label_idx) < len(classes):
                        label_names.append(classes[int(label_idx)])
                    else:
                        label_names.append(classes[0] if classes else "unknown")

                results["labels"].append(label_names)

                color_map = [
                    [31, 119, 180], [255, 127, 14], [44, 160, 44],
                    [214, 39, 40], [148, 103, 189], [140, 86, 75],
                    [227, 119, 194], [127, 127, 127], [188, 189, 34],
                    [23, 190, 207]
                ]

                label_colors = []
                for label_name in label_names:
                    if label_name in classes:
                        idx = classes.index(label_name)
                        label_colors.append(color_map[idx % len(color_map)])
                    else:
                        label_colors.append([128, 128, 128])

                results["label_colors"].append(label_colors)

                bgimg_path = epoch_dir / "bgimg.png"
                if bgimg_path.exists():
                    with open(bgimg_path, 'rb') as f:
                        img_data = f.read()
                        img_base64 = base64.b64encode(img_data).decode()
                        results["background_images"].append(f"data:image/png;base64,{img_base64}")
                    results["background_flip_y"].append(True)
                    results["background_source"].append("bgimg")
                    logger.info(f"Loaded background image for epoch {epoch}")
                else:
                    # Backward-compatible fallbacks used by existing detection bundles.
                    preview_path = epoch_dir / "vis_preview.png"
                    overlay_path = epoch_dir / "vis_overlay.png"
                    fallback_path = overlay_path if overlay_path.exists() else preview_path
                    if fallback_path.exists():
                        try:
                            from PIL import Image, ImageFilter
                            with Image.open(fallback_path).convert("RGB") as bg_img:
                                # Auto-crop figure margins/title area so image->data mapping
                                # uses the real axes region only.
                                arr = np.array(bg_img)
                                h, w = arr.shape[:2]
                                corners = np.array([
                                    arr[0, 0], arr[0, w - 1], arr[h - 1, 0], arr[h - 1, w - 1]
                                ], dtype=np.int16)
                                bg_color = np.median(corners, axis=0).astype(np.int16)
                                dist = np.abs(arr.astype(np.int16) - bg_color[None, None, :]).sum(axis=2)
                                is_bg = dist <= 12
                                row_bg_frac = is_bg.mean(axis=1)
                                col_bg_frac = is_bg.mean(axis=0)
                                rows = np.where(row_bg_frac < 0.30)[0]
                                cols = np.where(col_bg_frac < 0.30)[0]
                                if rows.size > 0 and cols.size > 0:
                                    r0, r1 = int(rows[0]), int(rows[-1])
                                    c0, c1 = int(cols[0]), int(cols[-1])
                                    if (r1 - r0) > 50 and (c1 - c0) > 50:
                                        bg_img = bg_img.crop((c0, r0, c1 + 1, r1 + 1))
                                # The fallback image may contain rendered points.
                                # Apply light blur so the background regions remain,
                                # while duplicated point dots are visually suppressed.
                                bg_img = bg_img.filter(ImageFilter.GaussianBlur(radius=2.2))
                                from io import BytesIO
                                buf = BytesIO()
                                bg_img.save(buf, format="PNG")
                                img_base64 = base64.b64encode(buf.getvalue()).decode()
                                results["background_images"].append(f"data:image/png;base64,{img_base64}")
                        except Exception:
                            with open(fallback_path, 'rb') as f:
                                img_data = f.read()
                                img_base64 = base64.b64encode(img_data).decode()
                                results["background_images"].append(f"data:image/png;base64,{img_base64}")
                        # Overlay/preview figures are already in plot coordinates;
                        # do not apply additional vertical flip on frontend.
                        results["background_flip_y"].append(False)
                        results["background_source"].append(fallback_path.stem)
                        logger.info(f"Loaded fallback background image for epoch {epoch}: {fallback_path.name}")
                    else:
                        results["background_images"].append("")
                        results["background_flip_y"].append(True)
                        results["background_source"].append("none")
                        logger.warning(f"No background image for epoch {epoch}")

                scale_path = epoch_dir / "scale.npy"
                if scale_path.exists():
                    scale = np.load(scale_path)
                    results["scales"].append(scale.tolist())
                    logger.info(f"Loaded scale for epoch {epoch}: {scale}")
                else:
                    results["scales"].append([])
                    logger.warning(f"No scale found for epoch {epoch}")

            except Exception as e:
                logger.error(f"Error loading detection data for epoch {epoch}: {e}")
                import traceback
                traceback.print_exc()
                results["embeddings"].append([])
                results["bounding_boxes"].append([])
                results["labels"].append([])
                results["detection_scores"].append([])
                results["image_ids"].append([])
                results["matched_ious"].append([])
                results["matched_pred_labels"].append([])
                results["detection_status"].append([])
                results["label_colors"].append([])
                results["background_images"].append("")
                results["background_flip_y"].append(True)
                results["background_source"].append("none")
                results["scales"].append([])

        logger.info(f"Loaded detection results for {len(results['epochs'])} epochs")
        return results


# Global training service instance
training_service = TrainingService()

