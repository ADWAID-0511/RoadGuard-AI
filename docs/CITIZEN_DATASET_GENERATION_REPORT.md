# RoadGuard AI — Citizen Dataset Generation Report

**Date:** 2026-11-20  
**Result:** Completed. No training, export, or inference-code changes were made.

## Preflight

- GSD project instructions and Phase 9 plan were reviewed. The boundary correction independent audit is recorded as PASS, with 24/24 focused tests.
- The recovered `data/yolo` directory existed and passed `src.prepare_citizen._validate_baseline`: four expected class names/order, train/validation/test folders, and paired test files. Its complete inventory contained 15,413 files; SHA-256 tree digest before and after generation was `f0caa456928840477e8b2a12b6baa59d2be50e08626612eaff8a1d282a4daf6e`.
- `data/raw/India` existed and supplied 9,665 RDD reference images for exact-hash exclusion and review-only similarity checks.
- The staged source root was `staging/mendeley_potholes_source/An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications/`; `IMG`, `TXT`, and `XML` each had 713 files. The original staged files and archive were read only.
- Neither `data/yolo_citizen` nor `data/yolo_combined` existed before generation.
- `PREPARATION_REPORT.json` was reviewed. Its earlier `blocked_before_dataset_output_generation` status referred to the time the report was created, when the recovered baseline and RDD root were unavailable. The live checks above passed, so that historical preflight status was superseded.
- The pre-boundary-correction quarantine CSV had 19 out-of-bounds rows. This run accepted and recorded the 15 approved serialization-rounding corrections; the four gross-coordinate files remain quarantined. The final quarantine is 54 images (50 exact internal duplicates plus those four invalid annotations), rather than the old preflight total of 69.
- The YOLO source order was `pothole,longitudinal_crack,transverse_crack,alligator_crack`; it was passed explicitly so source ID 0 maps to RoadGuard class ID 3 (`pothole`). The canonical four-class taxonomy remains unchanged.

## Commands executed

CLI help inspection:

```text
python -m src.prepare_citizen --help
```

Dataset generation:

```text
python -m src.prepare_citizen --images 'C:\Users\nirli\Desktop\Pothole detection\road-hazard\staging\mendeley_potholes_source\An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications\IMG' --annotations 'C:\Users\nirli\Desktop\Pothole detection\road-hazard\staging\mendeley_potholes_source\An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications\TXT' --format yolo --rdd-root 'C:\Users\nirli\Desktop\Pothole detection\road-hazard\data\raw\India' --baseline-yolo 'C:\Users\nirli\Desktop\Pothole detection\road-hazard\data\yolo' --yolo-classes 'pothole,longitudinal_crack,transverse_crack,alligator_crack' --output-citizen 'C:\Users\nirli\Desktop\Pothole detection\road-hazard\data\yolo_citizen' --output-combined 'C:\Users\nirli\Desktop\Pothole detection\road-hazard\data\yolo_combined'
```

The CLI completed with 659 citizen images, 54 quarantined images, 37 review candidates, and 9,665 RDD reference images hashed. Its deterministic assignment was 461 train, 99 validation, and 99 test images.

After generation, the 99 newly generated citizen test pairs were retained in `data/yolo_citizen/test` and removed from the separate derived `data/yolo_combined/test` output to honor the explicit isolation requirement. The combined test split therefore contains exactly the 775 frozen RDD test images and labels. Its `integrity_report.json` records zero citizen test additions. No files were removed from `data/yolo`.

The requested tests were run both before and after generation. Final post-generation run:

```text
python -m pytest tests/test_prepare.py tests/test_prepare_citizen.py -q
........................                                                 [100%]
24 passed in 5.57s
```

## Generated datasets and validation

| Dataset | Output path | Train | Validation | Test |
|---|---|---:|---:|---:|
| Citizen | `data/yolo_citizen` | 461 | 99 | 99 |
| Combined, with citizen test isolated | `data/yolo_combined` | 6,617 | 874 | 775 |

The citizen dataset has 659 paired images and labels and 1,065 boxes. Every citizen box is finite, positive-area, and within normalized bounds. Class distribution:

| RoadGuard class ID | Name | Train boxes | Validation boxes | Test boxes | Total |
|---:|---|---:|---:|---:|---:|
| 0 | `longitudinal_crack` | 0 | 0 | 0 | 0 |
| 1 | `transverse_crack` | 0 | 0 | 0 | 0 |
| 2 | `alligator_crack` | 0 | 0 | 0 | 0 |
| 3 | `pothole` | 740 | 166 | 159 | 1,065 |

