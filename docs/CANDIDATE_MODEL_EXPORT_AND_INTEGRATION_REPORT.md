# Candidate Model Export and Integration Report

**Date:** 2026-11-20  
**Outcome:** Exported the epoch-38 YOLO11n checkpoint to a separate ONNX candidate and added an explicit, reversible experimental selector. Production remains the default. No training, test-set-based selection, ONNX replacement, or deployment occurred.

## 1. Checkpoint and export

- **Source checkpoint:** `runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/best.pt`
- **Identity:** YOLO11n detect, epoch 38, four RoadGuard classes.
- **SHA-256:** `e8285d2f62bfafdbfff6f7aa4e77e1d8d92ac1ffece27852378ea5bb4aab1fbb`
- **Candidate:** `web/models/yolo11n_citizen_candidate.onnx`
- **Size:** 10,627,035 bytes (10.63 MB / 10.14 MiB)
- **SHA-256:** `c76bb62f83ea4985164b6a440c7f9d0ffc764d18c78cda48f93e53a4f3b0a114`

The export used Ultralytics 8.4.213 and the existing browser pipeline's fixed 640-pixel input, opset 17, static dimensions, and CPU export. The checkpoint was copied to an isolated temporary directory before export; the candidate was created with exclusive file creation, so an existing artifact could not be overwritten.

The repository venv lacks `onnx`, `onnxruntime`, and `onnxslim`; its exporter is offline. The existing `simplify=True` attempt therefore failed before export. To avoid installing or changing packages, the successful export used read-only system Python 3.12 packages (`onnx` 1.23.2 and `onnxruntime` 1.32.0) and `simplify=False`. No packages were installed or upgraded. This is the only deviation from the existing exporter’s settings.

## 2. ONNX structure and loading

`onnx.checker.check_model()` passed. The candidate is a float32 YOLO11n detection graph with ONNX IR version 8 and standard-domain opset 17. Its metadata records the four expected class IDs and names:

| ID | Class |
|---:|---|
| 0 | longitudinal_crack |
| 1 | transverse_crack |
| 2 | alligator_crack |
| 3 | pothole |

The input is named `images`, shape `[1, 3, 640, 640]`; output is `output0`, shape `[1, 8, 8400]`. Python ONNX Runtime 1.32.0 loaded and executed both production and candidate models on CPU, returning finite outputs of the expected shape. The candidate was also loaded through Ultralytics' ONNX model path.

## 3. PyTorch and ONNX parity

Parity used the checkpoint and candidate ONNX with identical preprocessed tensors from 12 RDD **training** images and 12 citizen **training** images. Preprocessing used RGB conversion, 640-square letterboxing, gray value 114, bilinear resizing, and float32 CHW normalization. No test-split images were used for candidate parity or selection.

- Across these 24 images, mean absolute raw-output difference averaged `0.0000133`; the maximum absolute difference was `0.005646` (primarily box-coordinate values). Outputs remained finite.
- The application's confidence filter (`0.25`) and class-wise NMS (`0.45`) produced 20 detections from both models. All 20 had matching classes and satisfied confidence difference `<0.001` and coordinate difference `<0.05` pixels.
- A separate comparison of Ultralytics' convenience `predict()` wrappers produced a one-box count difference on one citizen image at the default confidence. Those wrappers do not guarantee the app's exact fixed-square browser preprocessing and decoder; the comparison was not used as the parity criterion. With the same tensor and the app's decoder/NMS, the outputs matched as above.

The parity check is a small engineering sample, not a quality evaluation. The browser uses Canvas resizing, which may differ slightly from OpenCV bilinear resizing used to create the shared test tensors.

## 4. Browser compatibility

The graph has the app's expected static input/output contract, standard ONNX operators, fixed batch 1, four classes, and opset 17. The candidate is close in size to the 10,607,022-byte production model. FastAPI served `/models/yolo11n_citizen_candidate.onnx` with HTTP 200 and the expected 10,627,035 bytes and SHA-256.

