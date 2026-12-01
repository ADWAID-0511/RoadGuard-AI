"""Focused ownership, nearby matching, and appended evidence tests."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import backend.app.database as database
import backend.app.routes.complaints as complaint_routes
from backend.app.auth import create_access_token
from backend.app.database import get_connection, init_db
from backend.app.main import app


def _png_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (12, 10), color=(220, 30, 45)).save(output, format="PNG")
    return output.getvalue()


@pytest.fixture
def tracking_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "tracking.db")
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setattr(complaint_routes, "UPLOAD_DIR", upload_dir)
    init_db()

    tokens = {}
    with get_connection() as conn:
        for role in ("citizen", "citizen", "admin"):
            email = f"{uuid.uuid4().hex}@example.test"
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                ("Tracking User", email, "unused", role),
            )
            user_id = cursor.lastrowid
            tokens[role + str(len(tokens))] = (user_id, create_access_token({"sub": str(user_id)}))
        conn.commit()

    citizens = [value for key, value in tokens.items() if key.startswith("citizen")]
    admin = next(value for key, value in tokens.items() if key.startswith("admin"))
    headers = [{"Authorization": f"Bearer {token}"} for _, token in citizens]
    admin_headers = {"Authorization": f"Bearer {admin[1]}"}
    with TestClient(app) as client:
        yield client, headers, admin_headers, upload_dir


def _create(client: TestClient, headers: dict, lat=18.5204, lon=73.8567):
    data = {"description": "Citizen hazard report"}
    if lat is not None:
        data["latitude"] = str(lat)
    if lon is not None:
        data["longitude"] = str(lon)
    response = client.post("/api/complaints", data=data, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_nearby_matches_are_bounded_private_and_owner_authorized(tracking_client):
    client, (owner_headers, other_headers), admin_headers, _ = tracking_client
    target = _create(client, owner_headers)
    _create(client, other_headers, 18.5212, 73.8567)
    _create(client, other_headers, 18.535, 73.8567)
    _create(client, other_headers, None, None)
    with get_connection() as conn:
        owner_id = conn.execute("SELECT id FROM users WHERE role = 'citizen' ORDER BY id LIMIT 1").fetchone()[0]
        conn.execute(
            "INSERT INTO complaints (complaint_number, user_id, latitude, longitude, severity) VALUES (?, ?, ?, ?, ?)",
            (f"RG-INVALID-{uuid.uuid4().hex[:8]}", owner_id, 91.0, 73.8, "high"),
        )
        conn.commit()

    response = client.get(f"/api/complaints/{target['id']}/nearby", headers=owner_headers)
    assert response.status_code == 200
    result = response.json()
    assert result["radius_m"] == 500
    assert result["count"] == 1
    assert result["severity_counts"] == {"high": 0, "medium": 0, "low": 1}
    assert set(result) == {"radius_m", "count", "severity_counts"}
    assert client.get(f"/api/complaints/{target['id']}/nearby", headers=other_headers).status_code == 403
    assert client.get(f"/api/complaints/{target['id']}/nearby").status_code == 401
    assert client.get(f"/api/complaints/{target['id']}/nearby", headers=admin_headers).status_code == 200

    no_gps = _create(client, owner_headers, None, None)
    assert client.get(f"/api/complaints/{no_gps['id']}/nearby", headers=owner_headers).json()["count"] == 0


def test_owner_can_append_validated_evidence_and_other_citizens_cannot(tracking_client):
    client, (owner_headers, other_headers), admin_headers, upload_dir = tracking_client
    initial_payload = _png_bytes()
    initial_response = client.post(
        "/api/complaints",
        headers=owner_headers,
        data={"description": "Original photo", "latitude": "18.5204", "longitude": "73.8567"},
        files={"image": ("original.png", initial_payload, "image/png")},
    )
    assert initial_response.status_code == 201, initial_response.text
    complaint = initial_response.json()
    payload = _png_bytes()
    upload = {"image": ("follow-up.png", payload, "image/png")}

    added = client.post(f"/api/complaints/{complaint['id']}/evidence", headers=owner_headers, files=upload)
    assert added.status_code == 201, added.text
    evidence = added.json()
    assert evidence["image_url"].endswith(f"/evidence/{evidence['id']}/image")
    assert list(upload_dir.iterdir())

    listed = client.get(f"/api/complaints/{complaint['id']}/evidence", headers=owner_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2
    assert listed.json()[0]["is_initial"] is True
    assert listed.json()[0]["id"] is None
    assert listed.json()[1]["id"] == evidence["id"]
    initial_image = client.get(f"/api/complaints/{complaint['id']}/image", headers=owner_headers)
    assert initial_image.status_code == 200
    assert initial_image.content == initial_payload
    downloaded = client.get(evidence["image_url"], headers=owner_headers)
    assert downloaded.status_code == 200
    assert downloaded.content == payload
    assert client.get(f"/api/complaints/{complaint['id']}/evidence", headers=admin_headers).status_code == 200
    assert client.get(evidence["image_url"], headers=admin_headers).content == payload

    assert client.get(f"/api/complaints/{complaint['id']}/evidence", headers=other_headers).status_code == 403
    assert client.get(evidence["image_url"], headers=other_headers).status_code == 403
    assert client.post(f"/api/complaints/{complaint['id']}/evidence", headers=other_headers, files=upload).status_code == 403
    assert client.post(f"/api/complaints/{complaint['id']}/evidence", headers=admin_headers, files=upload).status_code == 403
    assert client.post(f"/api/complaints/{complaint['id']}/evidence", files=upload).status_code == 401

    invalid = client.post(
        f"/api/complaints/{complaint['id']}/evidence",
        headers=owner_headers,
        files={"image": ("spoofed.png", b"not image data", "image/png")},
    )
    assert invalid.status_code == 400
    assert len(client.get(f"/api/complaints/{complaint['id']}/evidence", headers=owner_headers).json()) == 2


def test_appending_evidence_does_not_change_citizen_status_or_admin_notes(tracking_client):
    client, (owner_headers, _), _, _ = tracking_client
    complaint = _create(client, owner_headers)
    response = client.post(
        f"/api/complaints/{complaint['id']}/evidence",
        headers=owner_headers,
        data={"status": "RESOLVED", "admin_notes": "citizen must not set this"},
        files={"image": ("evidence.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == 201
    current = client.get(f"/api/complaints/{complaint['id']}", headers=owner_headers).json()
    assert current["status"] == "SUBMITTED"
    assert current["admin_notes"] is None
    assert current["updated_at"] >= complaint["updated_at"]
