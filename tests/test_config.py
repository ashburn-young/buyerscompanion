"""Tests for AppConfig env-var loading."""

from __future__ import annotations

from config import AppConfig


def test_from_env_defaults(monkeypatch):
    for k in [
        "FOUNDRY_BASE_URL", "OPENAI_MODEL", "GRAPH_CLIENT_ID", "GRAPH_CLIENT_SECRET",
        "GRAPH_TENANT_ID", "BUYER_EMAIL", "MANAGER_EMAIL", "PLANNER_EMAIL",
        "DATA_SOURCE_PATH", "TEAMS_WEBHOOK_URL",
    ]:
        monkeypatch.delenv(k, raising=False)

    cfg = AppConfig.from_env()
    assert cfg.foundry_base_url == ""
    assert cfg.model == "gpt-4o"
    assert cfg.has_ai is False


def test_from_env_with_foundry(monkeypatch):
    monkeypatch.setenv("FOUNDRY_BASE_URL", "https://example.services.ai.azure.com/api/projects/p/openai/v1")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")

    cfg = AppConfig.from_env()
    assert cfg.foundry_base_url.endswith("/openai/v1")
    assert cfg.model == "gpt-4o-mini"
    assert cfg.has_ai is True


def test_has_ai_false_when_empty():
    cfg = AppConfig(foundry_base_url="")
    assert cfg.has_ai is False


def test_has_ai_true_when_set():
    cfg = AppConfig(foundry_base_url="https://x/openai/v1")
    assert cfg.has_ai is True
