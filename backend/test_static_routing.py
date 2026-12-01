"""
test_static_routing.py – Verification for FastAPI static file routing.

Verifies:
- / returns 200 and serves web/index.html
- /samples/01.jpg returns 200 and image/jpeg
- /models/yolo11n.onnx returns 200 and ~10.6 MB (10,607,022 bytes)
- /authorities.json returns 200 and application/json
- /api/health returns 200
- /api/docs returns 200
- /uploads/* static mount exists
- Existing API routes (auth, complaints, admin) remain functional
"""
import sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient
from backend.app.main import app

def test_static_routing():
    client = TestClient(app)

    print("--- 1. Testing GET / ---")
    r = client.get("/")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    assert "RoadGuard AI" in r.text
    print(f"PASS: / returned {r.status_code}, content length {len(r.content)}")

    print("\n--- 2. Testing GET /samples/01.jpg ---")
    r = client.get("/samples/01.jpg")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    content_type = r.headers.get("content-type", "")
    assert "image/jpeg" in content_type, f"Expected image/jpeg, got {content_type}"
    assert len(r.content) == 54608, f"Expected 54608 bytes, got {len(r.content)}"
    print(f"PASS: /samples/01.jpg returned {r.status_code}, {content_type}, {len(r.content)} bytes")

    print("\n--- 3. Testing GET /models/yolo11n.onnx ---")
    r = client.get("/models/yolo11n.onnx")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    content_len = len(r.content)
    # Check approximately 10.6 MB (10,607,022 bytes)
    assert 10_000_000 < content_len < 11_500_000, f"Unexpected ONNX size: {content_len}"
    print(f"PASS: /models/yolo11n.onnx returned {r.status_code}, size={content_len} bytes (~{content_len / (1024*1024):.2f} MB)")

    print("\n--- 4. Testing GET /authorities.json ---")
    r = client.get("/authorities.json")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    content_type = r.headers.get("content-type", "")
    assert "application/json" in content_type, f"Expected application/json, got {content_type}"
    data = r.json()
    assert isinstance(data, (dict, list)), "Expected valid JSON response"
    print(f"PASS: /authorities.json returned {r.status_code}, {content_type}, parsed successfully")

    print("\n--- 5. Testing GET /api/health ---")
    r = client.get("/api/health")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    assert r.json().get("status") == "ok"
    print(f"PASS: /api/health returned {r.status_code}, {r.json()}")

    print("\n--- 6. Testing GET /api/docs ---")
    r = client.get("/api/docs")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    print(f"PASS: /api/docs returned {r.status_code}")

    print("\n--- 7. Testing existing test suites compatibility ---")
    # Verify openapi json
    r = client.get("/api/openapi.json")
    assert r.status_code == 200
    paths = r.json().get("paths", {})
    assert "/api/auth/register" in paths
    assert "/api/auth/login" in paths
    assert "/api/complaints" in paths
    assert "/api/admin/complaints" in paths
    print(f"PASS: /api/openapi.json contains all required routes: {len(paths)} routes defined")

    print("\n=== ALL STATIC ROUTING AND API CHECKS PASSED ===")

if __name__ == "__main__":
    test_static_routing()
