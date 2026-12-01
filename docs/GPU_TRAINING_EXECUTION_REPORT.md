# GPU Training Execution Report

**Date:** 2026-11-20  
**Result:** Smoke test passed; controlled YOLO11n training completed all 50 epochs on the RTX 3050. No test split was evaluated, and no model was exported or deployed.

## 1. Pre-training verification

All gates passed before training:

| Check | Result |
|---|---|
| Python / environment | Project `.venv`, Python 3.12.4 |
| PyTorch / TorchVision | 2.6.0+cu124 / 0.21.0+cu124 |
| Ultralytics / PyYAML | 8.4.213 / 6.0.2 |
| CUDA | Available; runtime 12.4 |
| GPU | NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB reported |
| Official checkpoint | `weights/pretrained/yolo11n.pt` loaded as YOLO11n detection |
| Dataset | `configs/yolo_combined_train_val.yaml` resolved to combined train and val only |
| Split integrity | Train 6,617 images/6,617 labels; val 874 images/874 labels; no mismatches |
| Test isolation | YAML keys are `path`, `train`, `val`, `names`; there is no test key |
| Output isolation | Smoke and controlled output directories were absent before their runs |
| Production ONNX | SHA-256 matched baseline before training: `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9` |

The training path uses class IDs `0 longitudinal_crack`, `1 transverse_crack`, `2 alligator_crack`, and `3 pothole`. The loaded candidate checkpoint retained those four names.

## 2. One-epoch GPU smoke test

Command executed:

```powershell
.\.venv\Scripts\python.exe -m src.train --epochs 1 --batch 8 --imgsz 640 --workers 2 --seed 42 --name yolo11n_cuda_smoke_batch8_20261120
```

Output: `runs/citizen_phase1/yolo11n_cuda_smoke_batch8_20261120/`

**Outcome: PASS.** Ultralytics identified `CUDA:0 (NVIDIA GeForce RTX 3050 Laptop GPU, 4096MiB)`, AMP checks passed, and all 828 training batches completed. The observed GPU memory was about 1.2 GB. Train and validation label scans reported 0 corrupt entries. The saved `results.csv` contains one epoch with finite numeric values; `args.yaml` records batch 8, image size 640, workers 2, `device: "0"`, `amp: true`, `cache: false`, seed 42, and validation split `val`. Both `weights/best.pt` and `weights/last.pt` were saved.

Smoke-run metrics (validation, not test):

| Metric | Value |
|---|---:|
| Train box / class / DFL loss | 2.81360 / 6.48957 / 2.70707 |
| Validation box / class / DFL loss | 2.58537 / 5.12339 / 2.68369 |
| Precision / recall | 0.52698 / 0.03281 |
| mAP50 / mAP50–95 | 0.02436 / 0.00777 |
| Recorded elapsed time | 171.121 s |

No CUDA OOM occurred, so the permitted batch-4 retry was not needed. The current task required starting at batch 8; the run used that setting instead of the earlier preparation report's batch-4 suggested command.

## 3. Controlled training experiment

The controlled run used the preparation plan's 50-epoch duration and the same stable smoke-test settings, in a distinct directory. The exact training invocation was:

```powershell
.\.venv\Scripts\python.exe -m src.train --epochs 50 --batch 8 --imgsz 640 --workers 2 --seed 42 --name yolo11n_combined_controlled_20261120
```

The command ran with PowerShell output piped through `Tee-Object` to capture the full console log. The wrapper checked that the run and log paths did not exist, then moved the log into the completed run directory. The `src.train` implementation pins the official local checkpoint, `device=0`, `optimizer=auto`, deterministic seed handling, `patience=0`, AMP enabled, `cache=False`, checkpoint saving enabled, validation enabled, and `exist_ok=False`.

