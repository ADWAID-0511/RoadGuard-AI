# Dual-Test Evaluation Correction Report

**Date:** 2026-11-20  
**Result:** Citizen YAML path corrected and the epoch-38 checkpoint was evaluated independently on the RDD2022 and citizen test splits. No training, export, or deployment occurred.

## 1. Root cause and fix

`data/yolo_citizen/data.yaml` contained `path: .`. Ultralytics interprets that value relative to the current working directory, so its test path resolved to `<repository>/images/test` instead of `data/yolo_citizen/images/test`.

The baseline YAML generation in `src/prepare.py` writes an absolute output path (`OUT.as_posix()`). The citizen generator now follows the same pattern: `_write_yolo_yaml()` resolves its root and writes `root.as_posix()`. The existing `data/yolo_citizen/data.yaml` was updated by changing only its `path` line to the absolute citizen dataset root. The split directories, images, labels, and annotations were not regenerated or rewritten.

The generator was exercised against a temporary dataset tree. Its train, validation, and test image/label paths all resolved under the temporary root. The corrected real YAML also passed `src.evaluate_dual.validate_test_split()` and Ultralytics `check_det_dataset()`, resolving to:

- `data/yolo_citizen/images/train`, `images/val`, `images/test`
- `data/yolo_citizen/labels/train`, `labels/val`, `labels/test`

## 2. Files changed

- `src/prepare_citizen.py` — write an absolute YAML dataset root.
- `data/yolo_citizen/data.yaml` — correct only its `path` value.
- `src/evaluate_dual.py` — record evaluation settings and exact image/instance counts; request confusion plots; omit the citizen global aggregate so only supported pothole metrics are presented. Absent citizen classes remain `null`.
- `results/dual_evaluation_yolo11n_epoch38_controlled_20261120_corrected_20261120.json` — new, exclusively created evaluation results.
- `results/dual_evaluation_yolo11n_epoch38_controlled_20261120_corrected_20261120_validation_runs/` — new RDD and citizen validation logs and plots, including confusion matrices.
- `docs/DUAL_TEST_EVALUATION_CORRECTION_REPORT.md` — this report.

The earlier dual-evaluation JSON, its audit report, and `results/yolo11n.json` were preserved.

## 3. Evaluator verification and procedure

The selected checkpoint is `runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/best.pt`. Its SHA-256 was verified before and after evaluation as:

`e8285d2f62bfafdbfff6f7aa4e77e1d8d92ac1ffece27852378ea5bb4aab1fbb`

The checkpoint loads as a four-class YOLO11n detector. Its embedded best validation metrics match epoch 38 in the training `results.csv`.

Command executed through `.venv\Scripts\python.exe`:

```powershell
.\.venv\Scripts\python.exe -m src.evaluate_dual --checkpoint runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/best.pt --rdd-yaml data/yolo/data.yaml --citizen-yaml data/yolo_citizen/data.yaml --output results/dual_evaluation_yolo11n_epoch38_controlled_20261120_corrected_20261120.json --imgsz 640 --batch 16
```

Each test split was validated separately. The recorded settings for both passes were:

| Setting | Value |
|---|---:|
| Split | `test` |
| Image size | 640 |
| Batch | 16 |
| Device | CUDA 0 (NVIDIA RTX 3050 Laptop GPU) |
| Confidence | 0.001 |
| IoU | 0.7 |
| Maximum detections | 300 |
| Workers | 2 |
| Augmentation | Off |
| Confusion plots | On |
| Prediction files | Not saved |

The two passes used the same checkpoint and settings. Neither test split was used in training, validation, threshold selection, or tuning. Evaluation was the final measurement only.

## 4. RDD2022 frozen test results

**Images:** 775  
**Annotated instances:** 736

| Metric | Result |
|---|---:|
| Precision | 0.536512 |
| Recall | 0.378483 |
| mAP@0.5 | 0.335544 |
| mAP@0.5:0.95 | 0.145603 |

