# Checkpoint and Training Preparation Report

**Date:** 2026-11-20 (Asia/Calcutta)  
**Result:** Official checkpoint acquired and verified; training entry point now uses an isolated train/validation-only configuration. No training or evaluation was started.

## Official checkpoint

- **Source:** [Ultralytics assets release v8.3.0](https://github.com/ultralytics/assets/releases/tag/v8.3.0), published as the YOLO11 model release. The downloaded asset was the release's official [`yolo11n.pt`](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt). Ultralytics documents `yolo11n.pt` as a detection model that supports training ([YOLO11 documentation](https://docs.ultralytics.com/models/yolo11)).
- **Local path:** `weights/pretrained/yolo11n.pt`
- **Acquired:** 2026-11-20, via HTTPS from the official GitHub release URL above.
- **Size:** 5,613,764 bytes (5.36 MB decimal).
- **SHA-256:** `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`
- The file was fetched only after confirming the destination did not exist. It loaded successfully through the project's `.venv` interpreter with Ultralytics 8.4.213 as a detection model (`scale=n`, 80 pretrained COCO classes, 2,624,080 parameters). This confirms the official YOLO11n architecture checkpoint is readable and compatible for fine-tuning; the final four-class training dataset supplies RoadGuard class IDs 0–3.
- No upstream SHA-256 checksum was published alongside the release asset in the release page. The SHA-256 above was computed locally after acquisition.

## Files inspected and changed

Inspected:

- `src/train.py` — previously defaulted to `data/yolo/data.yaml`, accepted an implicit model name, used `exist_ok=True`, and automatically called a test-split evaluation after training.
- `src/evaluate_dual.py` — explicitly evaluates the RDD and citizen test splits. It remains separate and was not invoked or changed.
- `data/yolo/data.yaml`, `data/yolo_citizen/data.yaml`, and `data/yolo_combined/data.yaml` — all contain test splits, so none is now used as the training config.
- `.gitignore` — ignores `*.pt`, dataset data, and `runs/`; the checkpoint and training output remain local artifacts.
- `requirements.txt`, `.gsd/SPEC.md`, and the existing GPU/training-readiness report.

Changed:

- `src/train.py` now requires the acquired local checkpoint and a dedicated train/validation YAML. It validates the exact combined dataset root, split paths and four class names; refuses missing inputs, unavailable CUDA, unsafe names, and an existing experiment directory; uses `exist_ok=False`; and has no post-training evaluation call.
- `configs/yolo_combined_train_val.yaml` contains only `path`, `train`, `val`, and the unchanged RoadGuard taxonomy. It has no `test` entry.
- `requirements.txt` now declares `PyYAML>=6.0.2`. PyYAML was missing from the project virtual environment and prevented the training workflow from importing its YAML validation and Ultralytics configuration dependencies. PyYAML 6.0.2 was installed in `.venv` only; global Python was not changed.
- `weights/pretrained/yolo11n.pt` is the official pretrained checkpoint.

No dataset files, annotations, production model, inference code, or existing training runs were changed. No previous run directory was present at preflight. `web/models/yolo11n.onnx` still has SHA-256 `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9`, matching the preserved baseline recovery record.

## Training configuration and safeguards

The dedicated YAML resolves to:

- **Training images:** `data/yolo_combined/images/train` — 6,617 images with 6,617 matching label files.
- **Validation images:** `data/yolo_combined/images/val` — 874 images with 874 matching label files.
- **Classes:** `0 longitudinal_crack`, `1 transverse_crack`, `2 alligator_crack`, `3 pothole`.
- **Test isolation:** the training YAML contains no `test` key. `src/train.py` accepts only the exact combined root and exact `images/train` and `images/val` locations. It does not call `model.val()` or reference either test split. Test evaluation remains an explicit later action through `src/evaluate_dual.py` and was not run.
- **Checkpoint:** local `weights/pretrained/yolo11n.pt`; no implicit model download or arbitrary checkpoint selection.
- **Default settings:** 50 epochs, batch 8, image size 640, 2 workers, seed 42, deterministic mode enabled, optimizer `auto`, AMP enabled, patience 0 (no early stopping), Ultralytics default augmentations, and checkpoint saving enabled.
- **Experiment root:** `runs/citizen_phase1/`; default experiment: `runs/citizen_phase1/yolo11n_combined_seed42/`.
- **Overwrite prevention:** the CLI rejects an existing experiment directory before constructing the model, and Ultralytics receives `exist_ok=False`. The default experiment directory was absent during verification.

The checked-in YAML uses the current workspace's absolute Windows path so Ultralytics resolves the intended dataset unambiguously. If the repository is moved, update that path before the next run; the training entry point will reject a mismatched root.

## Verification results

Commands used (PowerShell, from the repository root):

```powershell
$url = 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt'; $target = Join-Path (Get-Location) 'weights\pretrained\yolo11n.pt'; $temp = "$target.download"; if (Test-Path -LiteralPath $target) { throw "Refusing to overwrite existing checkpoint: $target" }; if (Test-Path -LiteralPath $temp) { throw "Temporary download already exists; inspect before proceeding: $temp" }; Invoke-WebRequest -Uri $url -OutFile $temp -MaximumRedirection 10 -ErrorAction Stop; if (-not (Test-Path -LiteralPath $temp) -or (Get-Item -LiteralPath $temp).Length -lt 1000000) { throw 'Official release download missing or implausibly small.' }; if (Test-Path -LiteralPath $target) { throw "Checkpoint appeared during download; preserving it and leaving temp: $target" }; Move-Item -LiteralPath $temp -Destination $target; Get-Item -LiteralPath $target | Select-Object FullName,Length
.\.venv\Scripts\python.exe -m pip install PyYAML==6.0.2
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m src.train --help
```

The checkpoint hash and load check were collected with a PowerShell here-string piped to `.venv\Scripts\python.exe -`. The Python snippet imported `CHECKPOINT`, `DATA_CONFIG`, `RUNS`, and `_validate_training_inputs` from `src.train`, computed SHA-256, called `_validate_training_inputs()`, and instantiated `YOLO(str(CHECKPOINT))`. A second here-string piped to the same interpreter enumerated the train/validation image-label stems and confirmed the default run path was absent. These were read-only checks.

| Check | Result |
|---|---|
| Python | 3.12.4 |
| PyTorch / TorchVision | 2.6.0+cu124 / 0.21.0+cu124 |
| Ultralytics / PyYAML | 8.4.213 / 6.0.2 |
| CUDA availability and runtime | `True` / 12.4 |
| GPU | NVIDIA GeForce RTX 3050 Laptop GPU |
| Checkpoint load | PASS — detection, YOLO11n scale, 80 pretrained classes |
| Training YAML split keys | `train`, `val`; no `test` key |
| Train and validation pairs | 6,617/6,617 and 874/874; no unpaired images or orphan labels |
| Default experiment path | Absent; the script refuses an existing path |
| `pip check` | `No broken requirements found.` |
| CLI help | PASS |

## Next task: CUDA smoke-training command

The following command starts a **one-epoch training run** and writes only to a new smoke experiment directory. Execute it as a separate approved training task:

```powershell
.\.venv\Scripts\python.exe -m src.train --epochs 1 --batch 4 --imgsz 640 --workers 2 --seed 42 --name yolo11n_cuda_smoke_20261120
```

Expected output directory: `runs/citizen_phase1/yolo11n_cuda_smoke_20261120/`. The script will stop if that path already exists. This command is recorded for the next task only and was **not run** here.

## Remaining limitations and warnings

- This task did not train, run a model validation pass, evaluate either test split, or run a CUDA training smoke test.
- The absolute dataset path in the training YAML is specific to the current workspace.
- The `.gitignore` pattern `*.pt` means the downloaded checkpoint is present locally but will not be included in ordinary Git changes.
- The one-epoch smoke run is the next validation step for VRAM fit and data loading; no claim about training stability or model performance is made here.
