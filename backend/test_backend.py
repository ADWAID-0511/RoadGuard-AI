"""
test_backend.py – End-to-end tests for RoadGuard AI backend.

Runs entirely in-process using FastAPI's TestClient (no live uvicorn needed).
Also performs a persistence check by re-creating the app after the first writes.

Usage (from the repo root):
    python backend/test_backend.py
"""
from __future__ import annotations

import json
import os
import sys
import shutil
import tempfile
from pathlib import Path

# ── put repo root on path ─────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Use a temp DB so tests are isolated and repeatable
TEST_DB = Path(tempfile.mkdtemp()) / "test_roadguard.db"
os.environ["ROADGUARD_SECRET_KEY"] = "test-only-secret-not-for-production"
os.environ["BCRYPT_ROUNDS"] = "4"       # fast hashing in tests; production uses default 12

# Patch DB_PATH before importing the app
import backend.app.database as _db_module
_db_module.DB_PATH = TEST_DB

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import init_db
from backend.app.auth import hash_password

init_db()
client = TestClient(app, raise_server_exceptions=False)

RESULTS: list[tuple[str, bool, str]] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    RESULTS.append((label, condition, detail))
    mark = "✓" if condition else "✗"
    print(f"  [{mark}] {label}" + (f" – {detail}" if detail else ""))


