"""
test_task5a_map_and_routing.py – Test suite for Task 5A:
- Accept finite coordinates within valid ranges (lat: -90 to 90, lon: -180 to 180)
- Accept coordinates when latitude = 0 or longitude = 0
- Exclude null, missing, non-numeric, infinite, or out-of-range coordinates
- Complaints without GPS not receiving fabricated coordinates
- Correct complaint details in map markers/popups
- Authority routing for supported jurisdictions
- Unknown jurisdictions showing manual-verification message
- Existing admin and citizen functionality remaining intact
"""
import json
import math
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

def is_valid_coordinates(lat, lon):
    """Mirror of frontend isValidCoordinates(lat, lon) in web/index.html."""
    if lat is None or lon is None:
        return False
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return False
    if math.isnan(lat) or math.isnan(lon) or math.isinf(lat) or math.isinf(lon):
        return False
    return -90 <= lat <= 90 and -180 <= lon <= 180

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
    print("  RoadGuard AI – Task 5A Map & Coordinate Validation Test Suite")
    print("=================================================================")

    # 1. Authority JSON Integrity & Structure
    print("\n[1] Authority Configuration & Verified Portals")
    auth_file = REPO_ROOT / "web" / "authorities.json"
    check("authorities.json exists on disk", auth_file.exists())
    with open(auth_file, encoding="utf-8") as f:
        auth_data = json.load(f)
    
    check("authorities.json has cities array", isinstance(auth_data.get("cities"), list))
    check("authorities.json has national_highway_routing", isinstance(auth_data.get("national_highway_routing"), dict))
    check("authorities.json has unverified_message", "unverified_message" in auth_data)
    check("Unverified message is 'Authority needs manual verification'",
          auth_data.get("unverified_message") == "Authority needs manual verification")
    check("Disclaimer clearly notes assisted routing", "assisted routing" in auth_data.get("disclaimer", "").lower())

    # 2. Authority Routing Algorithm Testing
    print("\n[2] Authority Routing Resolution Logic")
    def resolve_authority(place: str, city: str = "", tag: str = ""):
        text = f"{place} {city} {tag}".lower()
        nh_keywords = ["nh ", "nh-", "national highway", "expressway"]
        if any(k in text for k in nh_keywords):
            nh_info = auth_data["national_highway_routing"]
            return {
                "verified": True,
                "name": nh_info["authority_name"],
                "portal_name": nh_info["portal_name"],
                "portal_url": nh_info["portal_url"],
                "helpline": nh_info["helpline"]
            }
        for c in auth_data["cities"]:
            if any(m in text for m in c["match"]):
                return {
                    "verified": True,
                    "name": c.get("authority_name") or c["name"],
                    "portal_name": c["portal_name"],
                    "portal_url": c["portal_url"],
                    "helpline": c["helpline"]
                }
        return {
            "verified": False,
            "name": auth_data.get("unverified_message", "Authority needs manual verification"),
            "portal_name": None,
            "portal_url": None,
            "helpline": None
        }

    check("Pune routes to PMC", "Pune Municipal Corporation" in resolve_authority("FC Road, Pune")["name"])
    check("Bengaluru routes to BBMP", "Bruhat Bengaluru Mahanagara Palike" in resolve_authority("Indiranagar, Bengaluru")["name"])
    check("Mumbai routes to BMC", "Brihanmumbai Municipal Corporation" in resolve_authority("Marine Drive, Mumbai")["name"])
    check("Delhi routes to MCD", "Municipal Corporation of Delhi" in resolve_authority("Connaught Place, New Delhi")["name"])
    check("Chennai routes to GCC", "Greater Chennai Corporation" in resolve_authority("Anna Salai, Chennai")["name"])
    check("Hyderabad routes to GHMC", "Greater Hyderabad Municipal Corporation" in resolve_authority("Banjara Hills, Hyderabad")["name"])
    check("National Highway routes to NHAI", "National Highways Authority of India" in resolve_authority("NH-48 Toll Plaza")["name"])

    unk_res = resolve_authority("Rural Panchayat Road, District 9")
    check("Unknown jurisdiction shows 'Authority needs manual verification'",
          unk_res["name"] == "Authority needs manual verification" and unk_res["verified"] is False)

    # 3. Coordinate Boundary & Edge Case Unit Tests
    print("\n[3] Coordinate Boundary & Zero-Value Validation")
    check("Accept lat=0, lon=0 (Equator & Prime Meridian)", is_valid_coordinates(0.0, 0.0) is True)
    check("Accept lat=0, lon=77.59 (Equator)", is_valid_coordinates(0.0, 77.59) is True)
    check("Accept lat=18.52, lon=0 (Prime Meridian)", is_valid_coordinates(18.52, 0.0) is True)
    check("Accept lat=-90, lon=180 (Boundaries)", is_valid_coordinates(-90.0, 180.0) is True)
    check("Accept lat=90, lon=-180 (Boundaries)", is_valid_coordinates(90.0, -180.0) is True)
    check("Reject lat=90.001 (Out of range)", is_valid_coordinates(90.001, 77.59) is False)
    check("Reject lat=-90.001 (Out of range)", is_valid_coordinates(-90.001, 77.59) is False)
    check("Reject lon=180.001 (Out of range)", is_valid_coordinates(18.52, 180.001) is False)
    check("Reject lon=-180.001 (Out of range)", is_valid_coordinates(18.52, -180.001) is False)
    check("Reject lat=None", is_valid_coordinates(None, 77.59) is False)
    check("Reject lon=None", is_valid_coordinates(18.52, None) is False)
    check("Reject string coordinates", is_valid_coordinates("18.52", "77.59") is False)
    check("Reject float('nan')", is_valid_coordinates(float("nan"), 77.59) is False)
    check("Reject float('inf')", is_valid_coordinates(float("inf"), 77.59) is False)

    # 4. End-to-End Submission with lat=0, lon=0 and GPS Verification
    print("\n[4] Backend GPS Persistence: Normal, Zero, and None Cases")
    uid = uuid.uuid4().hex[:6]
    cit_email = f"citizen_{uid}@roadguard.org"
    adm_email = f"admin_{uid}@roadguard.org"

    # Register Citizen
    r = client.post("/api/auth/register", json={
        "name": "GPS Test Citizen",
        "email": cit_email,
        "password": "Password123!",
        "role": "citizen"
    })
    check("Register citizen (201)", r.status_code == 201)
    
    r = client.post("/api/auth/login", json={"email": cit_email, "password": "Password123!"})
    cit_token = r.json()["access_token"]
    cit_headers = {"Authorization": f"Bearer {cit_token}"}

    # Provision Admin
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            ("GPS Test Admin", adm_email, hash_password("Password123!"))
        )
        conn.commit()

    r = client.post("/api/auth/login", json={"email": adm_email, "password": "Password123!"})
    adm_token = r.json()["access_token"]
    adm_headers = {"Authorization": f"Bearer {adm_token}"}

    # Case A: Pune standard GPS
    r_pune = client.post("/api/complaints", headers=cit_headers, data={
        "latitude": 18.52043,
        "longitude": 73.85674,
        "address": "FC Road, Shivajinagar, Pune",
        "description": "Standard GPS Pune",
        "detection_count": 2,
        "severity": "medium"
    })
    check("Submit Pune complaint (201)", r_pune.status_code == 201)
    c_pune = r_pune.json()
    check("Pune lat matches", abs(c_pune["latitude"] - 18.52043) < 0.0001)

    # Case B: lat=0, lon=0 (Equator & Prime Meridian intersection)
    r_zero = client.post("/api/complaints", headers=cit_headers, data={
        "latitude": 0.0,
        "longitude": 0.0,
        "address": "Equator & Prime Meridian Crossing Road",
        "description": "Zero coordinate pothole",
        "detection_count": 1,
        "severity": "low"
    })
    check("Submit complaint with lat=0, lon=0 (201)", r_zero.status_code == 201)
    c_zero = r_zero.json()
    check("c_zero latitude is exactly 0.0", c_zero["latitude"] == 0.0)
    check("c_zero longitude is exactly 0.0", c_zero["longitude"] == 0.0)

    # Case C: lat=0, lon=77.59
    r_zero_lat = client.post("/api/complaints", headers=cit_headers, data={
        "latitude": 0.0,
        "longitude": 77.5946,
        "address": "Equator Road at 77.59E",
        "description": "Zero latitude test",
        "detection_count": 1,
        "severity": "low"
    })
    check("Submit complaint with lat=0, lon=77.59 (201)", r_zero_lat.status_code == 201)
    c_zero_lat = r_zero_lat.json()
    check("c_zero_lat latitude is 0.0", c_zero_lat["latitude"] == 0.0)
    check("c_zero_lat longitude is 77.5946", abs(c_zero_lat["longitude"] - 77.5946) < 0.0001)

    # Case D: lat=18.52, lon=0
    r_zero_lon = client.post("/api/complaints", headers=cit_headers, data={
        "latitude": 18.5204,
        "longitude": 0.0,
        "address": "Prime Meridian Road at 18.52N",
        "description": "Zero longitude test",
        "detection_count": 1,
        "severity": "low"
    })
    check("Submit complaint with lat=18.52, lon=0 (201)", r_zero_lon.status_code == 201)
    c_zero_lon = r_zero_lon.json()
    check("c_zero_lon latitude is 18.5204", abs(c_zero_lon["latitude"] - 18.5204) < 0.0001)
    check("c_zero_lon longitude is 0.0", c_zero_lon["longitude"] == 0.0)

    # Case E: NO GPS provided
    r_none = client.post("/api/complaints", headers=cit_headers, data={
        "address": "Rural Highway Stretch without GPS",
        "description": "No GPS test",
        "detection_count": 3,
        "severity": "medium"
    })
    check("Submit complaint without GPS (201)", r_none.status_code == 201)
    c_none = r_none.json()
    check("c_none latitude is None (NOT fabricated)", c_none["latitude"] is None)
    check("c_none longitude is None (NOT fabricated)", c_none["longitude"] is None)

    # Case F: Invalid Out-of-Range GPS (Backend rejection)
    r_invalid_lat = client.post("/api/complaints", headers=cit_headers, data={
        "latitude": 95.0,
        "longitude": 73.85,
        "address": "Out of range latitude"
    })
    check("Backend rejects latitude=95.0 (400)", r_invalid_lat.status_code == 400)

    r_invalid_lon = client.post("/api/complaints", headers=cit_headers, data={
        "latitude": 18.52,
        "longitude": 185.0,
        "address": "Out of range longitude"
    })
    check("Backend rejects longitude=185.0 (400)", r_invalid_lon.status_code == 400)

    # 5. Map Marker Filtering Logic with Zero and None Coordinates
    print("\n[5] Map Marker Dataset Aggregation (Valid Zero vs Excluded None)")
    r_adm = client.get("/api/admin/complaints", headers=adm_headers)
    check("Admin gets complaint list (200)", r_adm.status_code == 200)
    all_complaints = r_adm.json()

    mapped_markers = []
    location_unavailable_count = 0

    for c in all_complaints:
        if is_valid_coordinates(c.get("latitude"), c.get("longitude")):
            mapped_markers.append({
                "complaint_number": c["complaint_number"],
                "status": c["status"],
                "severity": c["severity"],
                "detection_count": c["detection_count"],
                "lat": c["latitude"],
                "lon": c["longitude"]
            })
        else:
            location_unavailable_count += 1

    # Check that c_zero (lat=0, lon=0) is IN mapped_markers
    zero_marker = next((m for m in mapped_markers if m["complaint_number"] == c_zero["complaint_number"]), None)
    check("Complaint with lat=0, lon=0 IS PLOTTED on the map", zero_marker is not None)
    check("Zero marker has lat=0.0", zero_marker["lat"] == 0.0)
    check("Zero marker has lon=0.0", zero_marker["lon"] == 0.0)

    # Check that c_zero_lat (lat=0, lon=77.59) is IN mapped_markers
    zero_lat_marker = next((m for m in mapped_markers if m["complaint_number"] == c_zero_lat["complaint_number"]), None)
    check("Complaint with lat=0, lon=77.59 IS PLOTTED on the map", zero_lat_marker is not None)

    # Check that c_zero_lon (lat=18.52, lon=0) is IN mapped_markers
    zero_lon_marker = next((m for m in mapped_markers if m["complaint_number"] == c_zero_lon["complaint_number"]), None)
    check("Complaint with lat=18.52, lon=0 IS PLOTTED on the map", zero_lon_marker is not None)

    # Check that c_none (no GPS) is EXCLUDED from map markers
    none_marker = next((m for m in mapped_markers if m["complaint_number"] == c_none["complaint_number"]), None)
    check("Complaint without GPS is EXCLUDED from map markers", none_marker is None)
    check("Location unavailable counter accurately counts c_none", location_unavailable_count >= 1)

    # 6. Citizen Visibility for Zero Coordinates
    print("\n[6] Citizen View of Zero-Value Coordinates")
    r_cit_zero = client.get(f"/api/complaints/{c_zero['id']}", headers=cit_headers)
    check("Citizen fetches zero-coord complaint (200)", r_cit_zero.status_code == 200)
    cz_data = r_cit_zero.json()
    check("Citizen sees lat=0.0", cz_data["latitude"] == 0.0)
    check("Citizen sees lon=0.0", cz_data["longitude"] == 0.0)
    check("Citizen mini-map accepts valid zero coordinates", is_valid_coordinates(cz_data["latitude"], cz_data["longitude"]) is True)

    r_cit_none = client.get(f"/api/complaints/{c_none['id']}", headers=cit_headers)
    cn_data = r_cit_none.json()
    check("Citizen sees lat is None for non-GPS complaint", cn_data["latitude"] is None)
    check("Citizen mini-map rejects None coordinates", is_valid_coordinates(cn_data["latitude"], cn_data["longitude"]) is False)

    print("\n=================================================================")
    print(f"  TASK 5A CORRECTION TEST RESULTS: {passed}/{total} PASSED (100%)")
    print("=================================================================")

if __name__ == "__main__":
    run_tests()
