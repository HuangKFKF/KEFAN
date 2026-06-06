"""
Dataset management endpoints
"""
from fastapi import APIRouter, UploadFile, File, HTTPException
import json
import logging
import os
import shutil
import tarfile
import zipfile
from pathlib import Path

from app.core.config import settings
from app.core.paths import PROJECT_ROOT

router = APIRouter()
logger = logging.getLogger(__name__)


def _has_epoch_embedding(epoch_dir: Path, task_type: str = "classification") -> bool:
    """Whether an epoch folder has usable projection input."""
    if (epoch_dir / "embedding.npy").exists():
        return True
    # Detection datasets may keep features in train_data.npy and project on load.
    if task_type == "detection" and (epoch_dir / "train_data.npy").exists():
        return True
    return False


def _visualization_status(dataset_dir: Path, task_type: str = "classification") -> dict:
    """Check whether a dataset can be visualized directly."""
    status = {
        "visualizable": False,
        "visualization_reason": "",
        "available_epochs": [],
    }

    config_path = dataset_dir / "config.json"
    if not config_path.exists():
        status["visualization_reason"] = "missing config.json"
        return status

    model_dir = dataset_dir / "Model"
    if not model_dir.exists():
        status["visualization_reason"] = "missing Model/ directory"
        return status

    available_epochs = []
    for epoch_dir in sorted(model_dir.iterdir()):
        if not epoch_dir.is_dir() or not epoch_dir.name.startswith("Epoch_"):
            continue
        if _has_epoch_embedding(epoch_dir, task_type):
            try:
                available_epochs.append(int(epoch_dir.name.split("_")[1]))
            except ValueError:
                continue

    if not available_epochs:
        status["visualization_reason"] = "no Epoch_* directories with embedding.npy/train_data.npy"
        return status

    status["visualizable"] = True
    status["available_epochs"] = available_epochs
    status["visualization_reason"] = "ready" if task_type != "archive" else "archive file"
    return status


