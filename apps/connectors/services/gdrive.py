"""Google Drive sync service: supports BOTH Local Drive Desktop Mount (G:\\My Drive) and Service Account API."""
from __future__ import annotations

import hashlib
import json
import logging
import mimetypes
import os
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.chat.models import FileAsset
from apps.chat.services.storage import GDRIVE_LOCAL_PREFIX, save_bytes_file
from apps.connectors.models import SyncCursor
from apps.knowledge.models import KnowledgeChunk
from apps.knowledge.services.ai_gateway import get_ai_gateway
from apps.knowledge.services.chunker import chunk_text
from apps.knowledge.services.extractors import (
    TEXT_EXTENSIONS,
    extract_text_from_file,
    index_file_asset,
)

logger = logging.getLogger(__name__)

GOOGLE_WORKSPACE_EXPORTS: dict[str, tuple[str, str]] = {
    "application/vnd.google-apps.document": ("text/plain", ".txt"),
    "application/vnd.google-apps.spreadsheet": ("text/csv", ".csv"),
    "application/vnd.google-apps.presentation": ("application/pdf", ".pdf"),
}

GOOGLE_SHORTCUT_EXTS: frozenset[str] = frozenset({".gdoc", ".gsheet", ".gslides", ".gform", ".gdraw"})
EXTRACTABLE_DOC_EXTS: frozenset[str] = frozenset({".pdf", ".docx", ".xlsx", ".csv"}) | TEXT_EXTENSIONS


def _parse_google_shortcut_url(path: Path) -> str:
    """Parse tiny .gdoc/.gsheet/.gslides JSON shortcut to extract direct Google Drive web URL."""
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        url = (data.get("url") or "").strip()
        if url.startswith("https://"):
            return url
        doc_id = (data.get("doc_id") or data.get("resource_id") or "").strip()
        if doc_id:
            return f"https://drive.google.com/open?id={doc_id}"
    except Exception:
        pass
    return ""


def _stat_fingerprint(rel_path: str, size_bytes: int, mtime_ns: int) -> str:
    raw = f"gdrive-local|{rel_path}|{size_bytes}|{mtime_ns}".encode()
    return hashlib.sha256(raw).hexdigest()


