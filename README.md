# RoadGuard AI — Road Hazard Detection and Complaint Tracking

[![tests](https://github.com/ADWAID-0511/RoadGuard-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/ADWAID-0511/RoadGuard-AI/actions/workflows/tests.yml)

Finds **potholes and road cracks** in road images and dashcam / helmet-cam
video, using a YOLO11 detector fine-tuned on **7,706 real Indian road images**
(RDD2022, India subset) alongside an optional citizen-tuned pothole candidate model.

**Repository: [https://github.com/ADWAID-0511/RoadGuard-AI](https://github.com/ADWAID-0511/RoadGuard-AI)** — runs in your
browser (ONNX Runtime Web + WebAssembly, about 10.6 MB). Flip through the
sample roads, paste a photo (Ctrl+V), drag and drop a photo or video, or open
it on a phone and point the camera at a road. **Save** downloads the marked-up photo with a branded
footer listing what was found.

**Report a hazard** (public awareness): the app reads the photo's GPS and
capture time from its EXIF data (phones and most dashcams write them), turns
the coordinates into "road, area, city" with OpenStreetMap, tags that city's
civic body and traffic police on X (from `web/authorities.json`, editable,
marked "check before posting"), and writes a ready-to-post caption with the
location, date, counts and hashtags, counted against X's 280 limit. On phones,
**Share** sends the photo and caption straight to X, Instagram or WhatsApp;
on desktop, **Post on X** opens a pre-filled post. As soon as something is
found, the caption also appears in the sidebar with **Copy caption**. Nothing
is posted automatically: a person always reviews the tags and the photo first.

The tracked YOLO11n evaluation reports mAP@0.5 of 0.3858 and mAP@0.5:0.95 of
0.1642 on the held-out test split. These are dataset evaluation results, not a
promise of field accuracy or browser speed. See `results/yolo11n.json` for the
recorded metrics.

## Results (recorded held-out test split)

| Model | Params | mAP@0.5 | mAP@0.5:0.95 | Pothole AP@0.5 | Alligator crack AP@0.5 | Longitudinal crack AP@0.5 | Transverse crack AP@0.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| YOLO11n, first run (stopped early at epoch 40) | 2.6M | 0.267 | 0.106 | 0.323 | 0.534 | 0.195 | 0.016 |
| **YOLO11n, 50 epochs (browser model)** | 2.6M | **0.386** | **0.164** | **0.429** | **0.673** | **0.308** | **0.133** |
| YOLO11s, checkpoint picked on validation (epoch 32) | 9.4M | 0.299 | 0.133 | 0.293 | 0.591 | 0.249 | 0.065 |
| YOLO11s, final epoch 50 * | 9.4M | 0.379 | 0.175 | 0.370 | 0.661 | 0.356 | 0.128 |
| YOLO11n, final epoch 50 * | 2.6M | 0.392 | 0.167 | 0.438 | 0.693 | 0.304 | 0.133 |

\* Final-epoch rows were scored on the test set *after* the "best" checkpoints,
to investigate why YOLO11s looked worse. Picking a checkpoint by its test score
would be test-set peeking, so both are shown. What they show: validation mAP
was too noisy to pick checkpoints (YOLO11s's
"best" epoch 32 scores 0.30 on test, its final epoch 0.38), the same problem that
broke early stopping. The fix is a larger validation set or k-fold validation.

## RoadGuard complaint application

The repository includes a separate citizen and municipal complaint application
in addition to the model-training/demo workflow. Its single-page frontend is
`web/index.html`; FastAPI serves that page and its API from one local origin.
SQLite stores accounts and complaints, and uploaded evidence is kept under
`backend/uploads/`. No ORM or frontend build step is used.

| Part | Technology and role |
|---|---|
| Detection UI | Browser JavaScript, Canvas, ONNX Runtime Web / WASM, YOLO11n ONNX |
| Complaint UI | Same page: citizen sign-in, complaint filing/tracking and admin dashboard |
| API | FastAPI, Pydantic, JWT bearer authentication, SQLite |
| Evidence and reports | Validated JPEG/PNG/WebP uploads, protected image routes, ReportLab PDF reports |
| Maps | Leaflet and OpenStreetMap tiles; admin markers and a filtered hotspot view |
| Model training/demo | Ultralytics YOLO, PyTorch, OpenCV and Streamlit (`src/`, `app.py`) |

The browser detector runs image, video and camera inference locally with the
YOLO11n ONNX model. It resizes inputs to 640 pixels, decodes the model's
`[1, 8, 8400]` output (box coordinates plus four class scores), applies the
existing confidence threshold and class-wise non-maximum suppression, then
draws results on the page. Live FPS is measured from completed-frame cadence;
the latency indicator times the ONNX `session.run` call. Neither is a hardware
benchmark. Sound alerts are muted until enabled and require browser audio
support. Reporting a complaint deliberately sends the selected evidence and
complaint fields to the API; detection alone does not submit them.

Citizens register and sign in, file complaints, review the current status,
dates and available municipal notes, see aggregate nearby counts when valid GPS
is present, append additional evidence to their own complaints, and download a
PDF report. The database stores current status and `updated_at`, not a status
history, so earlier transition dates are not shown. Municipal admins use a
separate role-gated dashboard for priority actions, filters, CSV export, status
updates, the complaint map and severity/date-filtered heatmap. The heatmap and
dashboard operate on the latest API page (up to 100 records); they do not imply
that all historical complaints are loaded.

Evidence uploads are decoded and restricted to still JPEG, PNG or WebP files,
20 MiB maximum and 25 megapixels maximum. Names are generated UUIDs. Image
retrieval requires a bearer token and checks complaint ownership (or admin
role); the `/uploads/{filename}` route is protected, not a public static mount.
PDFs are generated on request and include the complaint's original evidence
image when available, model detection summary, current status, latest update
and admin notes. Follow-up evidence remains separately retrievable and is not
currently embedded in the PDF.

### Local setup

Use Python 3.11 or newer. From the repository root, install the backend
requirements and start the unified app (frontend, API and API docs):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
$env:ROADGUARD_ENV = "development"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --reload
```

Equivalent Bash commands for macOS/Linux:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
export ROADGUARD_ENV=development
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --reload
```

The database is created at `backend/roadguard.db` when the app starts. The
additive `complaint_evidence` table is created by the same `CREATE TABLE IF NOT
EXISTS` initialization for both new and existing databases; existing complaint
rows and original evidence paths are not rewritten. The working directory does
not need to be the backend folder when starting Uvicorn.

Create the first administrator from a separate terminal at the repository
root. The command prompts for credentials so the password need not appear in
shell history or process arguments:

```powershell
python -m backend.app.create_admin
```

When using production mode, configure `ROADGUARD_ENV` and
`ROADGUARD_SECRET_KEY` in that terminal before running the admin setup command
as well as before starting the server.

For production, configure these environment variables before importing or
starting the API:

| Variable | Requirement |
|---|---|
| `ROADGUARD_ENV` | Set to `production` to enable production validation. |
| `ROADGUARD_SECRET_KEY` | Required in production; at least 32 characters, trimmed, not the development fallback, and not a low-diversity placeholder. Generate a high-entropy value and keep it outside source control. |
| `CORS_ORIGINS` | Optional comma-separated allowed origins; default is localhost on ports 8000 and 8001. Review and set this for the actual deployed frontend origin. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Optional bearer-token lifetime in minutes; default is 60. |

The backend reads environment variables directly; it does not automatically
load a `.env` file. Generate a secret, then pass it through your deployment's
secret manager/environment (do not paste it into source or logs):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:ROADGUARD_ENV = "production"
$env:ROADGUARD_SECRET_KEY = "<generated value>"
```

The default CORS allowlist is for local development, and the code also permits
localhost origins through a regular expression. Production frontend origins
must be reviewed and configured explicitly; CORS settings have not been
changed as part of this work.

### Deploy on Render (Full App)

This repository includes a [`render.yaml`](render.yaml) Blueprint for deploying
the full RoadGuard AI application (web UI, ONNX models, FastAPI backend, and
complaint tracking):

1. Sign in to [Render](https://render.com/) with GitHub and choose **New + -> Blueprint** (or **Web Service**).
2. Select the `ADWAID-0511/RoadGuard-AI` repository.
3. Render automatically reads `render.yaml` (`ROADGUARD_ENV=production`, auto-generated `ROADGUARD_SECRET_KEY`, and `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`) and deploys the app.

> **Note:** Render's free tier uses an ephemeral filesystem, so SQLite data and uploaded evidence photos reset on redeploy/sleep unless you attach a Persistent Disk.

### API reference

Interactive OpenAPI docs: `http://127.0.0.1:8001/api/docs`.

| Method and path | Access | Purpose |
|---|---|---|
| `GET /api/health` | Public | Basic service health response |
| `POST /api/auth/register` | Public | Create a citizen account; role is assigned by the server |
| `POST /api/auth/login` | Public | Return a JWT bearer token |
| `GET /api/auth/me` | Authenticated | Current profile and role |
| `POST /api/complaints` | Authenticated | File a complaint, optionally with evidence and detection/location data |
| `GET /api/complaints` | Authenticated | List the caller's complaints |
| `GET /api/complaints/{id}` | Owner or admin | Complaint detail |
| `GET /api/complaints/{id}/nearby` | Owner or admin | Aggregate nearby count and severity distribution; default radius 500 m |
| `POST /api/complaints/{id}/evidence` | Owner citizen | Append a validated evidence image |
| `GET /api/complaints/{id}/evidence` | Owner or admin | List original and appended evidence |
| `GET /api/complaints/{id}/evidence/{evidence_id}/image` | Owner or admin | Retrieve appended evidence with authorization |
| `GET /api/complaints/{id}/image` | Owner or admin | Retrieve original complaint evidence |
| `GET /api/complaints/{id}/report.pdf` | Owner or admin | Generate and download a PDF report |
| `GET /api/admin/complaints` | Admin only | List/filter complaints, up to 100 per request by default |
| `PATCH /api/admin/complaints/{id}/status` | Admin only | Update current status and municipal notes |
| `GET /uploads/{filename}` | Owner or admin | Protected legacy evidence retrieval route |

### Model and training notes

The web model is YOLO11n exported to ONNX. Its four classes are longitudinal
crack (D00), transverse crack (D10), alligator crack (D20), and pothole (D40).
`src/download.py` retrieves the RDD2022 India archive; `src/prepare.py` converts
Pascal VOC boxes to YOLO labels, drops non-road-damage label codes, keeps
undamaged images and groups consecutive frames into 25-image blocks before a
seeded 80/10/10 train/validation/test split. `src/train.py` fine-tunes a
COCO-pretrained YOLO11 model at 640 px for 50 epochs and evaluates a checkpoint
on the held-out test split. The repository's project notes report 7,706 India
subset images; exact paired/usable counts are printed by `src/prepare.py` for
the supplied archive. The application runs the checked-in/exported ONNX model;
it does not train or update weights at runtime.

The tracked `results/yolo11n.json` records mAP@0.5 = 0.3858,
mAP@0.5:0.95 = 0.1642, and per-class AP@0.5. These numbers describe that
recorded held-out dataset run only. They are not field accuracy or a guarantee
for a particular road, camera, browser or device. The project has limited
motorcycle and rural-road coverage; transverse crack AP is comparatively low.

### Tests

Run the automatically collected Python tests and frontend helper tests from
the repository root:

```powershell
python -m pytest tests/test_prepare.py tests/test_prepare_citizen.py backend/ -q
node --test web/test-model-selector.js web/test-admin-login.js web/test-admin-dashboard.js
```

The `backend/test_*.py` integration scripts also cover auth/RBAC, evidence,
uploads, map/routing, PDF generation, static routing and end-to-end ONNX
detection. Run those on an isolated test database and temporary upload
directory; some legacy scripts assume an initialized database and may write
test records or files. Do not run them against a database or evidence folder
containing data you need to preserve.

### Limitations

- Nearby-complaint matching scans stored GPS rows in Python; there is no spatial
  index. Heatmap aggregation uses an approximate coordinate grid and only the
  latest 100 complaints currently loaded by the dashboard.
- There is no status-transition audit history, offline synchronization,
  repair-verification workflow or automatic government-system integration.
- Live FPS and ONNX latency vary by browser/device. Camera use requires a
  supported browser, a secure context (HTTPS or localhost) and permission.
- Leaflet tiles, browser libraries/fonts and geocoding may rely on external
  services/network access. The app's local inference path does not make those
  page assets or maps available offline on a first visit.
- Backend uploads are stored on the local filesystem. Production deployments
  must provide persistent protected storage and backups; the current SQLite
  deployment is a lightweight single-file setup, not a managed database.

## Model training demo

```powershell
uv venv --python 3.11 .venv
.venv\Scripts\activate
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
uv pip install -r requirements.txt

python -m src.download                          # India.zip only (527 MB of the 13 GB archive), resumable
python -m src.prepare                           # VOC XML -> YOLO labels, block split 80/10/10
python -m src.train --model yolo11n.pt
python -m src.train --model yolo11s.pt
streamlit run app.py                            # test images, uploads, or a video clip
python -m src.export_web                        # ONNX for the browser demo in web/
python -m pytest
```

## How it works

```mermaid
flowchart LR
    A[RDD2022 archive 13 GB] -->|HTTP range requests| B[India.zip 527 MB]
    B --> C[prepare.py<br/>VOC XML to YOLO txt<br/>4 classes, block split]
    C --> D[YOLO11 COCO-pretrained<br/>fine-tuned 50 epochs]
    D --> E[best.pt]
    E --> F[test split: mAP per class]
    E --> G[Streamlit app<br/>image / video]
```

- **Classes:** D00 longitudinal crack, D10 transverse crack, D20 alligator crack, D40 pothole.
- **Block split:** frames come from continuous drives, so neighbouring images
  show the same damage. Images are split in blocks of 25 consecutive frames,
  so near-duplicates cannot sit in both train and test.
- **Images with no damage are kept** (58% of the data) so the model learns what a normal road looks like.

The browser demo (`web/index.html`) re-implements YOLO's pre- and
post-processing in JavaScript: letterbox resize to 640, then decode the
[1, 8, 8400] output (box + 4 class scores per candidate) and non-maximum
suppression. It matches the Python predictions on the same image.

Design decisions and trade-offs: [docs/INTERVIEW_NOTES.md](docs/INTERVIEW_NOTES.md).

## Limits

- No bike-mounted footage yet: RDD India was shot from a car. The viewpoint
  from a motorcycle is lower and shakier.
- Speed breakers and debris are not in RDD.
- Transverse cracks have only 57 training boxes; that class is unreliable.
- Rough village roads can be missed: the training photos are mostly paved
  roads, so this is a dataset coverage gap.
  The app says so when it finds nothing. Fix: train with more RDD2022
  countries (China motorbike, Czech, US, Japan).

## Data

Arya, D., Maeda, H., Ghosh, S. K., Toshniwal, D., & Sekimoto, Y. (2022).
*RDD2022: A multi-national image dataset for automatic road damage detection.*
figshare, CC BY 4.0. Downloaded by the code, not redistributed here.

## Author

**Adwaid R Krishna** - [@ADWAID-0511](https://github.com/ADWAID-0511)  
Repository: [https://github.com/ADWAID-0511/RoadGuard-AI](https://github.com/ADWAID-0511/RoadGuard-AI)
