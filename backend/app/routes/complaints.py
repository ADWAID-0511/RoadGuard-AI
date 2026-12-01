"""
routes/complaints.py – Citizen complaint endpoints.
Citizens can POST new complaints (with an optional image upload) and
GET only their own complaints.
"""
from __future__ import annotations

import json
import math
import uuid
import warnings
from io import BytesIO
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
import aiofiles
from PIL import Image, UnidentifiedImageError

from ..auth import get_current_user
from ..database import get_connection
from ..models import ComplaintEvidenceOut, ComplaintOut, NearbyComplaintsOut
from ..pdf_generator import generate_complaint_pdf

router = APIRouter(prefix="/api/complaints", tags=["complaints"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}
MAX_IMAGE_BYTES = 20 * 1024 * 1024   # 20 MB
MAX_IMAGE_PIXELS = 25_000_000
UPLOAD_READ_CHUNK_BYTES = 64 * 1024


async def _read_upload_limited(image: UploadFile) -> bytes:
    """Read at most the configured upload limit plus one byte."""
    if image.size is not None and image.size > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image exceeds the 20 MB upload limit.",
        )

    contents = bytearray()
    while True:
        remaining = MAX_IMAGE_BYTES - len(contents)
        chunk = await image.read(min(UPLOAD_READ_CHUNK_BYTES, remaining + 1))
        if not chunk:
            return bytes(contents)
        contents.extend(chunk)
        if len(contents) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Image exceeds the 20 MB upload limit.",
            )


def _validate_image_content(contents: bytes, declared_content_type: Optional[str]) -> str:
    """Validate actual image bytes and return their canonical file extension."""
    content_type = (declared_content_type or "").split(";", 1)[0].strip().lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type. Upload a JPEG, PNG, or WebP image.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(contents)) as uploaded:
                detected = IMAGE_FORMATS.get(uploaded.format or "")
                if detected is None:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Unsupported image content. Upload a JPEG, PNG, or WebP image.",
                    )
                actual_content_type, extension = detected
                if content_type != actual_content_type:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Image content does not match the declared content type.",
                    )
                if getattr(uploaded, "n_frames", 1) != 1:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Animated images are not supported. Upload a still JPEG, PNG, or WebP image.",
                    )
                width, height = uploaded.size
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Image dimensions exceed the 25 megapixel limit.",
                    )
                uploaded.load()
                return extension
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, SyntaxError, ValueError, UnidentifiedImageError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file. Upload a valid JPEG, PNG, or WebP image.",
        ) from None


def _generate_complaint_number() -> str:
    """RG-YYYYMMDD-XXXXXXXX  (RoadGuard + date + 8 hex chars)"""
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:8].upper()
    return f"RG-{today}-{suffix}"


def _row_to_out(row: dict) -> ComplaintOut:
    detection_data = row["detection_data"]
    if isinstance(detection_data, str):
        try:
            detection_data = json.loads(detection_data)
        except Exception:
            detection_data = {}
    d = {**dict(row), "detection_data": detection_data}
    if d.get("image_path"):
        d["image_url"] = f"/api/complaints/{d['id']}/image"
    return ComplaintOut(**d)


