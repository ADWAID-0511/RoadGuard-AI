---
phase: 9
plan: 1-2
wave: 1-2
gap_closure: false
---

# Plan 9: Citizen Photo Dataset Pipeline

## Objective
Implement the user-approved revised specification for safe citizen-photo ingestion and dual evaluation. Keep all existing datasets, training code, weights, ONNX model and application behavior unchanged.

## Context
- `.gsd/SPEC.md` — Phase 9 finalized requirements and policies
- `src/prepare.py` — existing RDD VOC converter and split behavior (read-only reference)
- `src/train.py` — existing training pipeline (must remain unchanged)
- `tests/test_prepare.py` — current preparation tests
- `README.md` — current dataset/training descriptions

## Tasks

<task type="auto">
  <name>Build strict citizen dataset preparer and isolated assembly</name>
  <files>
    `src/prepare_citizen.py`
  </files>
  <action>
    Implement explicit VOC/COCO/YOLO parsing, exact four-class mapping, bounded image decode, all-or-quarantine annotation validation, deterministic source/content namespacing, optional CSV incident IDs, available EXIF metadata, conservative incident clustering, stable approximate cluster-level 70/15/15 splits, exact RDD hash exclusion, perceptual candidate review, pre/post baseline test checksums, and no-overwrite staged creation of the two outputs. Require all needed paths and explicit YOLO class order. Missing data or invalid input must exit without output creation.
  </action>
  <verify>
    Focused parser/pipeline tests with synthetic images and annotations; exercise CLI missing-input failure and checksum preservation.
  </verify>
  <done>
    Valid input produces reproducible isolated data; invalid annotations/duplicates have explicit reports; no output path or baseline dataset is modified.
  </done>
</task>

<task type="auto">
  <name>Implement dual checkpoint evaluation and focused tests</name>
  <files>
    `src/evaluate_dual.py`
    `tests/test_prepare_citizen.py`
  </files>
  <action>
    Evaluate one existing compatible checkpoint independently on frozen RDD and citizen test splits using YOLO validation only. Report global and per-class precision, recall, AP50 and AP50-95; refuse invalid or preexisting output paths. Add deterministic synthetic tests for formats, validation, duplicates, collisions, clustering, splitting/leakage, checksums, missing inputs, and evaluator behavior. Do not train or download data.
  </action>
  <verify>
    `python -m pytest tests/test_prepare.py tests/test_prepare_citizen.py -q`; inspect `src/train.py`, `src/prepare.py`, protected datasets and model paths for unchanged hashes/diffs.
  </verify>
  <done>
    All focused tests pass; missing real dataset paths are reported honestly; existing production/training assets remain untouched.
  </done>
</task>

## Must-Haves
- [x] No write path targets `data/yolo`, existing weights, or ONNX assets.
- [x] Taxonomy/boxes are strict and rejected inputs are reported, not repaired.
- [x] Only manifest incident IDs form clusters; uncertain candidates remain review-only.
- [x] No split leakage across explicit incident clusters.
- [x] Evaluation calls test validation independently and never trains.

## Success Criteria
- [x] Focused tests pass.
- [x] Missing inputs fail with no output side effects.
- [x] The recovered real `data/yolo` baseline validates and remains byte-identical across the 15,413-file tree; its test image/label checksums are preserved in the derived combined dataset.
- [x] Real Mendeley citizen datasets are generated after required inputs pass preflight, with class mapping, exact-duplicate exclusion, quarantine, correction reporting, and test-split isolation verified.
- [x] Preparation tests pass after generation; no training, export, source annotation edits, or production model changes occur.
