"""Fine-tune the official YOLO11n checkpoint on combined RoadGuard train/val data.

This entry point deliberately has no test-set evaluation step. Its dataset YAML
is restricted to ``data/yolo_combined/images/train`` and ``images/val``; the
original RDD and citizen test splits remain available only to the separate,
explicit evaluation workflow.

Example (one-epoch CUDA smoke run):
    .venv\\Scripts\\python.exe -m src.train --epochs 1 --batch 8 --imgsz 640 --workers 2 --seed 42 --name yolo11n_cuda_smoke_batch8_20261120
"""

import argparse
from pathlib import Path

import torch
import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent.parent
CHECKPOINT = ROOT / "weights" / "pretrained" / "yolo11n.pt"
DATA_CONFIG = ROOT / "configs" / "yolo_combined_train_val.yaml"
RUNS = ROOT / "runs" / "citizen_phase1"
CLASS_NAMES = [
    "longitudinal_crack",
    "transverse_crack",
    "alligator_crack",
    "pothole",
]


def _validate_training_inputs() -> None:
    """Fail closed unless the official checkpoint and exact train/val data exist."""
    if not CHECKPOINT.is_file():
        raise FileNotFoundError(f"Required official checkpoint is missing: {CHECKPOINT}")
    if not DATA_CONFIG.is_file():
        raise FileNotFoundError(f"Training-only dataset YAML is missing: {DATA_CONFIG}")

    try:
        config = yaml.safe_load(DATA_CONFIG.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot read training dataset YAML: {DATA_CONFIG}") from exc
    if not isinstance(config, dict) or "test" in config:
        raise ValueError("Training dataset YAML must be a mapping and must not define a test split.")

    expected_root = (ROOT / "data" / "yolo_combined").resolve()
    configured_root = Path(config.get("path", ""))
    if not configured_root.is_absolute():
        configured_root = DATA_CONFIG.parent / configured_root
    if configured_root.resolve() != expected_root:
        raise ValueError(f"Training dataset root must be exactly {expected_root}")

    names = config.get("names")
    if isinstance(names, dict):
        try:
            names = [names[index] for index in range(len(CLASS_NAMES))]
        except (KeyError, TypeError):
            names = None
    if names != CLASS_NAMES:
        raise ValueError(f"Training class order must be exactly {CLASS_NAMES}")

    for split in ("train", "val"):
        value = config.get(split)
        if not isinstance(value, str):
            raise ValueError(f"Training dataset YAML must define a {split} path")
        split_path = Path(value)
        if not split_path.is_absolute():
            split_path = configured_root / split_path
        expected_split = expected_root / "images" / split
        if split_path.resolve() != expected_split.resolve():
            raise ValueError(f"{split} must resolve exactly to {expected_split}")
        if not split_path.is_dir():
            raise FileNotFoundError(f"{split} image directory is missing: {split_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--name", default="yolo11n_combined_seed42")
    args = parser.parse_args()

    for label, value in (("epochs", args.epochs), ("batch", args.batch),
                         ("imgsz", args.imgsz), ("workers", args.workers)):
        if value < 1:
            parser.error(f"--{label} must be a positive integer")
    if not args.name or Path(args.name).name != args.name or args.name in {".", ".."}:
        parser.error("--name must be a single safe directory name")

    _validate_training_inputs()
    run_dir = RUNS / args.name
    if run_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing experiment directory: {run_dir}")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable; refusing to start this GPU training workflow.")

    model = YOLO(str(CHECKPOINT))
    model.train(
        data=str(DATA_CONFIG),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=0,
        optimizer="auto",
        seed=args.seed,
        deterministic=True,
        patience=0,
        amp=True,
        cache=False,
        save=True,
        project=str(RUNS),
        name=args.name,
        exist_ok=False,
        workers=args.workers,
    )


if __name__ == "__main__":
    main()