- **Experiment directory:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/`
- **Training / validation data:** `data/yolo_combined/images/train` / `data/yolo_combined/images/val`
- **Requested / completed epochs:** 50 / 50
- **Batch / image size / workers:** 8 / 640 / 2
- **Device:** CUDA 0, RTX 3050 Laptop GPU
- **AMP / image cache / seed:** enabled / disabled / 42
- **Optimizer / patience:** Ultralytics `auto` / 0 (no early stopping)
- **Runtime recorded in the final `results.csv` row:** 5,460.61 seconds (about 91.0 minutes)
- **Peak GPU memory shown in training logs:** about 1.66 GB
- All 50 rows in `results.csv` contained finite numeric metrics. The run log contained no CUDA OOM, CUDA error, traceback, or non-finite-loss warning. No setting changes or retries were made.

### Validation metrics

These values are from the combined **validation** split. No test metric was generated.

| Metric | Best checkpoint epoch 38 | Final epoch 50 |
|---|---:|---:|
| Precision | 0.50591 | 0.29109 |
| Recall | 0.34873 | 0.34769 |
| mAP50 | 0.37208 | 0.33587 |
| mAP50–95 | 0.19246 | 0.16249 |
| Train box / class / DFL loss | 1.74071 / 2.02671 / 1.67837 | 1.65297 / 1.77795 / 1.65511 |
| Validation box / class / DFL loss | 1.88550 / 2.05551 / 1.86868 | 1.87457 / 1.94530 / 1.85087 |

The selected `best.pt` checkpoint corresponds to epoch 38 by validation fitness. Its saved training metadata reports the same validation precision, recall, mAP50, and mAP50–95 values above. The final epoch has lower validation mAP than the selected checkpoint; both values are retained here without treating either as test performance.

## 4. Checkpoints, logs, and configuration

- **Best checkpoint:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/best.pt` (5,483,539 bytes; loaded successfully after training)
- **Last checkpoint:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/last.pt` (5,483,539 bytes)
- **Full console log:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/console.log`
- **Saved configuration:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/args.yaml`
- **Per-epoch metrics:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/results.csv`
- **Curves and plots:** `results.png`, `BoxP_curve.png`, `BoxR_curve.png`, `BoxF1_curve.png`, `BoxPR_curve.png`, and confusion-matrix plots in the same run directory.
- **Runtime versions:** Python 3.12.4, PyTorch 2.6.0+cu124, TorchVision 0.21.0+cu124, Ultralytics 8.4.213, PyYAML 6.0.2, CUDA runtime 12.4.

## 5. Isolation and protected assets

- Both runs used only the train/validation-only YAML. It contains no test key, and the trainer's saved arguments specify `split: val`. The captured controlled-run log contains no path to `data/yolo/test` or `data/yolo_citizen/test` and no `split=test` setting. Neither test split was opened or evaluated.
- `data/yolo` and `data/yolo_citizen` remained outside the configured dataset path. The production model `web/models/yolo11n.onnx` was not written; its post-training SHA-256 remains `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9`, matching the pre-training value.
- Training used `cache=False`. Ultralytics nevertheless created label-index metadata files `data/yolo_combined/labels/train.cache` and `data/yolo_combined/labels/val.cache` during its normal label scan; image caching was disabled, and no image or annotation file was rewritten.
- No ONNX export, inference integration, deployment, or test-set evaluation was performed.

## 6. Warnings and verification notes

- The one-epoch smoke metrics are intentionally early and weak; the smoke test proves execution/data/validation flow, not model quality.
- The controlled best validation checkpoint outperformed the final epoch on mAP. Use the saved `best.pt` for any future validation-only review. Test-set evaluation remains a separate, future task.
- One first-pass post-smoke verification assertion expected `args.yaml` to deserialize `device` as an integer. Ultralytics correctly serializes it as the string `"0"`; the check was corrected to accept that representation and then passed. Training itself did not fail.
- No OOM, retry, training interruption, test evaluation, model export, or ONNX modification occurred.
