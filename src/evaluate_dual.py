"""Evaluate one existing YOLO checkpoint independently on two frozen test splits.

This command uses validation only: it does not train, fine-tune, export, or
modify the checkpoint or source datasets.

Example:
  python -m src.evaluate_dual --checkpoint runs/yolo11n/weights/best.pt \
      --rdd-yaml data/yolo/data.yaml --citizen-yaml data/yolo_citizen/data.yaml
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable

import yaml

from .prepare_citizen import CLASSES, PipelineError

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = ROOT / "results"


def _class_names(data_yaml: Path) -> list[str]:
    try:
        document = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PipelineError(f"Cannot read dataset YAML: {data_yaml}") from exc
    names = document.get("names") if isinstance(document, dict) else None
    if isinstance(names, dict):
        try:
            ordered = [names[key] if key in names else names[str(key)] for key in range(4)]
        except KeyError as exc:
            raise PipelineError(f"Dataset YAML must define class IDs 0–3: {data_yaml}") from exc
    elif isinstance(names, list):
        ordered = names
    else:
        raise PipelineError(f"Dataset YAML does not define ordered class names: {data_yaml}")
    if ordered != list(CLASSES):
        raise PipelineError(f"Dataset class order must be exactly {', '.join(CLASSES)}: {data_yaml}")
    return ordered


def _dataset_root(data_yaml: Path) -> Path:
    try:
        document = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PipelineError(f"Cannot read dataset YAML: {data_yaml}") from exc
    root_value = document.get("path", ".") if isinstance(document, dict) else "."
    root = Path(root_value)
    return (root if root.is_absolute() else data_yaml.parent / root).resolve()


def _test_split_counts(data_yaml: Path) -> tuple[int, int]:
    """Return image and annotation counts for the already-validated test split."""
    document = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    test_path = Path(document["test"])
    if not test_path.is_absolute():
        test_path = _dataset_root(data_yaml) / test_path
    test_path = test_path.resolve()
    labels_path = test_path.parent.parent / "labels" / "test" if test_path.parent.name == "images" else test_path.parent / "labels" / "test"
    image_count = sum(1 for path in test_path.rglob("*") if path.is_file())
    instance_count = sum(
        1
        for path in labels_path.rglob("*.txt")
        if path.is_file()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    return image_count, instance_count


def validate_test_split(data_yaml: Path) -> Path:
    data_yaml = data_yaml.resolve()
    if not data_yaml.is_file():
        raise PipelineError(f"Dataset YAML not found: {data_yaml}")
    _class_names(data_yaml)
    root = _dataset_root(data_yaml)
    try:
        document = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PipelineError(f"Cannot read dataset YAML: {data_yaml}") from exc
    test_value = document.get("test") if isinstance(document, dict) else None
    if not test_value:
        raise PipelineError(f"Dataset YAML has no test split: {data_yaml}")
    test_path = Path(test_value)
    test_path = (test_path if test_path.is_absolute() else root / test_path).resolve()
    labels_path = test_path
    # Standard project datasets use images/test and labels/test.
    if test_path.name == "test" and test_path.parent.name == "images":
        labels_path = test_path.parent.parent / "labels" / "test"
    elif test_path.name == "test":
        labels_path = test_path.parent / "labels" / "test"
    if not test_path.is_dir() or not labels_path.is_dir():
        raise PipelineError(f"Test split image or label directory is missing for {data_yaml}.")
    image_files = sorted(path for path in test_path.rglob("*") if path.is_file())
    if not image_files:
        raise PipelineError(f"Test split contains no images: {test_path}")
    image_stems = {path.relative_to(test_path).with_suffix("").as_posix() for path in image_files}
    label_stems = {path.relative_to(labels_path).with_suffix("").as_posix()
                   for path in labels_path.rglob("*.txt") if path.is_file()}
    if image_stems != label_stems:
        missing_labels = sorted(image_stems - label_stems)
        missing_images = sorted(label_stems - image_stems)
        raise PipelineError(
            f"Test split image/label files are not paired for {data_yaml}; "
            f"missing labels={missing_labels[:5]}, orphan labels={missing_images[:5]}"
        )
    return data_yaml


def _finite_or_none(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return round(result, 6) if math.isfinite(result) else None


def _metrics_report(metrics: Any, class_names: list[str]) -> dict[str, Any]:
    box = getattr(metrics, "box", None)
    if box is None:
        raise PipelineError("YOLO validation returned no detection metrics.")
    indices = [int(value) for value in getattr(box, "ap_class_index", [])]
    precision = list(getattr(box, "p", []))
    recall = list(getattr(box, "r", []))
    ap50 = list(getattr(box, "ap50", []))
    ap = list(getattr(box, "ap", []))
    index_map = {class_id: position for position, class_id in enumerate(indices)}
    per_class = {}
    for class_id, class_name in enumerate(class_names):
        position = index_map.get(class_id)
        if position is None:
            per_class[class_name] = {"precision": None, "recall": None, "AP50": None, "AP50_95": None}
            continue
        ap_50_95 = ap[position]
        if hasattr(ap_50_95, "mean"):
            ap_50_95 = float(ap_50_95.mean())
        elif isinstance(ap_50_95, (list, tuple)):
            ap_50_95 = sum(float(value) for value in ap_50_95) / len(ap_50_95) if ap_50_95 else None
        if ap_50_95 is None:
            ap_50_95 = float("nan")
        per_class[class_name] = {
            "precision": _finite_or_none(precision[position]) if position < len(precision) else None,
            "recall": _finite_or_none(recall[position]) if position < len(recall) else None,
            "AP50": _finite_or_none(ap50[position]) if position < len(ap50) else None,
            "AP50_95": _finite_or_none(ap_50_95),
        }
    return {
        "global": {
            "precision": _finite_or_none(box.mp),
            "recall": _finite_or_none(box.mr),
            "AP50": _finite_or_none(box.map50),
            "AP50_95": _finite_or_none(box.map),
        },
        "per_class": per_class,
    }


def evaluate_dual(checkpoint: Path, rdd_yaml: Path, citizen_yaml: Path,
                  output: Path | None = None, imgsz: int = 640, batch: int = 16,
                  yolo_factory: Callable[[str], Any] | None = None) -> dict[str, Any]:
    checkpoint, rdd_yaml, citizen_yaml = checkpoint.resolve(), rdd_yaml.resolve(), citizen_yaml.resolve()
    if not checkpoint.is_file():
        raise PipelineError(f"Checkpoint not found: {checkpoint}")
    validate_test_split(rdd_yaml)
    validate_test_split(citizen_yaml)
    class_names = _class_names(rdd_yaml)
    if class_names != _class_names(citizen_yaml):
        raise PipelineError("RDD2022 and citizen dataset class orders differ.")
    if imgsz < 1 or batch < 1:
        raise PipelineError("--imgsz and --batch must be positive integers.")
    if output is None:
        output = DEFAULT_OUTPUT_DIR / f"dual_evaluation_{checkpoint.stem}.json"
    output = output.resolve()
    if output.exists():
        raise PipelineError(f"Evaluation output already exists; refusing to overwrite: {output}")

    if yolo_factory is None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:
            raise PipelineError("Dual evaluation requires the existing ultralytics dependency.") from exc
        yolo_factory = YOLO
    model = yolo_factory(str(checkpoint))
    model_names = getattr(model, "names", None)
    if isinstance(model_names, dict):
        try:
            model_names = [model_names[index] if index in model_names else model_names[str(index)] for index in range(4)]
        except KeyError as exc:
            raise PipelineError("Checkpoint must define exactly the four expected class names/order.") from exc
    if model_names != list(CLASSES):
        raise PipelineError("Checkpoint class names/order do not match the four-class dataset taxonomy.")
    run_root = output.parent / f"{output.stem}_validation_runs"
    results: dict[str, Any] = {
        "checkpoint": str(checkpoint),
        "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        "class_names": class_names,
        "evaluation_mode": "independent YOLO validation on each test split; no training",
        "evaluation_settings": {
            "split": "test",
            "imgsz": imgsz,
            "batch": batch,
            "device": 0,
            "conf": 0.001,
            "iou": 0.7,
            "max_det": 300,
            "workers": 2,
            "augment": False,
            "plots": True,
            "save_predictions": False,
        },
        "datasets": {},
    }
    for key, dataset_yaml in (("rdd2022", rdd_yaml), ("citizen", citizen_yaml)):
        metrics = model.val(
            data=str(dataset_yaml), split="test", imgsz=imgsz, batch=batch,
            device=0, conf=0.001, iou=0.7, max_det=300, workers=2,
            augment=False, plots=True, save=False, verbose=False,
            project=str(run_root), name=key, exist_ok=False,
        )
        images_evaluated, instances_evaluated = _test_split_counts(dataset_yaml)
        report = _metrics_report(metrics, class_names)
        if key == "citizen":
            # This set annotates potholes only; avoid presenting a global
            # four-class aggregate for a dataset with three unannotated classes.
            report.pop("global", None)
        results["datasets"][key] = {
            "data_yaml": str(dataset_yaml),
            "images_evaluated": images_evaluated,
            "instances_evaluated": instances_evaluated,
            "metrics_scope": "pothole only; classes 0–2 are unannotated and unavailable" if key == "citizen" else "all four annotated classes",
            "validation_run_dir": str(run_root / key),
            **report,
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents replacing a report if a concurrent run
    # creates the same deterministic path after the preflight check.
    try:
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(results, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except FileExistsError as exc:
        raise PipelineError(f"Evaluation output already exists; refusing to overwrite: {output}") from exc
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True, help="Existing compatible YOLO checkpoint.")
    parser.add_argument("--rdd-yaml", type=Path, default=ROOT / "data" / "yolo" / "data.yaml")
    parser.add_argument("--citizen-yaml", type=Path, default=ROOT / "data" / "yolo_citizen" / "data.yaml")
    parser.add_argument("--output", type=Path, help="New JSON report path; defaults to results/dual_evaluation_<checkpoint>.json.")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = evaluate_dual(args.checkpoint, args.rdd_yaml, args.citizen_yaml, args.output, args.imgsz, args.batch)
    except (PipelineError, OSError, ValueError) as exc:
        print(f"dual evaluation stopped: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
