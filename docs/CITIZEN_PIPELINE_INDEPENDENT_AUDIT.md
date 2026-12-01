# RoadGuard AI — Independent Citizen Pipeline Code Audit

**Audit Date:** 2026-11-20  
**Auditor:** Senior Python QA Engineer & Computer Vision Dataset Pipeline Auditor  
**Scope of Audit:** Independent inspection of Codex's implementation:
- `src/prepare_citizen.py` (907 lines)
- `src/evaluate_dual.py` (226 lines)
- `tests/test_prepare_citizen.py` (399 lines, 21 passing test cases)

---

## 1. Executive Summary & Verdict

### **OVERALL VERDICT: PASS WITH ISSUES**

The pipeline implementation exhibits high software engineering quality: comprehensive input validation, zero-silent-repair policy, robust path-traversal guards, atomic directory staging with automatic rollback, and strict protection of baseline files.

However, **one major architectural discrepancy and one CLI usability constraint were identified**:
1. **Major Finding — Test Set Mixing in `yolo_combined`:** `src/prepare_citizen.py` copies citizen test images into `yolo_combined/images/test` and `labels/test` alongside the baseline RDD2022 test images. While the original `data/yolo/` directory remains strictly untouched, `yolo_combined/data.yaml` defines a **mixed test split** rather than pointing exclusively to the pure 775-image RDD2022 dashcam benchmark.
2. **Minor Finding — Rigid `--yolo-classes` Cardinality:** `--yolo-classes` strictly requires mapping all 4 taxonomy classes exactly once. Single-class YOLO datasets (e.g. Mendeley TXT files containing only class `0 = pothole`) require passing dummy mappings for unused classes (e.g. `--yolo-classes pothole,longitudinal_crack,transverse_crack,alligator_crack`) rather than accepting a subset mapping.

---

## 2. Verification of Critical Requirements

### Requirement 1: Source Class Mapping
* **YOLO TXT Mapping:**
  * Controlled via `_parse_yolo_class_order()` (`src/prepare_citizen.py:244-254`).
  * Explicit mapping is required; omitting `--yolo-classes` when `--format yolo` is specified immediately raises `PipelineError("YOLO TXT input requires --yolo-classes with the four class names in file ID order.")`.
  * **Zero silent remapping to longitudinal crack:** A dataset with class `0` will not default to `0: longitudinal_crack`. Passing `--yolo-classes pothole,...` correctly maps source class `0` to target class `3`.
