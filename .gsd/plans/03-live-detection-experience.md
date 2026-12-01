---
phase: 3
plan: 1
wave: 1
gap_closure: false
---

# Plan 3.1: Live metrics, media states, and audio alerts

## Objective
Improve camera/video feedback around the existing browser ONNX detection pipeline while preserving model inference and postprocessing behavior.

## Context
Load these files for context:
- .gsd/SPEC.md
- web/index.html (live UI, `detectStill`, `detect`, `finish`, `loop`, `handleFile`, camera button, model startup)
- backend/test_frontend_integration.py
- backend/test_e2e_lifecycle.py

## Tasks

<task type="auto">
  <name>Add accurate live metrics and detection summary</name>
  <files>web/index.html</files>
  <action>
    Add a compact responsive live summary with current-frame hazard total/class counts, rolling completed-frame FPS, and ONNX `session.run` latency measured with performance.now. Add a promise queue around the existing session.run call sites so media switches cannot overlap model execution. Do not change preprocessing, decode, NMS, thresholds, or model.
  </action>
  <verify>
    Run JavaScript syntax validation and existing frontend/detection integration tests.
  </verify>
  <done>
    UI labels accurately describe measurements and live counts track current detections.
  </done>
</task>

<task type="auto">
  <name>Handle camera/video lifecycle and optional sound alerts</name>
  <files>web/index.html</files>
  <action>
    Add explicit requesting/processing/error/completed states for camera/video, map permission/device/unsupported failures to clear messages, and use a generation guard to stop stale media loops. Add muted-by-default audio controls; beep only on a transition into detections with confidence at least 0.65 and apply a cooldown against flicker duplicates.
  </action>
  <verify>
    Exercise JavaScript syntax and run existing frontend/detection tests; inspect exact source diff to ensure model and postprocessing functions are unchanged.
  </verify>
  <done>
    Source changes do not overlap inference; errors/completion are visible; alerts are optional and do not beep every frame.
  </done>
</task>

## Must-Haves
- [x] Report only measured FPS and inference latency with their methodology clear in the UI.
- [x] Keep live hazard totals and per-class counts synchronized with detections.
- [x] Serialize inference; surface camera/video state and errors.
- [x] Audio starts muted and deduplicates confident-hazard alerts.
- [x] YOLO model and preprocessing/postprocessing are unchanged.

## Success Criteria
- [x] Relevant frontend/detection checks pass.
- [x] No frontend deployment, API, or model changes outside the scoped UI/pipeline lifecycle.
