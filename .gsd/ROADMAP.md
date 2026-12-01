---
milestone: production-jwt-hardening
version: 1.0.0
updated: 2026-11-20
---

# Roadmap

> **Current Phase:** 10 - Experimental Citizen Model Candidate
> **Status:** verifying

## Current Task — Experimental Citizen Model Candidate

### Phase 10: Experimental Citizen Model Candidate
**Status:** 🔄 Verifying
**Objective:** Export the verified epoch-38 checkpoint to a separate ONNX candidate and expose it as an explicit opt-in while retaining the production model as the default.
**Depends on:** Verified epoch-38 checkpoint, frozen datasets, and existing browser ONNX Runtime contract

**Verification note (2026-11-20):** Candidate export, ONNX structure, static serving, train-split PyTorch/ONNX parity, selector unit checks, existing frontend regression checks, and Chrome ONNX Runtime Web/WASM inference/rendering passed. The offline export used `simplify=False` because onnxslim is unavailable. Production ONNX and checkpoint hashes remain unchanged. See `docs/CANDIDATE_MODEL_EXPORT_AND_INTEGRATION_REPORT.md`.

## Current Task — Separate Admin Login Section

### Phase 8: Separate Admin Login Section
**Status:** ✅ Complete
**Objective:** Add an admin-specific login entry and panel, enforcing the existing admin role check before establishing a browser session or opening the municipal dashboard.
**Depends on:** Existing `/api/auth/login`, session handling, dashboard guard, and backend RBAC

**Plans:**
- [x] Plan 8.1: Dedicated admin login UI, role-gated session and focused regression checks

**Must-Haves:**
- [x] Citizen login and registration remain unchanged.
- [x] Only role=admin login response can establish a session through the dedicated panel.
- [x] Invalid credentials and non-admin accounts show safe, clear errors.
- [x] Existing dashboard guard, backend RBAC, and logout behavior remain intact.

## Current Task — Citizen Photo Dataset Pipeline

### Phase 9: Citizen Photo Dataset Pipeline
**Status:** ✅ Complete
**Objective:** Add strict, isolated citizen annotation ingestion, reviewable duplicate/incident handling, deterministic cluster splits, protected baseline assembly, and dual evaluation tooling without training or changing production inference.
**Depends on:** Explicit caller-supplied citizen inputs, complete RDD reference root, and frozen baseline dataset

**Plans:**
- [x] Plan 9.1: Strict multi-format ingestion, quarantine/review reports, isolated split assembly and checksum protection
- [x] Plan 9.2: Independent dual-split checkpoint evaluator and synthetic regression tests

**Verification note (2026-11-20):** Real dataset generation completed. `data/yolo_citizen` contains 659 images (461/99/99 train/val/test), with 1,065 class-3 pothole boxes. Fifty exact citizen duplicates and four corrupt coordinate files were quarantined; 15 boundary corrections were recorded. Citizen test pairs remain in the citizen test split only, and `data/yolo_combined/test` matches the 775-image frozen RDD test set. The full 15,413-file RDD baseline tree and production ONNX hashes match their pre-generation snapshots. Focused preparation tests pass 24/24. See `docs/CITIZEN_DATASET_GENERATION_REPORT.md` for the commands, checks, and warnings. Dual checkpoint evaluation remains outside this task.

## Current Task — Final Integration, Testing, Bug Fixes and Documentation

### Phase 7: Final Integration and Documentation
**Status:** 🔄 Verifying
**Objective:** Verify existing feature integration and security, correct only confirmed regressions, and publish code-accurate operating documentation.
**Depends on:** Phases 1–6

**Plans:**
- [x] Plan 7.1: Regression/security verification and documentation reconciliation

## Must-Haves (from SPEC)

- [x] Production requires a valid configured JWT secret.
- [x] Development remains convenient with a development-only fallback.
- [x] Focused tests verify both modes and secret-safe failures.
- [x] CORS behavior is reviewed and unchanged.
- [x] Complaint evidence is validated by decoded content, size, and dimensions.
- [x] Existing upload authorization and storage behavior remain intact.
- [x] Live metrics and class summaries accurately reflect completed detections.
- [x] Camera/video lifecycle and optional audio feedback are clear and safe.