def _load_authorized_complaint(complaint_id: int, current_user: dict) -> dict:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM complaints WHERE id = ?", (complaint_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Complaint not found")
    complaint = dict(row)
    if current_user["role"] != "admin" and complaint["user_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    return complaint


def _valid_gps(latitude, longitude) -> bool:
    return (
        isinstance(latitude, (int, float)) and isinstance(longitude, (int, float))
        and math.isfinite(latitude) and math.isfinite(longitude)
        and -90 <= latitude <= 90 and -180 <= longitude <= 180
    )


def _safe_evidence_path(image_path: str) -> Path:
    clean = image_path.replace("\\", "/").strip().lstrip("/")
    candidate = (UPLOAD_DIR.parent / clean).resolve()
    if not candidate.is_relative_to(UPLOAD_DIR) or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Evidence image file not found")
    return candidate


def _evidence_media_type(path: Path) -> str:
    return {".png": "image/png", ".webp": "image/webp"}.get(path.suffix.lower(), "image/jpeg")


@router.post("", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def create_complaint(
    # Multipart form fields (all optional except the core payload)
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    address: Optional[str] = Form(None),
    authority: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    detection_count: int = Form(0),
    detection_data: Optional[str] = Form(None),   # JSON string from frontend
    severity: str = Form("low"),
    image: Optional[UploadFile] = File(None),
    current_user: dict = Depends(get_current_user),
):
    """
    Submit a new pothole / road hazard complaint.

    - **image**: Optional photo evidence (JPEG / PNG / WebP, max 20 MB).
    - **detection_data**: JSON object with bounding boxes and confidence scores from the YOLO detector.
    - **severity**: `low` | `medium` | `high` (auto-derived when detection_count is provided).
    """
    # ── validate severity ──────────────────────────────────────────
    if severity not in ("low", "medium", "high"):
        raise HTTPException(status_code=400, detail="severity must be low, medium, or high")

    # ── auto-derive severity from detection count if not supplied ──
    if detection_count >= 5:
        severity = "high"
    elif detection_count >= 2:
        severity = "medium"

    # ── validate GPS ───────────────────────────────────────────────
    if latitude is not None and not (-90 <= latitude <= 90):
        raise HTTPException(status_code=400, detail="latitude out of range")
    if longitude is not None and not (-180 <= longitude <= 180):
        raise HTTPException(status_code=400, detail="longitude out of range")

    # ── parse detection_data ───────────────────────────────────────
    detection_json: dict = {}
    if detection_data:
        try:
            detection_json = json.loads(detection_data)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="detection_data must be valid JSON")

    # ── save uploaded image ────────────────────────────────────────
    image_path: Optional[str] = None
    if image:
        contents = await _read_upload_limited(image)
        ext = _validate_image_content(contents, image.content_type)
        filename = f"{uuid.uuid4().hex}.{ext}"
        dest = UPLOAD_DIR / filename
        async with aiofiles.open(dest, "wb") as f:
            await f.write(contents)
        image_path = str(dest.relative_to(UPLOAD_DIR.parent))  # relative to backend/

    # ── insert row ────────────────────────────────────────────────
    complaint_number = _generate_complaint_number()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO complaints
              (complaint_number, user_id, image_path, latitude, longitude,
               address, authority, description,
               detection_count, detection_data, severity)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                complaint_number, current_user["id"], image_path,
                latitude, longitude, address, authority, description,
                detection_count, json.dumps(detection_json), severity,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (cur.lastrowid,)
        ).fetchone()

    return _row_to_out(dict(row))


@router.get("", response_model=List[ComplaintOut])
def list_my_complaints(
    current_user: dict = Depends(get_current_user),
    skip: int = 0,
    limit: int = 50,
):
    """Return complaints belonging to the authenticated citizen (most recent first)."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM complaints
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """,
            (current_user["id"], limit, skip),
        ).fetchall()
    return [_row_to_out(dict(r)) for r in rows]


@router.post("/{complaint_id}/evidence", response_model=ComplaintEvidenceOut, status_code=status.HTTP_201_CREATED)
async def add_complaint_evidence(
    complaint_id: int,
    image: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """Append validated photo evidence; only the owning citizen may upload."""
    complaint = _load_authorized_complaint(complaint_id, current_user)
    if current_user["role"] != "citizen" or complaint["user_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only the complaint owner can add evidence")

    contents = await _read_upload_limited(image)
    extension = _validate_image_content(contents, image.content_type)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    destination = UPLOAD_DIR / filename
    relative_path = str(destination.relative_to(UPLOAD_DIR.parent))
    uploaded_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        async with aiofiles.open(destination, "wb") as evidence_file:
            await evidence_file.write(contents)
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO complaint_evidence (complaint_id, user_id, image_path, uploaded_at) VALUES (?, ?, ?, ?)",
                (complaint_id, current_user["id"], relative_path, uploaded_at),
            )
            evidence_id = cursor.lastrowid
            conn.execute("UPDATE complaints SET updated_at = ? WHERE id = ?", (uploaded_at, complaint_id))
            conn.commit()
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return ComplaintEvidenceOut(
        id=evidence_id,
        image_url=f"/api/complaints/{complaint_id}/evidence/{evidence_id}/image",
        uploaded_at=uploaded_at,
        is_initial=False,
    )


@router.get("/{complaint_id}/evidence", response_model=List[ComplaintEvidenceOut])
def list_complaint_evidence(
    complaint_id: int,
    current_user: dict = Depends(get_current_user),
):
    """List initial and appended evidence for its owner or a municipal admin."""
    complaint = _load_authorized_complaint(complaint_id, current_user)
    evidence = []
    if complaint.get("image_path"):
        evidence.append(ComplaintEvidenceOut(
            image_url=f"/api/complaints/{complaint_id}/image",
            uploaded_at=complaint["created_at"],
            is_initial=True,
        ))
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, uploaded_at FROM complaint_evidence WHERE complaint_id = ? ORDER BY uploaded_at, id",
            (complaint_id,),
        ).fetchall()
    evidence.extend(
        ComplaintEvidenceOut(
            id=row["id"],
            image_url=f"/api/complaints/{complaint_id}/evidence/{row['id']}/image",
            uploaded_at=row["uploaded_at"],
            is_initial=False,
        ) for row in rows
    )
    return evidence


