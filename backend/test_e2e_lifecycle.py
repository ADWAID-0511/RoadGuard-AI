"""
test_e2e_lifecycle.py – Comprehensive End-to-End Verification of the 14-Step RoadGuard AI Flow:
1. Register a citizen.
2. Log in as the citizen.
3. Load the YOLO model (ONNX Runtime inference verification).
4. Run road damage detection on a sample image.
5. Submit a complaint with evidence and detection results.
6. Retrieve the complaint from My Complaints.
7. Log in as admin.
8. Find the submitted complaint in admin list.
9. Inspect its evidence and location.
10. Update its status and admin notes.
11. Confirm the citizen sees the updated status.
12. Download the PDF as the complaint owner.
13. Download the same PDF as admin.
14. Verify unauthorized users cannot download another citizen's report.
"""
import io
import json
import math
import sys
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
import onnxruntime as ort
from PIL import Image as PILImage
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database import get_connection
from backend.app.auth import hash_password

NAMES = ["longitudinal crack", "transverse crack", "alligator crack", "pothole"]

def run_e2e_flow():
    client = TestClient(app)
    step = 0

    def log_step(title, ok, detail=""):
        nonlocal step
        step += 1
        mark = "✓" if ok else "✗"
        print(f"[{step}] {mark} {title}" + (f" -> {detail}" if detail else ""))
        assert ok, f"Step {step} failed: {title}"

    print("=================================================================")
    print("  RoadGuard AI – 14-Step End-to-End Verification")
    print("=================================================================")

    uid = uuid.uuid4().hex[:6]
    cit_email = f"priya_{uid}@roadguard.org"
    cit_pass = "PriyaPassword2026!"
    cit_name = "Priya Sharma"

    adm_email = f"officer_{uid}@pune.gov.in"
    adm_pass = "OfficerPassword2026!"
    adm_name = "Ward Officer Deshmukh"

    # Step 1: Register citizen
    r_reg = client.post("/api/auth/register", json={
        "name": cit_name,
        "email": cit_email,
        "password": cit_pass
    })
    log_step("Register a citizen", r_reg.status_code == 201, f"User ID: {r_reg.json().get('id')}")

    # Step 2: Log in as citizen
    r_login = client.post("/api/auth/login", json={"email": cit_email, "password": cit_pass})
    log_step("Log in as citizen", r_login.status_code == 200, "JWT token acquired")
    cit_token = r_login.json()["access_token"]
    cit_headers = {"Authorization": f"Bearer {cit_token}"}

    # Step 3: Load YOLO model
    onnx_path = REPO_ROOT / "web" / "models" / "yolo11n.onnx"
    assert onnx_path.exists(), "Model weights file does not exist"
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    inp_name = session.get_inputs()[0].name
    out_name = session.get_outputs()[0].name
    log_step("Load YOLO model", session is not None, f"Input: {inp_name}, Output: {out_name}")

    # Step 4: Run road damage detection on a sample image
    sample_path = REPO_ROOT / "web" / "samples" / "01.jpg"
    assert sample_path.exists(), "Sample 01.jpg missing"
    with PILImage.open(sample_path) as pil_img:
        orig_w, orig_h = pil_img.size
        # Letterbox to 640x640
        scale = min(640 / orig_w, 640 / orig_h)
        nw, nh = int(round(orig_w * scale)), int(round(orig_h * scale))
        resized = pil_img.resize((nw, nh), PILImage.Resampling.BILINEAR)
        canvas = PILImage.new("RGB", (640, 640), (114, 114, 114))
        px, py = (640 - nw) // 2, (640 - nh) // 2
        canvas.paste(resized, (px, py))
        img_arr = np.array(canvas, dtype=np.float32).transpose(2, 0, 1) / 255.0
        inp_tensor = np.expand_dims(img_arr, axis=0)

    raw_out = session.run([out_name], {inp_name: inp_tensor})[0]
    # Post-process detections
    preds = raw_out[0].transpose()
    detected_items = []
    for row in preds:
        cx, cy, w, h = row[:4]
        scores = row[4:]
        cls_id = int(np.argmax(scores))
        score = float(scores[cls_id])
        if score >= 0.25:
            # Unpad to original coordinates
            x1 = max(0, int((cx - w / 2 - px) / scale))
            y1 = max(0, int((cy - h / 2 - py) / scale))
            x2 = min(orig_w, int((cx + w / 2 - px) / scale))
            y2 = min(orig_h, int((cy + h / 2 - py) / scale))
            detected_items.append({
                "class": NAMES[cls_id],
                "confidence": round(score, 3),
                "box": [x1, y1, x2, y2]
            })

    log_step("Run road damage detection on sample image", len(detected_items) > 0, f"Found {len(detected_items)} hazards")

    # Step 5: Submit a complaint with evidence and detection results
    with open(sample_path, "rb") as f:
        img_bytes = f.read()

    det_payload = {
        "hazard_counts": {"potholes": sum(1 for d in detected_items if d["class"] == "pothole"), "total_hazards": len(detected_items)},
        "detections": detected_items
    }
    r_sub = client.post(
        "/api/complaints",
        headers=cit_headers,
        data={
            "latitude": 18.52043,
            "longitude": 73.85674,
            "address": "FC Road, Shivajinagar, Pune, Maharashtra",
            "authority": "Pune Municipal Corporation (@PMCPune)",
            "description": "Hazardous road crater detected during morning inspection.",
            "detection_count": len(detected_items),
            "severity": "medium",
            "detection_data": json.dumps(det_payload)
        },
        files={"image": ("evidence_01.jpg", io.BytesIO(img_bytes), "image/jpeg")}
    )
    log_step("Submit complaint with evidence and detection results", r_sub.status_code == 201, f"Complaint #: {r_sub.json().get('complaint_number')}")
    comp_data = r_sub.json()
    comp_id = comp_data["id"]
    comp_num = comp_data["complaint_number"]

    # Step 6: Retrieve complaint from My Complaints
    r_my = client.get("/api/complaints", headers=cit_headers)
    found_in_my = any(c["id"] == comp_id for c in r_my.json())
    log_step("Retrieve complaint from My Complaints", r_my.status_code == 200 and found_in_my, f"Found complaint {comp_num}")

    # Step 7: Log in as admin
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            (adm_name, adm_email, hash_password(adm_pass))
        )
        conn.commit()

    r_adm_login = client.post("/api/auth/login", json={"email": adm_email, "password": adm_pass})
    adm_token = r_adm_login.json()["access_token"]
    adm_headers = {"Authorization": f"Bearer {adm_token}"}
    log_step("Log in as admin", r_adm_login.status_code == 200 and r_adm_login.json()["user"]["role"] == "admin", f"Role: admin")

    # Step 8: Find submitted complaint in admin list
    r_adm_list = client.get("/api/admin/complaints", headers=adm_headers)
    target_comp = next((c for c in r_adm_list.json() if c["id"] == comp_id), None)
    log_step("Find submitted complaint in admin list", target_comp is not None, f"Found {comp_num} in {len(r_adm_list.json())} complaints")

    # Step 9: Inspect evidence and location
    valid_coords = abs(target_comp["latitude"] - 18.52043) < 0.0001 and abs(target_comp["longitude"] - 73.85674) < 0.0001
    has_image = bool(target_comp["image_path"])
    log_step("Inspect evidence and location", valid_coords and has_image, f"GPS: ({target_comp['latitude']:.4f}, {target_comp['longitude']:.4f}), Image: {target_comp['image_path']}")

    # Step 10: Update status and admin notes
    r_patch = client.patch(
        f"/api/admin/complaints/{comp_id}/status",
        headers=adm_headers,
        json={
            "status": "IN_PROGRESS",
            "admin_notes": "Ward 4 Pothole Repair Crew dispatched to FC Road. Target fix: 4 hours."
        }
    )
    log_step("Update status and admin notes", r_patch.status_code == 200 and r_patch.json()["status"] == "IN_PROGRESS", "Status updated to IN_PROGRESS")

    # Step 11: Confirm citizen sees updated status
    r_cit_check = client.get(f"/api/complaints/{comp_id}", headers=cit_headers)
    cit_view = r_cit_check.json()
    status_synced = cit_view["status"] == "IN_PROGRESS" and "Ward 4 Pothole Repair Crew" in (cit_view.get("admin_notes") or "")
    log_step("Confirm citizen sees updated status", status_synced, f"Citizen sees: {cit_view['status']}, Notes: {cit_view.get('admin_notes')}")

    # Step 12: Download PDF as complaint owner
    r_pdf_owner = client.get(f"/api/complaints/{comp_id}/report.pdf", headers=cit_headers)
    is_valid_pdf_owner = r_pdf_owner.status_code == 200 and r_pdf_owner.content.startswith(b"%PDF-") and f"{comp_num}_report.pdf" in r_pdf_owner.headers.get("content-disposition", "")
    log_step("Download PDF as complaint owner", is_valid_pdf_owner, f"Received {len(r_pdf_owner.content)} bytes of valid PDF")

    # Step 13: Download same PDF as admin
    r_pdf_admin = client.get(f"/api/complaints/{comp_id}/report.pdf", headers=adm_headers)
    is_valid_pdf_admin = r_pdf_admin.status_code == 200 and r_pdf_admin.content.startswith(b"%PDF-")
    log_step("Download same PDF as admin", is_valid_pdf_admin, f"Admin received {len(r_pdf_admin.content)} bytes of valid PDF")

    # Step 14: Verify unauthorized users cannot download another citizen's report
    unauth_email = f"stranger_{uid}@roadguard.org"
    client.post("/api/auth/register", json={"name": "Stranger", "email": unauth_email, "password": "Password123!"})
    r_unauth_login = client.post("/api/auth/login", json={"email": unauth_email, "password": "Password123!"})
    stranger_token = r_unauth_login.json()["access_token"]
    stranger_headers = {"Authorization": f"Bearer {stranger_token}"}

    r_forbidden = client.get(f"/api/complaints/{comp_id}/report.pdf", headers=stranger_headers)
    r_anon = client.get(f"/api/complaints/{comp_id}/report.pdf")
    access_blocked = r_forbidden.status_code == 403 and r_anon.status_code == 401
    log_step("Verify unauthorized users cannot download another citizen's report", access_blocked, f"Stranger: {r_forbidden.status_code} Forbidden, Anon: {r_anon.status_code} Unauthorized")

    print("\n=================================================================")
    print("  ALL 14 E2E LIFECYCLE STEPS VERIFIED AND PASSED (100%)")
    print("=================================================================")

if __name__ == "__main__":
    run_e2e_flow()
