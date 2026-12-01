"""Focused API tests for complaint evidence upload validation."""
from __future__ import annotations

import struct
import uuid
import zlib
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import backend.app.database as database
import backend.app.routes.complaints as complaints
from backend.app.auth import create_access_token
from backend.app.database import get_connection, init_db
from backend.app.main import app


@pytest.fixture
def upload_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "upload-tests.db")
    upload_dir = tmp_path / "backend" / "uploads"
    upload_dir.mkdir(parents=True)
    monkeypatch.setattr(complaints, "UPLOAD_DIR", upload_dir)
    init_db()

    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("Upload Tester", f"{uuid.uuid4().hex}@example.test", "unused", "citizen"),
        )
        conn.commit()
        user_id = cur.lastrowid

    token = create_access_token({"sub": str(user_id)})
    with TestClient(app) as client:
        yield client, {"Authorization": f"Bearer {token}"}, upload_dir


def _image_bytes(image_format: str) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (16, 12), color=(50, 100, 150)).save(buffer, format=image_format)
    return buffer.getvalue()


def _animated_webp_bytes() -> bytes:
    buffer = BytesIO()
    frames = [Image.new("RGB", (8, 8), color=color) for color in ((255, 0, 0), (0, 0, 255))]
    frames[0].save(buffer, format="WEBP", save_all=True, append_images=frames[1:], duration=100, loop=0)
    return buffer.getvalue()


def _submit(client: TestClient, headers: dict[str, str], payload: bytes, media_type: str, filename: str):
    return client.post(
        "/api/complaints",
        data={"description": "Upload validation test"},
        files={"image": (filename, payload, media_type)},
        headers=headers,
    )


def _complaint_count() -> int:
    with get_connection() as conn:
        return conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]


@pytest.mark.parametrize(
    ("image_format", "media_type", "extension"),
    [
        ("JPEG", "image/jpeg", ".jpg"),
        ("PNG", "image/png", ".png"),
        ("WEBP", "image/webp", ".webp"),
    ],
)
def test_valid_supported_images_are_stored_with_canonical_uuid_names(
    upload_client, image_format: str, media_type: str, extension: str
) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, _image_bytes(image_format), media_type, "evidence.bin")

    assert response.status_code == 201, response.text
    stored_path = Path(response.json()["image_path"])
    assert stored_path.suffix == extension
    assert uuid.UUID(stored_path.stem)
    assert (upload_dir / stored_path.name).is_file()
    assert _complaint_count() == 1


def test_filename_extension_does_not_override_detected_format(upload_client) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, _image_bytes("PNG"), "image/png", "spoofed.jpg")

    assert response.status_code == 201, response.text
    stored_path = Path(response.json()["image_path"])
    assert stored_path.suffix == ".png"
    assert (upload_dir / stored_path.name).is_file()


def test_mismatched_mime_type_is_rejected_before_storage(upload_client) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, _image_bytes("JPEG"), "image/png", "evidence.png")

    assert response.status_code == 400
    assert response.json()["detail"] == "Image content does not match the declared content type."
    assert _complaint_count() == 0
    assert list(upload_dir.iterdir()) == []


def test_unsupported_mime_type_is_rejected(upload_client) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, _image_bytes("JPEG"), "image/gif", "evidence.gif")

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported image type. Upload a JPEG, PNG, or WebP image."
    assert _complaint_count() == 0
    assert list(upload_dir.iterdir()) == []


def test_unsupported_actual_image_format_is_rejected(upload_client) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, _image_bytes("GIF"), "image/png", "evidence.png")

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported image content. Upload a JPEG, PNG, or WebP image."
    assert _complaint_count() == 0
    assert list(upload_dir.iterdir()) == []


def test_animated_webp_is_rejected_before_storage(upload_client) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, _animated_webp_bytes(), "image/webp", "animated.webp")

    assert response.status_code == 400
    assert response.json()["detail"] == "Animated images are not supported. Upload a still JPEG, PNG, or WebP image."
    assert _complaint_count() == 0
    assert list(upload_dir.iterdir()) == []


def test_malformed_image_bytes_are_rejected_before_storage(upload_client) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, b"not an image", "image/jpeg", "evidence.jpg")

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid image file. Upload a valid JPEG, PNG, or WebP image."
    assert _complaint_count() == 0
    assert list(upload_dir.iterdir()) == []


def _png_with_dimensions(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")


def test_excessive_pixel_dimensions_are_rejected_before_storage(upload_client) -> None:
    client, headers, upload_dir = upload_client
    response = _submit(client, headers, _png_with_dimensions(5001, 5000), "image/png", "large.png")

    assert response.status_code == 400
    assert response.json()["detail"] == "Image dimensions exceed the 25 megapixel limit."
    assert _complaint_count() == 0
    assert list(upload_dir.iterdir()) == []


def test_oversized_upload_is_rejected_without_creating_a_complaint(upload_client) -> None:
    client, headers, upload_dir = upload_client
    payload = b"x" * (complaints.MAX_IMAGE_BYTES + 1)
    response = _submit(client, headers, payload, "image/png", "large.png")

    assert response.status_code == 413
    assert response.json()["detail"] == "Image exceeds the 20 MB upload limit."
    assert _complaint_count() == 0
    assert list(upload_dir.iterdir()) == []


def test_complaint_without_optional_evidence_still_succeeds(upload_client) -> None:
    client, headers, _ = upload_client
    response = client.post(
        "/api/complaints",
        data={"description": "No photo attached"},
        headers=headers,
    )

    assert response.status_code == 201, response.text
    assert response.json()["image_path"] is None
