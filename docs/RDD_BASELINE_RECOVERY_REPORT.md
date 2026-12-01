# RDD2022 India Baseline Recovery Report

**Recovery date:** 2026-11-20  
**Repository:** `road-hazard`  
**Scope:** Restore the sanctioned India archive and regenerate `data/yolo/`. No model training, checkpoint evaluation, inference changes, or Mendeley staging changes were made.

## Commands and configuration

The existing scripts were inspected before execution. `src/download.py` downloads only the stored `RDD2022/India.zip` member from Figshare into `data/raw/RDD2022/India.zip`, resumes by appending to a partial file, and checks the downloaded member's CRC-32 against the archive directory record. `src/prepare.py` extracts to `data/raw/India/` and writes `data/yolo/`.

Before running either command, `data/`, `data/raw/India/`, `data/raw/RDD2022/India.zip`, and `data/yolo/` were absent. This avoided invoking the preparer's `shutil.rmtree(data/yolo)` branch on an existing dataset.

```powershell
python -m src.download
python -m src.prepare
```

Preparation settings read from `src/prepare.py`:

| Setting | Actual configuration |
|---|---|
| Source archive | `data/raw/RDD2022/India.zip` |
| Extraction directory | `data/raw/India/` |
| Output directory | `data/yolo/` |
| Split seed | `42` |
| Consecutive-image block size | `25` |
| Split method | Shuffle blocks, then 80/10/10 train/validation/test |
| Class order | `0 D00 longitudinal_crack`, `1 D10 transverse_crack`, `2 D20 alligator_crack`, `3 D40 pothole` |

The downloader initially could not import `remotezip`; the already-declared `remotezip` requirement was installed into the active Python environment (`remotezip 0.12.6`, no repository dependency file changed). The first download attempt then failed DNS resolution inside the sandbox. The same sanctioned command succeeded outside the network-restricted sandbox.

## Download integrity

| Check | Result |
|---|---|
| Archive path | `data/raw/RDD2022/India.zip` |
| Downloaded size | 526,709,145 bytes |
| Downloader CRC-32 check | Passed (`src.download` printed `CRC verified`) |
| Independently computed CRC-32 | `f186f6f8` |
| SHA-256 | `28eab0aa85638855e1907e63b175be2305a0accd018c54603037d3fb8cab963a` |
| ZIP member integrity (`ZipFile.testzip()`) | Passed; returned no bad member |
| ZIP member count | 17,377 |

The existing source archive was 526,709,145 bytes and passed both the sanctioned Figshare-member CRC check and a local full ZIP member test before preparation.

## Generated dataset measurements

The preparer reported 7,706 images, 7,706 annotations, and 7,706 paired source stems. Generated split counts:

| Split | Images | Label files | Empty labels | D00 / class 0 | D10 / class 1 | D20 / class 2 | D40 / class 3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train | 6,156 | 6,156 | 3,592 | 1,235 | 57 | 1,591 | 2,490 |
| Validation | 775 | 775 | 442 | 145 | 3 | 221 | 353 |
| Test | **775** | **775** | 449 | 175 | 8 | 209 | 344 |
| **Total** | **7,706** | **7,706** | **4,483** | **1,555** | **68** | **2,021** | **3,187** |

The generated test split contains the expected 775 images. Re-running the existing `block_split()` function over the extracted source stems reproduced the generated membership exactly: train 6,156, validation 775, test 775. The source image bytes were compared with each generated image by stem; all 7,706 matched, with zero mismatches.

The preparer also reported these raw annotation names, which include classes intentionally excluded from the four-class taxonomy:

| Raw XML code | Occurrences | Handling |
|---|---:|---|
| D00 | 1,555 | Kept as class 0, longitudinal crack |
| D10 | 68 | Kept as class 1, transverse crack |
| D20 | 2,021 | Kept as class 2, alligator crack |
| D40 | 3,187 | Kept as class 3, pothole |
| D44 | 1,062 | Excluded by the existing four-class mapping |
| D43 | 57 | Excluded by the existing four-class mapping |
| D11 | 45 | Excluded by the existing four-class mapping |
| D01 | 179 | Excluded by the existing four-class mapping |
| D50 | 28 | Excluded by the existing four-class mapping |
| D0w0 | 1 | Excluded as an unrecognized source code |

The resulting labels contain 6,831 boxes, all with class IDs in `0–3`. Every label row has five fields, finite normalized coordinates, and positive width and height. One serialization caveat was found: **118 boxes** have an edge extending outside `[0,1]` by at most **0.0000005** when the six-decimal YOLO values are decoded. The scalar center/size values themselves remain within `[0,1]`. This is consistent with six-decimal rounding at image borders; the sanctioned output was left unchanged and the caveat is recorded rather than repaired.

## YAML and pairing checks

`data/yolo/data.yaml` resolves to the generated dataset root and declares:

```yaml
train: images/train
val: images/val
test: images/test
names:
  0: longitudinal_crack
  1: transverse_crack
  2: alligator_crack
  3: pothole
```

All three resolved split directories exist. For every split, image and label file counts match and their filename stems are paired exactly. The combined test image-and-label inventory contains 1,550 files (775 pairs); its deterministic checksum manifest, hashing each relative path and file SHA-256 in sorted order, is:

`35ade64fc4c06c259e632d74dffa539d3b06f627ad47cd39b983ed2a5662e038`

## Comparison with preserved baseline records

- `docs/BASELINE_DATA_RECOVERY_AUDIT.md` identifies 7,706 India training images and a recoverable 775-image test split. Both counts match the regenerated dataset.
- `results/yolo11n.json` preserves mAP@0.5 **0.3858**, mAP@0.5:0.95 **0.1642**, and per-class AP@0.5 values: longitudinal **0.3075**, transverse **0.1332**, alligator **0.6734**, pothole **0.4292**. These were read from the existing results file, not recalculated.
- `results/yolo11n_final_epoch.json` preserves mAP@0.5 **0.3919** and mAP@0.5:0.95 **0.1670**. These were also not recalculated.
- README's rounded values agree with the preserved result files. No checkpoint evaluation or training was run during this recovery.

## Verification commands and outcome

```powershell
python -m src.download
python -m src.prepare
python -m pytest tests/test_prepare.py -q
```

`tests/test_prepare.py`: **2 passed**. In addition, the archive ZIP test, YAML/split resolution, image-label pairing, class ID and coordinate inspection, deterministic split membership comparison, and all source-to-output image byte comparisons passed, subject to the 118 six-decimal edge-rounding cases above.

The original Mendeley archive and its staging tree were not modified. No training scripts, checkpoints, ONNX files, or inference code were changed.