@router.post("/upload")
async def upload_dataset(file: UploadFile = File(...)):
    """Upload and extract a dataset file"""
    try:
        file_extension = Path(file.filename).suffix.lower()
        if file_extension not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"File type {file_extension} not allowed. Allowed types: {settings.ALLOWED_EXTENSIONS}"
            )

        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)

        file_path = upload_dir / file.filename
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        extract_dir = upload_dir / "training_dynamic_uploads" / Path(file.filename).stem
        extract_dir.mkdir(parents=True, exist_ok=True)

        extracted_path = extract_archive(file_path, extract_dir)
        validation_result = validate_training_dynamic_structure(extracted_path)

        logger.info(f"Dataset uploaded and extracted: {file.filename} -> {extracted_path}")

        return {
            "message": "Dataset uploaded and extracted successfully",
            "filename": file.filename,
            "size": file_path.stat().st_size,
            "path": str(file_path),
            "extracted_path": str(extracted_path),
            "validation": validation_result,
        }

    except Exception as e:
        logger.error(f"Failed to upload dataset: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def extract_archive(archive_path: Path, extract_dir: Path) -> Path:
    """Extract archive file to specified directory."""
    try:
        suffix = archive_path.suffix.lower()
        if suffix == ".zip":
            with zipfile.ZipFile(archive_path, "r") as zip_ref:
                zip_ref.extractall(extract_dir)
        elif suffix in [".tar", ".tgz", ".gz"]:
            with tarfile.open(archive_path, "r:*") as tar_ref:
                tar_ref.extractall(extract_dir)
        else:
            raise ValueError(f"Unsupported archive format: {archive_path.suffix}. Supported formats: .zip, .tar, .tar.gz")

        training_dynamic_path = find_training_dynamic_folder(extract_dir)
        return training_dynamic_path or extract_dir

    except Exception as e:
        logger.error(f"Failed to extract archive {archive_path}: {e}")
        raise


def find_training_dynamic_folder(base_dir: Path) -> Path | None:
    """Find training_dynamic folder in extracted content."""
    for root, dirs, files in os.walk(base_dir):
        if "training_dynamic" in dirs:
            return Path(root) / "training_dynamic"
        if Path(root).name == "training_dynamic":
            return Path(root)

    required_files = ["config.json", "clean_label.json", "noisy_label.json"]
    if all((base_dir / f).exists() for f in required_files):
        return base_dir

    return None


def validate_training_dynamic_structure(path: Path) -> dict:
    """Validate training_dynamic folder structure."""
    validation = {
        "valid": True,
        "missing_files": [],
        "found_files": [],
        "model_epochs": [],
    }

    for file_name in ["config.json", "clean_label.json", "noisy_label.json"]:
        file_path = path / file_name
        if file_path.exists():
            validation["found_files"].append(file_name)
        else:
            validation["missing_files"].append(file_name)
            validation["valid"] = False

    model_dir = path / "Model"
    if model_dir.exists():
        validation["found_files"].append("Model/")
        for item in model_dir.iterdir():
            if item.is_dir() and item.name.startswith("Epoch_"):
                validation["model_epochs"].append(item.name.replace("Epoch_", ""))
                for epoch_file in ["embedding.npy", "train_data.npy", "index.json", "subject_model.pth"]:
                    if (item / epoch_file).exists():
                        validation["found_files"].append(f"Model/{item.name}/{epoch_file}")
    else:
        validation["missing_files"].append("Model/")
        validation["valid"] = False

    for data_dir in ["Training_data", "Testing_data"]:
        data_path = path / data_dir
        if data_path.exists():
            validation["found_files"].append(f"{data_dir}/")
        else:
            validation["missing_files"].append(f"{data_dir}/")

    return validation


@router.get("/list")
async def list_datasets():
    """List all available training datasets."""
    try:
        datasets = []
        seen_names = set()

        for item in PROJECT_ROOT.iterdir():
            if not item.is_dir():
                continue
            # Include any directory that looks like a visualization dataset
            # (not only names starting with "training_").
            if not ((item / "config.json").exists() and (item / "Model").exists()):
                continue
            if item.name in seen_names:
                continue

            seen_names.add(item.name)
            config_path = item / "config.json"
            task_type = "unknown"
            epochs = []
            visualizable = False
            visualization_reason = "missing config.json"
            available_epochs = []

            if config_path.exists():
                try:
                    with open(config_path, "r") as f:
                        config = json.load(f)

                    task_type = config.get("TASK_TYPE", config.get("SETTING", "classification"))

                    model_dir = item / "Model"
                    if model_dir.exists():
                        for epoch_dir in model_dir.iterdir():
                            if epoch_dir.is_dir() and epoch_dir.name.startswith("Epoch_"):
                                epochs.append(epoch_dir.name)

                    vis_status = _visualization_status(item, task_type)
                    visualizable = vis_status["visualizable"]
                    visualization_reason = vis_status["visualization_reason"]
                    available_epochs = vis_status["available_epochs"]
                except Exception as e:
                    logger.warning(f"Failed to read config for {item.name}: {e}")
                    visualization_reason = "failed to read config.json"

            datasets.append({
                "name": item.name,
                "path": str(item.absolute()),
                "task_type": task_type,
                "epochs": len(epochs),
                "size": item.stat().st_size,
                "modified": item.stat().st_mtime,
                "visualizable": visualizable,
                "visualization_reason": visualization_reason,
                "available_epochs": available_epochs,
            })

        upload_dir = Path(settings.UPLOAD_DIR)
        if upload_dir.exists():
            for file_path in upload_dir.iterdir():
                if file_path.is_file() and file_path.name not in seen_names:
                    seen_names.add(file_path.name)
                    datasets.append({
                        "name": file_path.name,
                        "path": str(file_path.absolute()),
                        "task_type": "archive",
                        "epochs": 0,
                        "size": file_path.stat().st_size,
                        "modified": file_path.stat().st_mtime,
                        "visualizable": False,
                        "visualization_reason": "archive file",
                        "available_epochs": [],
                    })

        return {"datasets": datasets}

    except Exception as e:
        logger.error(f"Failed to list datasets: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{filename}")
async def delete_dataset(filename: str):
    """Delete a dataset file"""
    try:
        file_path = Path(settings.UPLOAD_DIR) / filename

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Dataset not found")

        file_path.unlink()
        logger.info(f"Dataset deleted: {filename}")

        return {"message": f"Dataset {filename} deleted successfully"}

    except Exception as e:
        logger.error(f"Failed to delete dataset: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/import-local")
async def import_local_dataset(body: dict):
    """
    Register a local directory as a dataset.
    The directory must contain a valid config.json and Model/ folder.

    Body: { "path": "/absolute/path/to/training_fmnist", "name": "fmnist_50epochs" }
    """
    import json as _json

    local_path = body.get("path", "").strip()
    name = body.get("name", "").strip()

    if not local_path:
        raise HTTPException(status_code=400, detail="path is required")

    dataset_dir = Path(local_path)
    if not dataset_dir.exists():
        raise HTTPException(status_code=404, detail=f"Path does not exist: {local_path}")

    config_path = dataset_dir / "config.json"
    if not config_path.exists():
        raise HTTPException(status_code=400, detail="config.json not found in the specified path")

    try:
        with open(config_path, "r") as f:
            config = _json.load(f)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read config.json: {e}")

    dataset_name = config.get("DATASET", "")
    classes = config.get("CLASSES", [])

    if "VISUALIZATION" in config:
        vis_cfg = config["VISUALIZATION"]
        epoch_start = config.get("EPOCH_START", vis_cfg.get("EPOCH_START", 1))
        epoch_end = config.get("EPOCH_END", vis_cfg.get("EPOCH_END", 1))
        epoch_period = config.get("EPOCH_PERIOD", vis_cfg.get("EPOCH_PERIOD", 1))
    elif "TimeVis" in config:
        tv = config["TimeVis"]
        epoch_start = tv.get("EPOCH_START", 1)
        epoch_end = tv.get("EPOCH_END", 1)
        epoch_period = tv.get("EPOCH_PERIOD", 1)
        classes = tv.get("CLASSES", classes)
        dataset_name = tv.get("DATASET", dataset_name)
    else:
        epoch_start, epoch_end, epoch_period = 1, 1, 1

    model_dir = dataset_dir / "Model"
    available_epochs = []
    if model_dir.exists():
        for ep_dir in sorted(model_dir.iterdir()):
            if ep_dir.is_dir() and ep_dir.name.startswith("Epoch_"):
                if _has_epoch_embedding(ep_dir, config.get("TASK_TYPE", "classification")):
                    try:
                        available_epochs.append(int(ep_dir.name.split("_")[1]))
                    except ValueError:
                        pass

    if not available_epochs:
        raise HTTPException(
            status_code=400,
            detail="No valid Epoch_* directories with embedding.npy/train_data.npy found in Model/"
        )

    display_name = name or dataset_dir.name

    registry_dir = Path(settings.UPLOAD_DIR) / "local_registry"
    registry_dir.mkdir(parents=True, exist_ok=True)
    registry_file = registry_dir / f"{display_name}.json"

    registry_entry = {
        "name": display_name,
        "path": str(dataset_dir.absolute()),
        "dataset": dataset_name,
        "classes": classes,
        "epoch_start": epoch_start,
        "epoch_end": epoch_end,
        "epoch_period": epoch_period,
        "available_epochs": available_epochs,
        "task_type": config.get("TASK_TYPE", "classification"),
        "visualizable": True,
        "visualization_reason": "ready",
    }

    with open(registry_file, "w") as f:
        _json.dump(registry_entry, f, indent=2)

    logger.info(f"Registered local dataset '{display_name}' at {local_path}")

    return {
        "message": f"Dataset '{display_name}' registered successfully",
        "name": display_name,
        "path": str(dataset_dir.absolute()),
        "dataset": dataset_name,
        "classes": classes,
        "available_epochs": available_epochs,
        "task_type": registry_entry["task_type"],
        "visualizable": True,
        "visualization_reason": "ready",
    }


@router.get("/local-registry")
async def list_local_registry():
    """List all locally registered datasets."""
    import json as _json

    registry_dir = Path(settings.UPLOAD_DIR) / "local_registry"
    if not registry_dir.exists():
        return {"datasets": []}

    datasets = []
    for f in sorted(registry_dir.glob("*.json")):
        try:
            with open(f, "r") as fp:
                entry = _json.load(fp)
            entry.setdefault("visualizable", bool(entry.get("available_epochs")))
            entry.setdefault("visualization_reason", "ready" if entry.get("visualizable") else "no available epochs")
            datasets.append(entry)
        except Exception:
            pass

    return {"datasets": datasets}
