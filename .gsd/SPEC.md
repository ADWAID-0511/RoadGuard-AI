# SPEC.md — Production JWT Secret Hardening

> **Status**: `FINALIZED`
>
> Scope and acceptance criteria were completed for this focused security change.

## Vision
RoadGuard AI must not run in production with a predictable JWT signing secret, while remaining easy to start for local development and preserving its existing authentication behavior.

## Goals
1. **Require production configuration** — Production must use an environment configured JWT signing key with at least 32 characters.
2. **Fail safely** — Missing or invalid production configuration must stop application import/startup with a generic error that never includes secret values.
3. **Preserve development** — Local development defaults to a clearly development-only fallback; a supplied environment secret continues to work.
4. **Prove behavior** — Add focused automated coverage for development, valid production, and invalid production configurations.

## Non-Goals (Out of Scope)
- Changing CORS origins, deployment behavior, routes, token claims, expiry, algorithms, or password handling.
- Changing the database schema, frontend, YOLO model, or complaint/evidence authorization.
- Adding deployment integrations or unrelated security changes.

## Constraints
- Preserve all existing authentication and role-based access behavior.
- Do not alter pre-existing user changes outside the minimal files needed for this task.
- Production is selected with `ROADGUARD_ENV=production`; default environment is development.
- Production key is configured with `ROADGUARD_SECRET_KEY`, must be at least 32 characters, and must not be the development fallback or a low-diversity placeholder.
- No secret value may appear in logs or raised error text.

## Success Criteria
- [x] Production configuration without `ROADGUARD_SECRET_KEY` fails at startup with a generic message.
- [x] Production configuration with a key shorter than 32 characters fails at startup with a generic message.
- [x] Production configuration rejects the development fallback and low-diversity placeholders.
- [x] Production configuration with a valid key loads and signs/verifies JWTs.
- [x] Development starts without an explicit key using only a development fallback; an explicitly supplied key is honored.
- [x] Focused tests cover all configuration outcomes and do not expose secret values.
- [x] Existing CORS configuration and authentication flow remain unchanged.

## Technical Requirements

| Requirement | Priority | Notes |
|-------------|----------|-------|
| Environment aware JWT key loading | Must-have | Production requires explicit key; development keeps local default. |
| Startup validation | Must-have | Generic `RuntimeError`, no key material in message. |
| Focused tests | Must-have | Isolate configuration cases from imported app state. |
| CORS review | Must-have | Document current behavior; do not change without frontend deployment requirements. |

---

*Last updated: 2026-11-19*

## Task Addendum — Live Detection Experience

### Scope
Improve the browser UI around the existing YOLO11n ONNX pipeline without changing model, preprocessing, decoding, NMS, or confidence behavior. Show live frame-rate and ONNX inference latency with explicit measurement semantics; update hazard totals and per-class counts from each completed frame; surface camera/video processing, failure, and completion states; and add opt-in, muted-by-default audio alerts for detections at confidence 0.65 or higher. Serialize inference calls and rate-limit audio alerts. Keep existing file/image behavior and UI responsive.

### Acceptance Criteria
- [x] Live metrics report completed-frame cadence and time spent in `session.run` without making benchmark claims.
- [x] Live hazard total and per-class counts update from the current frame's detections.
- [x] Camera/video errors and video completion receive clear UI states; unsupported camera APIs and permissions are handled.
- [x] Audio alerts are opt-in, muteable, thresholded, and do not repeat every frame for a persistent detection.
- [x] Source changes cannot overlap ONNX inference loops or allow stale loops to continue.
- [x] Existing frontend/detection regressions pass; model and detection logic remain unchanged.

## Task Addendum — Secure Upload Content Validation

### Scope
Validate uploaded complaint evidence using actual decoded image contents. Continue to support only single-frame JPEG, PNG, and WebP, preserve the existing optional image field, authenticated complaint submission, storage directory, UUID-based filenames, ownership controls, and response behavior. Reject inconsistent MIME declarations, invalid or unsupported files, files above 20 MiB, and images above 25 megapixels with clear safe errors. Do not change frontend behavior, YOLO, database schema, or unrelated APIs.