def sync_local_gdrive_folder(
    *,
    root_path: str | Path | None = None,
    include_dirs: list[str] | None = None,
    max_files: int = 0,
) -> dict[str, object]:
    """Strictly read-only incremental sync from mounted Google Drive Desktop folder (e.g. G:\\My Drive)."""
    cfg = getattr(settings, "CONNECTORS", {})
    raw_root = str(root_path or cfg.get("GDRIVE_LOCAL_ROOT", "")).strip()
    if not raw_root:
        return {"status": "skipped", "reason": "GDRIVE_LOCAL_ROOT not configured", "synced": 0}

    root = Path(raw_root).resolve()
    if not root.is_dir():
        return {"status": "error", "error": f"Drive folder not found: {root}", "synced": 0}

    dirs_to_scan = include_dirs if include_dirs is not None else list(cfg.get("GDRIVE_LOCAL_DIRS", []))
    exclude_set = {d.lower() for d in cfg.get("GDRIVE_EXCLUDE_DIRS", [])}
    max_extract_bytes = int(cfg.get("GDRIVE_MAX_EXTRACT_MB", 25)) * 1024 * 1024

    scan_all = not dirs_to_scan or dirs_to_scan == ["*"]
    scope_label = "all" if scan_all else ",".join(dirs_to_scan)[:200]

    cursor_obj, _ = SyncCursor.objects.get_or_create(
        connector=SyncCursor.Connector.GDRIVE,
        target_id=f"local:{scope_label}",
        defaults={"target_name": f"Google Drive ({root.name}: {scope_label})"},
    )

    gateway = get_ai_gateway()
    synced = 0
    skipped_unchanged = 0
    indexed_text = 0
    indexed_meta = 0
    errors = 0

    def _iter_target_files():
        if scan_all:
            roots_to_walk = [root]
        else:
            roots_to_walk = [root / d for d in dirs_to_scan if (root / d).exists()]

        for walk_root in roots_to_walk:
            if walk_root.is_file():
                yield walk_root
                continue
            for dirpath, dirnames, filenames in os.walk(walk_root):
                dirnames[:] = [
                    d for d in dirnames
                    if d.lower() not in exclude_set and not d.startswith(".")
                ]
                for fname in filenames:
                    if fname.startswith("~$") or fname.lower() in {"desktop.ini", "thumbs.db", ".ds_store"}:
                        continue
                    yield Path(dirpath) / fname

    try:
        for fpath in _iter_target_files():
            if max_files and synced >= max_files:
                break
            try:
                rel_path = fpath.relative_to(root).as_posix()
                st = fpath.stat()
            except OSError:
                continue

            fingerprint = _stat_fingerprint(rel_path, st.st_size, st.st_mtime_ns)
            existing = FileAsset.objects.filter(
                source=FileAsset.Source.GDRIVE,
                external_id=rel_path,
            ).first()
            if existing and existing.sha256_hash == fingerprint and existing.extracted_status in {
                FileAsset.ExtractedStatus.INDEXED,
                FileAsset.ExtractedStatus.SKIPPED,
            }:
                skipped_unchanged += 1
                continue

            ext = fpath.suffix.lower()
            mime = (mimetypes.guess_type(fpath.name)[0] or "application/octet-stream").lower()[:150]
            stored_ref = f"{GDRIVE_LOCAL_PREFIX}{rel_path}"
            folder_display = fpath.parent.relative_to(root).as_posix() if fpath.parent != root else "/"

            if existing:
                asset = existing
                asset.original_name = fpath.name[:500]
                asset.stored_path = stored_ref
                asset.mime_type = mime
                asset.size_bytes = st.st_size
                asset.sha256_hash = fingerprint
                asset.error_message = ""
                asset.save()
            else:
                asset = FileAsset.objects.create(
                    source=FileAsset.Source.GDRIVE,
                    external_id=rel_path,
                    original_name=fpath.name[:500],
                    stored_path=stored_ref,
                    mime_type=mime,
                    size_bytes=st.st_size,
                    uploaded_by_name="Google Drive",
                    sha256_hash=fingerprint,
                    extracted_status=FileAsset.ExtractedStatus.PENDING,
                )

            try:
                KnowledgeChunk.objects.filter(
                    source_type=KnowledgeChunk.SourceType.FILE,
                    ref_id=asset.id,
                ).delete()

                source_url = asset.download_url
                extracted_text: str | None = None

                if ext in GOOGLE_SHORTCUT_EXTS:
                    drive_url = _parse_google_shortcut_url(fpath)
                    if drive_url:
                        source_url = drive_url
                    pieces = [
                        f"เอกสาร Google Drive: {fpath.name} | โฟลเดอร์: {folder_display} | ประเภท: {ext}"
                    ]
                    final_status = FileAsset.ExtractedStatus.SKIPPED
                    indexed_meta += 1
                elif ext in EXTRACTABLE_DOC_EXTS and 0 < st.st_size <= max_extract_bytes:
                    extracted_text, _ = extract_text_from_file(fpath, mime, fpath.name)
                    if extracted_text:
                        pieces = chunk_text(extracted_text)
                        final_status = FileAsset.ExtractedStatus.INDEXED
                        indexed_text += 1
                    else:
                        pieces = [
                            f"ไฟล์ Google Drive: {fpath.name} | โฟลเดอร์: {folder_display} | "
                            f"ประเภท: {mime} | ขนาด: {st.st_size} bytes"
                        ]
                        final_status = FileAsset.ExtractedStatus.SKIPPED
                        indexed_meta += 1
                else:
                    # Large (>25MB) or binary/media/archive file: 0 bytes downloaded, metadata chunk only
                    size_mb = st.st_size / (1024 * 1024)
                    pieces = [
                        f"ไฟล์ Google Drive: {fpath.name} | โฟลเดอร์: {folder_display} | "
                        f"ประเภท: {ext or mime} | ขนาด: {size_mb:.1f} MB"
                    ]
                    final_status = FileAsset.ExtractedStatus.SKIPPED
                    indexed_meta += 1

                vectors = gateway.embed_texts(pieces)
                KnowledgeChunk.objects.bulk_create(
                    [
                        KnowledgeChunk(
                            source_type=KnowledgeChunk.SourceType.FILE,
                            ref_id=asset.id,
                            title=f"Drive: {fpath.name}",
                            content=piece,
                            source_url=source_url,
                            embedding_model=gateway.embedding_model,
                            embedding_json=vec,
                        )
                        for piece, vec in zip(pieces, vectors, strict=True)
                    ]
                )
                asset.extracted_status = final_status
                asset.error_message = ""
                asset.save(update_fields=["extracted_status", "error_message"])
                synced += 1
            except Exception as exc:
                logger.warning("Failed indexing Drive file %s: %s", rel_path, exc)
                asset.extracted_status = FileAsset.ExtractedStatus.FAILED
                asset.error_message = str(exc)[:1000]
                asset.save(update_fields=["extracted_status", "error_message"])
                errors += 1

        cursor_obj.last_cursor = f"synced={synced},unchanged={skipped_unchanged},text={indexed_text},meta={indexed_meta}"
        cursor_obj.last_status = SyncCursor.Status.OK
        cursor_obj.last_error = "" if errors == 0 else f"{errors} file(s) failed extraction"
        cursor_obj.last_run_at = timezone.now()
        cursor_obj.save()
        return {
            "status": "ok",
            "mode": "local_mount",
            "synced": synced,
            "unchanged": skipped_unchanged,
            "indexed_text": indexed_text,
            "indexed_meta": indexed_meta,
            "errors": errors,
        }
    except Exception as exc:
        logger.exception("Local Google Drive sync failed: %s", exc)
        cursor_obj.last_status = SyncCursor.Status.ERROR
        cursor_obj.last_error = str(exc)[:1000]
        cursor_obj.last_run_at = timezone.now()
        cursor_obj.save()
        return {"status": "error", "error": str(exc), "synced": synced}


