import logging
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)


def is_s3_storage_enabled() -> bool:
    return getattr(settings, "STORAGE_BACKEND", "local").strip().lower() == "s3"


def resolve_local_path_if_applicable(file_field) -> Path | None:
    if not file_field or is_s3_storage_enabled():
        return None
    media_root = Path(settings.MEDIA_ROOT).resolve()
    target = Path(file_field.path).resolve()
    if not target.is_relative_to(media_root):
        raise PermissionError("Invalid document storage path.")
    return target


def read_private_file_bytes(file_field) -> bytes:
    """Safely read bytes from local MEDIA_ROOT or configured private S3/R2 storage."""
    local_path = resolve_local_path_if_applicable(file_field)
    if local_path is not None:
        return local_path.read_bytes()
    with file_field.open("rb") as fh:
        return fh.read()


def delete_private_file(document) -> None:
    """Delete a Document's stored PDF cleanly across local or S3/R2 backends."""
    if not getattr(document, "file", None):
        return
    local_path = resolve_local_path_if_applicable(document.file)
    if local_path is not None:
        if local_path.exists():
            local_path.unlink()
        return
    document.file.delete(save=False)


def safe_header_filename(filename: str) -> str:
    base = Path(filename or "document.pdf").name
    return base.replace('"', "").replace(";", "").replace("\r", "").replace("\n", "") or "document.pdf"


def get_presigned_download_url(file_field, filename: str, expires_in: int | None = None) -> str | None:
    """
    Generate a short-lived presigned URL when using private S3/R2 object storage.
    Returns None in local filesystem mode so Django streams via FileResponse.
    """
    if not is_s3_storage_enabled() or not file_field:
        return None
    ttl = expires_in or int(getattr(settings, "PRESIGNED_URL_EXPIRY_SECONDS", 300))
    try:
        storage = file_field.storage
        if hasattr(storage, "bucket") and hasattr(storage, "connection"):
            client = storage.connection.meta.client
            return client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": storage.bucket_name,
                    "Key": file_field.name,
                    "ResponseContentDisposition": f'inline; filename="{safe_header_filename(filename)}"',
                },
                ExpiresIn=ttl,
            )
    except Exception as exc:
        logger.warning("Failed to generate presigned URL: %s", exc)
    return None
