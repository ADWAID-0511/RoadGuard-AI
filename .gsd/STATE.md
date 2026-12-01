# State Snapshot — Production JWT Secret Hardening

**Objective:** Require production JWT secret configuration without disrupting local development or existing authentication behavior.

**Changes:**
- Added startup configuration that requires a production secret of at least 32 characters, rejects the development fallback and low-diversity placeholder strings, and reports generic errors.
- Kept a development-only local fallback and honored explicit local secrets.
- Left CORS unchanged after reviewing the existing localhost defaults, local development regex, and `CORS_ORIGINS` override; deployment origins remain unknown.

**Files Touched:**
- `.gsd/SPEC.md`
- `.gsd/ROADMAP.md`
- `.gsd/plans/01-jwt-secret-hardening.md`
- `.gsd/STATE.md`
- `backend/app/config.py`
- `backend/app/auth.py`
- `backend/test_jwt_configuration.py`

**Verification:**
- `python -m pytest backend/test_jwt_configuration.py -q`: 7 passed; isolated subprocesses import the actual `backend.app.main` application, exercise development and production configuration, and sign/verify a JWT for accepted keys.
- `$env:PYTHONIOENCODING='utf-8'; python -u backend/test_backend.py` (outside sandbox): 43/43 passed, including login, `/me`, token validation, citizen/admin role access, and complaint workflows.
- `$env:PYTHONIOENCODING='utf-8'; python -u backend/test_evidence_security.py` (outside sandbox): 30/30 passed.
- The scripts stalled inside the sandbox because Windows `socket.socketpair()` blocked while AnyIO/Starlette `TestClient` started its asyncio blocking portal. The trace showed this before either endpoint handler ran. Running outside the sandbox resolved it. UTF-8 output was separately required because both scripts print checkmark characters unsupported by the Windows cp1252 console encoding.
- `git diff --check` reported pre-existing whitespace in `.gitignore` and `web/index.html`; these files were not changed by this task.

**Risks/Debt:**
- No known regression remains from the JWT configuration change; both existing integration scripts passed outside the sandbox.
- Production operators must deploy `ROADGUARD_ENV=production` and a generated, high-entropy `ROADGUARD_SECRET_KEY` of at least 32 characters. Existing tokens will no longer verify if the signing key changes.
- CORS deployment requirements remain unverified; current behavior is unchanged.

**Next Wave TODO:**
- Confirm the deployed frontend origin list before considering any CORS changes; this remains outside the current task.

## Phase 2 Summary — Secure Upload Content Validation

**Objective:** Validate complaint evidence by its actual image bytes before storage while preserving the existing upload/API security model.

**Changes:**
- Accept and fully decode only single-frame JPEG, PNG, and WebP uploads whose declared MIME type matches the detected format.
- Enforce the existing 20 MiB limit while reading in bounded chunks, reject images above 25 megapixels, and use UUID filenames with extensions based on detected content.
- Declare Pillow in backend requirements; it was already used by PDF generation.
- Keep authentication, ownership rules, optional evidence behavior, upload storage location, frontend, and database schema unchanged.

**Verification:**
- `python -m pytest backend/test_upload_validation.py -q` (outside sandbox): 12 passed. Covers valid JPEG/PNG/WebP, MIME/content mismatch, filename extension spoofing, malformed and animated images, byte and pixel limits, and no-image complaints.
- `$env:PYTHONIOENCODING='utf-8'; python -u backend/test_evidence_security.py` (outside sandbox): 30/30 passed.
- `$env:PYTHONIOENCODING='utf-8'; python -u backend/test_backend.py` (outside sandbox): 43/43 passed.
- Pytest reports two existing FastAPI `on_event` deprecation warnings from `backend/app/main.py`; no upload-validation warnings remain.

**Risks/Debt:**
- Starlette parses/spools multipart data before entering the endpoint; endpoint validation bounds application reads and decoding but does not enforce an ASGI-wide request-body limit before multipart parsing.

**Next Wave TODO:**
- None for this task.

## Phase 3 Summary — Live Detection Experience

**Objective:** Improve feedback around browser-based live camera/video detection without changing YOLO11n inference or postprocessing.

