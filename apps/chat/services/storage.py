"""Local disk storage service supporting ANY file type with Path Traversal & Stored XSS guards."""
from __future__ import annotations

import hashlib
import mimetypes
import re
import uuid
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.http import FileResponse, Http404

from apps.chat.models import Channel, FileAsset

# Strict allowlist for Content-Disposition: inline to prevent Stored XSS (.html/.svg/.xml forced to attachment)
INLINE_SAFE_MIMES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/webp",
    }
)


def get_media_root() -> Path:
    root = Path(settings.MEDIA_ROOT).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_extension(filename: str) -> str:
    """Extract a safe alphanumeric extension (or 'bin' when absent/unsafe)."""
    raw_ext = Path(filename or "").suffix.lstrip(".")
    clean = re.sub(r"[^a-zA-Z0-9]", "", raw_ext)[:12].lower()
    return clean or "bin"


def sanitize_original_name(filename: str) -> str:
    """Strip directory traversal segments while preserving Thai/Unicode display filename."""
    cleaned = (filename or "untitled").replace("\\", "/").split("/")[-1].strip()
    cleaned = cleaned.replace("\x00", "")
    return (cleaned or "untitled")[:500]


GDRIVE_LOCAL_PREFIX = "gdrive_local::"


def resolve_stored_path(stored_path: str) -> Path:
    """Resolve a stored relative path strictly inside MEDIA_ROOT or GDRIVE_LOCAL_ROOT."""
    if not stored_path or "\x00" in stored_path:
        raise PermissionDenied("Invalid file path.")
    if stored_path.startswith(GDRIVE_LOCAL_PREFIX):
        rel = stored_path[len(GDRIVE_LOCAL_PREFIX) :]
        gdrive_root_raw = getattr(settings, "CONNECTORS", {}).get("GDRIVE_LOCAL_ROOT", "")
        if not gdrive_root_raw:
            raise PermissionDenied("Local Google Drive root is not configured.")
        gdrive_root = Path(gdrive_root_raw).resolve()
        candidate = (gdrive_root / rel).resolve()
        if not candidate.is_relative_to(gdrive_root):
            raise PermissionDenied("Path traversal detected.")
        return candidate

    media_root = get_media_root()
    candidate = (media_root / stored_path).resolve()
    if not candidate.is_relative_to(media_root):
        raise PermissionDenied("Path traversal detected.")
    return candidate


def _detect_mime_type(filename: str, content_type: str | None) -> str:
    if content_type and content_type != "application/octet-stream":
        return content_type.split(";")[0].strip().lower()[:150]
    guessed, _ = mimetypes.guess_type(filename)
    return (guessed or "application/octet-stream").lower()[:150]


def save_uploaded_file(
    uploaded_file: UploadedFile,
    *,
    source: str = FileAsset.Source.CHAT,
    uploaded_by_name: str = "Unknown",
    channel: Channel | None = None,
    external_id: str = "",
) -> tuple[FileAsset, bool]:
    """Save ANY file type safely to D:\\team-hub-files\\ with SHA-256 deduplication.

    Returns (file_asset, is_duplicate).
    """
    max_bytes = int(getattr(settings, "MAX_UPLOAD_FILE_BYTES", 100 * 1024 * 1024))
    if uploaded_file.size is not None and uploaded_file.size > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ValidationError(f"ไฟล์มีขนาดเกินกำหนด ({max_mb} MB)")

    original_name = sanitize_original_name(getattr(uploaded_file, "name", "file"))
    safe_ext = sanitize_extension(original_name)
    mime_type = _detect_mime_type(original_name, getattr(uploaded_file, "content_type", None))

    now = datetime.now()
    safe_source = source if source in {"chat", "line", "gdrive"} else "chat"
    file_uuid = uuid.uuid4()
    rel_path = Path(safe_source) / f"{now.year:04d}" / f"{now.month:02d}" / f"{file_uuid}.{safe_ext}"
    full_path = resolve_stored_path(rel_path.as_posix())
    full_path.parent.mkdir(parents=True, exist_ok=True)

    hasher = hashlib.sha256()
    total_bytes = 0
    try:
        with full_path.open("wb") as out_fp:
            for chunk in uploaded_file.chunks():
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise ValidationError("ไฟล์มีขนาดเกินกำหนด")
                hasher.update(chunk)
                out_fp.write(chunk)
    except Exception:
        full_path.unlink(missing_ok=True)
        raise

    sha256_hex = hasher.hexdigest()

    # Check SHA-256 deduplication
    existing = FileAsset.objects.filter(sha256_hash=sha256_hex).order_by("created_at").first()
    if existing:
        try:
            existing_path = resolve_stored_path(existing.stored_path)
            if existing_path.is_file():
                full_path.unlink(missing_ok=True)
                dup_asset = FileAsset.objects.create(
                    id=file_uuid,
                    source=safe_source,
                    external_id=external_id,
                    channel=channel,
                    original_name=original_name,
                    stored_path=existing.stored_path,
                    mime_type=mime_type,
                    size_bytes=total_bytes,
                    uploaded_by_name=(uploaded_by_name or "Unknown")[:120],
                    sha256_hash=sha256_hex,
                    extracted_status=FileAsset.ExtractedStatus.SKIPPED
                    if existing.extracted_status
                    in {FileAsset.ExtractedStatus.INDEXED, FileAsset.ExtractedStatus.SKIPPED}
                    else FileAsset.ExtractedStatus.PENDING,
                )
                return dup_asset, True
        except PermissionDenied:
            pass

    asset = FileAsset.objects.create(
        id=file_uuid,
        source=safe_source,
        external_id=external_id,
        channel=channel,
        original_name=original_name,
        stored_path=rel_path.as_posix(),
        mime_type=mime_type,
        size_bytes=total_bytes,
        uploaded_by_name=(uploaded_by_name or "Unknown")[:120],
        sha256_hash=sha256_hex,
        extracted_status=FileAsset.ExtractedStatus.PENDING,
    )
    return asset, False


def save_bytes_file(
    raw_bytes: bytes,
    *,
    original_name: str,
    mime_type: str = "application/octet-stream",
    source: str = FileAsset.Source.LINE,
    uploaded_by_name: str = "LINE User",
    channel: Channel | None = None,
    external_id: str = "",
) -> tuple[FileAsset, bool]:
    """Save raw bytes (e.g. from LINE Content API or Google Drive) as a FileAsset."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    uploaded = SimpleUploadedFile(
        name=sanitize_original_name(original_name),
        content=raw_bytes,
        content_type=mime_type or "application/octet-stream",
    )
    return save_uploaded_file(
        uploaded,
        source=source,
        uploaded_by_name=uploaded_by_name,
        channel=channel,
        external_id=external_id,
    )


def build_safe_file_response(
    file_asset: FileAsset,
    *,
    force_download: bool = False,
) -> FileResponse:
    """Build a hardened FileResponse with Path Traversal and Stored XSS protection."""
    full_path = resolve_stored_path(file_asset.stored_path)
    if not full_path.is_file():
        raise Http404("File not found on local storage.")

    mime = (file_asset.mime_type or "application/octet-stream").lower()
    as_attachment = force_download or (mime not in INLINE_SAFE_MIMES)

    response = FileResponse(
        full_path.open("rb"),
        as_attachment=as_attachment,
        filename=file_asset.original_name,
        content_type=mime,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=300"
    return response
