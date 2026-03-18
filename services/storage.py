"""
Storage service — supports two modes:

LOCAL MODE  (AZURE_STORAGE_CONNECTION_STRING=local)
  Files are saved to ./uploads/<filename> on disk.
  Served at http://localhost:8000/uploads/<filename> via StaticFiles.

AZURE MODE  (any real connection string)
  Files are uploaded to Azure Blob Storage using the async client.
"""

import os
from pathlib import Path

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob.aio import BlobServiceClient

from config import settings

# Local uploads directory (relative to project root)
_UPLOADS_DIR = Path(__file__).parent.parent / "uploads"
_LOCAL_BASE_URL = "http://localhost:8000/uploads"


def _is_local() -> bool:
    """Return True when running in local filesystem mode."""
    return settings.AZURE_STORAGE_CONNECTION_STRING.strip().lower() == "local"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def upload_image(file_bytes: bytes, filename: str, content_type: str) -> str:
    """
    Upload image bytes to storage.

    LOCAL MODE  → saves to ./uploads/<filename>, returns localhost URL.
    AZURE MODE  → uploads to Azure Blob Storage, returns public blob URL.

    Args:
        file_bytes:   Raw image bytes.
        filename:     Relative path/name, e.g. "{user_id}/{uuid}.jpg".
        content_type: MIME type, e.g. "image/jpeg".

    Returns:
        Full accessible URL for the stored image.
    """
    if _is_local():
        return await _local_upload(file_bytes, filename)
    return await _azure_upload(file_bytes, filename, content_type)


async def delete_image(blob_name: str) -> None:
    """
    Delete an image by its blob/file name.
    Silently ignores "not found" errors.

    Args:
        blob_name: Relative path used when uploading, e.g. "{user_id}/{uuid}.jpg".
    """
    if _is_local():
        await _local_delete(blob_name)
    else:
        await _azure_delete(blob_name)


# ---------------------------------------------------------------------------
# Local filesystem implementation
# ---------------------------------------------------------------------------

async def _local_upload(file_bytes: bytes, filename: str) -> str:
    dest = _UPLOADS_DIR / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(file_bytes)
    # Return a URL that FastAPI's StaticFiles will serve
    return f"{_LOCAL_BASE_URL}/{filename}"


async def _local_delete(blob_name: str) -> None:
    target = _UPLOADS_DIR / blob_name
    try:
        target.unlink(missing_ok=True)
        # Remove empty parent dirs (the user_id subfolder)
        parent = target.parent
        if parent != _UPLOADS_DIR and not any(parent.iterdir()):
            parent.rmdir()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Azure Blob Storage implementation
# ---------------------------------------------------------------------------

async def _azure_upload(
    file_bytes: bytes, filename: str, content_type: str
) -> str:
    async with BlobServiceClient.from_connection_string(
        settings.AZURE_STORAGE_CONNECTION_STRING
    ) as service_client:
        container_client = service_client.get_container_client(
            settings.AZURE_STORAGE_CONTAINER_NAME
        )
        blob_client = container_client.get_blob_client(filename)
        await blob_client.upload_blob(
            file_bytes,
            blob_type="BlockBlob",
            content_settings={"content_type": content_type},
            overwrite=True,
        )
        account_url = service_client.url.rstrip("/")
        return (
            f"{account_url}/{settings.AZURE_STORAGE_CONTAINER_NAME}/{filename}"
        )


async def _azure_delete(blob_name: str) -> None:
    try:
        async with BlobServiceClient.from_connection_string(
            settings.AZURE_STORAGE_CONNECTION_STRING
        ) as service_client:
            container_client = service_client.get_container_client(
                settings.AZURE_STORAGE_CONTAINER_NAME
            )
            blob_client = container_client.get_blob_client(blob_name)
            await blob_client.delete_blob()
    except ResourceNotFoundError:
        pass