The actual app was loaded in Chrome 157 with its existing ONNX Runtime Web 1.20.1 WASM runtime. Production loaded by default; a train-split RDD image ran through browser letterboxing, inference, parsing, confidence filtering, NMS, canvas rendering, and the production-to-candidate selector flow. The candidate then loaded and detected one pothole on a citizen training image, rendered the result, and switched back to production. A simulated missing candidate returned to production and subsequent production inference still ran. The check used no test-split images. Chrome's first sandboxed launch failed; running the local browser check outside the restricted sandbox succeeded.

## 5. Integration changes

- `web/index.html` adds a selector with **Production YOLO11n (default)** selected at page load and **Citizen-tuned YOLO11n (experimental)** as explicit opt-in. The selector enables after production loads; inference waits for active work, and image reprocessing does not block model selection.
- The candidate loads only after selection. Switching waits for queued inference, then replaces and releases the previous session; a still image is reprocessed after a successful switch.
- A failed model load keeps the active model and resets the selector to it.
- The production URL remains `models/yolo11n.onnx`; the candidate URL is `models/yolo11n_citizen_candidate.onnx`.
- `src/export_web.py` was inspected but not changed because it copies over the production filename.
- `web/test-model-selector.js` covers the default, explicit candidate switch, queued inference, still-image reprocessing, and failed-load fallback.

## 6. Regression results

| Check | Result |
|---|---|
| `node --test web/test-model-selector.js web/test-admin-login.js web/test-admin-dashboard.js` | **17 passed, 0 failed** |
| `python -X utf8 -u backend/test_static_routing.py` (system Python; outside sandbox) | **Passed**; production model, UI, samples, and API routes served correctly |
| Existing `backend/test_frontend_integration.py` (system Python; isolated test DB) | **43/43 passed**; production ONNX detection and complaint/auth/admin flows passed |
| Candidate static path via FastAPI TestClient | **HTTP 200**, size and SHA-256 matched |
| Inline application JavaScript syntax (`node --check`) | **Passed** |
| Candidate and production ONNX Runtime CPU inference | **Passed** on RDD and citizen training images |
| Chrome 157 with ONNX Runtime Web 1.20.1 WASM | **Passed**; production/candidate switching, train-split inference, rendering, rollback, and missing-candidate error fallback |

The project `.venv` cannot run the backend pytest module because it has no FastAPI installation. Its in-sandbox TestClient request also stalled at app startup; the existing backend checks completed outside the sandbox. The integration test used a temporary database and a uniquely generated upload, which was removed afterward; pre-existing uploads were preserved.

## 7. Integrity safeguards

| Asset | Verification |
|---|---|
| Epoch-38 checkpoint | SHA-256 unchanged: `e8285d2f62bfafdbfff6f7aa4e77e1d8d92ac1ffece27852378ea5bb4aab1fbb` |
| Production `web/models/yolo11n.onnx` | SHA-256 unchanged: `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9` |
| RDD test split | 775 image/label pairs; all 1,550 current files match `data/yolo_citizen/integrity_report.json`'s frozen baseline SHA-256 manifest |
| Citizen test split | 99 image/label pairs; no dataset files were written or regenerated |
| Evaluation reports/results | Existing baseline and dual-evaluation JSON artifacts were preserved; no evaluation was rerun |

No training, dataset modification, annotation changes, export to the production path, test-set model selection, or deployment occurred. Existing frontend regression coverage exercises the production demo sample as before; candidate parity used train-split images only.

## 8. Limitations and rollback

The candidate remains experimental. The browser flow was verified in Chrome, but model quality was not compared or selected in this task, and the simplified export setting remains unavailable in the offline project environment. No test results were used for model selection.

To roll back the integration, restore the prior `web/index.html` and remove `web/models/yolo11n_citizen_candidate.onnx`. The production model remains at its original path and remains the initial application selection.