**Changes:**
- Added a live panel for current frame hazard totals, per-class counts, rolling FPS, ONNX inference time, and a muted-by-default sound-alert toggle.
- FPS is calculated from up to 10 recent completed live frames. ONNX latency is timed around `session.run` only with `performance.now`; no target-device performance claim is made.
- Serialized ONNX runs with a promise queue and invalidated stale media generations when sources change.
- Added camera permission/device errors, unsupported video messages, processing and completion states, and high-confidence (>=0.65) audio alerts with per-episode deduplication and a 2-second cooldown.
- YOLO model, letterbox preprocessing, decode/NMS logic, confidence threshold behavior, backend APIs, and database were unchanged.

**Verification:**
- Node inline-script parse check: `Inline JavaScript syntax OK`.
- `backend/test_frontend_integration.py`: 43/43 passed, including model-serving and YOLO ONNX CPU detection checks.
- `backend/test_e2e_lifecycle.py`: all 14 steps passed; the Python ONNX path detected 11 hazards in its sample.
- The existing Chrome window displayed the previous page before refresh; subsequent browser snapshots reported its window minimized. No camera permission was requested and no test video was uploaded. Live camera/audio interaction and a post-change screenshot were not manually verified.

**Risks/Debt:**
- Live FPS and latency depend on device, browser, model runtime, and thermal/load conditions; values are observed per session and are not benchmarks.
- Audio requires browser Web Audio support and a user click to enable. Camera requires a secure context and permission.
- Manual visual/device verification remains pending because the current browser window could not be restored through the available automation surface.

**Next Wave TODO:**
- Capture a post-change browser view and manually exercise camera/video states and audio alert/mute behavior on a permitted device.

## Phase 4 Summary — Municipal Admin Dashboard Usability

**Objective:** Improve municipal triage and status handling with existing admin APIs and fields.

**Changes:**
- Added a loaded-record priority queue for SUBMITTED/high-severity complaints, with inspector navigation and quick severity distribution bars.
- Added CSV download for the currently server-filtered and locally searched records. Cells are quoted, quotes escaped, and formula-leading values prefixed to limit spreadsheet formula injection.
- Added confirmed quick status actions, sharing the same PATCH handler and notes field as the existing status editor.
- Added a retryable load error state, refresh disabling, stale-response protection, and responsive dashboard columns.
- Added Node built-in tests for search filtering, CSV content/safety, and confirmation plus PATCH request behavior.

**Files Touched:**
- `web/index.html`
- `web/test-admin-dashboard.js`
- `.gsd/SPEC.md`
- `.gsd/ROADMAP.md`
- `.gsd/plans/04-admin-dashboard-usability.md`
- `.gsd/STATE.md`

**Verification:**
- `node --test web/test-admin-dashboard.js`: 3 passed.
- Inline JavaScript parse check: passed.
- `backend/test_admin_dashboard.py`: 37/37 passed, including citizen denial, status/severity filters, and status progression.
- `backend/test_backend.py`: 43/43 passed.
- Python TestClient scripts stalled during first request in the restricted sandbox; rerunning outside it completed successfully.
- Browser inventory exposed only the ChatGPT conversation; no dashboard app page was available for screenshot verification.
- No backend routes, schema, auth/RBAC logic, model, or dependencies changed.

**Risks/Debt:**
- The priority section and summary explicitly reflect the loaded complaint set; the existing list API defaults to 100 records, so records outside that page are not summarized/exported.
- Visual screenshot review remains pending because the available browser was not displaying the project.

**Next Wave TODO:**
- Capture the dashboard in a running app session and review the layout at desktop and mobile widths.

## Phase 5 Summary — Road Damage Heatmap

**Objective:** Visualize aggregated reported road damage using existing complaint GPS in the admin dashboard.

**Changes:**
- Added a dedicated, responsive Leaflet/OpenStreetMap hotspot map within the existing admin-only municipal dashboard.
- Fetches a separate latest-page (up to 100) record set through the existing admin-protected complaints endpoint so heatmap filters stay independent of dashboard filters.
- Reuses WGS84 coordinate validation, excludes missing/invalid GPS and invalid timestamps, and groups valid coordinates by approximate 0.001° cells.
- Added inclusive local-date range and severity filters, reset/retry controls, intensity legend, mapped/excluded counts, and hotspot popups with aggregate count and severity mix only.
- Preserved the existing marker map, auth/RBAC, complaint fields/schema, and dependencies.