### Acceptance Criteria
- [x] Valid single-frame JPEG, PNG, and WebP uploads are accepted and stored with UUID names and canonical extensions derived from decoded format.
- [x] MIME type mismatch, unsupported type, malformed or animated image, oversized upload, and excessive dimensions are rejected before storage or complaint creation.
- [x] Upload reading stops once the configured byte cap is exceeded.
- [x] Existing complaint submission without evidence and authenticated evidence-security behavior remain functional.
- [x] Focused tests and evidence-security regressions pass.
- [x] Frontend, YOLO, database schema, and unrelated endpoints remain unchanged.

## Task Addendum — Municipal Admin Dashboard Usability

> **Status**: `FINALIZED`

### Scope
Improve the existing admin-only municipal complaint dashboard using its current complaint list and status update APIs. Highlight all loaded SUBMITTED high-severity complaints in a priority queue, export the current status/severity/search result as CSV, provide confirmed quick actions for ACKNOWLEDGED, IN_PROGRESS, and RESOLVED through the existing PATCH route, summarize the currently loaded records by severity, and clarify loading, error, and empty states. Keep admin authentication/RBAC, APIs, database, and complaint fields unchanged.

### Acceptance Criteria
- [x] Priority Actions shows loaded SUBMITTED high-severity complaints with a clear count and inspector navigation.
- [x] CSV exports only complaints matching the active server filters and search; values are safely quoted and spreadsheet formula prefixes are neutralized.
- [x] Quick status actions use existing admin PATCH API and require confirmation; citizens remain denied by existing RBAC.
- [x] Status and severity summaries are derived only from loaded data and clearly labeled.
- [x] Loading, retryable error, filtered-empty, and no-data states are clear; overlapping refreshes cannot replace newer results.
- [x] Focused frontend checks and existing admin/backend regressions pass; no unrelated behavior/schema/API changes.

## Task Addendum — Road Damage Heatmap

> **Status**: `FINALIZED`

### Scope
Add a separate admin-only Leaflet hotspot map inside the existing municipal dashboard. Derive hotspots only from complaints returned by the existing admin-only complaint API, and use only actual finite GPS coordinates in WGS84 ranges. Cluster nearby points into approximate 100-meter grid cells for density display. Provide date range and severity filters, with count and low/medium/high distributions in each hotspot popup. Do not add endpoints, dependencies, inferred coordinates, citizen identifiers, schema changes, or alter existing markers and authentication.

### Acceptance Criteria
- [x] Dedicated heatmap uses the existing Leaflet/OpenStreetMap setup and never changes the existing marker map behavior.
- [x] Missing, non-finite, and out-of-range coordinates are excluded; zero latitude/longitude remain valid.
- [x] Date and severity filters are applied to loaded complaint records before hotspots are prepared.
- [x] Hotspot inspection shows aggregate complaint count and severity distribution only.
- [x] Heatmap stays within the existing admin-only dashboard and only consumes the admin-protected endpoint.
- [x] Focused coordinate/data/filter/auth tests and existing map/admin/backend regressions pass.

## Task Addendum — Citizen Complaint Tracking

> **Status**: `FINALIZED`

### Scope
Improve citizen-owned complaint details with an honest workflow timeline that highlights only the current status, submitted/latest-update dates, and available municipal notes. Show nearby complaint summaries within a bounded default radius when the complaint has valid GPS, without disclosing citizen identity, exact neighbor coordinates, or evidence paths. Allow the owning citizen to append validated JPEG/PNG/WebP evidence to an existing complaint. Add an additive evidence table and owner-authorized evidence list/upload/image endpoints because the existing `image_path` stores one original file. Keep status/admin notes read-only to citizens and preserve current auth/RBAC and evidence-file protections.

