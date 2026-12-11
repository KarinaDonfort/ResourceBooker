from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import settings


def test_upload_and_download_file(
    client: TestClient,
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    content = b"\x89PNG\r\n\x1a\n" + b"test-image-data"

    upload = client.post(
        "/api/v1/files",
        files={"file": ("room.png", content, "image/png")},
    )

    assert upload.status_code == 201
    metadata = upload.json()
    assert metadata["filename"] == "room.png"
    assert metadata["content_type"] == "image/png"
    assert metadata["size_bytes"] == len(content)
    assert metadata["download_url"] == f"/api/v1/files/{metadata['id']}"
    assert list(tmp_path.iterdir())[0].parent == tmp_path

    download = client.get(metadata["download_url"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "image/png"
    assert download.content == content


def test_upload_rejects_invalid_media_type(
    client: TestClient,
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)

    response = client.post(
        "/api/v1/files",
        files={"file": ("fake.jpg", b"not-a-jpeg", "image/jpeg")},
    )

    assert response.status_code == 415
    assert response.headers["content-type"].startswith("application/problem+json")
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_files_over_configured_limit(
    client: TestClient,
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(settings, "max_upload_size_bytes", 16)

    response = client.post(
        "/api/v1/files",
        files={"file": ("large.png", b"\x89PNG\r\n\x1a\n" + b"x" * 9, "image/png")},
    )

    assert response.status_code == 413
    assert list(tmp_path.iterdir()) == []


def test_download_returns_problem_detail_when_file_is_missing(
    client: TestClient,
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)

    response = client.get(f"/api/v1/files/{uuid4()}")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")


def test_openapi_documents_main_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert paths["/api/v1/resources"]["get"]["summary"] == "Переглянути ресурси"
    assert paths["/api/v1/bookings"]["post"]["summary"] == "Створити бронювання"
    assert paths["/api/v1/files"]["post"]["summary"] == "Завантажити файл"
    assert (
        "multipart/form-data"
        in paths["/api/v1/files"]["post"]["requestBody"]["content"]
    )
    assert paths["/api/v1/files/{file_id}"]["get"]["responses"]["200"]["description"]