**Files Touched:**
- `web/index.html`
- `web/test-admin-dashboard.js`
- `.gsd/SPEC.md`
- `.gsd/ROADMAP.md`
- `.gsd/plans/05-road-damage-heatmap.md`
- `.gsd/STATE.md`

**Verification:**
- `node --test web/test-admin-dashboard.js`: 7 passed, including coordinate validity, aggregation, date/severity filtering, and citizen dashboard/data-fetch gating.
- `backend/test_task5a_map_and_routing.py`: 59/59 passed using an initialized temporary database; script emitted a Windows SQLite temp-file cleanup warning after its successful result.
- `backend/test_admin_dashboard.py`: 37/37 passed, including citizen denial for admin list and status endpoints.
- `backend/test_backend.py`: 43/43 passed.
- Visual browser verification remains pending; the available browser session was not showing the app.

**Risks/Debt:**
- Heatmap fetches the latest API page of 100 records because that is the existing API default/pagination size; older records require paging support that is outside this task's scope.
- The 0.001° grouping cell has latitude-dependent ground distance and is an approximate visual aggregation, not a surveyed municipal boundary.

**Next Wave TODO:**
- Manually review the new heatmap at desktop/mobile sizes in a running authorized app session.

## Phase 6 Summary — Citizen Complaint Tracking

**Objective:** Make citizen complaint progress and follow-up evidence understandable while preserving owner-only access.

**Changes:**
- Added a progress guide for SUBMITTED → ACKNOWLEDGED → IN_PROGRESS → RESOLVED/REJECTED. It highlights only the current status and includes a clear note that previous status dates are not stored.
- Added submitted/latest-update dates and retained the existing municipal notes display.
- Added nearby complaint summaries for valid GPS within 500 m by default. The response contains only an aggregate total and severity counts; it excludes complaint IDs/numbers, status, exact coordinates, citizen fields, address, notes, and evidence paths.
- Added owner-only additional photo submission with the existing JPEG/PNG/WebP content checks, byte/pixel caps, UUID file storage, and auth headers. Existing original evidence remains intact.
- Added an additive `complaint_evidence` table and authenticated list/upload/image endpoints. `init_db()` creates the table for existing deployments; no existing columns were changed.
- Added retry/error/empty/no-GPS/loading states for citizen complaints, nearby data, and evidence.

**Files Touched:**
- `web/index.html`
- `web/test-admin-dashboard.js`
- `backend/app/database.py`
- `backend/app/models.py`
- `backend/app/routes/complaints.py`
- `backend/test_complaint_tracking.py`
- `.gsd/SPEC.md`
- `.gsd/ROADMAP.md`
- `.gsd/plans/06-citizen-complaint-tracking.md`
- `.gsd/STATE.md`

**Verification:**
- `python -m pytest backend/test_complaint_tracking.py -q`: 3 passed (2 pre-existing FastAPI lifecycle deprecation warnings).
- `python -m pytest backend/test_upload_validation.py -q`: 12 passed (same warnings).
- `backend/test_evidence_security.py`: 30/30 passed.
- `backend/test_frontend_integration.py`: 43/43 passed, including ONNX verification. An initial isolated-directory run hit one legacy test path assertion; rerunning using the expected `/uploads` path passed.
- `backend/test_backend.py`: 43/43 passed.
- `backend/test_admin_dashboard.py`: 37/37 passed.
- `node --test web/test-admin-dashboard.js`: 8 passed, including truthful timeline states.
- Inline JavaScript syntax check passed; final visual browser review remains pending because no app page was available in the browser session.
- Test-generated image and temporary upload directory were removed; no commits were made.

**Risks/Debt:**
- Current status history remains unavailable because the existing complaint row stores only `status` and `updated_at`; the UI intentionally does not claim earlier status transitions or dates.
- The nearby query scans complaints with stored coordinates and computes distance in application code; a spatial index/pagination system does not exist in the current database.
- Citizen evidence upload is limited to one file per request, matching existing upload validation behavior; multiple additional photos can be submitted in separate requests.

**Next Wave TODO:**
- Manually review the citizen detail layout and evidence upload flow in a running authorized browser session.

## Phase 7 Summary — Final Integration, Testing, Bug Fixes and Documentation

**Objective:** Verify integration and security across the six planned feature groups, repair only confirmed issues, and make project documentation match the implementation.

