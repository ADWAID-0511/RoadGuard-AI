"""
verify_http_live.py – Starts uvicorn server on port 8001 and tests real HTTP requests.
"""
import sys
import time
import subprocess
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

def run_live_tests():
    print("Starting uvicorn server on port 8001...")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8001"],
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    
    # Wait for server to boot
    base_url = "http://127.0.0.1:8001"
    ready = False
    for i in range(15):
        time.sleep(1)
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=2) as resp:
                if resp.status == 200:
                    ready = True
                    break
        except Exception:
            pass

    if not ready:
        server.terminate()
        out, err = server.communicate()
        print("Failed to start server:\n", out.decode(), err.decode())
        sys.exit(1)

    print("Server ready on port 8001. Running live HTTP checks...")

    results = {}
    try:
        # 1. /
        req = urllib.request.Request(f"{base_url}/")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read()
            results["/"] = {
                "status": resp.status,
                "content_type": resp.headers.get("content-type"),
                "size": len(data),
            }

        # 2. /samples/01.jpg
        req = urllib.request.Request(f"{base_url}/samples/01.jpg")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read()
            results["/samples/01.jpg"] = {
                "status": resp.status,
                "content_type": resp.headers.get("content-type"),
                "size": len(data),
            }

        # 3. /models/yolo11n.onnx
        req = urllib.request.Request(f"{base_url}/models/yolo11n.onnx")
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read()
            results["/models/yolo11n.onnx"] = {
                "status": resp.status,
                "content_type": resp.headers.get("content-type"),
                "size": len(data),
            }

        # 4. /authorities.json
        req = urllib.request.Request(f"{base_url}/authorities.json")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read()
            results["/authorities.json"] = {
                "status": resp.status,
                "content_type": resp.headers.get("content-type"),
                "size": len(data),
            }

        # 5. /api/health
        req = urllib.request.Request(f"{base_url}/api/health")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read()
            results["/api/health"] = {
                "status": resp.status,
                "content_type": resp.headers.get("content-type"),
                "size": len(data),
                "body": data.decode(),
            }

        # 6. /api/docs
        req = urllib.request.Request(f"{base_url}/api/docs")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read()
            results["/api/docs"] = {
                "status": resp.status,
                "content_type": resp.headers.get("content-type"),
                "size": len(data),
            }

    finally:
        server.terminate()
        server.wait(timeout=5)

    print("\n--- LIVE HTTP TEST RESULTS ---")
    for endpoint, res in results.items():
        print(f"Endpoint: {endpoint} -> Status: {res['status']}, Content-Type: {res.get('content_type')}, Size: {res.get('size')} bytes")

    # Assertions
    assert results["/"]["status"] == 200
    assert "image/jpeg" in results["/samples/01.jpg"]["content_type"]
    assert results["/samples/01.jpg"]["status"] == 200
    assert results["/models/yolo11n.onnx"]["status"] == 200
    assert 10_000_000 < results["/models/yolo11n.onnx"]["size"] < 11_500_000
    assert "application/json" in results["/authorities.json"]["content_type"]
    assert results["/authorities.json"]["status"] == 200
    assert results["/api/health"]["status"] == 200
    assert results["/api/docs"]["status"] == 200

    print("\nALL MANDATORY LIVE HTTP REQUIREMENTS VERIFIED SUCCESSFULLY!")

if __name__ == "__main__":
    run_live_tests()
