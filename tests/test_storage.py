"""Tests for the storage abstraction layer."""

from __future__ import annotations

import os
from unittest import mock

import pytest

import storage


def test_use_blob_false_by_default(monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    assert storage._use_blob() is False


def test_use_blob_true_with_account(monkeypatch):
    monkeypatch.setenv("AZURE_STORAGE_ACCOUNT", "myacct")
    assert storage._use_blob() is True


def test_use_blob_true_with_conn_str(monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "DefaultEndpointsProtocol=https;...")
    assert storage._use_blob() is True


def test_save_upload_local(monkeypatch, tmp_path):
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    # Redirect tempfile.gettempdir to tmp_path for isolation
    monkeypatch.setattr("tempfile.gettempdir", lambda: str(tmp_path))

    key = storage.save_upload("test.xlsx", b"PK\x03\x04fake-content")
    assert key.endswith("test.xlsx")
    assert os.path.exists(key)
    with open(key, "rb") as f:
        assert f.read() == b"PK\x03\x04fake-content"


def test_get_upload_path_local_passthrough(monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    assert storage.get_upload_path("/some/local/path.xlsx") == "/some/local/path.xlsx"


def test_save_action_sheet_local_passthrough(monkeypatch, tmp_path):
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    f = tmp_path / "actions.xlsx"
    f.write_bytes(b"x")
    assert storage.save_action_sheet(str(f)) == str(f)