**Changes:**
- Updated README with the browser/complaint application architecture, YOLO11n classes and inference flow, supported training/evaluation details, local setup, JWT/CORS variables, admin provisioning, database/API behavior, user workflows, evidence/PDF security, heatmap/dashboard behavior, tests, and limitations.
- Removed undocumented hardware-specific inference timings and a rural-road score from the README; the UI now labels the model metric as belonging to the held-out test split without an unverified sample count.
- Corrected the optional Streamlit demo's dataset caption to avoid its inconsistent image count.
- Fixed API validation feedback that rendered structured FastAPI details as `[object Object]`. The shared formatter uses only safe `msg` strings and does not echo request input. Added a focused regression test.
- Added a final integration note to `PROJECT_STATUS.md`; old implementation notes are identified as historical.

**Files Touched:**
- `README.md`
- `PROJECT_STATUS.md`
- `app.py`
- `web/index.html`
- `web/test-admin-dashboard.js`
- `.gsd/SPEC.md`
- `.gsd/ROADMAP.md`
- `.gsd/STATE.md`
- `.gsd/plans/07-final-integration-and-documentation.md`

**Verification:**
- `python -m pytest -q`: **25 passed, 0 failed, 0 skipped**; two pre-existing FastAPI `on_event` deprecation warnings.
- `node --test web/test-admin-dashboard.js`: **9 passed, 0 failed, 0 skipped**.
- Standalone regressions passed: backend/auth 43/43; evidence security 30/30; admin 37/37; frontend/ONNX integration 43/43; static routing 7 checks; map/authority routing 59/59; PDF reports 32/32; e2e lifecycle 14/14.
- One initial isolated map script invocation failed before endpoint checks because the harness had not initialized its temporary database. Rerunning after `init_db()` passed all 59 checks; no application fix was needed.
- Existing SQLite database was queried read-only: 79 users, 73 complaints, and 0 appended-evidence rows. A SQLite backup copy initialized successfully; all complaint/evidence counts were preserved and `complaint_evidence` remained available. The repository database counts were unchanged after browser verification.
- Frontend scan found no JWT-like values, hard-coded secret assignments, or token query parameters. Application source has no credential/token logging; CORS was inspected and left unchanged.
- Browser: model loaded and produced sample-image detections; citizen registration and the empty complaint state worked on the unified local server. Desktop and narrow viewport layouts showed no horizontal overflow. Browser check used a temporary database; the temporary server was stopped. Seven UUID JPEGs created by standalone test scripts were verified as new test outputs and removed; pre-existing uploads were preserved.
- Full admin visual review, camera permission/use, video playback, and an audio alert during live media were not manually verified. No camera/microphone permission was granted; the repository contains no video test clip. Automated API/UI helper and ONNX regression coverage passed.
- `git diff --check` reports only the inherited blank line at `.gitignore:23` and trailing whitespace in the pre-existing `web/index.html` diff (line numbers shifted as this task added code); no new whitespace issue was introduced. The `web/authorities.json` LF-to-CRLF message is Git's existing working-copy warning.

**Risks/Debt:**
- The roadmap remains **Verifying**, not Complete, until an authorized manual review covers the admin layout and live camera/video/audio paths.
- Status transition history is not stored; nearby matching scans coordinates in application code; the admin dashboard/heatmap uses the latest 100 records and approximate coordinate-grid hotspots.
- Backend uses local SQLite and filesystem uploads; production needs persistent protected storage, backups, a generated production `ROADGUARD_SECRET_KEY`, and a verified `CORS_ORIGINS` allowlist for the actual frontend deployment.
- No commits were made. Pre-existing changes in `.gitignore`, `web/authorities.json`, and the large pre-existing `web/index.html` worktree diff were preserved.

**Next Wave TODO:**
- In an authorized browser session, visually inspect the admin dashboard at desktop and narrow widths, then exercise camera/video states and the enabled/muted audio path with an approved device and sample clip.

## Phase 8 Summary — Separate Admin Login Section

**Objective:** Add a separate admin entry and login form that accepts only existing administrator accounts while preserving citizen authentication and backend authorization.

**Changes:**
- Added a distinct Admin Login header control and dedicated email/password dialog with no registration route.
- Reused `/api/auth/login`; admin role is checked before writing the existing sessionStorage token/user values. Invalid credentials and citizen roles receive clear inline errors. A failed admin attempt does not alter an existing session.
- Successful admin sign-in opens the existing municipal dashboard. Existing role-aware dashboard visibility, client dashboard guard, backend `require_admin`, and logout/session cleanup remain unchanged.
- Citizen login and registration dialog and API handlers are unchanged.

