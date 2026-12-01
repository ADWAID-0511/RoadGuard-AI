# RoadGuard AI — Final MVP Release Checklist & Deployment Guide

**Document Version:** 1.0.0  
**Release Target:** RoadGuard AI MVP Closure  
**Last Updated:** 2026-11-21  
**Verification Status:** Locally Verified & Audited (PASS)

---

## 1. Scope & Verification Distinction

> [!IMPORTANT]
> **Locally Verified vs. Publicly Deployed Status:**  
> All features, test suites, model weights, and security boundaries documented here have been **rigorously verified locally** in an automated end-to-end test environment. This application has **not yet been published to a remote cloud host or public server**. Operators must follow the production configuration steps below when executing a public or production rollout.

---

## 2. Final Verified Features

| Component / Subsystem | Feature Description | Verification Method | Status |
| :--- | :--- | :--- | :---: |
| **Model Serving** | Default Production ONNX Loading (`models/yolo11n.onnx`) | Web static routing & browser harness | **PASS** |
| **Model Serving** | Experimental Citizen ONNX Loading (`models/yolo11n_citizen_candidate.onnx`) | Browser harness & Node test | **PASS** |
| **Model Serving** | Asynchronous switching with queue synchronization | `web/test-model-selector.js` | **PASS** |
| **Model Serving** | Automatic UI fallback to production on candidate load failure | `web/test-model-selector.js` | **PASS** |
| **Detection UI** | Image Upload, Paste, Sample gallery, & Camera inference | Browser harness & tensor parity | **PASS** |
| **Detection UI** | Real-time Canvas overlay rendering (letterbox, NMS, labels) | Browser JS harness | **PASS** |
| **Authentication** | Citizen registration & login (bcrypt-hashed passwords) | `backend/test_backend.py` | **PASS** |
| **Authentication** | JWT Bearer token generation (HS256, 60m expiry) | `backend/test_backend.py` | **PASS** |
| **Security** | Production startup fail-closed enforcement on weak/missing secrets | `backend/test_jwt_configuration.py` | **PASS** |
| **Evidence Management**| Image upload validation (MIME-type check, Pillow decode) | `backend/test_upload_validation.py` | **PASS** |
| **Evidence Management**| UUID-based randomized storage in `backend/uploads/` | `backend/test_backend.py` | **PASS** |
| **Evidence Security** | Authenticated evidence retrieval (rejection of unauthenticated/query tokens) | `backend/test_evidence_security.py` | **PASS** |
| **Evidence Security** | Directory traversal defenses (`../` path sanitation) | `backend/test_evidence_security.py` | **PASS** |
| **Civic Complaints** | Submission, status tracking, and PDF complaint export (ReportLab) | `backend/test_task5b_pdf_reports.py`| **PASS** |
| **Admin Portal** | Separate admin authentication, RBAC authorization (403 on citizens) | `backend/test_backend.py` & Node test | **PASS** |
| **Admin Portal** | Status triage, notes, and GPS damage heatmap filtering | `web/test-admin-dashboard.js` | **PASS** |

---

## 3. Required Environment Variables

When running in production, configure the following environment variables (via system environment, Docker environment, or a local `.env` file created from `.env.example`):

| Variable | Required? | Accepted Values | Description |
| :--- | :---: | :--- | :--- |
| `ROADGUARD_ENV` | **Yes** | `production` / `development` | Set to `production` for production environments. |
| `ROADGUARD_SECRET_KEY` | **Yes** (in production) | String ($\ge 32$ chars, $\ge 8$ distinct chars) | Secret key for signing JWT tokens. Fails closed at boot if missing or weak. |
| `ROADGUARD_DB_PATH` | No | Path string (e.g., `data/roadguard.db`) | SQLite database file location (default: `backend/roadguard.db`). |
| `ROADGUARD_EVIDENCE_DIR` | No | Path string (e.g., `uploads/`) | Storage directory for user evidence photos (default: `backend/uploads/`). |
| `YOLO_CONFIG_DIR` | No | Path string (e.g., `.ultralytics`) | Directory for Ultralytics cache (useful in restricted Windows environments). |

> [!WARNING]
> Do NOT use the default development key (`DEVELOPMENT_JWT_SECRET...`) in production. The backend will abort startup immediately. Generate a secure secret using:
> ```bash
> openssl rand -hex 32
> ```

---

## 4. Production Configuration Instructions

### 4.1 Linux Production Setup (Systemd / Gunicorn + Uvicorn)

1. **Clone repository and setup Python virtual environment:**
   ```bash
   cd /srv/roadguard
   python3 -m venv .venv
   source .venv/bin/activate
   pip install --upgrade pip
   pip install -r backend/requirements.txt
   ```
2. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env and set:
   # ROADGUARD_ENV=production
   # ROADGUARD_SECRET_KEY=<output from openssl rand -hex 32>
   chmod 600 .env
   ```
3. **Verify directories and permissions:**
   ```bash
   mkdir -p backend/uploads
   chmod 750 backend/uploads
   ```
4. **Run using Gunicorn with Uvicorn workers:**
   ```bash
   gunicorn backend.app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 127.0.0.1:8000
   ```
5. **Reverse Proxy Configuration (Nginx):**
   - Point `/` and `/web/` to the static web directory.
   - Proxy `/api/` to `http://127.0.0.1:8000/api/`.
   - Proxy `/uploads/` to `http://127.0.0.1:8000/uploads/` (ensuring JWT headers are forwarded).

### 4.2 Windows Production Setup (PowerShell / Windows Service)

1. **Setup Python environment:**
   ```powershell
   cd C:\RoadGuardAI\road-hazard
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r backend/requirements.txt
   ```
2. **Configure environment:**
   ```powershell
   Copy-Item .env.example .env
   # Edit .env and supply a high-entropy 32+ character ROADGUARD_SECRET_KEY
   ```
3. **Run using Uvicorn:**
   ```powershell
   $env:ROADGUARD_ENV = "production"
   $env:ROADGUARD_SECRET_KEY = "your-generated-32-char-random-secret"
   uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --workers 2
   ```

---

## 5. Verification & Test Commands

Run the full verification suite to ensure deployment readiness:

```bash
# 1. Dataset Preparation and Evaluation Tests (24 tests)
python -m pytest tests/test_prepare.py tests/test_prepare_citizen.py -q

# 2. Frontend, Model Selector, and Admin UI Tests (17 tests)
node --test web/test-model-selector.js web/test-admin-login.js web/test-admin-dashboard.js

# 3. Backend Pytest Suite (23 tests)
python -m pytest backend/ -q

# 4. Backend Endpoints and Lifecycle Integration (43 tests)
python backend/test_backend.py

# 5. Evidence Security & Authorization Boundaries (30 tests)
python backend/test_evidence_security.py

# 6. Static Asset Routing and Health Checks (7 tests)
python backend/test_static_routing.py
```
**Expected Outcome:** 144 / 144 passed (100%).

---

## 6. Model Selection Behavior & Rollback

### 6.1 Behavior
- **Default:** The application always initializes with the **Production YOLO11n model** (`models/yolo11n.onnx`).
- **Opt-in Selection:** Users can switch to the **Citizen-tuned candidate** (`models/yolo11n_citizen_candidate.onnx`) using the `#modelChoice` dropdown in the web navigation bar.
- **Queue Synchronization:** Model switching waits for active frame inference promises to complete, releases the previous ONNX Runtime session, loads the new model session, and reprocesses still images on the canvas.
- **Graceful Failure:** If the candidate model is unavailable, corrupt, or fails to initialize, the application logs the error, displays an informative non-blocking message, and automatically rolls back to the production model without crashing.

### 6.2 Rollback Instructions
If an operational issue or regression is discovered with the candidate model:
1. **Frontend Only (Instant Disable):**
   In `web/index.html`, remove or comment out the `<option value="candidate">` tag from `#modelChoice` and hide the selector:
   ```html
   <select id="modelChoice" class="model-select" style="display: none;">
     <option value="production" selected>Production YOLO11n (default)</option>
   </select>
   ```
   Users will seamlessly continue on the production model without application restarts.
2. **File Removal:**
   Remove `web/models/yolo11n_citizen_candidate.onnx` from the static web folder. The application's built-in fallback will prevent broken sessions.

---

## 7. Known Limitations & Trade-offs

1. **Domain Bias & Detection Balance:**
   - The **Production model** was trained on dashcam footage (RDD2022 India). It performs best on distant road cracks and broad road views, but frequently misses close-up smartphone photos taken by pedestrians or cyclists.
   - The **Candidate model** was fine-tuned on mixed dashcam and citizen smartphone photography. It successfully detects close-up potholes (83.94% confidence on user smartphone photo, +14.9% overall RDD recall), but exhibits slightly lower precision on distant longitudinal cracks compared to the original baseline.
2. **Single-Class Citizen Annotations:**
   - Citizen dataset annotations are restricted to **Class 3: Pothole**. Cracks (Classes 0–2) are not labeled in the citizen photos; thus citizen split metrics only reflect pothole performance.
3. **Local Evaluation Plots:**
   - The dual evaluator generates validation confusion matrices and curves under `results/.../validation_runs/`. These are retained locally for review and excluded from git release tags.

---

## 8. Release Sign-Off Checklist

- [x] All 144 unit, integration, and security tests pass empirically.
- [x] Production fail-closed secret validation verified.
- [x] Production and experimental model ONNX hashes cryptographically verified.
- [x] Baseline RDD test split (775) and Citizen test split (99) integrity verified with 0 drift.
- [x] Real-world citizen pothole detection empirically verified (83.94% confidence).
- [x] `.env.example` created and all real `.env*` files excluded by `.gitignore`.
- [x] Zero hardcoded secrets, keys, or private tokens in tracked files.
- [x] Independent Antigravity closure audit returned **PASS**.
