"""API endpoint integration tests using FastAPI TestClient."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

import api


@pytest.fixture
def client():
    return TestClient(api.app)


@pytest.fixture(autouse=True)
def _reset_store():
    """Ensure each test starts with an empty in-memory session store."""
    api._store.clear()
    yield
    api._store.clear()


def test_health_returns_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["version"] == "3.2"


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


# ── v3.2: API versioning, tenant scoping, LRU bound ──────────────────────────

def test_api_v1_health_alias(client):
    """v1 alias should return the same payload as /api/health."""
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["version"] == "3.2"


def test_api_v1_ready_alias(client):
    r = client.get("/api/v1/ready")
    assert r.status_code in (200, 503)  # depends on deps, but route must exist


def test_tenant_results_are_isolated(client):
    """Data written under one tenant must not leak to another."""
    api._store_set("latest:tenant-a", {"summary": {"total_skus": 1}, "action_sheet_path": None})
    api._store_set("latest:tenant-b", {"summary": {"total_skus": 99}, "action_sheet_path": None})

    a = client.get("/api/results", headers={"X-Tenant-Id": "tenant-a"})
    b = client.get("/api/results", headers={"X-Tenant-Id": "tenant-b"})
    assert a.status_code == 200
    assert b.status_code == 200
    assert a.json()["summary"]["total_skus"] == 1
    assert b.json()["summary"]["total_skus"] == 99


def test_tenant_id_charset_enforced():
    """Malicious tenant IDs must be sanitized to alnum/-/_ only."""
    class _StubRequest:
        def __init__(self, hdrs):
            self.headers = hdrs

    tid = api._resolve_tenant(_StubRequest({"X-Tenant-Id": "evil/../path\x00"}))
    assert "/" not in tid
    assert "\x00" not in tid
    assert ".." not in tid
    # Empty after sanitization => fall back to 'default'
    assert api._resolve_tenant(_StubRequest({"X-Tenant-Id": "///"})) == "default"


def test_lru_bound_evicts_oldest(monkeypatch):
    """In-memory store must cap at MAX_IN_MEMORY_SESSIONS and evict oldest."""
    monkeypatch.setattr(api, "_MAX_IN_MEMORY_SESSIONS", 3)
    for i in range(5):
        api._store_set(f"k{i}", {"n": i})
    # Only last 3 survive (k2, k3, k4)
    assert api._store_get("k0") is None
    assert api._store_get("k1") is None
    assert api._store_get("k2") is not None
    assert api._store_get("k4") is not None


def test_lru_moves_accessed_key_to_end(monkeypatch):
    """Reading a key should mark it as most-recently-used."""
    monkeypatch.setattr(api, "_MAX_IN_MEMORY_SESSIONS", 3)
    api._store_set("k0", {"n": 0})
    api._store_set("k1", {"n": 1})
    api._store_set("k2", {"n": 2})
    # Touch k0 so it's no longer the oldest
    api._store_get("k0")
    # Inserting k3 should evict k1 (now the oldest), not k0
    api._store_set("k3", {"n": 3})
    assert api._store_get("k0") is not None
    assert api._store_get("k1") is None
    assert api._store_get("k3") is not None


def test_json_log_formatter_emits_valid_json():
    """LOG_FORMAT=json must produce parseable JSON lines with required fields."""
    import logging as _logging
    fmt = api._JsonLogFormatter()
    record = _logging.LogRecord(
        name="buyer", level=_logging.INFO, pathname="", lineno=0,
        msg="hello %s", args=("world",), exc_info=None,
    )
    record.request_id = "abc-123"
    record.tenant_id = "tenant-x"
    out = fmt.format(record)
    parsed = __import__("json").loads(out)
    assert parsed["message"] == "hello world"
    assert parsed["level"] == "INFO"
    assert parsed["request_id"] == "abc-123"
    assert parsed["tenant_id"] == "tenant-x"
    assert "timestamp" in parsed