**Files Touched:**
- `web/index.html`
- `web/test-admin-login.js`
- `.gsd/SPEC.md`
- `.gsd/ROADMAP.md`
- `.gsd/plans/08-admin-login.md`
- `.gsd/STATE.md`

**Verification:**
- `node --test web/test-admin-login.js web/test-admin-dashboard.js`: **14 passed, 0 failed, 0 skipped** (admin success, invalid credentials, citizen rejection before session storage, citizen auth separation, logout cleanup, and direct dashboard citizen guard).
- `python -X utf8 -u backend/test_backend.py` (outside sandbox): **43/43 passed**, including citizen/admin login, role response, citizen denial on admin endpoints, and token-protected auth flows.
- `python -X utf8 -u backend/test_admin_dashboard.py` (outside sandbox): **37/37 passed**, including admin login and 401/403 RBAC checks.
- `python -X utf8 -m pytest backend/test_jwt_configuration.py -q`: **7 passed**.
- `python -X utf8 -m pytest -q` (outside sandbox): **25 passed, 0 failed, 0 skipped**; two existing FastAPI `on_event` deprecation warnings.
- Manual browser check on the isolated local demo: admin login reached the existing dashboard; invalid credentials showed “Incorrect email or password”; a citizen login through Admin Login was rejected without granting a session; admin logout returned to the signed-out header; existing citizen login succeeded and the separate Admin Login control remained visible. Sample model loaded during the browser check. No production account, repository database, or existing uploads were used.
- Captured browser screenshot showing the updated header with separate Admin Login and the authenticated citizen navigation.
- Backend login endpoints, RBAC dependencies, database schema, and dependencies were not changed.
- No commits were made, per task instruction. The sandboxed first backend script attempt stalled during TestClient startup without output; its outside-sandbox rerun completed successfully.
- `git diff --check` was reviewed. It still reports the inherited `.gitignore` blank line and whitespace already present in the large pre-existing `web/index.html` diff; the new admin-login lines have no trailing whitespace. Git also notes the existing `web/authorities.json` LF/CRLF working-copy conversion.

**Risks/Debt:**
- Admin and citizen login share the same browser session storage by design; a successful admin login replaces the signed-in session, and logout clears it as before.
- The roadmap remains globally **Verifying** because Phase 7's unrelated manual camera/video/audio and responsive checks remain pending.

**Next Wave TODO:**
- None for Phase 8.

## Phase 9 Summary — Citizen Photo Dataset Pipeline

**Objective:** Add isolated multi-format citizen-image preparation and read-only dual test-split evaluation without changing training or production inference.

**Changes:**
- Completed strict Pascal VOC, COCO JSON and YOLO TXT ingestion with the canonical ordered four-class map, all-or-quarantine validation, path/content namespacing, optional incident manifest IDs, EXIF metadata, exact duplicate quarantine, perceptual/metadata review candidates, deterministic incident-level splitting, baseline checksums, and isolated citizen/combined outputs.
- Added independent dual-checkpoint test evaluation with checkpoint/dataset class compatibility checks, paired test image/label validation, global/per-class metrics, and `null` for unavailable or non-finite values.
- Kept outputs protected from overwriting source directories and `data/yolo`; shortened staging paths for Windows compatibility.

**Files Touched:**
- `src/prepare_citizen.py`
- `src/evaluate_dual.py`
- `tests/test_prepare_citizen.py`
- `.gsd/plans/09-citizen-photo-dataset-pipeline.md`
- `.gsd/ROADMAP.md`
- `.gsd/STATE.md`

