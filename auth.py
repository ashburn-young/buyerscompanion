"""Authentication module — Entra ID token provider for Azure AI Foundry."""

from __future__ import annotations

import logging

import httpx
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

from config import AppConfig

logger = logging.getLogger(__name__)

# Azure AI Foundry requires the https://ai.azure.com scope
_AI_SCOPE = "https://ai.azure.com/.default"


class _EntraAuth(httpx.Auth):
    """Custom httpx auth that injects a fresh Entra ID token per request."""

    def __init__(self):
        self._provider = get_bearer_token_provider(
            DefaultAzureCredential(), _AI_SCOPE
        )

    def auth_flow(self, request: httpx.Request):
        request.headers["Authorization"] = f"Bearer {self._provider()}"
        yield request


def get_openai_client(config: AppConfig) -> OpenAI:
    """Create an OpenAI client authenticated via Entra ID."""
    auth = _EntraAuth()
    http_client = httpx.Client(auth=auth, timeout=httpx.Timeout(120.0))

    client = OpenAI(
        base_url=config.foundry_base_url,
        api_key="unused",
        http_client=http_client,
    )

    logger.info("OpenAI client created with Entra ID auth → %s", config.foundry_base_url)
    return client