* **VOC XML Mapping:**
  * Supported labels: `longitudinal_crack`, `transverse_crack`, `alligator_crack`, `pothole`, and RDD codes `D00`, `D10`, `D20`, `D40` (case-insensitive).
  * Typos (such as `'o'` in Mendeley's `Pothole-487.xml`) raise `ValueError("unsupported class label: 'o'")` and are safely quarantined into `quarantine.csv` rather than misclassified.
* **COCO JSON Mapping:**
  * Resolves `categories` by `name` via `_class_id()`. Unrecognized category IDs are flagged, and annotations referencing them trigger per-image quarantine.

### Requirement 2: Strict Annotation Validation (Zero Silent Repair)
* **Out-of-Bounds & Non-Finite Coordinates:**
  * `_yolo_line()` (`lines 123-140`) verifies that coordinates are finite numbers and that $c_x \pm w/2 \in [0, 1]$ and $c_y \pm h/2 \in [0, 1]$.
  * `_xyxy_line()` (`lines 143-154`) verifies $0 \le x_1 < x_2 \le W$ and $0 \le y_1 < y_2 \le H$.
  * **No Clamping:** Coordinates are **never** clamped with `min/max` or clipped. Any coordinate violation raises `ValueError` and sends the file to `quarantine.csv`.
* **Verification on Mendeley Defects:**
  * The 4 corrupted Mendeley files (`Pothole-261`, `Pothole-262`, `Pothole-268`, `Pothole-271`) containing $c_x > 1.0$ (up to $6.33$) trigger `ValueError("box is outside image bounds")` in YOLO mode and `ValueError("box is degenerate or outside image bounds")` in VOC mode. They are reliably quarantined.
* **Corrupt & Missing Files:**
  * Missing image or missing label raises `ValueError` (quarantined).
  * Truncated/corrupt images fail `PIL.Image.verify()` and `decoded.load()` and are quarantined.
  * Safety limits enforced: `MAX_IMAGE_BYTES = 50 MB`, `MAX_IMAGE_PIXELS = 40,000,000 px`.

### Requirement 3: Duplicate & Split Safety
* **Exact Duplicate Exclusion (SHA-256):**
  * Evaluated against both the local RDD image index (`rdd_hashes`) and internal citizen ingestions (`seen_source_hash`).
  * Exact duplicates are quarantined with descriptive reasons (`"exact duplicate of RDD2022 image: ..."` or `"exact duplicate of citizen image: ..."`).
* **Perceptual Near-Duplicates & EXIF Candidates:**
  * Perceptual similarity is computed via 64-bit DCT perceptual hash (`perceptual_hash()` using OpenCV/NumPy) indexed in a `BKTree` metric tree.
  * Near-duplicates ($\text{Hamming distance} \le 8$) and spatio-temporal matches ($\le 100\text{m}, \le 1\text{h}$) are exported to `duplicate_review.csv` with the explicit note:  
    `"Visual similarity is not proof of a shared incident; no automatic merge or discard."`
  * They are **not** automatically merged into clusters, satisfying the requirement to treat them as review candidates.
* **Incident Clustering & Deterministic Splitting:**
  * Clusters are constructed strictly from explicit manifest IDs (`incident:<hash>`).
  * If an image lacks an `incident_id`, it defaults to a singleton cluster (`image:<filename>`).
  * `_assign_splits()` uses a deterministic greedy bin-packing algorithm ordered by cluster size and stable cluster hash (`lines 505-523`).
  * **Zero Cross-Split Leakage:** All images sharing an `incident_id` are placed in the same split. Verified in `test_only_explicit_incident_ids_cluster_and_splits_never_leak`.

### Requirement 4: Dataset Isolation & Frozen Test Integrity
* **Protection of Baseline (`data/yolo/`):**
  * Baseline data is treated as read-only. `_validate_baseline()` records SHA-256 checksums of all baseline test files before processing, and `_test_checksums_from_dataset()` verifies that checksums match after processing.
  * Output paths inside any source or baseline root are rejected (`_path_is_within`).
  * Outputs are assembled in a temporary directory (`tempfile.mkdtemp(prefix=".rc-")`) and moved via atomic `os.replace`.
* **Major Discrepancy — Test Split Dilution in `yolo_combined`:**
  * In lines 801–813 of `src/prepare_citizen.py`, when iterating over `assigned.items()`:
    ```python
    for split, members in assigned.items(): # split is "train", "val", "test"
        ...
        combined_image_dir = stage_combined / "images" / split
        shutil.copy2(citizen_image, combined_image_dir / record.filename)
    ```
  * When `split == "test"`, citizen test images are copied directly into `yolo_combined/images/test`.
  * `yolo_combined/data.yaml` points `test: images/test`.
  * Consequently, `yolo_combined`'s test split is a **hybrid set (775 RDD images + citizen test images)**, rather than preserving the frozen 775 RDD2022 benchmark in isolation.
  * *Impact:* Evaluating a model on `yolo_combined/data.yaml` measures mixed performance rather than pure dashcam regression. Pure dashcam evaluation must point explicitly to `data/yolo/data.yaml`.

### Requirement 5: Dual Evaluation Architecture (`src/evaluate_dual.py`)
* **Independent Evaluation:**
  * Runs two separate `model.val()` passes: one on `--rdd-yaml`, one on `--citizen-yaml`.
  * Flags: `split="test"`, `plots=False`, `save=False`. Does not call `.train()` or modify weights.
* **Per-Class Metrics & Absent Classes:**
  * Generates per-class Precision, Recall, `AP50`, and `AP50_95`.
  * When a class is absent from the test set (e.g., cracks in a pure pothole dataset), the metrics are populated as `null` (`None`) rather than defaulting to `0.0`, preventing false metric degradation.
* **Safety & Output:**
  * Writes to `results/dual_evaluation_<checkpoint>.json`.
  * Enforces exclusive file creation (`open(..., "x")`) to prevent accidental overwrites.
  * Verifies checkpoint and dataset YAML class order against `CLASSES`.

---

## 3. Test Suite Verification

Pytest execution output:
```powershell
cd road-hazard; python -m pytest tests/test_prepare.py tests/test_prepare_citizen.py -q
.....................                                                    [100%]
21 passed in 3.27s
```

All 21 unit and integration tests in `tests/test_prepare_citizen.py` passed cleanly:
* VOC, COCO, and YOLO ingestion and remapping verified.
* EXIF datetime extraction and coordinate calculation verified.
* Zero clamping and strict quarantine verified.
* Exact duplicate rejection (RDD and internal) verified.
* Namespace collision prevention verified.
* BKTree perceptual similarity candidate generation verified.
* Dual evaluator independent passes, metric reporting, and missing-class handling verified.

---

## 4. Identified Issues & Recommendations

### Issue 1 (High Priority): Combined Test Set Contamination
* **Description:** Citizen test images are added to `yolo_combined/images/test`.
* **Risk:** Running `python -m src.train` with `data/yolo_combined/data.yaml` will evaluate the checkpoint on a mixed test set, confounding dashcam regression analysis.
* **Remediation Recommendation:** In `src/prepare_citizen.py`, when assembling `stage_combined`, only populate `train` and `val` with citizen images. Leave `stage_combined/images/test` and `labels/test` strictly identical to the frozen baseline, OR configure `src/train.py` to point to `data/yolo/data.yaml` for dashcam testing and `data/yolo_citizen/data.yaml` for citizen testing.

### Issue 2 (Low Priority): Rigid Single-Class YOLO Ingestion
* **Description:** `--yolo-classes` validates `len(mapped) == 4 and set(mapped) == {0, 1, 2, 3}`.
* **Risk:** For single-class YOLO datasets (like Mendeley with only class 0 = pothole), passing `--yolo-classes pothole` fails with a CLI error.
* **Workaround for Mendeley:** Pass `--yolo-classes pothole,longitudinal_crack,transverse_crack,alligator_crack` so index 0 maps to `pothole` (class 3) and indices 1–3 are assigned unused dummy slots.
* **Remediation Recommendation:** Allow `--yolo-classes` to accept fewer than 4 classes if higher class IDs do not appear in the label files.

---

## 5. Audit Conclusion

The implementation is verified as **safe and functional** for initial staging. It enforces strict data sanitization, cryptographic duplicate rejection, and non-destructive output handling. Once the dataset owner applies the recommended workaround for `--yolo-classes` and accounts for the mixed test split in `yolo_combined`, the pipeline is ready for dataset processing.
