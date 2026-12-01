"""
main.py – FastAPI application entry point for RoadGuard AI backend.

Run with:
    uvicorn backend.app.main:app --reload --port 8001
  or from inside backend/:
    uvicorn app.main:app --reload --port 8001
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .auth import get_current_user
from .database import get_connection, init_db
from .routes import admin, complaints, users

# ── application ───────────────────────────────────────────────
app = FastAPI(
    title="RoadGuard AI – Backend API",
    description=(
        "Lightweight backend that turns YOLO11 pothole-detection results "
        "into persistent, trackable civic complaints.\n\n"
        "**Roles**\n"
        "- `citizen`: register, login, create and view own complaints.\n"
        "- `admin`: view all complaints, update statuses.\n\n"
        "**Admin provisioning**: run `python -m backend.app.create_admin` from the repo root."
    ),
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# ── CORS (allow the local web app and dev servers) ────────────
origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000,http://localhost:8001,http://127.0.0.1:8001"
).split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── routers ───────────────────────────────────────────────────
app.include_router(users.router)
app.include_router(complaints.router)
app.include_router(admin.router)


# ── health check ─────────────────────────────────────────────
@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok", "service": "RoadGuard AI Backend"}


# ── paths ─────────────────────────────────────────────────────
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
WEB_DIR = PROJECT_ROOT / "web"
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SAMPLES_DIR = WEB_DIR / "samples"
MODELS_DIR = WEB_DIR / "models"
AUTHORITIES_FILE = WEB_DIR / "authorities.json"
INDEX_FILE = WEB_DIR / "index.html"

# ── secure authenticated evidence retrieval ───────────────────
@app.get("/uploads/{filename}", tags=["evidence"])
def get_uploaded_evidence(
    filename: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Secure retrieval of uploaded evidence images.
    - Owner citizen: 200
    - Admin: 200
    - Unauthenticated: 401
    - Unauthorized citizen: 403
    - Missing file or unassociated file: 404
    """
    # Sanitize filename and prevent directory traversal
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    file_path = (UPLOAD_DIR / filename).resolve()
    if not file_path.is_relative_to(UPLOAD_DIR) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Evidence image file not found")

    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT * FROM complaints
            WHERE image_path LIKE ? OR image_path = ?
            """,
            (f"%{filename}", f"uploads/{filename}"),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Evidence image not associated with any complaint",
        )

    complaint = dict(row)
    if current_user["role"] != "admin" and complaint["user_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    media_type = "image/jpeg"
    if ext == "png":
        media_type = "image/png"
    elif ext == "webp":
        media_type = "image/webp"

    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=3600"},
    )

# ── static mounts and routes for frontend assets ──────────────
if SAMPLES_DIR.exists():
    app.mount("/samples", StaticFiles(directory=str(SAMPLES_DIR)), name="samples")

if MODELS_DIR.exists():
    app.mount("/models", StaticFiles(directory=str(MODELS_DIR)), name="models")


@app.get("/authorities.json", include_in_schema=False)
def authorities():
    if AUTHORITIES_FILE.exists():
        return FileResponse(AUTHORITIES_FILE, media_type="application/json")
    return {"error": "authorities.json not found"}


@app.get("/", include_in_schema=False)
def root():
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE, media_type="text/html")
    return {"message": "RoadGuard AI API is running. web/index.html not found."}


@app.get("/index.html", include_in_schema=False)
def index_html():
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE, media_type="text/html")
    return {"message": "RoadGuard AI API is running. web/index.html not found."}


if WEB_DIR.exists():
    app.mount("/web", StaticFiles(directory=str(WEB_DIR), html=True), name="web")


# ── startup ───────────────────────────────────────────────────
@app.on_event("startup")
def startup():
    init_db()
