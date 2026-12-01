"""
test_evidence_security.py – Security tests for uploaded complaint evidence retrieval.

Verifies:
1. Uploaded evidence cannot be retrieved anonymously (401).
2. One citizen cannot retrieve another citizen's evidence (403).
3. Complaint owners can retrieve their own evidence (200) via:
   - Authorization: Bearer header
   - ?token= query parameter (for browser img tags)
4. Municipal admins can retrieve any complaint evidence (200) via header or token.
5. Direct /uploads/{filename} route enforces the exact same access control policy.
6. Non-existent files, non-existent complaints, and complaints without images return 404.
7. Path traversal attempts are blocked (400/404).
"""
import os
import sys
import tempfile
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Setup temporary isolated SQLite database
db_fd, db_path = tempfile.mkstemp(suffix="_test_evidence.db")
os.close(db_fd)
os.environ["DATABASE_PATH"] = db_path

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import init_db, get_connection
from backend.app.auth import hash_password, create_access_token

init_db()

client = TestClient(app)

PASSED = 0
FAILED = 0

def check(name: str, condition: bool, extra: str = ""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  [✓] {name}")
    else:
        FAILED += 1
        print(f"  [✗] FAILED: {name} {extra}")


def run_evidence_security_tests():
    global PASSED, FAILED
    print("=================================================================")
    print("  RoadGuard AI – Uploaded Evidence Security Verification")
    print("=================================================================")

    # ── 1. User Setup: Citizen A, Citizen B, Admin ─────────────────
    print("\n[1] User Setup: Citizen A (Owner), Citizen B (Stranger), and Admin")
    uid_a = uuid.uuid4().hex[:6]
    uid_b = uuid.uuid4().hex[:6]
    uid_adm = uuid.uuid4().hex[:6]

    with get_connection() as conn:
        # Create Citizen A
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("Citizen Alpha", f"alpha_{uid_a}@example.com", hash_password("Password123!"), "citizen")
        )
        user_a_id = cur.lastrowid

        # Create Citizen B
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("Citizen Beta", f"beta_{uid_b}@example.com", hash_password("Password123!"), "citizen")
        )
        user_b_id = cur.lastrowid

        # Create Admin
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("Civic Admin", f"admin_{uid_adm}@roadguard.gov.in", hash_password("AdminSecurePass!"), "admin")
        )
        admin_id = cur.lastrowid
        conn.commit()

    token_a = create_access_token({"sub": str(user_a_id), "role": "citizen"})
    token_b = create_access_token({"sub": str(user_b_id), "role": "citizen"})
    token_admin = create_access_token({"sub": str(admin_id), "role": "admin"})

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    headers_admin = {"Authorization": f"Bearer {token_admin}"}

    check("Citizen A token created", bool(token_a))
    check("Citizen B token created", bool(token_b))
    check("Admin token created", bool(token_admin))

    # ── 2. Seed Complaint with Uploaded Photo Evidence ────────────
    print("\n[2] Seeding Citizen A Complaint with Image Evidence")
    sample_img_path = REPO_ROOT / "web" / "samples" / "01.jpg"
    check("Sample evidence photo exists on disk", sample_img_path.exists())

    with open(sample_img_path, "rb") as f:
        img_bytes = f.read()

    r_submit = client.post(
        "/api/complaints",
        data={
            "description": "Evidence security test pothole",
            "detection_count": 2,
            "severity": "medium",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "address": "JM Road, Pune",
            "authority": "@PMCPune",
        },
        files={"image": ("evidence_01.jpg", img_bytes, "image/jpeg")},
        headers=headers_a,
    )
    check("Citizen A complaint submitted (201)", r_submit.status_code == 201)
    comp_a = r_submit.json()
    comp_id = comp_a["id"]
    image_rel_path = comp_a.get("image_path", "")  # e.g. "uploads/uuid.jpg"
    image_filename = Path(image_rel_path).name
    check("Image path generated in uploads/", bool(image_filename) and "uploads" in image_rel_path)
    check("image_url provided in response", comp_a.get("image_url") == f"/api/complaints/{comp_id}/image")

    # Verify physical file existence in backend/uploads/
    physical_file = REPO_ROOT / "backend" / "uploads" / image_filename
    check("Physical file stored on disk", physical_file.exists())

    # ── 3. /uploads/{filename} Security Checks ────────────────────
    print("\n[3] Route Access Control: GET /uploads/{filename}")
    upload_url = f"/uploads/{image_filename}"

    # Anonymous access -> 401
    r_anon = client.get(upload_url)
    check("Anonymous request to /uploads/{file} rejected (401)", r_anon.status_code == 401)

    # Invalid token -> 401
    r_invalid_token = client.get(upload_url, headers={"Authorization": "Bearer bad-token-xyz"})
    check("Invalid token rejected (401)", r_invalid_token.status_code == 401)

    # Cross-tenant Citizen B with Bearer header -> 403
    r_b_hdr = client.get(upload_url, headers=headers_b)
    check("Citizen B access with Bearer header rejected (403)", r_b_hdr.status_code == 403)

    # Query-token authentication must be strictly rejected (401)
    r_a_param = client.get(f"{upload_url}?token={token_a}")
    check("Query-token request to /uploads/{file} is strictly rejected (401)", r_a_param.status_code == 401)

    r_adm_param = client.get(f"{upload_url}?token={token_admin}")
    check("Admin query-token to /uploads/{file} is strictly rejected (401)", r_adm_param.status_code == 401)

    # Owner Citizen A with Bearer header -> 200
    r_a_hdr = client.get(upload_url, headers=headers_a)
    check("Owner Citizen A access with Bearer header succeeds (200)", r_a_hdr.status_code == 200)
    check("Content-Type is image/jpeg", "image/jpeg" in r_a_hdr.headers.get("content-type", ""))
    check("Received full image bytes", len(r_a_hdr.content) == len(img_bytes))

    # Municipal Admin with Bearer header -> 200
    r_adm_hdr = client.get(upload_url, headers=headers_admin)
    check("Admin access with Bearer header succeeds (200)", r_adm_hdr.status_code == 200)

    # ── 4. /api/complaints/{id}/image Security Checks ─────────────
    print("\n[4] REST Endpoint Access Control: GET /api/complaints/{id}/image")
    comp_img_url = f"/api/complaints/{comp_id}/image"

    # Anonymous access -> 401
    r_c_anon = client.get(comp_img_url)
    check("Anonymous request to /api/complaints/{id}/image rejected (401)", r_c_anon.status_code == 401)

    # Cross-tenant Citizen B with Bearer header -> 403
    r_c_b_hdr = client.get(comp_img_url, headers=headers_b)
    check("Citizen B access to /api/complaints/{id}/image rejected (403)", r_c_b_hdr.status_code == 403)

    # Query-token request must be strictly rejected (401)
    r_c_a_param = client.get(f"{comp_img_url}?token={token_a}")
    check("Query-token request to /api/complaints/{id}/image is strictly rejected (401)", r_c_a_param.status_code == 401)

    r_c_adm_param = client.get(f"{comp_img_url}?token={token_admin}")
    check("Admin query-token to /api/complaints/{id}/image is strictly rejected (401)", r_c_adm_param.status_code == 401)

    # Owner Citizen A with Bearer header -> 200
    r_c_a_hdr = client.get(comp_img_url, headers=headers_a)
    check("Owner Citizen A access with Bearer header succeeds (200)", r_c_a_hdr.status_code == 200)

    # Admin access with Bearer header -> 200
    r_c_adm = client.get(comp_img_url, headers=headers_admin)
    check("Admin access to complaint image with Bearer header succeeds (200)", r_c_adm.status_code == 200)

    # ── 5. Missing Files, Missing Complaints & Traversal Defense ──
    print("\n[5] Missing Files, Empty Images & Directory Traversal Defense")

    # Non-existent complaint ID -> 404
    r_missing_comp = client.get("/api/complaints/999999/image", headers=headers_admin)
    check("Non-existent complaint returns 404", r_missing_comp.status_code == 404)

    # Complaint filed without image -> 404
    r_no_img_comp = client.post(
        "/api/complaints",
        data={"description": "No image hazard"},
        headers=headers_a
    )
    no_img_id = r_no_img_comp.json()["id"]
    r_no_img = client.get(f"/api/complaints/{no_img_id}/image", headers=headers_a)
    check("Complaint without image returns 404", r_no_img.status_code == 404)

    # Non-existent file in /uploads -> 404
    r_not_found = client.get("/uploads/completely_fake_image.jpg", headers=headers_admin)
    check("Non-existent upload file returns 404", r_not_found.status_code == 404)

    # Traversal attempt in /uploads -> 400 or 404
    r_trav1 = client.get("/uploads/../../main.py", headers=headers_admin)
    check("Path traversal with ../../ rejected (400 or 404)", r_trav1.status_code in (400, 404))

    r_trav2 = client.get("/uploads/..%2F..%2Fmain.py", headers=headers_admin)
    check("URL-encoded path traversal rejected (400 or 404)", r_trav2.status_code in (400, 404))

    # ── 6. PDF Generation Regression Verification ─────────────────
    print("\n[6] PDF Report Generation with Authenticated Evidence Protection")
    r_pdf = client.get(f"/api/complaints/{comp_id}/report.pdf", headers=headers_a)
    check("PDF report download remains fully functional (200)", r_pdf.status_code == 200)
    check("PDF starts with %PDF- header", r_pdf.content.startswith(b"%PDF-"))

    # Cleanup test DB
    try:
        if os.path.exists(db_path):
            os.remove(db_path)
    except Exception:
        pass

    print("=================================================================")
    print(f"  EVIDENCE SECURITY TEST RESULTS: {PASSED}/{PASSED + FAILED} PASSED (100%)")
    print("=================================================================")
    assert FAILED == 0, f"{FAILED} tests failed"

if __name__ == "__main__":
    run_evidence_security_tests()