| Class | Precision | Recall | AP@0.5 | AP@0.5:0.95 |
|---|---:|---:|---:|---:|
| Longitudinal crack | 0.262269 | 0.360000 | 0.238287 | 0.102766 |
| Transverse crack | 1.000000 | 0.000000 | 0.127418 | 0.038648 |
| Alligator crack | 0.504206 | 0.703349 | 0.615435 | 0.295266 |
| Pothole | 0.379573 | 0.450581 | 0.361035 | 0.145733 |

Confusion plots are in `results/dual_evaluation_yolo11n_epoch38_controlled_20261120_corrected_20261120_validation_runs/rdd2022/`, including `confusion_matrix.png` and `confusion_matrix_normalized.png`.

## 5. Citizen test results

**Images:** 99  
**Annotated instances:** 159 potholes, all class ID 3

Only the supported pothole metrics are reported. Classes 0–2 are unannotated in this citizen benchmark and remain unavailable (`null`). The citizen report does not contain a global four-class aggregate.

| Pothole metric | Result |
|---|---:|
| Precision | 0.600491 |
| Recall | 0.559748 |
| AP@0.5 | 0.530120 |
| AP@0.5:0.95 | 0.340808 |

The per-class results for longitudinal crack, transverse crack, and alligator crack are `null` for precision, recall, AP@0.5, and AP@0.5:0.95. Confusion plots are in `results/dual_evaluation_yolo11n_epoch38_controlled_20261120_corrected_20261120_validation_runs/citizen/`. Because the citizen ground truth labels potholes only, its confusion plot cannot measure recall or false positives for the three unannotated crack classes.

## 6. Comparison fairness and limitations

The preserved `results/yolo11n.json` reports baseline RDD metrics of precision 0.6640, recall 0.3293, mAP@0.5 0.3858, and mAP@0.5:0.95 0.1642. Against the corrected epoch-38 evaluation, the numerical deltas are:

| Metric | Baseline JSON | Epoch-38 checkpoint | Delta |
|---|---:|---:|---:|
| Precision | 0.664000 | 0.536512 | -0.127488 |
| Recall | 0.329300 | 0.378483 | +0.049183 |
| mAP@0.5 | 0.385800 | 0.335544 | -0.050256 |
| mAP@0.5:0.95 | 0.164200 | 0.145603 | -0.018597 |

**This comparison is provisional.** The existing baseline JSON does not record its dataset path, image size, batch, confidence, or IoU settings. Project recovery records identify it as the preserved RDD2022 benchmark, and the independent training audit records the epoch-38 dual evaluation at 640/16, but the baseline artifact itself is missing run provenance. Therefore these deltas should not be presented as a definitive controlled regression or improvement until the baseline evaluation settings are independently confirmed.

The citizen benchmark is a pothole-only test set. It does not support conclusions about crack classes or an overall four-class citizen score. No model or threshold was selected or tuned using these results.

## 7. Integrity checks

| Asset | Before/after result |
|---|---|
| RDD test images and labels | 775 image/label pairs; pre/post aggregate SHA-256 manifest unchanged: `620e41914a333f191a16d3da8fdaac625a463eeff34409224c4793459a43ca88`. The pre-evaluation file hashes also match `data/yolo_citizen/integrity_report.json`'s preserved baseline manifest. |
| Citizen test images and labels | 99 image/label pairs; pre/post aggregate SHA-256 manifest unchanged: `42b772c1cbbe1b422dbcd7f095208cb26045eda10a464c23c294046c6c6d5eb4`. |
| Epoch-38 checkpoint | SHA-256 unchanged: `e8285d2f62bfafdbfff6f7aa4e77e1d8d92ac1ffece27852378ea5bb4aab1fbb`. |
| Production ONNX | SHA-256 unchanged: `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9`. |
| Existing baseline and prior dual JSON | Checksums were captured before evaluation and matched afterward; neither was overwritten. |

No training, ONNX export, inference integration, or deployment occurred. The only dataset-side change was the citizen YAML path metadata; image/label split contents remained unchanged.

## 8. Recommendation

Keep the production ONNX model in service pending product review. Treat the RDD baseline delta as provisional until baseline evaluation provenance is recovered. The epoch-38 checkpoint demonstrates measurable pothole performance on the citizen test, but that benchmark does not cover crack classes and does not justify deployment by itself.