@router.get("/{complaint_id}/evidence/{evidence_id}/image")
def get_additional_evidence_image(
    complaint_id: int,
    evidence_id: int,
    current_user: dict = Depends(get_current_user),
):
    complaint = _load_authorized_complaint(complaint_id, current_user)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT image_path FROM complaint_evidence WHERE id = ? AND complaint_id = ?",
            (evidence_id, complaint_id),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Evidence not found")
    path = _safe_evidence_path(row["image_path"])
    return FileResponse(
        path=str(path),
        media_type=_evidence_media_type(path),
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.get("/{complaint_id}/nearby", response_model=NearbyComplaintsOut)
def list_nearby_complaints(
    complaint_id: int,
    radius_m: int = Query(500, ge=50, le=2000),
    current_user: dict = Depends(get_current_user),
):
    """Return privacy-minimized nearby complaint summaries to the owner/admin."""
    complaint = _load_authorized_complaint(complaint_id, current_user)
    if not _valid_gps(complaint.get("latitude"), complaint.get("longitude")):
        return NearbyComplaintsOut(radius_m=radius_m, count=0, severity_counts={"high": 0, "medium": 0, "low": 0})

    origin_lat, origin_lon = complaint["latitude"], complaint["longitude"]
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT id, complaint_number, latitude, longitude, severity, status, created_at
               FROM complaints WHERE id != ? AND latitude IS NOT NULL AND longitude IS NOT NULL""",
            (complaint_id,),
        ).fetchall()

    count = 0
    severity_counts = {"high": 0, "medium": 0, "low": 0}
    earth_radius_m = 6_371_000
    origin_lat_rad = math.radians(origin_lat)
    for row in rows:
        lat, lon = row["latitude"], row["longitude"]
        if not _valid_gps(lat, lon):
            continue
        lat_delta = math.radians(lat - origin_lat)
        lon_delta = math.radians(lon - origin_lon)
        haversine = math.sin(lat_delta / 2) ** 2 + math.cos(origin_lat_rad) * math.cos(math.radians(lat)) * math.sin(lon_delta / 2) ** 2
        distance = 2 * earth_radius_m * math.asin(min(1, math.sqrt(haversine)))
        if distance <= radius_m:
            count += 1
            if row["severity"] in severity_counts:
                severity_counts[row["severity"]] += 1

    return NearbyComplaintsOut(radius_m=radius_m, count=count, severity_counts=severity_counts)


@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(complaint_id: int, current_user: dict = Depends(get_current_user)):
    """Return a single complaint; citizens may only access their own."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Complaint not found")

    row = dict(row)
    if current_user["role"] != "admin" and row["user_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")

    return _row_to_out(row)


@router.get("/{complaint_id}/report.pdf")
def download_complaint_pdf(
    complaint_id: int,
    current_user: dict = Depends(get_current_user),
):
    """
    Download a professional PDF evidence report for a complaint.
    - Citizens may only download reports for their own complaints.
    - Admins may download reports for any complaint.
    """
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT c.*, u.name AS citizen_name, u.email AS citizen_email
            FROM complaints c
            LEFT JOIN users u ON u.id = c.user_id
            WHERE c.id = ?
            """,
            (complaint_id,),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Complaint not found")

    complaint_dict = dict(row)
    if current_user["role"] != "admin" and complaint_dict["user_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")

    pdf_bytes = generate_complaint_pdf(complaint_dict)
    filename = f"{complaint_dict['complaint_number']}_report.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache, no-store, must-revalidate",
        },
    )


@router.get("/{complaint_id}/image")
def get_complaint_image(
    complaint_id: int,
    current_user: dict = Depends(get_current_user),
):
    """
    Retrieve the evidence image for a specific complaint.
    - Owner citizen: 200
    - Admin: 200
    - Anonymous: 401
    - Unauthorized citizen: 403
    - Missing complaint / missing image file: 404
    """
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Complaint not found")

    complaint = dict(row)
    if not complaint.get("image_path"):
        raise HTTPException(status_code=404, detail="Complaint has no attached evidence image")

    if current_user["role"] != "admin" and complaint["user_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")

    clean = complaint["image_path"].replace("\\", "/").strip().lstrip("/")
    candidate = (UPLOAD_DIR.parent / clean).resolve()

    if not candidate.is_relative_to(UPLOAD_DIR) or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Evidence image file not found")

    ext = candidate.suffix.lower().lstrip(".")
    media_type = "image/jpeg"
    if ext == "png":
        media_type = "image/png"
    elif ext == "webp":
        media_type = "image/webp"

    return FileResponse(
        path=str(candidate),
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=3600"},
    )