### Acceptance Criteria
- [x] Timeline lists SUBMITTED → ACKNOWLEDGED → IN_PROGRESS → RESOLVED/REJECTED, marks only the current status, and does not fabricate historical status transitions.
- [x] Complaint detail shows submission date, latest update date, current status, and available admin notes.
- [x] Similar complaints are matched only when GPS is valid and within the default 500 m threshold; response excludes citizen identity, exact coordinates, address, notes, and evidence paths.
- [x] Only the complaint owner can append evidence; uploaded evidence reuses existing content/type/size/dimension validation and UUID storage.
- [x] Evidence listing and image retrieval preserve owner/admin access rules; citizens cannot alter status/admin notes.
- [x] Loading, errors, retry, empty, and no-GPS states are understandable.
- [x] Focused tests and existing backend, evidence-security, upload, and frontend regressions pass.

## Task Addendum — Final Integration, Testing, Bug Fixes and Documentation

> **Status**: `FINALIZED`

### Scope
Run the relevant project test suites and inspect current routes, UI, database initialization, model/training artifacts, and existing documentation. Verify that detection, citizen, evidence, nearby summary, admin, map/heatmap, and PDF flows integrate without weakening authentication, evidence authorization, or upload validation. Update README and related operational/project documentation to match the code and supported claims. Make only minimal fixes for confirmed integration regressions; do not add features, retrain/replace models, alter unrelated user changes, delete data, or commit.

### Acceptance Criteria
- [x] All runnable relevant tests are executed and their actual results recorded.
- [x] Authorization, upload validation, evidence path protections, and database initialization behavior are reviewed and regression-tested.
- [x] Secret/token leakage review is completed for source and logs without exposing credential values.
- [x] Desktop/mobile browser checks were completed for the available citizen and detection surfaces; camera permission, video playback, live audio alerts, and admin visual review are explicitly listed as pending.
- [x] README and related project docs accurately describe architecture, setup, environment, APIs, workflows, model/training claims, testing, and limitations.
- [x] `git diff` and `git diff --check` are reviewed, with pre-existing worktree issues distinguished from this task.
- [x] GSD state records final test evidence; the roadmap remains verifying because the listed manual checks are incomplete.

### Constraints
- Preserve all pre-existing worktree modifications and user data; no commits.
- No new features, dependencies, schema changes, or architectural rewrites.
- Do not state unsupported performance, accuracy, integrations, or deployment claims.

## Task Addendum — Separate Admin Login Section

> **Status**: `FINALIZED`

### Scope
Add a clearly distinct Admin Login option to the existing website header and a dedicated email/password login panel. Authenticate through the existing `/api/auth/login` endpoint, accept and persist a session only when its returned user has `role="admin"`, then open the existing municipal dashboard. Invalid credentials and citizen accounts receive clear errors. Keep Citizen Login and Registration unchanged, expose no admin registration, and reuse the existing session storage, logout behavior, dashboard, and backend RBAC.

### Acceptance Criteria
- [x] Header provides a distinct Admin Login option without merging it into the citizen login/register dialog.
- [x] Admin panel submits email/password to the existing login API and only installs the returned session for an admin role.
- [x] Invalid credentials and a valid citizen account show clear errors without creating/replacing a session.
- [x] Successful admin login opens the existing municipal dashboard; direct dashboard access remains guarded in frontend and backend RBAC remains unchanged.
- [x] Existing admin logout clears the session; citizen login and registration behavior remains unchanged.
- [x] Focused browser-logic tests cover admin success, invalid credentials, citizen rejection, logout, direct dashboard gating, and citizen auth compatibility.

### Constraints
- Do not create admin accounts or hardcode credentials in the frontend.
- Do not modify backend auth endpoints, authorization dependencies, database schema, or role behavior.
- Preserve all pre-existing worktree changes and user data; do not commit.

## Task Addendum — Citizen Photo Dataset Pipeline