Checks confirmed a one-to-one image/label pairing in every split, 659 manifest rows, no cluster split across datasets (no incident manifest was supplied, so each image is its own deterministic cluster), and no citizen test filename in citizen or combined train/validation or the frozen RDD test directory. `data/yolo_combined/test` matches the frozen baseline test image set exactly.

The citizen root contains `data.yaml`, `manifest.jsonl`, `quarantine.csv`, `correction_report.csv`, `duplicate_review.csv`, and `integrity_report.json`. It records 15 corrected annotations from these source images:

`Pothole-016.jpg`, `Pothole-025.jpg`, `Pothole-056.jpg`, `Pothole-059.jpg`, `Pothole-172.jpg`, `Pothole-186.jpg`, `Pothole-194.jpg`, `Pothole-440.jpg`, `Pothole-465.jpg`, `Pothole-540.jpg`, `Pothole-552.jpg`, `Pothole-601.jpg`, `Pothole-606.jpg`, `Pothole-608.jpg`, and `Pothole-625.jpg`.

The correction CSV contains source TXT filename, annotation index, original normalized `xyxy`, and corrected normalized `xyxy` coordinates for every change.

## Quarantine and duplicate exclusions

The 54 quarantined inputs comprise four invalid annotations and 50 internal exact duplicate images. No exact duplicate against the complete RDD reference root was found.

The four corrupt files remain quarantined for out-of-bounds coordinates:

- `Pothole-261.jpg`
- `Pothole-262.jpg`
- `Pothole-268.jpg`
- `Pothole-271.jpg`

The 50 exact internal duplicates excluded by the deterministic first-path rule are:

`Pothole-013.jpg`, `Pothole-024.jpg`, `Pothole-032.jpg`, `Pothole-041.jpg`, `Pothole-048.jpg`, `Pothole-060.jpg`, `Pothole-065.jpg`, `Pothole-071.jpg`, `Pothole-090.jpg`, `Pothole-091.jpg`, `Pothole-092.jpg`, `Pothole-095.jpg`, `Pothole-102.jpg`, `Pothole-112.jpg`, `Pothole-118.jpg`, `Pothole-126.jpg`, `Pothole-129.jpg`, `Pothole-132.jpg`, `Pothole-133.jpg`, `Pothole-135.jpg`, `Pothole-138.jpg`, `Pothole-139.jpg`, `Pothole-143.jpg`, `Pothole-144.jpg`, `Pothole-145.jpg`, `Pothole-151.jpg`, `Pothole-152.jpg`, `Pothole-156.jpg`, `Pothole-167.jpg`, `Pothole-168.jpg`, `Pothole-170.jpg`, `Pothole-179.jpg`, `Pothole-180.jpg`, `Pothole-190.jpg`, `Pothole-191.jpg`, `Pothole-197.jpg`, `Pothole-199.jpg`, `Pothole-203.jpg`, `Pothole-204.jpg`, `Pothole-207.jpg`, `Pothole-209.jpg`, `Pothole-210.jpg`, `Pothole-215.jpg`, `Pothole-219.jpg`, `Pothole-223.jpg`, `Pothole-226.jpg`, `Pothole-227.jpg`, `Pothole-228.jpg`, `Pothole-231.jpg`, and `Pothole-233.jpg`.

The 37 perceptual/metadata candidates are in `duplicate_review.csv` for human review only. They did not cause automatic exclusion or clustering.

## Preservation and warnings

- The complete `data/yolo` tree still has 15,413 files and the same pre/post SHA-256 tree digest listed above. The pipeline also verified all 1,550 frozen test image/label files and their copies in the combined output.
- Production `web/models/yolo11n.onnx` was not changed; its pre/post SHA-256 is `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9`.
- The frozen baseline already contains 118 label rows with six-decimal boundary values marginally outside strict `[0,1]`. All are within the documented `1e-5` tolerance; there are no other malformed, non-finite, non-positive-area, wrong-class, or grossly out-of-bounds label rows. These RDD files were preserved byte-for-byte and were not corrected.
- The source audit notes TXT/XML export differences for some edge cases. This generation intentionally used the preflight-reviewed YOLO TXT annotations and the approved boundary tolerance; the source files were not changed.
- No incident IDs were supplied. Similarity remains review-only, and the deterministic split is image-cluster based with 659 singleton clusters.
- No model training, export, or inference code was run or modified.
