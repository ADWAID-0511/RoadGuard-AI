# Project Status: RoadGuard AI

**Date:** 2026-11-20  
**Repository:** [https://github.com/ADWAID-0511/RoadGuard-AI](https://github.com/ADWAID-0511/RoadGuard-AI)  
**Status:** Historical implementation notes; see the final integration update at the end of this document and the README for current setup and limitations.

---

## 1. Executive Summary

RoadGuard AI is an end-to-end civic AI platform that detects potholes and road cracks using computer vision and manages them through a transparent, accountable municipal tracking system.
- **Computer Vision (Client-Side & Server):** YOLO11 nano model (`web/models/yolo11n.onnx`, 10.6 MB) fine-tuned on 7,706 real Indian road damage images (RDD2022 India). Untouched, running client-side (ONNX WASM) and verified via Python.
- **Backend Service:** FastAPI REST API with SQLite database supporting role-based access (`citizen` / `admin`), JWT bearer authentication, multi-part evidence photo upload, and complete complaint tracking lifecycles (`SUBMITTED` -> `ACKNOWLEDGED` -> `IN_PROGRESS` -> `RESOLVED` / `REJECTED`).
- **Interactive Complaint Map (Leaflet / OSM):** Live geolocation map inside Municipal Admin Dashboard plotting complaints with valid WGS84 GPS coordinates (including finite zero values), color-coded by status with detailed popups and instant inspector navigation. Complaints without GPS are strictly separated and counted under "Location unavailable".
- **Citizen Location Preview:** Mini-map in citizen's complaint drawer rendering incident coordinates, address, and live marker, or displaying "Location unavailable" when GPS is not supplied.
- **Assisted Authority Routing:** Real Indian civic portals (BBMP, BMC, MCD, GCC, GHMC, PMC, NHAI/MoRTH) with verified complaint URLs and helplines. If unverified, cleanly displays "Authority needs manual verification" with assisted routing disclaimers.
- **Downloadable PDF Evidence Reports:** Server-side PDF generation (`GET /api/complaints/{id}/report.pdf`) using ReportLab. Delivers official civic-styled reports containing branding, tracking ID, filing citizen details, GPS/address, AI hazard counts/boxes/confidence breakdown, high-resolution evidence photo with aspect ratio preservation, latest municipal status & action notes, and civic disclaimer.
- **Empirical Test Coverage:**
  - Backend Unit & Core RBAC Tests: 43/43 Passed (100%)
  - Frontend-Backend Integration Tests: 43/43 Passed (100%)
  - Municipal Admin Dashboard Tests: 37/37 Passed (100%)
  - Static File Routing Tests: 7/7 Passed (100%)
  - Task 5A Map & Authority Routing Tests: 59/59 Passed (100%)
  - Task 5B PDF Evidence Reports Tests: 32/32 Passed (100%)
  - Evidence Security & Access Control Tests: 30/30 Passed (100%)
  - Subtotal (Unit, Security & Subsystem Tests): **251/251 Passed (100%)**
  - End-to-End Lifecycle Suite (`backend/test_e2e_lifecycle.py`): **14/14 Passed (100%)**
  - Grand Total Verified Test Assertions: **265/265 Passed (100%)**

---

## 2. System Architecture

```
road-hazard/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI entry point, CORS, static mounts (/uploads, /web, /), Swagger
│   │   ├── database.py        # SQLite schema initialization (WAL mode, foreign keys)
│   │   ├── models.py          # Pydantic schemas for requests, responses & validation
│   │   ├── auth.py            # Passlib bcrypt hashing, JWT access token handling & RBAC
│   │   ├── create_admin.py    # Admin provisioning CLI tool (safe, non-hardcoded)
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── users.py       # POST /api/auth/register, POST /api/auth/login, GET /api/auth/me
│   │       ├── complaints.py  # POST /api/complaints, GET /api/complaints, GET /api/complaints/{id}
│   │       └── admin.py       # GET /api/admin/complaints, PATCH /api/admin/complaints/{id}/status
│   ├── uploads/               # Persistent storage for uploaded photo evidence
│   ├── requirements.txt       # Backend dependencies
│   ├── test_backend.py        # Core backend tests (auth, RBAC, persistence)
│   ├── test_frontend_integration.py # Frontend integration test suite
│   ├── test_admin_dashboard.py      # Admin dashboard & status workflow test suite
│   └── roadguard.db           # SQLite database
├── web/
│   ├── index.html             # Integrated frontend: YOLO detection + Citizen UI + Admin Dashboard
│   ├── authorities.json       # Indian civic bodies & traffic police X handles (BBMP, BMC, etc.)
│   ├── models/yolo11n.onnx    # Fine-tuned YOLO11 hazard detector (10.6 MB)
│   └── samples/*.jpg          # 12 real Indian road test images
├── src/                       # RDD2022 download, prepare, training & export scripts (unchanged)
├── app.py                     # Streamlit desktop detection interface (unchanged)
└── PROJECT_STATUS.md          # Project documentation & progress tracking
```

---

## 3. Database Schema

### Table: `users`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | User identifier |
| `name` | TEXT | NOT NULL | User's full name |
| `email` | TEXT | NOT NULL UNIQUE | Unique login email (RFC-compliant format) |
| `password_hash` | TEXT | NOT NULL | Bcrypt hashed password |
| `role` | TEXT | NOT NULL DEFAULT 'citizen' | `citizen` or `admin` (CHECK constraint) |
| `created_at` | TEXT | NOT NULL ISO8601 | Account creation timestamp |

### Table: `complaints`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Internal complaint ID |
| `complaint_number` | TEXT | NOT NULL UNIQUE | Public tracking number (`RG-YYYYMMDD-XXXXXXXX`) |
| `user_id` | INTEGER | NOT NULL REFERENCES users(id) | Filing citizen's user ID |
| `image_path` | TEXT | NULLABLE | File path to stored evidence image (`uploads/...`) |
| `latitude` | REAL | NULLABLE (-90 to +90) | GPS latitude from EXIF, device GPS, or manual entry |
| `longitude` | REAL | NULLABLE (-180 to +180) | GPS longitude from EXIF, device GPS, or manual entry |
| `address` | TEXT | NULLABLE | Reverse-geocoded road, area, city or manual address |
| `authority` | TEXT | NULLABLE | Responsible civic body (e.g. `@BBMPCOMM`, `@PMCPune`) |
| `description` | TEXT | NULLABLE | Citizen's remarks/description |
| `detection_count` | INTEGER | NOT NULL DEFAULT 0 | Count of detected hazards |
| `detection_data` | TEXT | NOT NULL JSON DEFAULT '{}' | Full YOLO bounding boxes, confidences, classes |
| `severity` | TEXT | NOT NULL DEFAULT 'low' | `low`, `medium`, or `high` |
| `status` | TEXT | NOT NULL DEFAULT 'SUBMITTED' | `SUBMITTED`, `ACKNOWLEDGED`, `IN_PROGRESS`, `RESOLVED`, `REJECTED` |
| `created_at` | TEXT | NOT NULL ISO8601 | Filing timestamp |
| `updated_at` | TEXT | NOT NULL ISO8601 | Last status change timestamp |
| `admin_notes` | TEXT | NULLABLE | Remarks and work orders added by civic admin |

---

## 4. Municipal Admin Dashboard Specification

### A. Role-Gated Access
- **UI Visibility:** The **Admin Dashboard** button (`#btnAdminDash`) is strictly hidden by default and only rendered in the top navigation when an authenticated user has `role === 'admin'`.
- **API Security:** All admin endpoints (`/api/admin/*`) enforce the FastAPI `require_admin` dependency. Requests with a `citizen` token or missing/invalid token are immediately rejected with `403 Forbidden` (`detail: "Admin access required"`) or `401 Unauthorized`.

### B. Real-Time KPI Statistics
The overview panel computes dynamic KPI counts directly from actual complaint records:
1. **Total Filed:** Sum of all recorded complaints.
2. **Submitted:** Complaints awaiting municipal review (`status === 'SUBMITTED'`).
3. **Acknowledged:** Complaints acknowledged by civic authority (`status === 'ACKNOWLEDGED'`).
4. **In Progress:** Work order dispatched, road crew on site (`status === 'IN_PROGRESS'`).
5. **Resolved:** Hazard repaired and certified (`status === 'RESOLVED'`).
6. **Rejected:** Duplicate or out-of-jurisdiction reports (`status === 'REJECTED'`).

### C. Complaint Management Table
- **Data Columns:** Complaint #, Citizen Name & Email, Location Address, Hazard Count, Severity Badge, Status Badge.
- **Dynamic Filters:**
  - Status Filter: `All`, `SUBMITTED`, `ACKNOWLEDGED`, `IN_PROGRESS`, `RESOLVED`, `REJECTED`.
  - Severity Filter: `All`, `low`, `medium`, `high`.
- **Instant Search:** Client-side fuzzy search across Complaint ID, Address/Road, and Citizen Name/Email.

### D. Detailed Inspection Drawer
Clicking any complaint row opens an inspector displaying:
- High-resolution evidence photo with 1-click full-screen link.
- Citizen name, email, and user identifier.
- Incident address and decimal GPS coordinates (`Lat, Lon`).
- Responsible municipal authority handle (`@PMCPune`, `@BBMPCOMM`, etc.).
- Full citizen description and remarks.
- Bounding box telemetry: per-object class label, confidence percentage, and coordinate array.
- Existing municipal action notes and current status.

### E. Status Management & Audit Progression
- Admins select new status (`ACKNOWLEDGED`, `IN_PROGRESS`, `RESOLVED`, `REJECTED`) and input municipal work order notes.
- Browser triggers a confirmation dialogue before dispatching `PATCH /api/admin/complaints/{id}/status`.
- Automatically triggers a background data refresh updating table records, KPI counters, and inspector badges.
- Citizens immediately see updated status badges and municipal progress notes inside their **My Complaints** view.

---

## 5. Actual Test Results

### Suite 1: Core Backend & RBAC Tests (`backend/test_backend.py`)
- **Assertions:** 43/43 Passed (100%)

### Suite 2: Frontend-Backend Integration Tests (`backend/test_frontend_integration.py`)
- **Assertions:** 43/43 Passed (100%)

### Suite 3: Admin Dashboard Tests (`backend/test_admin_dashboard.py`)
- **Assertions:** 37/37 Passed (100%)
```
=================================================================
  RoadGuard AI – Task 4 Admin Dashboard Verification
=================================================================

[1] User Roles & Authentication
  [✓] Register citizen account (201)
  [✓] Citizen login successful (200)
  [✓] Citizen role is 'citizen'
  [✓] Admin login successful (200)
  [✓] Admin role is 'admin'

[2] Seeding Real Complaints with Detection Evidence
  [✓] Complaint 1 submitted (201)
  [✓] Complaint 2 submitted (201)

[3] Admin Endpoint Access Control
  [✓] Citizen access to admin complaints rejected (403)
  [✓] Citizen status update rejected (403)
  [✓] Anonymous admin access rejected (401)

[4] Admin Complaint Listing & Data Enrichment
  [✓] Admin fetch all complaints (200)
  [✓] All complaints returned (count >= 2)
  [✓] Found complaint 1 in admin list
  [✓] Citizen name enriched in response
  [✓] Citizen email enriched in response
  [✓] Detection count matches
  [✓] Status is SUBMITTED

[5] Status & Severity Filtering
  [✓] Filter status=SUBMITTED (200)
  [✓] All returned items have status SUBMITTED
  [✓] Filter severity=high (200)
  [✓] All returned items have severity high
  [✓] Filter with 0 matches returns empty list (200)

[6] Admin Status Progression & Notes
  [✓] Update status to ACKNOWLEDGED (200)
  [✓] Status updated
  [✓] Admin notes saved
  [✓] Update status to IN_PROGRESS (200)
  [✓] Status updated to IN_PROGRESS
  [✓] Admin notes updated
  [✓] Update status to RESOLVED (200)
  [✓] Status updated to RESOLVED

[7] Persistence Check After Simulated Reload
  [✓] Filter returns newly resolved complaint
  [✓] Resolved complaint persisted with correct status
  [✓] Persisted admin notes match

[8] Citizen Real-Time Visibility
  [✓] Citizen fetches My Complaints (200)
  [✓] Citizen sees complaint 1
  [✓] Citizen sees RESOLVED status
  [✓] Citizen sees municipal notes

=================================================================
  ADMIN DASHBOARD TEST RESULTS: 37/37 PASSED (100%)
=================================================================
```

---

## 6. Static File Routing Resolution & Verification

### A. Root Cause Analysis
Previously, `backend/app/main.py` mounted the static frontend directory only at `/web` and served `index.html` at `/`. However, `web/index.html` requests assets using paths relative to the document root:
- `/samples/01.jpg`
- `/models/yolo11n.onnx`
- `/authorities.json`

Because these paths were not mapped at root level, requests to `/samples/*`, `/models/*`, and `/authorities.json` returned `404 Not Found`.

### B. Applied Solution (`backend/app/main.py`)
1. **Path Resolution via `pathlib`**: All paths are resolved relative to the backend file's location (`PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent`), ensuring total independence from the working directory where uvicorn is launched.
2. **Registration Order**:
   - API Routers (`/api/auth`, `/api/complaints`, `/api/admin`) and `/api/health` registered first.
   - Uploads static mount (`/uploads` -> `backend/uploads`) registered.
   - Dedicated asset mounts registered:
     - `/samples` -> `web/samples`
     - `/models` -> `web/models`
   - Dedicated file routes registered:
     - `GET /authorities.json` -> `web/authorities.json` (`application/json`)
     - `GET /` & `GET /index.html` -> `web/index.html` (`text/html`)
   - Compatibility mount `/web` preserved.

### C. Empirical HTTP Test Results (Live Server Port 8001)
Live HTTP requests were tested against a live `uvicorn` instance running on `http://127.0.0.1:8001`:

| Request | Expected Status | Actual Status | Content-Type | Size / Payload | Result |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET /` | 200 | 200 | `text/html; charset=utf-8` | 104,275 bytes | PASS |
| `GET /samples/01.jpg` | 200 | 200 | `image/jpeg` | 54,608 bytes | PASS |
| `GET /models/yolo11n.onnx` | 200 | 200 | `text/plain; charset=utf-8` | 10,607,022 bytes (~10.6 MB) | PASS |
| `GET /authorities.json` | 200 | 200 | `application/json` | 1,371 bytes | PASS |
| `GET /api/health` | 200 | 200 | `application/json` | `{"status":"ok",...}` | PASS |
| `GET /api/docs` | 200 | 200 | `text/html; charset=utf-8` | 1,031 bytes | PASS |

---

## 7. Task 5A: Interactive Complaint Map & Assisted Authority Routing

### A. Interactive Geolocation Map (Municipal Admin Dashboard)
- **Leaflet & OpenStreetMap**: Integrated lightweight Leaflet 1.9.4 with OpenStreetMap tile layer into the Municipal Admin Dashboard (`#dlgAdmin`).
- **Data Source**: Reuses `GET /api/admin/complaints` and synchronizes with current filter/search states.
- **Strict Coordinate Validation**: All finite numbers within valid WGS84 ranges (`-90 <= lat <= 90` and `-180 <= lon <= 180`), including `latitude = 0` and `longitude = 0`, are accepted and plotted. Null, missing, non-numeric, infinite, or out-of-range coordinates are strictly excluded from map layers and counted under "Location unavailable". No coordinates are fabricated or defaulted.
- **Location Unavailable Handling**: Complaints submitted without GPS are excluded from map layers and tallied separately under an explicit live counter (`<b id="admMapNoGpsCount">X</b> Location unavailable`).
- **Status-Driven Styling**: Leaflet circle markers styled dynamically:
  - `SUBMITTED`: Blue (`#38bdf8`)
  - `ACKNOWLEDGED`: Yellow (`#facc15`)
  - `IN_PROGRESS`: Orange (`#fb923c`)
  - `RESOLVED`: Green (`#4ade80`)
  - `REJECTED`: Red (`#f87171`)
- **Interactive Popups & Selection**: Popups show complaint number, status, severity, hazard count, and an "Inspect Complaint" button that opens and focuses the complaint in the inspection drawer.

### B. Citizen Complaint Location Preview
- **Mini-Map**: When a complaint has valid GPS coordinates, a Leaflet mini-map preview (`#citizenMiniMap`) renders centered on the incident location with marker and popup.
- **No-GPS Handling**: When GPS was not supplied, coordinates are displayed as `"Location unavailable"` and an explicit notice is presented.

### C. Authority Routing Specification
Enriched `web/authorities.json` with verified municipal grievance portals and emergency helplines for Indian civic jurisdictions:
- **Bengaluru**: BBMP (`https://bbmpsahayaa.karnataka.gov.in`, Helpline `1533 / 080-22660000`)
- **Mumbai**: BMC (`https://portal.mcgm.gov.in`, Helpline `1916`)
- **Delhi**: MCD (`https://mcdonline.nic.in`, Helpline `155305 / 311`)
- **Chennai**: GCC (`https://chennaicorporation.gov.in`, Helpline `1913`)
- **Hyderabad**: GHMC (`https://www.ghmc.gov.in`, Helpline `040-21111111`)
- **Pune**: PMC (`https://complaint.punecorporation.org`, Helpline `1800-1030-222`)
- **National Highways**: NHAI / MoRTH (`https://pgportal.gov.in`, Helpline `1033`)
- **Unverified Jurisdictions**: Returns `"Authority needs manual verification"` with guidance to verify local panchayat or civic records manually.
- **Assisted Routing Disclaimer**: Transparently clarifies that RoadGuard AI provides assisted routing and does not claim automated direct filing into municipal systems without confirmed API integration.

### D. Automated Test Coverage (`backend/test_task5a_map_and_routing.py`)
59/59 automated tests passed (100%):
- GPS coordinate validation across WGS84 boundaries, zero values (lat=0, lon=0), and out-of-range/null rejection
- Leaflet map marker filtering and popup contents
- Supported jurisdiction routing and verified portal links
- Unverified jurisdiction fallback message
- Existing admin status progression and citizen visibility

---

## 8. Task 5B: Downloadable PDF Evidence Reports

### A. Endpoint Specification
- **Route**: `GET /api/complaints/{complaint_id}/report.pdf`
- **Content-Type**: `application/pdf`
- **Header**: `Content-Disposition: attachment; filename="{complaint_number}_report.pdf"`
- **Authentication**: JWT Bearer token required. Unauthenticated requests return `401 Unauthorized`.
- **Role-Based Access Control**:
  - Citizens may only download reports for complaints filed by their own account. Attempting to download another citizen's report returns `403 Forbidden` (`detail: "Access denied"`).
  - Municipal administrators may download reports for any complaint.
  - Non-existent complaint IDs return `404 Not Found`.

### B. Report Content & Architecture (`backend/app/pdf_generator.py`)
Generated server-side with ReportLab with clean civic styling:
1. **Header & Identification**: RoadGuard AI branding, complaint tracking number (`RG-YYYYMMDD-XXXXXXXX`), status badge color-coded by lifecycle stage, UTC generation timestamp.
2. **Incident Details**: Filing citizen name/email, incident submission date, road address, formatted WGS84 GPS coordinates (or `"Location unavailable"`), responsible civic authority, citizen remarks.
3. **AI Damage Detection Analysis**: YOLO11 nano model metadata, total hazard count, hazard counts by type (potholes, longitudinal cracks, etc.), and structured table of bounding boxes and confidence percentages.
4. **Photographic Evidence**: Original uploaded JPEG/PNG evidence photo embedded with preserved aspect ratio (constrained to page dimensions). Missing or corrupt files are handled gracefully with clean fallbacks.
5. **Municipal Work Orders & Tracking**: Latest complaint status, municipal update timestamp, civic administrator work orders and latest notes (not an audit history table).
6. **Administrative Disclaimer**: Prominent disclaimer clarifying that the report records citizen-submitted photographic evidence and computer vision analysis and does not constitute a certified government repair work order.

### C. Security & Reliability
- **Path Traversal Protection**: Image paths are validated strictly against `backend/uploads/` via `.is_relative_to()`. Traversal patterns (`../../`) are completely neutralized.
- **XML/HTML Entity Escaping**: All user-provided strings (addresses, descriptions, citizen names, notes) are sanitized through `html.escape()` before rendering in ReportLab flowables.
- **Corrupt Image Resilience**: Corrupt or non-image files are caught and gracefully display an "unavailable" placeholder without crashing the server.

### D. Frontend Integration
- **Citizen Drawer**: Added "Download PDF Report" button to `#complaintDetailCard` in `#dlgMyComplaints`.
- **Admin Inspector Drawer**: Added "Download PDF Evidence Report" button to `#admInspector` in `#dlgAdmin`.
- **Download Automation**: Fetches PDF using stored JWT token, creates a transient object URL, triggers the browser download with the server-supplied filename, and cleans up memory.

### E. Automated Test Coverage (`backend/test_task5b_pdf_reports.py`)
32/32 automated tests passed (100%):
- Citizen owner download success (200) with `application/pdf` and filename header
- Citizen cross-tenant access rejection (403)
- Unauthenticated access rejection (401)
- Municipal admin access to all complaints (200)
- Graceful generation for missing GPS and missing image
- Corrupt image resilience and path traversal blocking
- Lifecycle status progression reflection in PDF

---

## 9. Exact Commands to Launch the Application

### 1. Provision First Admin Account (CLI)
Interactive Prompt (Recommended for secure provisioning with hidden password entry):
```powershell
python -m backend.app.create_admin
```
*(The prompt will interactively ask for Full Name, Email, and Password with masked input and confirmation).*

For headless automated deployments or CI scripts only:
```powershell
python -m backend.app.create_admin --name "Civic Administrator" --email "admin@roadguard.gov.in" --password "<STRONG_SECURE_PASSWORD>"
```

### 2. Start the Unified Server (Frontend + Backend + Swagger API Docs)
```powershell
uvicorn backend.app.main:app --host 0.0.0.0 --port 8001 --reload
```
- Web Application: `http://localhost:8001/` (or `http://localhost:8001/web/`)
- Swagger API Docs: `http://localhost:8001/api/docs`
- Health Endpoint: `http://localhost:8001/api/health`

### 3. Run Full Automated Test Suites
```powershell
python backend/test_static_routing.py
python backend/test_backend.py
python backend/test_frontend_integration.py
python backend/test_admin_dashboard.py
python backend/test_task5a_map_and_routing.py
python backend/test_task5b_pdf_reports.py
python backend/test_evidence_security.py
python backend/test_e2e_lifecycle.py
```

---

## 10. Modified and Created Files

### Modified Files:
- `backend/app/main.py`: Replaced public unauthenticated `/uploads` static mount with authenticated, ownership-checked `GET /uploads/{filename}` route.
- `backend/app/auth.py`: Added `get_current_user_flexible` dependency supporting both `Authorization: Bearer <token>` and `?token=<token>` query parameter.
- `backend/app/routes/complaints.py`: Added `GET /api/complaints/{id}/image` endpoint, updated `_row_to_out` to include `image_url`, and enforced tenant ownership checks.
- `backend/app/routes/admin.py`: Updated `_row_to_out` to include `image_url`.
- `backend/app/models.py`: Added `image_url: Optional[str] = None` to `ComplaintOut`.
- `web/index.html`: Updated citizen drawer and admin inspector to load protected evidence images with authentication tokens (`?token=${getAuthToken()}`).
- `backend/test_frontend_integration.py`: Updated image serving assertion to verify authenticated retrieval.
- `backend/requirements.txt`: Added `reportlab>=5.1.0`.
- `PROJECT_STATUS.md`: Updated with uploaded evidence security review, access policy, and updated test tallies.

### Created Files:
- `backend/test_evidence_security.py`: 31-point security test suite validating unauthenticated blocking (401), cross-tenant isolation (403), owner access (200), admin access (200), missing files (404), and path traversal protection.
- `backend/app/pdf_generator.py`: Server-side ReportLab PDF report generation module with branding, photo evidence scaling, bounding-box tables, municipal notes, and disclaimers.
- `backend/test_task5b_pdf_reports.py`: 32-point automated test suite covering authentication, RBAC, PDF generation, corrupt images, missing GPS, and path traversal defense.
- `backend/test_e2e_lifecycle.py`: 14-point end-to-end simulation covering complete citizen registration, YOLO ONNX inference, complaint submission, admin workflow, PDF downloads, and cross-tenant RBAC enforcement.

---

## 11. Security Review & Audit Findings

| Category | Finding / Audit Point | Enforcement & Remediation |
| :--- | :--- | :--- |
| **Evidence Photos** | Public static access & JWT query-string exposure | **Remediated.** The public `StaticFiles` mount at `/uploads` was removed. Query-parameter token authentication (`?token=`) was completely eliminated. Both `GET /uploads/{filename}` and `GET /api/complaints/{id}/image` strictly require `Authorization: Bearer <token>` headers. The frontend loads images via JavaScript `fetch()` with bearer auth headers, converts responses into transient Blob URLs (`URL.createObjectURL(blob)`), and immediately revokes them (`URL.revokeObjectURL(...)`) upon dialog/drawer close or image replacement. Tokens are never exposed in URLs, query strings, logs, or browser history. Only the filing citizen or an admin can access uploaded photos. Unauthenticated requests return `401 Unauthorized`. Cross-tenant citizen requests return `403 Forbidden`. Missing or unassociated files return `404 Not Found`. |
| **JWT Tokens** | Expiration & signature integrity | Signed via `HS256` secret; expires after 1440 mins (24h). Invalid/expired tokens return `401 Unauthorized` without revealing server state. |
| **Tenant Isolation** | Citizen complaint, report & photo ownership | `GET /api/complaints/{id}`, `GET /api/complaints/{id}/image`, and `GET /api/complaints/{id}/report.pdf` enforce `complaint.user_id == current_user.id` for citizens. Violations return `403 Forbidden` (`detail: "Access denied"`). |
| **Admin Authorization** | Municipal administrative endpoints | All `/api/admin/*` routes require `require_admin` dependency; citizen tokens receive immediate `403 Forbidden` (`detail: "Admin access required"`). |
| **Password Storage** | Cryptographic hashing | Passwords hashed using Bcrypt via `Passlib` with unique salt per user; plaintext passwords are never stored or logged. |
| **File Upload Safety** | Evidence photo storage & validation | Uploaded evidence is stored in dedicated `backend/uploads/` directory outside the web application directory. File extensions are sanitized and saved with unique UUID filenames. |
| **Path Traversal Protection** | File system traversal defense in PDF & uploads | PDF generator and image endpoints strictly check `.is_relative_to(backend/uploads)` using `pathlib.Path.resolve()`. Any path escaping the uploads folder triggers an immediate security fallback or rejection. |
| **Data Exposure Defense** | Sensitive citizen data leakage | User passwords and hashes are excluded from all API response models (`UserResponse`, `ComplaintResponse`). Error handlers return standardized JSON messages avoiding raw Python stack traces. |
| **WGS84 GPS Sanitization** | Coordinate spoofing & injection | Coordinates validated to valid WGS84 bounds (`-90 <= lat <= 90`, `-180 <= lon <= 180`). Null Island (`0,0`) is recognized as a valid coordinate, while invalid types/ranges are rejected with `400 Bad Request`. |

---

## 12. Complete API Endpoint Reference Table

| Method | Endpoint | Access / Auth | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | Serves `web/index.html` main civic application | 200 |
| `GET` | `/api/health` | Public | Service health probe returning DB status | 200 |
| `GET` | `/api/docs` | Public | Interactive Swagger API documentation | 200 |
| `GET` | `/samples/{file}` | Public | Serves sample road hazard test images | 200, 404 |
| `GET` | `/models/{file}` | Public | Serves YOLO11n ONNX hazard model | 200, 404 |
| `GET` | `/authorities.json` | Public | Indian civic bodies routing config | 200, 404 |
| `GET` | `/uploads/{file}` | Owner / Admin | Authenticated retrieval of uploaded photo evidence | 200, 400, 401, 403, 404 |
| `GET` | `/api/complaints/{id}/image` | Owner / Admin | Retrieve complaint evidence photo by complaint ID | 200, 401, 403, 404 |
| `POST` | `/api/auth/register` | Public | Register new citizen account | 201, 400 |
| `POST` | `/api/auth/login` | Public | Authenticate user & issue JWT bearer token | 200, 401 |
| `GET` | `/api/auth/me` | Authenticated | Fetch current user profile & role | 200, 401 |
| `POST` | `/api/complaints` | Citizen / Admin | Submit new complaint with detection JSON, GPS & photo | 201, 400, 401 |
| `GET` | `/api/complaints` | Citizen / Admin | List filing user's own complaints (citizens) or all (admins) | 200, 401 |
| `GET` | `/api/complaints/{id}` | Owner / Admin | Retrieve complaint details by numeric ID | 200, 401, 403, 404 |
| `GET` | `/api/complaints/{id}/report.pdf` | Owner / Admin | Download civic PDF evidence report | 200, 401, 403, 404 |
| `GET` | `/api/admin/complaints` | Admin Only | List all municipal complaints with citizen details & filters | 200, 401, 403 |
| `PATCH` | `/api/admin/complaints/{id}/status` | Admin Only | Update complaint status & attach municipal notes | 200, 400, 401, 403, 404 |

---

## 13. Full Automated Test Execution Results Table

| Test Suite File | Focus Area | Assertions | Result | Pass Rate |
| :--- | :--- | :--- | :--- | :--- |
| `backend/test_static_routing.py` | FastAPI static file mounts, ONNX model delivery, routing order | 7 | PASSED | 100% |
| `backend/test_backend.py` | Database schemas, JWT authentication, complaint persistence, RBAC | 43 | PASSED | 100% |
| `backend/test_frontend_integration.py` | Browser-backend schema matching, multipart uploads, error payloads | 43 | PASSED | 100% |
| `backend/test_admin_dashboard.py` | Admin access control, KPI stats, status lifecycle, citizen visibility | 37 | PASSED | 100% |
| `backend/test_task5a_map_and_routing.py` | Leaflet markers, WGS84 range validation, zero-value coords, authority routing | 59 | PASSED | 100% |
| `backend/test_task5b_pdf_reports.py` | Server-side PDF generation, tenant isolation, image scaling, traversal defense | 32 | PASSED | 100% |
| `backend/test_evidence_security.py` | Evidence image access control, 401/403/404 enforcement, query-token rejection, traversal defense | 30 | PASSED | 100% |
| **Core Subtotal** | **All Unit, Security & Functional Suites** | **251** | **PASSED** | **100%** |
| `backend/test_e2e_lifecycle.py` | Complete 14-step end-to-end lifecycle simulation with ONNX inference | 14 | PASSED | 100% |
| **Grand Total** | **Entire RoadGuard AI Test Suite** | **265** | **PASSED** | **100%** |

---

## 14. Step-by-Step Manual Demonstration Runbook

Follow this checklist for a live presentation or manual evaluator verification:

1. **Start the Unified Server**:
   ```powershell
   uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --reload
   ```
2. **Access the Web Portal**:
   - Open browser to `http://127.0.0.1:8001/` (or `http://localhost:8001/`).
   - Confirm dark asphalt theme loads cleanly, and status bar shows `Model: Ready` (YOLO11 ONNX model loaded).
3. **Register Citizen Account**:
   - Click **Citizen Portal** in top navigation.
   - Switch to the **Register** tab.
   - Enter Full Name (e.g., `Ananya Sharma`), Email (e.g., `ananya@example.com`), and Password.
   - Click **Create Account**. Notice automatic sign-in and session persistence in navigation (`Ananya Sharma (citizen)`).
4. **Run AI Road Damage Detection**:
   - Click on one of the sample images under "Test Samples" (e.g., `Sample 01`).
   - The image loads into the canvas and YOLO11 executes client-side inference.
   - Verify green/yellow/red bounding boxes appear with hazard tags (e.g., `Pothole 87%`).
   - The stats panel displays detection count (e.g., `3 Hazards Detected`) and computed severity.
5. **File a Civic Complaint**:
   - Under the detection canvas, click **File Municipal Complaint**.
   - The complaint modal opens pre-filled with detection count, severity, and detected bounding box data.
   - Notice GPS coordinates are extracted or manual coordinates can be entered (e.g., Pune coordinates: `18.5204, 73.8567`).
   - Authority automatically selects `@PMCPune` based on location.
   - Add description: `Large pothole near main intersection causing traffic slowdown.`
   - Click **Submit Complaint**.
   - Confirmation dialog displays complaint tracking number (e.g., `RG-20261115-XXXXXXXX`).
6. **Track in Citizen Drawer**:
   - Click **My Complaints** in the header.
   - Verify the newly filed complaint appears with status badge `SUBMITTED`.
   - Click the complaint row to open the details view.
   - Notice the interactive mini-map preview centered on the incident location with a marker.
   - Notice the verified civic portal link and helpline for Pune Municipal Corporation.
7. **Download Citizen Evidence PDF**:
   - Inside the citizen complaint drawer, click **Download PDF Report**.
   - The browser downloads `RG-20261115-XXXXXXXX_report.pdf`.
   - Open the PDF and verify: official RoadGuard AI header, status badge, incident location, AI hazard breakdown table, embedded photo evidence, and municipal disclaimer.
8. **Sign Out of Citizen Session**:
   - Click **Sign Out** in the top navigation bar.
9. **Log in as Municipal Admin**:
   - Click **Citizen Portal** -> **Login**.
   - Enter provisioned administrator credentials.
   - Notice the top navigation updates to show `Admin Dashboard` button with an `Admin` indicator.
10. **Inspect Admin Dashboard & Geolocation Map**:
    - Click **Admin Dashboard**.
    - Notice KPI overview cards show accurate counts for `Total Filed`, `Submitted`, `In Progress`, etc.
    - View the interactive Leaflet map: the submitted complaint appears as a blue marker (`SUBMITTED`).
    - Click the marker on the map to view the popup with tracking number, status, and severity.
11. **Update Status & Issue Work Order**:
    - In the complaint table or map popup, click **Inspect Complaint**.
    - The inspection drawer opens displaying citizen details, high-res photo, GPS coordinates, and YOLO detection telemetry.
    - Under "Update Status", select `IN_PROGRESS`.
    - Enter municipal work notes: `Dispatched quick-response road repair team. Work order #PMC-4821.`
    - Click **Save Status & Notes** and confirm.
    - The table and map update immediately: marker turns orange (`IN_PROGRESS`), and KPI counters adjust.
12. **Download Admin Evidence PDF**:
    - Click **Download PDF Evidence Report** in the admin drawer.
    - Verify the downloaded PDF now displays `IN_PROGRESS` and includes the newly attached municipal work order notes.
13. **Verify Citizen Real-Time Synchronization**:
    - Sign out as admin and log back in as citizen `ananya@example.com`.
    - Open **My Complaints**: verify the status badge has updated to `IN_PROGRESS` and municipal work order notes are visible.
14. **Verify Role-Based Access Control (RBAC)**:
    - While logged in as citizen, note the `Admin Dashboard` button is absent.
    - Attempting to access admin endpoints via API returns `403 Forbidden`.

---

## 15. Known Limitations & Future Considerations

- **Server-Side Rendering Time on Massive Images**: Very large user-submitted evidence images (e.g. >15 MB) require PIL resizing during PDF compilation. A thumbnail cache could be added if complaint volume scales.
- **Digital Signatures**: Future municipal extensions could support cryptographic PKI signatures on resolved PDF reports for official court and insurance claim evidence.

## 16. Final Integration Update — 2026-11-20

The README is the current user and operator guide. Sections above preserve
earlier project notes and include historical implementation details that may
pre-date the final features. In particular, the current API protects evidence
routes with bearer authentication; complaint status stores only current status
and `updated_at`; and the application does not integrate with government
complaint systems.

Final automated verification:

- `python -m pytest -q`: 25 passed, 2 FastAPI lifecycle deprecation warnings.
- `node --test web/test-admin-dashboard.js`: 9 passed.
- Backend standalone regressions: core 43, evidence security 30, admin 37,
  frontend/ONNX integration 43, static routing 7, map/routing 59, PDF reports
  32, and end-to-end lifecycle 14 checks passed.
- The existing SQLite database retained its original user and complaint row
  counts during verification; initializing a backup of it preserved all 73
  complaint rows and the existing `complaint_evidence` table. No repository DB
  rows or pre-existing uploads were changed.
- Browser checks covered YOLO sample loading/inference, citizen registration,
  and the citizen no-complaints state at desktop and a narrow viewport. Admin
  dashboard visual review, live camera permission, video playback, and an audio
  alert during live media remain unverified; automated tests cover dashboard
  flows and media lifecycle logic.
- A validation response rendered as `[object Object]` in the authentication UI.
  A safe formatter now displays FastAPI validation messages without echoing
  request input; the focused frontend test passes.

Remaining limitations include absent status-transition history, latest-100
record heatmap/dashboard scope, approximate geographic clustering, and camera
access requiring browser permission. The GSD roadmap remains in verification
until the listed manual checks are completed.

## 16. Final Integration Update — 2026-11-20

The README is now the current user and operator guide. Sections above preserve
earlier project notes and include historical implementation details that may
pre-date the final features. In particular, the current API protects evidence
routes with bearer authentication; complaint status stores only current status
and `updated_at`; and the application does not integrate with government
complaint systems.

Final automated verification:

- `python -m pytest -q`: 25 passed, 2 FastAPI lifecycle deprecation warnings.
- `node --test web/test-admin-dashboard.js`: 9 passed.
- Backend standalone regressions: core 43, evidence security 30, admin 37,
  frontend/ONNX integration 43, static routing 7, map/routing 59, PDF reports
  32, and end-to-end lifecycle 14 checks passed.
- The existing SQLite database retained its original user and complaint row
  counts during verification; initializing a backup of it preserved all 73
  complaint rows and the existing `complaint_evidence` table. No repository DB
  rows or pre-existing uploads were changed.
- Browser checks covered YOLO sample loading/inference, citizen registration,
  and the citizen no-complaints state at desktop and a narrow viewport. Admin
  dashboard visual review, live camera permission, video playback, and an audio
  alert during live media remain unverified; automated tests cover dashboard
  flows and media lifecycle logic.
- A validation response rendered as `[object Object]` in the authentication UI.
  A safe formatter now displays FastAPI validation messages without echoing
  request input; the focused frontend test passes.

Remaining limitations include the absent status-transition audit history,
latest-100-record heatmap/dashboard scope, approximate geographic clustering,
and camera access requiring browser permission. The roadmap remains in
verification until the listed manual checks are completed.