> **Status**: `FINALIZED`

### Scope
Add an isolated, reproducible citizen-photo preparation pipeline and read-only dual checkpoint evaluator without changing the existing RDD2022 preparation/training scripts, datasets, checkpoint files, deployed ONNX model, browser inference, or production application. The provided task description is the approved revised technical specification. Format, class-map, metadata, clustering, split, duplicate, integrity and missing-input behaviors are made explicit below.

### Taxonomy and Annotation Rules
- Canonical ordered taxonomy is `longitudinal_crack` (0, `D00`), `transverse_crack` (1, `D10`), `alligator_crack` (2, `D20`), `pothole` (3, `D40`). Accept only these canonical labels or exact RDD codes (case-insensitive); YOLO requires explicit `--yolo-classes` names in ID order.
- Caller must select Pascal VOC XML, COCO JSON, or YOLO TXT explicitly. An image with missing, malformed, unknown-class, out-of-bounds, non-finite, or degenerate annotations is quarantined as a whole; coordinates are never clamped or repaired. The report records source and reason without rewriting the source.
- Images receive deterministic namespaced IDs from normalized relative source path and content SHA-256. An optional CSV manifest maps image-relative paths to external incident IDs. EXIF date/time and GPS are extracted when present.
- Only explicit manifest incident IDs merge images into a cluster. Similarity or approximate EXIF matches only create review candidates and never establish a shared incident automatically.
- Exact image duplicates found anywhere under the caller-supplied complete RDD2022 root are quarantined. Internal citizen exact duplicates are deterministically quarantined after the first path. Perceptual matches are reported for human review and retained unless also exact duplicates.
- Split whole clusters deterministically toward 70/15/15 by image count; do not rebalance classes or divide a cluster. Create fresh `data/yolo_citizen/` and `data/yolo_combined/` only when both destinations are absent and required inputs (`--images`, `--annotations`, full `--rdd-root`, frozen `--baseline-yolo`) validate. The existing `data/yolo/` is read-only.
- Capture SHA-256 for every frozen baseline test image and label before and after assembly; require source and combined test checksums to match. Do not create either output if required data are absent or validation fails.

### Evaluator Rules
- `src/evaluate_dual.py` requires an existing checkpoint, frozen RDD YAML and citizen YAML, and matching exact 4-class ordered names. It performs two separate `model.val(... split="test")` calls, reports global precision/recall/mAP50/mAP50-95 and per-class precision/recall/AP50/AP50-95, and does not train, fine-tune, export, or alter any model/checkpoint.
- Evaluation output path is explicit or deterministic and must not already exist; report missing files and unavailable classes as errors/null metrics, never fabricated values.

### Acceptance Criteria
- [ ] VOC, COCO and YOLO TXT parsers enforce the four-class taxonomy and strict box validity with per-image quarantine reporting.
- [ ] Namespacing, manifest IDs, EXIF extraction, duplicate checks, perceptual review, conservative incident grouping and cluster-level deterministic approximate splits are reproducible.
- [ ] Both outputs are created only from fully valid supplied inputs; source `data/yolo` is not modified and frozen test checksums are preserved.
- [ ] Missing required inputs fail clearly without creating partial datasets; no network/download or training is triggered.
- [ ] Dual evaluator independently evaluates both test splits and reports global/per-class metrics for an existing compatible checkpoint only.
- [ ] Focused synthetic tests cover formats, invalid annotations, duplicate detection, collisions, clustering, reproducibility, leakage, missing inputs, integrity preservation and evaluator compatibility/reporting.

### Constraints
- No dataset downloads, training/fine-tuning, new production inference behavior, modifications to `src/prepare.py` or `src/train.py`, existing data, weights, ONNX files or application code.
- New generated datasets are reproducible and isolated; existing output paths cause a safe refusal, never overwrite.
- Never infer citizen dataset size, format, metadata availability, quality, baseline performance or thresholds as achieved.
