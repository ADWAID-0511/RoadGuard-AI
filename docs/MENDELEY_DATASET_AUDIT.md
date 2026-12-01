# RoadGuard AI — Mendeley Dataset Inspection Audit

**Audit Date:** 2026-11-20  
**Auditor Role:** Senior Computer Vision Dataset Auditor & QA Engineer  
**Dataset Name:** An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications  
**Source:** Mendeley Data, V1 (DOI: [10.17632/tp95cdvgm8.1](https://doi.org/10.17632/tp95cdvgm8.1))  
**Associated Publication:** *Data in Brief*, Elsevier (Dib, Sirlantzis, & Howells, University of Kent)  
**License:** Creative Commons Attribution 4.0 International (CC BY 4.0)  
**Archive File Location:** `C:\Users\nirli\Downloads\An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications.zip`  
**Archive Size:** 581,276,409 bytes (~554.3 MiB / ~581.3 MB)  

---

## 1. Executive Verdict

### **VERDICT: SUITABLE WITH LIMITATIONS & MANDATORY PRE-PROCESSING**

The Mendeley dataset provides high-value visual representations of **close-up, handheld smartphone-captured, and water-filled potholes** with substantial bounding-box coverage (23.6% of instances occupy $>20\%$ of the image frame, up to 84.3% area). This directly addresses RoadGuard AI's primary failure mode (receptive-field and reflection scale mismatch on citizen smartphone photos).

However, **it cannot be ingested directly into the RoadGuard AI training pipeline without strict pre-processing and data-cleaning safeguards**:
1. **Critical Label Inversion Risk:** All YOLO TXT labels use class index `0`. In RoadGuard AI, `0` is `longitudinal_crack` and `3` is `pothole`. Ingesting raw TXT files would corrupt model weights by mislabeling all potholes as cracks.
2. **Duplicate Image Redundancy & Annotation Inconsistency:** 50 images (7.0% of the dataset) are exact byte-for-byte SHA-256 duplicates of other images, and in all 36 duplicate groups, human annotators applied conflicting, inconsistent bounding boxes.
3. **Corrupted Bounding Boxes:** 4 image files contain normalized coordinates $> 1.0$ (up to $c_x = 6.33$), which would cause training instability or NaN loss in YOLO.
4. **Typo in XML Annotations:** 1 annotation in `Pothole-487.xml` is labeled with class `'o'` instead of `'pothole'`.
5. **Stripped EXIF Metadata:** 0% of images contain GPS or capture timestamps, necessitating perceptual visual clustering for anti-leakage splitting.
6. **Zero Negative (Clean Road) Samples:** 100% of images contain at least one pothole; negative background balance must be provided by RDD2022.

---

## 2. Dataset Structure & Physical Inventory

* **Total Zip Entries:** 2,143 entries.
* **Internal Folder Hierarchy:**
  ```
  An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications/
  ├── IMG/                 713 JPEG images (.jpg)
  ├── XML/                 713 Pascal VOC XML annotation files (.xml)
  ├── TXT/                 713 YOLO-format label files (.txt)
  ├── Potholes.zip         Compressed sub-archive (290,505,592 bytes) mirroring IMG, XML, TXT
  ├── Dashcam-Front.mp4    Front-facing car dashcam benchmark video (96,383,988 bytes)
  ├── Dashcam-Rear.mp4     Rear-facing car dashcam benchmark video (93,494,153 bytes)
  └── ReadMe.txt           Dataset documentation and manifest note (756 bytes)
  ```
* **Pairing Completeness:**
  * Exactly 713 stems named `Pothole-001` through `Pothole-713`.
  * Every image in `IMG/` has a matching `.xml` in `XML/` and `.txt` in `TXT/` (symmetric difference = $\emptyset$).

---

## 3. Image Characteristics & Quality Analysis

| Metric | Measured Value | Notes & QA Implications |
| :--- | :--- | :--- |
| **Total Images** | **713** | Stems `Pothole-001` to `Pothole-713` |
| **Unique Images (SHA-256)** | **663** | **50 redundant duplicate images** across 36 duplicate sets |
| **Image Format** | 100% JPEG (`.jpg`) | All 3-channel RGB (`modes = {'RGB': 713}`) |
| **Corrupt Files** | **0** | Verified via `PIL.Image.verify()` |
| **Distinct Resolutions** | 67 distinct sizes | Downsampled from original camera captures |
| **Top Image Sizes ($W \times H$)** | $549 \times 412$ (151 imgs)<br>$392 \times 806$ (131 imgs)<br>$618 \times 412$ (59 imgs)<br>$454 \times 605$ (57 imgs)<br>$605 \times 454$ (57 imgs)<br>$806 \times 412$ (42 imgs) | Significant presence of vertical/portrait captures ($392 \times 806$ and $454 \times 605$) representing handheld phone usage |
| **Aspect Ratio Distribution** | $1.33$ (4:3 landscape): 211 imgs<br>$0.49$ (9:16 portrait): 131 imgs<br>$1.50$ (3:2 landscape): 100 imgs<br>$0.75$ (3:4 portrait): 91 imgs<br>$1.96$ (16:9 landscape): 42 imgs | High aspect ratio diversity; lettersized padding to $640 \times 640$ is required |
| **EXIF Metadata** | **2 / 713** have EXIF tags | **0 images have GPS coordinates**<br>**0 images have capture timestamps** |

---

## 4. Annotation Analysis & Class Breakdown

### Annotation Inventory
* **Total Bounding Boxes:** **1,157 instances** across 713 files.
* **Density:** Mean: $1.62\text{ boxes/image}$, Median: $1\text{ box}$, Min: $1\text{ box}$, Max: $16\text{ boxes/image}$.
* **Images with Zero Hazards (Clean Road):** **0 images (0.0%)**. Every image is a positive sample.

### Class Label Distribution

| Annotation Format | Label Found | Box Count | Percentage | RoadGuard AI Target Mapping |
| :--- | :---: | :---: | :---: | :--- |
| **Pascal VOC (`XML/`)** | `pothole` | 1,156 | 99.91% | `3: pothole` (`D40`) |
| **Pascal VOC (`XML/`)** | `o` | 1 | 0.09% | `3: pothole` (Annotator typo in `Pothole-487.xml`) |
| **YOLO TXT (`TXT/`)** | `0` | 1,157 | 100.00% | **MUST REMAP to `3`** (In RoadGuard, `0` is `longitudinal_crack`) |

### Water-Filled vs. Dry Distinguishability
* **Label Granularity:** **Undifferentiated in Annotations.**  
  Neither the XML files nor the TXT files contain sub-class tags for `water_filled` vs `dry`. All annotations are uniformly categorized as `pothole`.
* **Visual Representation:** Visual inspection reveals a rich mix of wet, mud-slurried, deep puddle, and bone-dry craters, providing natural visual diversity without needing split classes.

---

## 5. Critical Annotation Defect & Duplicate Findings

### A. Corrupted Out-of-Bounds Coordinates ($> 1.0$)
Four TXT and XML pairs contain bounding box coordinates calculated against full-resolution raw captures while the image in the dataset was downsampled to $392 \times 806$:

| Image Stem | Defective Line in TXT | Normalized Values ($c_x, c_y, w, h$) | Root Cause in XML |
| :--- | :--- | :--- | :--- |
| `Pothole-261` | Line 0 | `5.5255 1.4888 2.2653 1.1414` | Raw XML box $[1721, 740, 2609, 1660]$ exceeds image width 392 |
| `Pothole-262` | Line 0 | `6.3316 1.1216 3.1224 1.7171` | Raw XML box $[1870, 211, 3094, 1596]$ exceeds image width 392 |
| `Pothole-268` | Line 0 | `5.2959 1.4144 1.1939 0.6154` | Raw XML box $[1841, 891, 2309, 1388]$ exceeds image width 392 |
| `Pothole-271` | Line 0 | `5.1327 1.5112 2.6020 0.9777` | Raw XML box $[1543, 825, 2563, 1613]$ exceeds image width 392 |

*Action Required:* These 4 defective bounding boxes must be quarantined or removed.

### B. Exact Duplicate Images (SHA-256) with Inconsistent Annotations
* **Exact Duplicate Groups:** **36 groups** representing **50 redundant files**.
* Examples of identical byte-for-byte image files:
  * `Pothole-016.jpg` $\equiv$ `Pothole-041.jpg` $\equiv$ `Pothole-090.jpg` $\equiv$ `Pothole-144.jpg` (4 copies).
  * `Pothole-076.jpg` $\equiv$ `Pothole-112.jpg` $\equiv$ `Pothole-168.jpg` $\equiv$ `Pothole-223.jpg` $\equiv$ `Pothole-228.jpg` (5 copies).
  * `Pothole-094.jpg` $\equiv$ `Pothole-180.jpg` $\equiv$ `Pothole-197.jpg` $\equiv$ `Pothole-227.jpg` (4 copies).
* **Inconsistent Bounding Boxes:** In **all 36 duplicate groups**, annotators drew slightly different bounding boxes on the identical underlying photo:
  * `Pothole-010.txt`: `0 0.434677 0.548544 0.375806 0.237864`
  * `Pothole-013.txt`: `0 0.436290 0.547330 0.375806 0.235437`
* *Leakage Risk:* If ingested without deduplication, identical images would be scattered across train and test sets, artificially inflating test scores.

### C. Perceptual Near-Duplicates (Multi-Angle Captures)
* dHash analysis ($\text{Hamming distance} \le 6$) identified **72 multi-image clusters** of near-duplicate shots (e.g., slight perspective shifts or burst shots of the same hole).
* These 72 clusters must be split as atomic units to preserve cross-split independence.

---

## 6. Bounding Box Scale & Visual Perspective Analysis

Analysis of 1,153 valid bounding boxes demonstrates how this dataset fills the scale gap of RDD2022:

| Metric | Width Fraction ($w$) | Height Fraction ($h$) | Area Fraction ($w \times h$) |
| :--- | :---: | :---: | :---: |
| **Mean** | **0.3802 (38.0%)** | **0.2792 (27.9%)** | **0.1356 (13.6%)** |
| **Median** | 0.3133 (31.3%) | 0.2379 (23.8%) | 0.0785 (7.8%) |
| **Min** | 0.0310 (3.1%) | 0.0243 (2.4%) | 0.0014 (0.1%) |
| **Max** | 0.9951 (99.5%) | 0.9903 (99.0%) | 0.8426 (84.3%) |

### Scale Tier Distribution
* **Small Bounding Boxes ($< 5\%$ frame area):** 438 boxes (38.0%) — comparable to distant dashcam hazards.
* **Medium Bounding Boxes ($5\% \le \text{area} < 20\%$):** 443 boxes (38.4%) — typical pedestrian/standing viewpoint.
* **Large Bounding Boxes ($\ge 20\%$ frame area):** **272 boxes (23.6%)** — macro close-ups where the pothole dominates the frame.

---

## 7. Suitability for RoadGuard AI Objectives

| Capability / Task | Suitability Evaluation | Justification & Safeguards |
| :--- | :---: | :--- |
| **Citizen-Photo Pothole Training** | **EXCELLENT** | Introduces 663 unique real-world smartphone photos with close-up perspectives, varied angles, and water-filled surfaces. Requires remapping class index `0 -> 3`. |
| **Independent Citizen Test Benchmark** | **SUITABLE** | ~100–120 unique held-out images can serve as a challenging benchmark for close-up pothole generalization. Must be clustered by dHash to prevent leakage. |
| **Close-Up & Water-Filled Pothole Detection** | **EXCELLENT** | Contains high proportions of large-scale, water-logged, and reflective craters that directly address RoadGuard AI's current detection gap. |
| **Crack Training (`D00`, `D10`, `D20`)** | **NOT SUITABLE** | Contains zero crack annotations. Must never be used to train or evaluate cracks. |
| **Clean Road Negative Training** | **NOT SUITABLE** | Contains 0 negative images. Negative sample balance must continue to come from RDD2022. |

---

## 8. Required Ingestion Pipeline Safeguards

Before integrating this dataset into `data/yolo_combined/`:

1. **Deduplication:** Remove the 50 exact byte-for-byte duplicate images, keeping only 1 master image and annotation per SHA-256 hash (reducing image pool from 713 to 663).
2. **Defect Sanitization:** Drop or repair the 4 corrupt out-of-bounds boxes (`Pothole-261`, `Pothole-262`, `Pothole-268`, `Pothole-271`) and map class `'o'` in `Pothole-487` to `'pothole'`.
3. **Class ID Transformation:** Remap class index `0` to `3` in all TXT files.
4. **Perceptual Cluster Splitting:** Group the 72 near-duplicate clusters using dHash ($\text{Hamming} \le 6$) and split clusters as atomic units (e.g., 70% train / 15% val / 15% test).
5. **Namespacing:** Prefix all files as `ctz_mendeley_pothole_XXX.jpg` and `.txt` to prevent collisions with RDD2022 (`India_XXXXXX.jpg`).
6. **Supplemental Data:** Complement with Indian citizen photos over time to account for UK vs. Indian asphalt and soil differences.

---

## 9. Inspection Tools & Methods Used

* **Archive Inspection:** Python `zipfile` module executing in-memory read without extracting files to disk.
* **Corrupt Image Check:** Pillow `Image.verify()` and `Image.getexif()` scanning all 713 images.
* **Integrity Hashing:** Python `hashlib.sha256()` on raw image byte streams.
* **Perceptual Similarity:** 64-bit difference hash (dHash) with bilateral gradient comparison and pairwise Hamming distance calculations.
* **Annotation Parsing:** Python `xml.etree.ElementTree` and strict line-by-line float parsing on all 713 XML and 713 TXT files.