---

## Phases

### Phase 1: JWT configuration hardening
**Status:** ✅ Complete
**Objective:** Validate production JWT configuration at startup without changing authentication behavior.
**Requirements:** REQ-01, REQ-02, REQ-03, REQ-04

**Plans:**
- [x] Plan 1.1: Environment aware JWT secret and focused tests

### Phase 2: Secure upload content validation
**Status:** ✅ Complete
**Objective:** Validate uploaded evidence contents and resource bounds before storing it.
**Depends on:** Phase 1

**Plans:**
- [x] Plan 2.1: Secure complaint evidence validation

### Phase 3: Live detection experience
**Status:** 🔄 Verifying
**Objective:** Add truthful live performance and detection feedback, graceful media lifecycle states, and optional deduplicated audio alerts.
**Depends on:** Phase 2

**Plans:**
- [x] Plan 3.1: Live metrics, media states, and audio alerts

### Phase 4: Municipal Admin Dashboard Usability
**Status:** 🔄 Verifying
**Objective:** Improve priority triage, filtered exports, status actions, loaded-record summaries, and request feedback through existing admin APIs.
**Depends on:** Existing admin authentication and complaint APIs

**Plans:**
- [x] Plan 4.1: Priority queue, filtered CSV, quick status actions, and feedback states

## Progress Summary

| Phase | Status | Plans | Complete |
|-------|--------|-------|----------|
| 1 | ✅ | 1/1 | Production/development configuration and auth/evidence regression checks passed |
| 2 | ✅ | 1/1 | 12 focused upload tests, 30 evidence-security checks, and 43 backend workflow checks passed |
| 3 | 🔄 | 1/1 | Frontend integration and ONNX lifecycle passed; manual browser/media verification pending |
| 4 | 🔄 | 1/1 | 3 focused frontend helper tests, 37 admin checks, and 43 backend checks passed; browser screenshot unavailable |
| 5 | 🔄 | 1/1 | 7 focused frontend tests, 59 map checks, 37 admin checks, and 43 backend checks passed; browser screenshot pending |
| 6 | 🔄 | 1/1 | Focused tracking API and timeline tests plus evidence, upload, backend, admin, and frontend regressions passed; browser screenshot pending |
| 7 | 🔄 | 1/1 | Automated regressions and docs complete; admin visual review and live camera/video/audio checks remain pending |
| 8 | ✅ | 1/1 | Dedicated login manually exercised; focused UI checks (14/14) and backend auth/admin RBAC regressions (43/43, 37/37) passed |

### Phase 5: Road Damage Heatmap
**Status:** 🔄 Verifying
**Objective:** Add a protected hotspot visualization using valid GPS and existing complaint attributes.
**Depends on:** Phase 4 and existing admin complaints API

**Plans:**
- [x] Plan 5.1: Admin heatmap, coordinate aggregation, filters, and focused tests

### Phase 6: Citizen Complaint Tracking
**Status:** 🔄 Verifying
**Objective:** Make complaint status and follow-up evidence understandable and secure for owners.
**Depends on:** Existing citizen complaint and evidence validation flows

**Plans:**
- [x] Plan 6.1: Honest status timeline, nearby summaries, and owner-only evidence append

### Phase 8: Separate Admin Login Section
**Status:** ✅ Complete
**Objective:** Add an independent admin sign-in entry and role-gated session setup while preserving citizen authentication and backend RBAC.
**Depends on:** Existing login API, auth session handling, and municipal dashboard

**Plans:**
- [x] Plan 8.1: Dedicated admin login UI, role-gated session and focused regression checks

## Timeline

| Phase | Started | Completed | Duration |
|-------|---------|-----------|----------|
| 1 | 2026-11-19 | 2026-11-19 | Same day |
| 2 | 2026-11-19 | 2026-11-19 | Same day |
| 3 | 2026-11-19 | — | — |
| 4 | 2026-11-19 | — | — |
| 5 | 2026-11-19 | — | — |
| 6 | 2026-11-19 | — | — |
| 8 | 2026-11-20 | 2026-11-20 | Same day |