def _build_drive_service(sa_json_path: str):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        sa_json_path,
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def sync_gdrive_changes(
    drive_service=None,
    *,
    include_dirs: list[str] | None = None,
    max_files: int = 0,
) -> dict[str, object]:
    """Pull changed files from Local Google Drive Mount (if configured) or Service Account API."""
    cfg = getattr(settings, "CONNECTORS", {})
    if drive_service is None and cfg.get("GDRIVE_LOCAL_ROOT"):
        return sync_local_gdrive_folder(include_dirs=include_dirs, max_files=max_files)

    sa_path = cfg.get("GDRIVE_SERVICE_ACCOUNT_JSON", "")
    if drive_service is None and (not sa_path or not Path(sa_path).is_file()):
        return {
            "status": "skipped",
            "reason": "GDRIVE_LOCAL_ROOT and GDRIVE_SERVICE_ACCOUNT_JSON not configured",
            "synced": 0,
        }

    cursor_obj, _ = SyncCursor.objects.get_or_create(
        connector=SyncCursor.Connector.GDRIVE,
        target_id="service_account_drive",
        defaults={"target_name": "Google Drive (Shared Folders)"},
    )

    try:
        service = drive_service or _build_drive_service(sa_path)
        page_token = cursor_obj.last_cursor
        if not page_token:
            token_resp = service.changes().getStartPageToken().execute()
            page_token = token_resp.get("startPageToken", "")

        synced = 0
        next_token = page_token
        while next_token:
            resp = (
                service.changes()
                .list(
                    pageToken=next_token,
                    spaces="drive",
                    fields="nextPageToken,newStartPageToken,changes(fileId,removed,file(id,name,mimeType,trashed))",
                )
                .execute()
            )
            for change in resp.get("changes", []):
                if change.get("removed"):
                    continue
                fmeta = change.get("file") or {}
                if fmeta.get("trashed") or fmeta.get("mimeType") == "application/vnd.google-apps.folder":
                    continue

                file_id = fmeta.get("id") or change.get("fileId")
                name = fmeta.get("name") or f"drive-{file_id}"
                mime = fmeta.get("mimeType") or "application/octet-stream"

                if mime in GOOGLE_WORKSPACE_EXPORTS:
                    export_mime, suffix = GOOGLE_WORKSPACE_EXPORTS[mime]
                    raw_bytes = service.files().export(fileId=file_id, mimeType=export_mime).execute()
                    if not name.lower().endswith(suffix):
                        name = f"{name}{suffix}"
                    mime = export_mime
                else:
                    raw_bytes = service.files().get_media(fileId=file_id).execute()

                if isinstance(raw_bytes, str):
                    raw_bytes = raw_bytes.encode("utf-8")

                asset, is_dup = save_bytes_file(
                    raw_bytes,
                    original_name=name,
                    mime_type=mime,
                    source=FileAsset.Source.GDRIVE,
                    uploaded_by_name="Google Drive Sync",
                    external_id=str(file_id),
                )
                if not is_dup:
                    index_file_asset(asset)
                synced += 1

            if resp.get("newStartPageToken"):
                cursor_obj.last_cursor = resp["newStartPageToken"]
            next_token = resp.get("nextPageToken")

        cursor_obj.last_status = SyncCursor.Status.OK
        cursor_obj.last_error = ""
        cursor_obj.last_run_at = timezone.now()
        cursor_obj.save()
        return {"status": "ok", "mode": "service_account", "synced": synced, "cursor": cursor_obj.last_cursor}
    except Exception as exc:
        logger.exception("Google Drive sync failed: %s", exc)
        cursor_obj.last_status = SyncCursor.Status.ERROR
        cursor_obj.last_error = str(exc)[:1000]
        cursor_obj.last_run_at = timezone.now()
        cursor_obj.save()
        return {"status": "error", "error": str(exc), "synced": 0}
