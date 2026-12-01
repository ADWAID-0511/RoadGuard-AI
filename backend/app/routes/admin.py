"""
routes/admin.py – Admin-only complaint management endpoints.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import require_admin
from ..database import get_connection
from ..models import ComplaintOut, StatusUpdate

router = APIRouter(prefix="/api/admin", tags=["admin"])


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


@router.get("/complaints", response_model=List[ComplaintOut])
def list_all_complaints(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = Query(None, description="Filter by status"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    _admin: dict = Depends(require_admin),
):
    """
    Return all complaints (paginated, with optional filters).
    Admin only.
    """
    clauses = []
    params: list = []
    if status:
        valid = {"SUBMITTED", "ACKNOWLEDGED", "IN_PROGRESS", "RESOLVED", "REJECTED"}
        if status not in valid:
            raise HTTPException(status_code=400, detail=f"Invalid status '{status}'")
        clauses.append("c.status = ?")
        params.append(status)
    if severity:
        if severity not in ("low", "medium", "high"):
            raise HTTPException(status_code=400, detail=f"Invalid severity '{severity}'")
        clauses.append("c.severity = ?")
        params.append(severity)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params += [limit, skip]

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT c.*, u.name as citizen_name, u.email as citizen_email 
            FROM complaints c 
            LEFT JOIN users u ON c.user_id = u.id
            {where} 
            ORDER BY c.created_at DESC 
            LIMIT ? OFFSET ?
            """,
            params,
        ).fetchall()

    return [_row_to_out(dict(r)) for r in rows]


@router.patch("/complaints/{complaint_id}/status", response_model=ComplaintOut)
def update_status(
    complaint_id: int,
    body: StatusUpdate,
    _admin: dict = Depends(require_admin),
):
    """
    Update complaint status and optionally add admin notes.
    Admin only.
    """
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Complaint not found")

        conn.execute(
            """
            UPDATE complaints
            SET status = ?, admin_notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (body.status, body.admin_notes, now, complaint_id),
        )
        conn.commit()
        updated = conn.execute(
            """
            SELECT c.*, u.name as citizen_name, u.email as citizen_email 
            FROM complaints c 
            LEFT JOIN users u ON c.user_id = u.id
            WHERE c.id = ?
            """,
            (complaint_id,),
        ).fetchone()

    return _row_to_out(dict(updated))
