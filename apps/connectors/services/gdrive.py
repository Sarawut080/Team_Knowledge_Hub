"""Google Drive Service Account incremental sync via changes.list API."""
from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.chat.models import FileAsset
from apps.chat.services.storage import save_bytes_file
from apps.connectors.models import SyncCursor
from apps.knowledge.services.extractors import index_file_asset

logger = logging.getLogger(__name__)

GOOGLE_WORKSPACE_EXPORTS: dict[str, tuple[str, str]] = {
    "application/vnd.google-apps.document": ("text/plain", ".txt"),
    "application/vnd.google-apps.spreadsheet": ("text/csv", ".csv"),
    "application/vnd.google-apps.presentation": ("application/pdf", ".pdf"),
}


def _build_drive_service(sa_json_path: str):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        sa_json_path,
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def sync_gdrive_changes(drive_service=None) -> dict[str, object]:
    """Pull changed files shared with the team's Google Drive Service Account."""
    cfg = getattr(settings, "CONNECTORS", {})
    sa_path = cfg.get("GDRIVE_SERVICE_ACCOUNT_JSON", "")
    if drive_service is None and (not sa_path or not Path(sa_path).is_file()):
        return {
            "status": "skipped",
            "reason": "GDRIVE_SERVICE_ACCOUNT_JSON not configured or missing",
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
        return {"status": "ok", "synced": synced, "cursor": cursor_obj.last_cursor}
    except Exception as exc:
        logger.exception("Google Drive sync failed: %s", exc)
        cursor_obj.last_status = SyncCursor.Status.ERROR
        cursor_obj.last_error = str(exc)[:1000]
        cursor_obj.last_run_at = timezone.now()
        cursor_obj.save()
        return {"status": "error", "error": str(exc), "synced": 0}
