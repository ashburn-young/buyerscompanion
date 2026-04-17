"""Storage abstraction — local filesystem or Azure Blob Storage.

Uses local filesystem by default. When AZURE_STORAGE_ACCOUNT is set,
uses Azure Blob Storage with DefaultAzureCredential (managed identity in
Azure, az login / env vars locally). When AZURE_STORAGE_CONNECTION_STRING
is set, falls back to shared-key auth (legacy).
"""

from __future__ import annotations

import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

_BLOB_CONTAINER = "buyercomp"


def _use_blob() -> bool:
    return bool(
        os.environ.get("AZURE_STORAGE_ACCOUNT")
        or os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
    )


def _get_blob_client(blob_name: str):
    from azure.storage.blob import BlobServiceClient

    account = os.environ.get("AZURE_STORAGE_ACCOUNT")
    if account:
        from azure.identity import DefaultAzureCredential
        svc = BlobServiceClient(
            account_url=f"https://{account}.blob.core.windows.net",
            credential=DefaultAzureCredential(),
        )
    else:
        conn_str = os.environ["AZURE_STORAGE_CONNECTION_STRING"]
        svc = BlobServiceClient.from_connection_string(conn_str)

    container = svc.get_container_client(_BLOB_CONTAINER)
    try:
        container.get_container_properties()
    except Exception:
        try:
            container.create_container()
        except Exception as e:
            # Race / already exists — safe to ignore
            logger.debug("Container ensure: %s", e)
    return container.get_blob_client(blob_name)


def save_upload(filename: str, content: bytes) -> str:
    """Save an uploaded file. Returns the path/key to retrieve it."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = f"uploads/{ts}_{filename}"

    if _use_blob():
        client = _get_blob_client(safe_name)
        client.upload_blob(content, overwrite=True)
        logger.info("Saved upload to blob: %s (%d bytes)", safe_name, len(content))
        return safe_name
    else:
        local_dir = Path(tempfile.gettempdir()) / "buyer_companion_uploads"
        local_dir.mkdir(parents=True, exist_ok=True)
        dest = local_dir / f"{ts}_{filename}"
        dest.write_bytes(content)
        logger.info("Saved upload to local: %s (%d bytes)", dest, len(content))
        return str(dest)


def get_upload_path(key: str) -> str:
    """Get a local file path for a previously saved upload.
    For blob storage, downloads to a temp file first."""
    if _use_blob() and key.startswith("uploads/"):
        client = _get_blob_client(key)
        local = Path(tempfile.gettempdir()) / "buyer_companion_downloads" / Path(key).name
        local.parent.mkdir(parents=True, exist_ok=True)
        with open(local, "wb") as f:
            f.write(client.download_blob().readall())
        return str(local)
    return key


def save_action_sheet(local_path: str) -> str:
    """Save an action sheet Excel file. Returns the path/key."""
    if _use_blob():
        blob_name = f"output/{Path(local_path).name}"
        client = _get_blob_client(blob_name)
        with open(local_path, "rb") as f:
            client.upload_blob(f, overwrite=True)
        logger.info("Saved action sheet to blob: %s", blob_name)
        return blob_name
    return local_path


def get_action_sheet_path(key: str) -> str:
    """Get a local file path for a previously saved action sheet."""
    if _use_blob() and key.startswith("output/"):
        client = _get_blob_client(key)
        local = Path(tempfile.gettempdir()) / "buyer_companion_downloads" / Path(key).name
        local.parent.mkdir(parents=True, exist_ok=True)
        with open(local, "wb") as f:
            f.write(client.download_blob().readall())
        return str(local)
    return key