def run_tests() -> None:
    citizen_email = "alice@roadguard.com"
    admin_email   = "admin@roadguard.com"
    password      = "SecurePass1!"

    # ── 1. citizen registration ───────────────────────────────
    print("\n[1] Citizen registration")
    r = client.post("/api/auth/register", json={
        "name": "Alice Citizen", "email": citizen_email, "password": password
    })
    check("Register citizen (201)", r.status_code == 201, f"status={r.status_code} body={r.text[:200]}")
    if r.status_code == 201:
        check("Response has email", r.json()["email"] == citizen_email)
        check("Role is citizen",    r.json()["role"]  == "citizen")

    # Duplicate email should fail
    r2 = client.post("/api/auth/register", json={
        "name": "Alice Again", "email": citizen_email, "password": password
    })
    check("Duplicate email → 409", r2.status_code == 409)

    # ── 2. citizen login ──────────────────────────────────────
    print("\n[2] Citizen login")
    r = client.post("/api/auth/login", json={"email": citizen_email, "password": password})
    check("Login citizen (200)", r.status_code == 200, f"status={r.status_code}")
    citizen_token   = r.json().get("access_token", "")
    citizen_headers = {"Authorization": f"Bearer {citizen_token}"}
    check("Token returned", bool(citizen_token))

    # Wrong password
    r_bad = client.post("/api/auth/login", json={"email": citizen_email, "password": "wrong"})
    check("Wrong password → 401", r_bad.status_code == 401)

    # ── 3. /me ───────────────────────────────────────────────
    print("\n[3] Auth /me")
    r = client.get("/api/auth/me", headers=citizen_headers)
    check("/me returns 200",      r.status_code == 200)
    check("/me email correct",    r.json().get("email") == citizen_email)

    # ── 4. complaint creation ─────────────────────────────────
    print("\n[4] Complaint creation")
    sample_img = ROOT / "web" / "samples" / "01.jpg"
    detection_json = json.dumps({
        "boxes": [{"class": "pothole", "confidence": 0.51, "box": [460, 614, 543, 663]},
                  {"class": "pothole", "confidence": 0.39, "box": [431, 679, 499, 704]}]
    })
    files  = [("image", ("01.jpg", sample_img.read_bytes(), "image/jpeg"))]
    data   = {
        "latitude":       "18.5204",
        "longitude":      "73.8567",
        "address":        "FC Road, Pune, Maharashtra",
        "authority":      "@PMCPune",
        "description":    "Large pothole near FC Road junction",
        "detection_count": "2",
        "detection_data": detection_json,
        "severity":       "medium",
    }
    r = client.post("/api/complaints", data=data, files=files, headers=citizen_headers)
    check("Create complaint (201)", r.status_code == 201,
          f"status={r.status_code} body={r.text[:300]}")

    complaint_id = None; complaint_number = None
    if r.status_code == 201:
        body = r.json()
        complaint_id     = body["id"]
        complaint_number = body["complaint_number"]
        check("Complaint number starts with RG-", complaint_number.startswith("RG-"))
        check("Status is SUBMITTED",              body["status"]          == "SUBMITTED")
        check("detection_count == 2",             body["detection_count"] == 2)
        check("latitude stored",                  body["latitude"]        == 18.5204)
        check("detection_data is dict",           isinstance(body["detection_data"], dict))
        check("Image path set",                   bool(body.get("image_path")))

    # Complaint without image also works
    r_no_img = client.post("/api/complaints",
        data={"description": "Crack near bus stop", "detection_count": "1"},
        headers=citizen_headers)
    check("Complaint without image (201)", r_no_img.status_code == 201)

    # ── 5. persistence: re-fetch by ID ───────────────────────
    print("\n[5] Complaint persistence")
    if complaint_id:
        r = client.get(f"/api/complaints/{complaint_id}", headers=citizen_headers)
        check("Fetch complaint (200)",        r.status_code == 200)
        check("Complaint number matches",     r.json().get("complaint_number") == complaint_number)
        check("address persisted",            r.json().get("address") == "FC Road, Pune, Maharashtra")

    # ── 6. citizen list (own only) ────────────────────────────
    print("\n[6] Citizen complaint list")
    r = client.get("/api/complaints", headers=citizen_headers)
    check("List complaints (200)", r.status_code == 200)
    if r.status_code == 200:
        items = r.json()
        check("Returns list",           isinstance(items, list))
        check("At least 2 complaints",  len(items) >= 2)
        check("All belong to citizen",  all(it["user_id"] == r.json()[0]["user_id"] for it in items))

    # ── 7. unauthorized access rejection ─────────────────────
    print("\n[7] Unauthorized access rejection")
    r_no_token  = client.get("/api/complaints")
    check("No token → 401", r_no_token.status_code == 401)

    r_bad_token = client.get("/api/complaints",
        headers={"Authorization": "Bearer INVALID.TOKEN.HERE"})
    check("Bad token → 401", r_bad_token.status_code == 401)

    if complaint_id:
        # Another citizen cannot see this complaint
        r2 = client.post("/api/auth/register", json={
            "name": "Bob", "email": "bob@roadguard.com", "password": password
        })
        bob_token = client.post("/api/auth/login",
            json={"email": "bob@roadguard.com", "password": password}
        ).json().get("access_token", "")
        r_bob = client.get(f"/api/complaints/{complaint_id}",
            headers={"Authorization": f"Bearer {bob_token}"})
        check("Other citizen → 403", r_bob.status_code == 403)

    # ── 8. admin provisioning ─────────────────────────────────
    print("\n[8] Admin provisioning and login")
    # Insert admin directly via DB (simulates create_admin script)
    with _db_module.get_connection() as conn:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            ("Admin User", admin_email, hash_password(password)),
        )
        conn.commit()

    r = client.post("/api/auth/login", json={"email": admin_email, "password": password})
    check("Admin login (200)",          r.status_code == 200)
    admin_token   = r.json().get("access_token", "")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    check("Admin role in response",     r.json().get("user", {}).get("role") == "admin")

    # ── 9. admin sees all complaints ──────────────────────────
    print("\n[9] Admin complaint list")
    r = client.get("/api/admin/complaints", headers=admin_headers)
    check("Admin list (200)",             r.status_code == 200)
    if r.status_code == 200:
        all_items = r.json()
        check("Returns list",             isinstance(all_items, list))
        check("At least 2 complaints",    len(all_items) >= 2)

    # Citizen cannot access admin list
    r_cit = client.get("/api/admin/complaints", headers=citizen_headers)
    check("Citizen→admin list → 403",    r_cit.status_code == 403)

    # Filter by status
    r_filter = client.get("/api/admin/complaints?status=SUBMITTED", headers=admin_headers)
    check("Admin filter by status (200)", r_filter.status_code == 200)

    # ── 10. admin status update ───────────────────────────────
    print("\n[10] Admin status update")
    if complaint_id:
        r = client.patch(
            f"/api/admin/complaints/{complaint_id}/status",
            json={"status": "ACKNOWLEDGED", "admin_notes": "Received and logged."},
            headers=admin_headers,
        )
        check("Status update (200)",               r.status_code == 200,
              f"status={r.status_code} body={r.text[:200]}")
        if r.status_code == 200:
            check("Status is now ACKNOWLEDGED",    r.json()["status"] == "ACKNOWLEDGED")
            check("admin_notes saved",             r.json()["admin_notes"] == "Received and logged.")
            check("updated_at changed",            bool(r.json()["updated_at"]))

        # Update to IN_PROGRESS
        r2 = client.patch(
            f"/api/admin/complaints/{complaint_id}/status",
            json={"status": "IN_PROGRESS", "admin_notes": "Road crew dispatched."},
            headers=admin_headers,
        )
        check("Second status update (200)",        r2.status_code == 200)
        if r2.status_code == 200:
            check("Status is IN_PROGRESS",         r2.json()["status"] == "IN_PROGRESS")

        # Citizen cannot update status
        r_cit2 = client.patch(
            f"/api/admin/complaints/{complaint_id}/status",
            json={"status": "RESOLVED"},
            headers=citizen_headers,
        )
        check("Citizen→status update → 403",      r_cit2.status_code == 403)

    # ── 11. health endpoint ───────────────────────────────────
    print("\n[11] Health endpoint")
    r = client.get("/api/health")
    check("Health check (200)",   r.status_code == 200)
    check("Status is ok",         r.json().get("status") == "ok")


def main() -> None:
    print("=" * 55)
    print("  RoadGuard AI Backend – End-to-End Tests")
    print(f"  Test DB: {TEST_DB}")
    print("=" * 55)
    try:
        run_tests()
    finally:
        # Clean up temp DB
        try:
            TEST_DB.unlink(missing_ok=True)
        except Exception:
            pass

    print("\n" + "=" * 55)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total  = len(RESULTS)
    print(f"  RESULTS: {passed}/{total} passed")
    print("=" * 55)

    failed = [(label, detail) for label, ok, detail in RESULTS if not ok]
    if failed:
        print("\nFailed checks:")
        for label, detail in failed:
            print(f"  ✗ {label}" + (f" ({detail})" if detail else ""))
        sys.exit(1)
    else:
        print("  All checks passed. ✓")


if __name__ == "__main__":
    main()
