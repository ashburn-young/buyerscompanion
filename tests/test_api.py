"""API endpoint integration tests using FastAPI TestClient."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

import api


@pytest.fixture
def client():
    return TestClient(api.app)


def test_health_returns_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["version"] == "3.1"


def test_health_includes_request_id(client):
    r = client.get("/api/health")
    assert "x-request-id" in {k.lower() for k in r.headers}


def test_ready_returns_ok_when_no_deps_configured(client, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.delenv("FOUNDRY_BASE_URL", raising=False)
    r = client.get("/api/ready")
    # All skipped => ok
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["checks"]["redis"] == "skipped"
    assert body["checks"]["storage"] == "skipped"


def test_upload_rejects_non_xlsx_extension(client):
    r = client.post(
        "/api/upload",
        files={"file": ("bad.txt", b"not an xlsx", "text/plain")},
    )
    assert r.status_code == 400
    assert "xlsx" in r.json()["detail"].lower()


def test_upload_rejects_invalid_magic_bytes(client):
    r = client.post(
        "/api/upload",
        files={"file": ("evil.xlsx", b"not-a-real-xlsx-header-at-all", "application/octet-stream")},
    )
    assert r.status_code == 400
    assert "valid" in r.json()["detail"].lower()


def test_upload_rejects_oversized(client, monkeypatch):
    # Shrink the limit so the test stays fast
    monkeypatch.setattr(api, "MAX_UPLOAD_SIZE", 1024)
    big = b"PK\x03\x04" + (b"x" * 2048)
    r = client.post(
        "/api/upload",
        files={"file": ("big.xlsx", big, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r.status_code == 413


def test_upload_accepts_valid_xlsx_magic(client):
    content = b"PK\x03\x04" + b"stub-zip-content"
    r = client.post(
        "/api/upload",
        files={"file": ("good.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["filename"] == "good.xlsx"
    assert body["size"] == len(content)


def test_upload_sanitizes_filename_path_traversal(client):
    content = b"PK\x03\x04data"
    r = client.post(
        "/api/upload",
        files={"file": ("../../etc/passwd.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r.status_code == 200
    # Basename only — no traversal retained
    assert r.json()["filename"] == "passwd.xlsx"


def test_run_rejects_path_traversal(client):
    r = client.post("/api/run", json={"workbook_path": "/etc/passwd"})
    assert r.status_code == 400


def test_run_rejects_invalid_params(client):
    r = client.post("/api/run", json={"top_n": 999})  # above max 20
    assert r.status_code == 422


def test_results_404_before_run(client):
    # Reset store to avoid leak from previous tests
    api._store.clear()
    r = client.get("/api/results")
    assert r.status_code == 404


def test_api_key_enforced_when_set(client, monkeypatch):
    monkeypatch.setattr(api, "_API_KEY", "secret123")
    r = client.post("/api/chat", json={"question": "hi"})
    assert r.status_code == 401

    r2 = client.post("/api/chat", json={"question": "hi"}, headers={"X-Api-Key": "wrong"})
    assert r2.status_code == 401

    r3 = client.post("/api/chat", json={"question": "hi"}, headers={"X-Api-Key": "secret123"})
    assert r3.status_code == 200


def test_request_id_echoed(client):
    r = client.get("/api/health", headers={"X-Request-Id": "test-trace-abc"})
    assert r.headers.get("X-Request-Id") == "test-trace-abc"