**Verification:**
- `python -m pytest tests/test_prepare.py tests/test_prepare_citizen.py -q`: **24 passed** after citizen dataset generation.
- The real `data/yolo` baseline and `data/raw/India` reference tree were present. Baseline validation passed; all 15,413 baseline files retained the pre-generation tree digest `f0caa456928840477e8b2a12b6baa59d2be50e08626612eaff8a1d282a4daf6e`.
- Generated `data/yolo_citizen` with **659 images** (461 train / 99 val / 99 test), 1,065 pothole boxes, 50 exact internal duplicate exclusions, and four corrupt annotations quarantined. Fifteen boundary corrections are in `correction_report.csv`; 37 similarity candidates remain review-only.
- Generated `data/yolo_combined`; train/validation contain the corresponding citizen additions, while its test split matches the 775-image frozen RDD test set. The 99 citizen test image/label pairs remain in `data/yolo_citizen/test` only.
- Full output checks confirmed paired labels, strict citizen box bounds, class ID 3 only, deterministic singleton clusters (no incident manifest supplied), and zero citizen-test leakage into train/validation or the frozen RDD test split.
- Production ONNX SHA-256 remained `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9`. No training, export, inference change, or dataset source modification occurred.
- Detailed evidence and exact commands are in `docs/CITIZEN_DATASET_GENERATION_REPORT.md`.

**Risks/Debt:**
- The frozen RDD baseline contains 118 label rows with six-decimal boundary excesses within `1e-5`; those files were preserved without correction. The generated citizen labels all satisfy strict normalized bounds.
- No incident IDs were supplied; all citizen images were split as singleton clusters. Thirty-seven visual/metadata candidates remain for human review and do not establish clusters or remove images.
- Dual checkpoint evaluation was not part of this dataset-generation task and was not run.

**Next Wave TODO:**
- If separately authorized, run dual test evaluation with a compatible existing checkpoint; do not train as part of this dataset-generation completion.

## Phase 10 Summary — Experimental Citizen Model Candidate

**Objective:** Export the verified epoch-38 YOLO11n checkpoint to an isolated ONNX candidate and integrate it as explicit browser opt-in while preserving production as default.

**Changes:**
- Exported `runs/citizen_phase1/yolo11n_combined_controlled_20261120/weights/best.pt` to `web/models/yolo11n_citizen_candidate.onnx` (10,627,035 bytes; SHA-256 `c76bb62f83ea4985164b6a440c7f9d0ffc764d18c78cda48f93e53a4f3b0a114`). Used 640 input, opset 17, static batch, CPU export, `simplify=False` because the offline project environment lacks onnxslim.
- Added a reversible explicit model selector in `web/index.html`; production remains the default. Production load enables the selector; switching waits for queued inference and non-blockingly reprocesses the current still image. Added `web/test-model-selector.js` coverage for selector default, queued switching, still-image reprocessing, and load failure fallback.
- Added `docs/CANDIDATE_MODEL_EXPORT_AND_INTEGRATION_REPORT.md`.

**Verification:**
- ONNX checker passed; input `[1,3,640,640]`, output `[1,8,8400]`, four expected class IDs, opset 17. Python ONNX Runtime loaded both production and candidate.
- On 24 train-split images, raw output mean absolute difference averaged `0.0000133`; the application's confidence filter/NMS matched all 20 output detections within `<0.001` confidence and `<0.05` pixel coordinate difference.
- `node --test web/test-model-selector.js web/test-admin-login.js web/test-admin-dashboard.js`: **17 passed**.
- Existing static routing check passed; existing frontend integration suite passed **43/43** using an isolated DB and a cleaned-up unique upload. Candidate static serving returned HTTP 200 with the expected checksum.
- Production model SHA-256 remained `a93a8e1735aaf6cd502d13be54684b6335eb8cca1eec270d053e43550531e1f9`; epoch-38 checkpoint remained `e8285d2f62bfafdbfff6f7aa4e77e1d8d92ac1ffece27852378ea5bb4aab1fbb`. All 1,550 RDD test files still match the frozen integrity manifest; citizen test file counts remain 99 image/label pairs.
- Chrome 157 with ONNX Runtime Web 1.20.1/WASM loaded both paths; RDD and citizen train-split inference rendered, switching back worked, and a missing candidate correctly fell back to production.
- No training, dataset writes, test-set candidate evaluation, production replacement, or deployment occurred.

**Risks/Debt:**
- A simplified export could not be produced offline because the project venv lacks ONNX simplification dependencies. Candidate graph export and CPU ONNX Runtime loading passed without simplification.
- Export simplification remains unavailable in the offline environment; the unsimplified graph passed browser WASM loading and inference. Phase 10 remains **Verifying** pending product review of this experimental candidate.

**Next Wave TODO:**
- Keep production selected by default pending review; do not deploy or replace the production ONNX in this phase.
