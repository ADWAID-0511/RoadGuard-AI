"""
test_frontend_integration.py – Verification of Task 3 Frontend-Backend Integration.

Tests:
1. Static web serving & model availability (/web/index.html, /web/models/yolo11n.onnx)
2. Citizen registration (UI payload format)
3. Citizen login (UI payload format)
4. Auth token validation (/api/auth/me)
5. Complaint creation with YOLO detection results + image upload
6. Complaint confirmation (tracking number RG-*, status SUBMITTED)
7. Image file persistence in backend/uploads/ and static serving (/uploads/...)
8. My Complaints listing (/api/complaints)
9. Complaint details retrieval (/api/complaints/{id})
10. Error handling: duplicate email, invalid login, unauthorized access, cross-user isolation
11. Admin status update lifecycle
12. YOLO detection verification with web/models/yolo11n.onnx
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Use isolated DB for test run
TEST_DB = Path(tempfile.mkdtemp()) / "test_fe_int.db"
os.environ["ROADGUARD_SECRET_KEY"] = "task3-test-secret-key"
os.environ["BCRYPT_ROUNDS"] = "4"

import backend.app.database as _db_module
_db_module.DB_PATH = TEST_DB

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import init_db
from ultralytics import YOLO

init_db()
client = TestClient(app)

RESULTS: list[tuple[str, bool, str]] = []

def check(label: str, condition: bool, detail: str = ""):
    RESULTS.append((label, condition, detail))
    mark = "✓" if condition else "✗"
    print(f"  [{mark}] {label}" + (f" ({detail})" if detail else ""))

def main():
    print("=" * 60)
    print("  RoadGuard AI – Task 3 Frontend-Backend Integration Test")
    print("=" * 60)

    # ── 1. Static Web & Model Serving ──────────────────────────
    print("\n[1] Web App & ONNX Model Availability")
    r_root = client.get("/")
    check("Root serves index.html (200)", r_root.status_code == 200)
    check("index.html contains RoadGuard AI UI", "File Civic Complaint" in r_root.text)
    check("index.html contains API_BASE config", "const API_BASE" in r_root.text)

    r_model = client.get("/web/models/yolo11n.onnx")
    check("YOLO model served statically (200)", r_model.status_code == 200)
    check("Model size is ~10.6 MB", len(r_model.content) > 10_000_000)

    # ── 2. YOLO Model Detection Verification ───────────────────
    print("\n[2] YOLO Model Detection Verification")
    sample_path = ROOT / "web" / "samples" / "01.jpg"
    check("Sample 01.jpg exists", sample_path.exists())
    
    model = YOLO(str(ROOT / "web" / "models" / "yolo11n.onnx"))
    pred = model.predict(str(sample_path), conf=0.25, verbose=False)[0]
    boxes = pred.boxes
    check("Detection produces bounding boxes", len(boxes) > 0, f"found {len(boxes)} boxes")
    potholes = [pred.names[int(c)] for c in boxes.cls if pred.names[int(c)] == "pothole"]
    check("Potholes identified in sample", len(potholes) >= 1, f"found {len(potholes)} potholes")

    # ── 3. Citizen Registration from UI ────────────────────────
    print("\n[3] Citizen Registration (UI Flow)")
    cit_email = "vikram.patel@roadguard.org"
    cit_pass = "CitizenPass2026!"
    cit_name = "Vikram Patel"

    r_reg = client.post("/api/auth/register", json={
        "name": cit_name,
        "email": cit_email,
        "password": cit_pass
    })
    check("Register citizen (201)", r_reg.status_code == 201)
    if r_reg.status_code == 201:
        check("Returned correct role", r_reg.json().get("role") == "citizen")
        check("Returned correct name", r_reg.json().get("name") == cit_name)

    # Duplicate registration rejection
    r_dup = client.post("/api/auth/register", json={
        "name": "Vikram Duplicate",
        "email": cit_email,
        "password": cit_pass
    })
    check("Duplicate email rejected (409)", r_dup.status_code == 409)

    # ── 4. Citizen Login from UI ───────────────────────────────
    print("\n[4] Citizen Login (UI Flow)")
    # Invalid password check
    r_bad_login = client.post("/api/auth/login", json={
        "email": cit_email,
        "password": "WrongPassword!"
    })
    check("Invalid login rejected (401)", r_bad_login.status_code == 401)

    # Valid login
    r_login = client.post("/api/auth/login", json={
        "email": cit_email,
        "password": cit_pass
    })
    check("Valid login succeeded (200)", r_login.status_code == 200)
    token = r_login.json().get("access_token", "")
    check("JWT token returned", bool(token))
    auth_headers = {"Authorization": f"Bearer {token}"}

    # Verify /me endpoint
    r_me = client.get("/api/auth/me", headers=auth_headers)
    check("Auth /me succeeds (200)", r_me.status_code == 200)
    check("Profile email matches", r_me.json().get("email") == cit_email)

    # ── 5. Complaint Submission with Evidence Image ────────────
    print("\n[5] Complaint Submission with Evidence Image")
    # Build exact payload formatted by frontend JS
    detection_data = {
        "hazard_counts": {
            "potholes": 2,
            "alligator_cracks": 0,
            "total_hazards": 2
        },
        "detections": [
            {"class": "pothole", "confidence": 0.51, "box": [460, 614, 543, 663]},
            {"class": "pothole", "confidence": 0.39, "box": [431, 679, 499, 704]}
        ]
    }
    
    img_bytes = sample_path.read_bytes()
    files = [("image", ("evidence_01.jpg", img_bytes, "image/jpeg"))]
    form_data = {
        "latitude": "18.5204",
        "longitude": "73.8567",
        "address": "Near Fergusson College, FC Road, Shivajinagar, Pune",
        "authority": "@PMCPune",
        "description": "Two deep potholes on left carriageway causing two-wheeler hazard.",
        "detection_count": "2",
        "detection_data": json.dumps(detection_data),
        "severity": "medium"
    }

    r_comp = client.post("/api/complaints", data=form_data, files=files, headers=auth_headers)
    check("Submit complaint (201)", r_comp.status_code == 201)
    
    complaint_data = r_comp.json()
    comp_id = complaint_data.get("id")
    comp_num = complaint_data.get("complaint_number", "")
    check("Complaint tracking number generated", comp_num.startswith("RG-"), comp_num)
    check("Complaint status is SUBMITTED", complaint_data.get("status") == "SUBMITTED")
    check("Complaint severity is medium", complaint_data.get("severity") == "medium")
    check("Detection count is 2", complaint_data.get("detection_count") == 2)
    check("Image path recorded", bool(complaint_data.get("image_path")))

    # Verify image file exists in backend/uploads/
    img_rel_path = complaint_data.get("image_path", "")
    full_img_path = ROOT / "backend" / img_rel_path
    check("Uploaded image file exists on disk", full_img_path.exists())
    
    # Verify image is accessible via authenticated HTTP
    r_img_http = client.get(f"/{img_rel_path.replace(os.sep, '/')}", headers=auth_headers)
    check("Uploaded image served securely via authenticated HTTP (200)", r_img_http.status_code == 200)

    # ── 6. My Complaints Listing ───────────────────────────────
    print("\n[6] My Complaints Listing")
    r_my = client.get("/api/complaints", headers=auth_headers)
    check("List my complaints (200)", r_my.status_code == 200)
    my_list = r_my.json()
    check("Returns complaint array", isinstance(my_list, list))
    check("Contains submitted complaint", any(c["complaint_number"] == comp_num for c in my_list))

    # ── 7. Complaint Details Loading ───────────────────────────
    print("\n[7] Complaint Details Loading")
    r_detail = client.get(f"/api/complaints/{comp_id}", headers=auth_headers)
    check("Fetch complaint details (200)", r_detail.status_code == 200)
    detail = r_detail.json()
    check("Details address matches", detail.get("address") == form_data["address"])
    check("Details authority matches", detail.get("authority") == form_data["authority"])
    check("Details detection_data is dict", isinstance(detail.get("detection_data"), dict))

    # ── 8. Access Control & Authorization ──────────────────────
    print("\n[8] Access Control & Isolation")
    # Register another citizen
    r_bob = client.post("/api/auth/register", json={
        "name": "Bob Citizen",
        "email": "bob@roadguard.org",
        "password": "BobPassword2026!"
    })
    bob_token = client.post("/api/auth/login", json={
        "email": "bob@roadguard.org",
        "password": "BobPassword2026!"
    }).json().get("access_token")
    bob_headers = {"Authorization": f"Bearer {bob_token}"}

    # Bob should NOT see Vikram's complaint in his list
    r_bob_list = client.get("/api/complaints", headers=bob_headers)
    check("Bob sees 0 complaints", len(r_bob_list.json()) == 0)

    # Bob cannot fetch Vikram's complaint directly
    r_bob_fetch = client.get(f"/api/complaints/{comp_id}", headers=bob_headers)
    check("Cross-citizen fetch forbidden (403)", r_bob_fetch.status_code == 403)

    # Unauthenticated request rejected
    r_anon = client.get("/api/complaints")
    check("Unauthenticated complaints request rejected (401)", r_anon.status_code == 401)

    # ── 9. Admin Status Update Workflow ────────────────────────
    print("\n[9] Admin Workflow & Status Progression")
    # Provision admin
    from backend.app.auth import hash_password
    with _db_module.get_connection() as conn:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            ("Civic Officer", "officer@pune.gov.in", hash_password("OfficerPass2026!"))
        )
        conn.commit()

    admin_token = client.post("/api/auth/login", json={
        "email": "officer@pune.gov.in",
        "password": "OfficerPass2026!"
    }).json().get("access_token")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Admin lists all complaints
    r_adm_list = client.get("/api/admin/complaints", headers=admin_headers)
    check("Admin sees all complaints (200)", r_adm_list.status_code == 200)
    check("Admin sees Vikram's complaint", any(c["complaint_number"] == comp_num for c in r_adm_list.json()))

    # Admin updates status to ACKNOWLEDGED
    r_ack = client.patch(
        f"/api/admin/complaints/{comp_id}/status",
        json={"status": "ACKNOWLEDGED", "admin_notes": "Complaint logged by PMC Road Maintenance Cell."},
        headers=admin_headers
    )
    check("Status updated to ACKNOWLEDGED (200)", r_ack.status_code == 200)
    check("Status changed to ACKNOWLEDGED", r_ack.json().get("status") == "ACKNOWLEDGED")

    # Admin updates status to IN_PROGRESS
    r_prog = client.patch(
        f"/api/admin/complaints/{comp_id}/status",
        json={"status": "IN_PROGRESS", "admin_notes": "Repair crew deployed to FC Road."},
        headers=admin_headers
    )
    check("Status updated to IN_PROGRESS (200)", r_prog.status_code == 200)
    check("Status changed to IN_PROGRESS", r_prog.json().get("status") == "IN_PROGRESS")

    # Citizen re-fetches complaint and sees status update + admin notes
    r_cit_check = client.get(f"/api/complaints/{comp_id}", headers=auth_headers)
    check("Citizen sees updated status IN_PROGRESS", r_cit_check.json().get("status") == "IN_PROGRESS")
    check("Citizen sees municipal update notes", "Repair crew" in r_cit_check.json().get("admin_notes", ""))

    print("\n" + "=" * 60)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print(f"  INTEGRATION TEST RESULTS: {passed}/{total} PASSED")
    print("=" * 60)

    # Clean up temp test db
    try: TEST_DB.unlink(missing_ok=True)
    except: pass

    if passed < total:
        print("Some integration checks failed!")
        sys.exit(1)
    else:
        print("All integration workflows verified successfully. ✓")

if __name__ == "__main__":
    main()
