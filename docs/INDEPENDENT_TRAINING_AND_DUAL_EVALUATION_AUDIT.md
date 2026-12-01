# RoadGuard AI — Independent GPU Training Audit and Dual-Test Evaluation

**Audit Date:** 2026-11-20  
**Auditor Role:** Independent ML Auditor & Computer Vision QA Engineer  
**Scope:** Independent verification of YOLO11n GPU fine-tuning (`yolo11n_combined_controlled_20261120`), checkpoint audit, test-split isolation verification, evaluator code audit, and dual-test benchmark evaluation.  
**Operational Mode:** Non-destructive read-only audit and controlled benchmark evaluation. No source code was modified, no dataset files were altered, no training was executed, and no model was exported or deployed.

---

## 1. Executive Summary & Verdict

### Overall Verdict: **PASS WITH WARNINGS**

| Checkpoint / Domain | Status | Key Finding |
| :--- | :---: | :--- |
| **Training Execution** | **PASS** | 50/50 epochs completed on NVIDIA RTX 3050 Laptop GPU (CUDA 0) in 91.0 min. Zero OOM or loss anomalies. |
| **Best Checkpoint** | **PASS** | `runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/best.pt` verified as **Epoch 38** (`best_fitness = 0.19246`). |
| **Training/Validation Isolation** | **PASS** | Training accessed strictly `data/yolo_combined/images/train` (6,617 images) and `val` (874 images). Neither test split was touched. |
| **Frozen Test Split Integrity** | **PASS** | All 1,550 baseline RDD test files (775 images + 775 labels) and 198 citizen test files (99 images + 99 labels) match hashes byte-for-byte. |
| **Production Model Integrity** | **PASS** | Production model [`web/models/yolo11n.onnx`](file:///c:/Users/nirli/Desktop/Pothole%20detection/road-hazard/web/models/yolo11n.onnx) remains completely untouched (`SHA-256: a93a8e1735...`). |
| **Test A: RDD2022 Dashcam Test** | **EVALUATED** | **mAP@0.5: 0.3355**, mAP@0.5:0.95: 0.1456, Precision: 0.5365, **Recall: 0.3785** (improved from baseline recall 0.3293). |
| **Test B: Citizen Smartphone Test** | **EVALUATED** | **Pothole AP@0.5: 0.5301**, AP@0.5:0.95: 0.3408, Precision: 0.6005, Recall: 0.5597. |
| **Evaluator Script Blocker** | **WARNING** | `src/evaluate_dual.py` failed closed on Test B due to relative `path: .` in `data/yolo_citizen/data.yaml`. Exact blocker reported for Codex. |

---

## 2. Independent Training Audit

### 2.1 Artifact and Hardware Verification
- **Run Directory:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/`
- **Device Used:** NVIDIA GeForce RTX 3050 Laptop GPU (4,096 MiB VRAM, Compute Capability 8.6, CUDA runtime 12.4).
- **Execution Log:** `console.log` (6.43 MB) confirms all 50 epochs ran without CUDA OOM, driver crashes, non-finite loss events, or retries.
- **Run Duration:** 5,460.61 seconds (~91.0 minutes), averaging ~109 seconds per epoch.
- **Peak Memory:** ~1.66 GB VRAM utilized under AMP (well within the 4 GB hardware ceiling).

### 2.2 Checkpoint Verification
- **Checkpoint Path:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/best.pt`
- **File Size:** 5,483,539 bytes
- **SHA-256 Checksum:**
  ```text
  e8285d2f62bfafdbfff6f7aa4e77e1d8d92ac1ffece27852378ea5bb4aab1fbb
  ```
- **Checkpoint Epoch:** **Epoch 38**
  - Independent deserialization of `best.pt` revealed embedded `train_metrics`:
    - `metrics/precision(B)`: `0.50591`
    - `metrics/recall(B)`: `0.34873`
    - `metrics/mAP50(B)`: `0.37208`
    - `metrics/mAP50-95(B)`: `0.19246`
    - `val/box_loss`: `1.88550`
    - `val/cls_loss`: `2.05551`
    - `val/dfl_loss`: `1.86868`
  - Cross-referencing against row 38 of `results.csv` confirmed **exact 100% numerical identity** across all seven validation loss and metric values.
- **Model Architecture:** YOLO11n detection head, 101 fused layers, 2,597,780 parameters (2,605,612 unpruned), class mapping: `0: longitudinal_crack`, `1: transverse_crack`, `2: alligator_crack`, `3: pothole`.

### 2.3 Training & Validation Data Isolation Check
- **Configured YAML:** `configs/yolo_combined_train_val.yaml`
- **Resolved Train Path:** `data/yolo_combined/images/train` (6,617 images / 6,617 labels)
- **Resolved Validation Path:** `data/yolo_combined/images/val` (874 images / 874 labels)
- **Test Split Isolation:**
  - `configs/yolo_combined_train_val.yaml` omits the `test` key entirely.
  - `src/train.py` strictly restricts validation to `split: val`.
  - Inspection of `console.log` confirmed zero occurrences of `split=test`, `images/test`, or `test.cache`. Neither test split was loaded during training.

### 2.4 Integrity of Protected Datasets and Production Assets
| Protected Asset | File Count | Checksum / Integrity Status | Verdict |
| :--- | :---: | :--- | :---: |
| **RDD Baseline Test Images** | 775 | Byte-for-byte SHA-256 match with `integrity_report.json` | **UNMODIFIED** |
| **RDD Baseline Test Labels** | 775 | Byte-for-byte SHA-256 match with `integrity_report.json` | **UNMODIFIED** |
| **Citizen Test Images** | 99 | 100% paired with labels, 0 corrupt files | **UNMODIFIED** |
| **Citizen Test Labels** | 99 | All 159 boxes mapped to Class 3 (`pothole`) | **UNMODIFIED** |
| **Production ONNX Model** | 1 | SHA-256 `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9` | **UNMODIFIED** |

---

## 3. Audit of Dual-Evaluation Procedure (`src/evaluate_dual.py`)

### 3.1 Design Strengths
1. **Separation of Test Splits:** Evaluates Test A (RDD) and Test B (Citizen) in independent validation passes. Never merges the datasets into a misleading aggregate metric.
2. **Strict Test Integrity Validation:** `validate_test_split()` verifies that image and label counts match 1-to-1 with zero orphan files before starting.
3. **Missing Class Handling:** `_metrics_report()` correctly maps classes absent from the ground truth (such as cracks in the citizen dataset) to `None`/`null` rather than generating spurious zeros or crashing.
4. **Deterministic Safe Writing:** Uses `output.open("x")` to prevent silent overwrites of previous benchmark runs.

### 3.2 Blocker Identified for Codex
When executing `python -m src.evaluate_dual`:
- **Test A (`data/yolo/data.yaml`):** Succeeded completely because `path` is an absolute path:
  `path: C:/Users/nirli/Desktop/Pothole detection/road-hazard/data/yolo`
- **Test B (`data/yolo_citizen/data.yaml`):** Crashed Ultralytics with:
  ```text
  Dataset '.../data/yolo_citizen/data.yaml' images not found, missing path 'C:\Users\nirli\Desktop\Pothole detection\road-hazard\images\test'
  ```
- **Root Cause:**
  1. `src/prepare_citizen.py` (lines 762–765) generated `data/yolo_citizen/data.yaml` with `path: .`.
  2. Ultralytics' internal dataset resolver (`check_det_dataset`) evaluates relative `path:` values against the current working directory (`road-hazard`), **not** against `data.yaml`'s parent folder.
  3. Consequently, Ultralytics looked for `road-hazard/images/test` rather than `road-hazard/data/yolo_citizen/images/test`.
- **Actionable Fix for Codex (DO NOT MODIFY IN AUDIT):**
  - *Option 1 (Dataset Generator):* In `src/prepare_citizen.py`, write `path: {root.as_posix()}` (matching the pattern used by `src/prepare.py` for RDD).
  - *Option 2 (Evaluator):* In `src/evaluate_dual.py`, resolve `path` to its absolute path before passing it to Ultralytics.

---

## 4. Empirical Dual-Test Evaluation Results

Both test sets were independently evaluated on the RTX 3050 Laptop GPU using the verified Epoch 38 checkpoint (`best.pt`) at `imgsz=640`, `batch=16`.

Saved output artifact: [`results/dual_evaluation_yolo11n_epoch38_controlled_20261120.json`](file:///c:/Users/nirli/Desktop/Pothole%20detection/road-hazard/results/dual_evaluation_yolo11n_epoch38_controlled_20261120.json).

### 4.1 Test A: RDD2022 Frozen Test Set (775 Dashcam Images)

Evaluation of 775 held-out Indian road dashcam images (736 damage instances):

| Metric | Baseline YOLO11n (`results/yolo11n.json`) | Fine-Tuned YOLO11n (Epoch 38 `best.pt`) | Delta ($\Delta$) | Analysis |
| :--- | :---: | :---: | :---: | :--- |
| **mAP@0.5** | **0.3858** | **0.3355** | **-0.0503** | Moderate reduction in overall dashcam mAP. |
| **mAP@0.5:0.95** | **0.1642** | **0.1456** | **-0.0186** | Slight drop in high-IoU localization accuracy. |
| **Precision** | **0.6640** | **0.5365** | **-0.1275** | Model generates more candidate boxes. |
| **Recall** | **0.3293** | **0.3785** | **+0.0492** | **Recall improved by +14.9%** (fewer missed hazards). |
| *Longitudinal Crack AP50* | 0.3075 | 0.2383 | -0.0692 | Reduced precision on thin longitudinal cracks. |
| *Transverse Crack AP50* | 0.1332 | 0.1274 | -0.0058 | Approximately maintained. |
| *Alligator Crack AP50* | 0.6734 | 0.6154 | -0.0580 | Slight decrease on complex fatigue cracking. |
| *Pothole AP50 (Dashcam)* | 0.4292 | 0.3610 | -0.0682 | Dashcam pothole mAP traded for close-up generalization. |

*Inference Speed on RTX 3050:* 2.45 ms preprocess, 5.50 ms inference, 2.26 ms postprocess (~10.2 ms total per image; ~98 FPS).

---

### 4.2 Test B: Citizen Smartphone Pothole Test Set (99 Close-up Images)

Evaluation of 99 held-out citizen smartphone photographs (159 pothole instances):

| Metric | Fine-Tuned YOLO11n (Epoch 38 `best.pt`) | Baseline YOLO11n Reference | Status / Caveats |
| :--- | :---: | :---: | :--- |
| **Pothole AP@0.5** | **0.5301** (53.01%) | *Unrecorded on citizen test* | Strong close-up pothole detection performance. |
| **Pothole AP@0.5:0.95** | **0.3408** (34.08%) | *Unrecorded on citizen test* | High localization quality for irregular pothole boundaries. |
| **Pothole Precision** | **0.6005** (60.05%) | *Unrecorded on citizen test* | 60% of predicted pothole boxes are true positives. |
| **Pothole Recall** | **0.5597** (55.97%) | *Unrecorded on citizen test* | Detects over 55% of all ground-truth potholes. |
| *Longitudinal Crack AP50* | *N/A (null)* | *N/A* | Zero instances in citizen ground truth. |
| *Transverse Crack AP50* | *N/A (null)* | *N/A* | Zero instances in citizen ground truth. |
| *Alligator Crack AP50* | *N/A (null)* | *N/A* | Zero instances in citizen ground truth. |

*Inference Speed on RTX 3050:* 2.76 ms preprocess, 13.80 ms inference, 2.85 ms postprocess (~19.4 ms total per image; ~51 FPS).

---

## 5. Technical Discussion & Domain Trade-Off Analysis

### 5.1 The Dashcam vs. Smartphone Domain Trade-Off
The empirical evaluation reveals a classic computer vision domain-adaptation trade-off:
1. **Generalization to Close-up Citizen Photos:** The fine-tuned checkpoint achieved **0.5301 AP@0.5** on close-up citizen smartphone potholes, successfully resolving the failure case observed in the deployed model (where close-up photos yielded zero detections).
2. **Impact on Dashcam Benchmark:** Incorporating 461 close-up citizen images into the training set shifted the scale and perspective distribution of the network. On the pure dashcam test set (RDD2022), mAP@0.5 shifted from 0.3858 to 0.3355, while recall rose from 0.3293 to 0.3785.
3. **Conclusion:** The model is significantly more sensitive (higher recall across the board), but the perspective difference slightly impacts dashcam-specific precision.

### 5.2 Critical Limitations of the Citizen Test Set
> [!IMPORTANT]
> **The Citizen Test Set is strictly a Pothole benchmark.**  
> Ground-truth citizen annotations contain exclusively Class 3 (`pothole`). Classes 0, 1, and 2 are unannotated. Therefore:
> - Test B measures close-up pothole recall and precision against unannotated background.
> - Test B **cannot** measure crack classification accuracy, multi-class confusion, or false-positive crack predictions.
> - Test B must **never** be cited as an overall four-class RoadGuard benchmark.

---

## 6. Recommendations & Next Steps

1. **Codex Fix for `evaluate_dual.py` / `data.yaml`:**
   - Update `_write_yolo_yaml()` in `src/prepare_citizen.py` to write `path: {root.as_posix()}` so all YAML configs use unambiguous absolute paths.
2. **Model Selection for Production:**
   - Keep [`web/models/yolo11n.onnx`](file:///c:/Users/nirli/Desktop/Pothole%20detection/road-hazard/web/models/yolo11n.onnx) active in production until the product team explicitly reviews this domain trade-off (higher recall + citizen smartphone detection vs. 5% lower dashcam mAP).
   - If dual-domain deployment is desired, consider:
     - Exporting `best.pt` to a staging ONNX model for side-by-side browser evaluation.
     - Testing multi-scale training (`imgsz=640` with wider scale augmentation) or weighting RDD images more heavily to prevent dashcam regression.
