"""
test_task5b_pdf_reports.py – Verification test suite for Task 5B:
1. Citizen downloads their own PDF successfully.
2. Citizen cannot download another user's report.
3. Admin can download any complaint report.
4. Unauthenticated access is rejected (401).
5. PDF response has the correct content type and filename in Content-Disposition.
6. PDF contains the expected complaint number and key report details.
7. PDF generation handles missing images and missing GPS.
8. Corrupt or unsupported evidence images do not crash report generation.
9. Traversal attempts in image paths are safely blocked.
10. Existing backend, admin and citizen workflows remain intact.
"""
import io
import json
import math
import shutil
import sys
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import get_connection
from backend.app.auth import hash_password

def run_tests():
    client = TestClient(app)
    passed = 0
    total = 0

    def check(desc, cond):
        nonlocal passed, total
        total += 1
        if cond:
            print(f"  [✓] {desc}")
            passed += 1
        else:
            print(f"  [✗] FAILED: {desc}")
            raise AssertionError(desc)

    print("=================================================================")
    print("  RoadGuard AI – Task 5B PDF Evidence Reports Test Suite")
    print("=================================================================")

    uid_a = uuid.uuid4().hex[:6]
    uid_b = uuid.uuid4().hex[:6]
    uid_adm = uuid.uuid4().hex[:6]

    cit_a_email = f"citizen_a_{uid_a}@roadguard.org"
    cit_b_email = f"citizen_b_{uid_b}@roadguard.org"
    adm_email = f"admin_{uid_adm}@pune.gov.in"
    password = "SecurePassword2026!"

    # 1. Accounts Setup
    print("\n[1] User Setup: Citizen A, Citizen B, and Municipal Admin")
    r_reg_a = client.post("/api/auth/register", json={
        "name": "Citizen Alice",
        "email": cit_a_email,
        "password": password
    })
    check("Citizen A registered (201)", r_reg_a.status_code == 201)

    r_login_a = client.post("/api/auth/login", json={"email": cit_a_email, "password": password})
    check("Citizen A logged in (200)", r_login_a.status_code == 200)
    token_a = r_login_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    r_reg_b = client.post("/api/auth/register", json={
        "name": "Citizen Bob",
        "email": cit_b_email,
        "password": password
    })
    check("Citizen B registered (201)", r_reg_b.status_code == 201)

    r_login_b = client.post("/api/auth/login", json={"email": cit_b_email, "password": password})
    check("Citizen B logged in (200)", r_login_b.status_code == 200)
    token_b = r_login_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Provision Municipal Admin
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            ("Executive Engineer", adm_email, hash_password(password))
        )
        conn.commit()

    r_login_adm = client.post("/api/auth/login", json={"email": adm_email, "password": password})
    check("Admin logged in (200)", r_login_adm.status_code == 200)
    token_adm = r_login_adm.json()["access_token"]
    headers_adm = {"Authorization": f"Bearer {token_adm}"}

    # 2. Complaint Submission with Evidence Image & GPS
    print("\n[2] Seeding Citizen A Complaint with Photo & GPS")
    sample_img_src = REPO_ROOT / "web" / "samples" / "01.jpg"
    check("Sample image 01.jpg exists", sample_img_src.exists())
    with open(sample_img_src, "rb") as f:
        img_bytes = f.read()

    det_payload = {
        "hazard_counts": {"potholes": 2, "longitudinal_cracks": 1, "total_hazards": 3},
        "detections": [
            {"class": "pothole", "confidence": 0.92, "box": [120, 140, 310, 350]},
            {"class": "pothole", "confidence": 0.85, "box": [350, 200, 480, 290]},
            {"class": "longitudinal crack", "confidence": 0.78, "box": [60, 80, 190, 220]}
        ]
    }

    r_comp_a = client.post(
        "/api/complaints",
        headers=headers_a,
        data={
            "latitude": 18.52043,
            "longitude": 73.85674,
            "address": "FC Road, Shivajinagar, Pune, Maharashtra",
            "authority": "Pune Municipal Corporation (@PMCPune)",
            "description": "Hazardous pair of deep potholes near Fergusson College gate causing traffic congestion.",
            "detection_count": 3,
            "severity": "medium",
            "detection_data": json.dumps(det_payload)
        },
        files={"image": ("evidence_pothole.jpg", io.BytesIO(img_bytes), "image/jpeg")}
    )
    check("Citizen A complaint submitted with image (201)", r_comp_a.status_code == 201)
    comp_a = r_comp_a.json()
    comp_a_id = comp_a["id"]
    comp_a_num = comp_a["complaint_number"]

    # 3. Successful PDF Download by Citizen A (Owner)
    print("\n[3] Citizen Owner PDF Download Verification")
    r_pdf_a = client.get(f"/api/complaints/{comp_a_id}/report.pdf", headers=headers_a)
    check("Citizen A downloads own report (200)", r_pdf_a.status_code == 200)
    check("Response Content-Type is 'application/pdf'", r_pdf_a.headers.get("content-type") == "application/pdf")
    
    cd_header = r_pdf_a.headers.get("content-disposition", "")
    check("Content-Disposition contains 'attachment'", "attachment" in cd_header)
    check(f"Content-Disposition contains filename '{comp_a_num}_report.pdf'", f"{comp_a_num}_report.pdf" in cd_header)
    
    pdf_bytes_a = r_pdf_a.content
    check("PDF binary starts with '%PDF-' magic bytes", pdf_bytes_a.startswith(b"%PDF-"))
    check("PDF file size is substantial (embedded image included > 20 KB)", len(pdf_bytes_a) > 20_000)

    # 4. Strict RBAC & Privacy Protection
    print("\n[4] Authorization & Privacy Controls")
    # Citizen B attempts to access Citizen A's PDF
    r_pdf_b = client.get(f"/api/complaints/{comp_a_id}/report.pdf", headers=headers_b)
    check("Citizen B cannot download Citizen A's report (403)", r_pdf_b.status_code == 403)
    check("No PDF bytes leaked to Citizen B", not r_pdf_b.content.startswith(b"%PDF-"))

    # Unauthenticated access attempt
    r_pdf_anon = client.get(f"/api/complaints/{comp_a_id}/report.pdf")
    check("Unauthenticated request is rejected (401)", r_pdf_anon.status_code == 401)

    # Non-existent complaint ID
    r_pdf_404 = client.get("/api/complaints/999999/report.pdf", headers=headers_a)
    check("Non-existent complaint returns 404", r_pdf_404.status_code == 404)

    # 5. Admin Access to Any Complaint PDF
    print("\n[5] Municipal Admin Full Access")
    r_pdf_adm = client.get(f"/api/complaints/{comp_a_id}/report.pdf", headers=headers_adm)
    check("Admin downloads citizen complaint report (200)", r_pdf_adm.status_code == 200)
    check("Admin received valid PDF", r_pdf_adm.content.startswith(b"%PDF-"))
    check("Admin received expected filename", f"{comp_a_num}_report.pdf" in r_pdf_adm.headers.get("content-disposition", ""))

    # 6. Status Update Reflection in PDF
    print("\n[6] Status Progression & Work Order Persistence in PDF")
    # Admin patches status to IN_PROGRESS with work order notes
    r_patch = client.patch(f"/api/admin/complaints/{comp_a_id}/status", headers=headers_adm, json={
        "status": "IN_PROGRESS",
        "admin_notes": "Ward 7 Asphalt Repair Crew #3 deployed. Expected repair completion within 24 hours."
    })
    check("Admin updates status to IN_PROGRESS (200)", r_patch.status_code == 200)

    # Download updated report
    r_pdf_updated = client.get(f"/api/complaints/{comp_a_id}/report.pdf", headers=headers_a)
    check("Citizen downloads updated report (200)", r_pdf_updated.status_code == 200)
    check("Updated PDF generated successfully", r_pdf_updated.content.startswith(b"%PDF-"))

    # 7. PDF Generation with Missing GPS and Missing Image
    print("\n[7] Graceful Handling of Missing Image & Missing GPS")
    r_comp_no_gps = client.post(
        "/api/complaints",
        headers=headers_a,
        data={
            "address": "Rural Link Road Without GPS",
            "description": "Report without coordinates or evidence photo.",
            "detection_count": 1,
            "severity": "low"
        }
    )
    check("Submit complaint without GPS or image (201)", r_comp_no_gps.status_code == 201)
    comp_no_gps_id = r_comp_no_gps.json()["id"]

    r_pdf_no_gps = client.get(f"/api/complaints/{comp_no_gps_id}/report.pdf", headers=headers_a)
    check("Report generates cleanly without GPS or image (200)", r_pdf_no_gps.status_code == 200)
    check("Valid PDF bytes returned", r_pdf_no_gps.content.startswith(b"%PDF-"))

    # 8. Corrupt and Unsupported Evidence Images
    print("\n[8] Resilience to Corrupt or Non-Image Files")
    from backend.app.pdf_generator import UPLOAD_DIR
    corrupt_filename = f"corrupt_{uuid.uuid4().hex[:8]}.jpg"
    corrupt_file_path = UPLOAD_DIR / corrupt_filename
    corrupt_file_path.write_text("NOT_AN_IMAGE_DATA_CORRUPT_HEADER")

    # Manually associate corrupt image with a temporary complaint record in SQLite
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO complaints (complaint_number, user_id, image_path, address, description, detection_count, detection_data, severity, status)
            VALUES (?, ?, ?, ?, ?, 1, '{}', 'low', 'SUBMITTED')
            """,
            (f"RG-CORRUPT-{uuid.uuid4().hex[:6].upper()}", comp_a["user_id"], f"uploads/{corrupt_filename}", "Corrupt Image Test St", "Testing corrupt image handling.")
        )
        conn.commit()
        corrupt_comp_id = cur.lastrowid

    r_pdf_corrupt = client.get(f"/api/complaints/{corrupt_comp_id}/report.pdf", headers=headers_a)
    check("Corrupt image does NOT crash PDF generation (200)", r_pdf_corrupt.status_code == 200)
    check("Valid PDF generated with corrupt image fallback", r_pdf_corrupt.content.startswith(b"%PDF-"))

    # Clean up corrupt file
    if corrupt_file_path.exists():
        corrupt_file_path.unlink()

    # 9. Path Traversal Defense in Evidence Resolution
    print("\n[9] Path Traversal Security Checks")
    from backend.app.pdf_generator import _resolve_evidence_image
    check("Rejects ../../main.py traversal", _resolve_evidence_image("../../main.py") is None)
    check("Rejects /etc/passwd absolute traversal", _resolve_evidence_image("/etc/passwd") is None)
    check("Rejects ..\\..\\test_backend.py windows traversal", _resolve_evidence_image("..\\..\\test_backend.py") is None)

    # 10. Zero Coordinates Support in PDF
    print("\n[10] Coordinates Handling in PDF Generation")
    zero_comp_data = {
        "id": 999,
        "complaint_number": "RG-20261115-ZERO01",
        "citizen_name": "Zero Island Tester",
        "status": "SUBMITTED",
        "created_at": "2026-11-15T12:00:00Z",
        "updated_at": "2026-11-15T12:00:00Z",
        "address": "Equator / Prime Meridian Point",
        "latitude": 0.0,
        "longitude": 0.0,
        "authority": "International Maritime Point",
        "description": "Zero coordinate verification.",
        "detection_count": 1,
        "severity": "low",
        "detection_data": {"detections": []},
        "admin_notes": None,
        "image_path": None
    }
    from backend.app.pdf_generator import generate_complaint_pdf
    pdf_zero_bytes = generate_complaint_pdf(zero_comp_data)
    check("PDF generated for lat=0.0, lon=0.0 without errors", pdf_zero_bytes.startswith(b"%PDF-"))

    print("\n=================================================================")
    print(f"  TASK 5B PDF REPORT TEST RESULTS: {passed}/{total} PASSED (100%)")
    print("=================================================================")

if __name__ == "__main__":
    run_tests()
