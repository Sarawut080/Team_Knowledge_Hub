"""Tests for External Connectors (ClickUp/Discord), LINE OA Webhook Security, and API Guard."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

import pytest

from apps.connectors.models import ExternalRawEvent, SyncCursor
from apps.connectors.services.clickup import sync_clickup_tasks
from apps.connectors.services.discord import sync_discord_channels
from apps.knowledge.models import KnowledgeChunk

pytestmark = pytest.mark.django_db


def test_api_key_guard_blocks_unauthorized_and_allows_health(client):
    health = client.get("/api/health/")
    assert health.status_code == 200
    assert health.json()["db"] == "ok"

    unauth = client.get("/api/chat/channels/")
    assert unauth.status_code == 401


def test_clickup_and_discord_incremental_sync_cursors(settings):
    settings.CONNECTORS = {
        **settings.CONNECTORS,
        "CLICKUP_API_TOKEN": "pk_test",
        "CLICKUP_TEAM_ID": "999",
        "DISCORD_BOT_TOKEN": "bot_test",
        "DISCORD_CHANNEL_IDS": ["123456"],
    }

    fake_clickup_client = MagicMock()
    fake_clickup_resp = MagicMock()
    fake_clickup_resp.json.return_value = {
        "tasks": [
            {
                "id": "task-1",
                "name": "ทำระบบ RAG ภาษาไทย",
                "status": {"status": "in progress"},
                "description": "เชื่อมต่อ pg_trgm และ Hybrid Search",
                "assignees": [{"username": "sarawut"}],
                "url": "https://app.clickup.com/t/task-1",
                "date_updated": "1735290000000",
                "list": {"name": "Sprint 1"},
            }
        ]
    }
    fake_clickup_client.get.return_value = fake_clickup_resp

    res_cu = sync_clickup_tasks(http_client=fake_clickup_client)
    assert res_cu["status"] == "ok"
    assert res_cu["synced"] == 1
    assert SyncCursor.objects.get(connector="clickup", target_id="999").last_cursor == "1735290000000"
    assert KnowledgeChunk.objects.filter(source_type=KnowledgeChunk.SourceType.CLICKUP).exists()

    fake_dc_client = MagicMock()
    fake_dc_resp = MagicMock()
    fake_dc_resp.json.return_value = [
        {
            "id": "880001",
            "content": "ประชุมทีมวันนี้สรุปเลือก Django 5.2",
            "author": {"username": "dev1"},
            "timestamp": "2026-12-27T10:00:00Z",
        }
    ]
    fake_dc_client.get.return_value = fake_dc_resp

    res_dc = sync_discord_channels(http_client=fake_dc_client)
    assert res_dc["status"] == "ok"
    assert res_dc["synced"] == 1
    assert ExternalRawEvent.objects.filter(source="discord", external_id="880001").exists()


def test_line_webhook_signature_verification(client, settings):
    settings.LINE_CHANNEL_SECRET = "my-line-secret"
    settings.LINE_CHANNEL_ACCESS_TOKEN = "my-line-token"

    payload = json.dumps(
        {
            "events": [
                {
                    "type": "message",
                    "replyToken": "reply-123",
                    "source": {"userId": "U12345"},
                    "message": {"id": "m1", "type": "text", "text": "สรุปงานล่าสุด"},
                }
            ]
        }
    ).encode("utf-8")

    # Invalid signature -> 403 Forbidden
    bad_resp = client.post(
        "/api/line/webhook/",
        data=payload,
        content_type="application/json",
        HTTP_X_LINE_SIGNATURE="invalid-signature",
    )
    assert bad_resp.status_code == 403

    # Valid HMAC-SHA256 signature -> 200 OK
    sig = base64.b64encode(
        hmac.new(b"my-line-secret", payload, hashlib.sha256).digest()
    ).decode("ascii")
    with patch("apps.linebot.views.reply_line_message", return_value=True) as mock_reply:
        ok_resp = client.post(
            "/api/line/webhook/",
            data=payload,
            content_type="application/json",
            HTTP_X_LINE_SIGNATURE=sig,
        )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["processed"] == 1
    mock_reply.assert_called_once()


def test_local_gdrive_sync_and_path_traversal_guard(client, api_headers, settings, tmp_path):
    from apps.chat.models import FileAsset
    from apps.connectors.services.gdrive import sync_local_gdrive_folder

    fake_drive = tmp_path / "MyDrive"
    (fake_drive / "03_Smart_City").mkdir(parents=True)
    (fake_drive / "VDO").mkdir(parents=True)

    (fake_drive / "03_Smart_City" / "spec.txt").write_text(
        "แผนงาน Smart City ท่าโพธิ์ ระบบบริหารจัดการขยะ",
        encoding="utf-8",
    )
    (fake_drive / "03_Smart_City" / "handover.gdoc").write_text(
        json.dumps({"doc_id": "abc123", "url": "https://docs.google.com/document/d/abc123"}),
        encoding="utf-8",
    )
    (fake_drive / "03_Smart_City" / "archive.7z").write_bytes(b"7z\xbc\xaf\x27\x1c" + b"x" * 20)
    (fake_drive / "VDO" / "movie.mp4").write_bytes(b"fakevideo")

    settings.CONNECTORS = {
        **settings.CONNECTORS,
        "GDRIVE_LOCAL_ROOT": str(fake_drive),
        "GDRIVE_LOCAL_DIRS": ["*"],
        "GDRIVE_EXCLUDE_DIRS": ["VDO"],
        "GDRIVE_MAX_EXTRACT_MB": 25,
    }

    res1 = sync_local_gdrive_folder()
    assert res1["status"] == "ok"
    assert res1["synced"] == 3  # spec.txt, handover.gdoc, archive.7z (VDO excluded)
    assert res1["indexed_text"] == 1
    assert res1["indexed_meta"] == 2

    # Second run is incremental -> 0 new synced, 3 unchanged
    res2 = sync_local_gdrive_folder()
    assert res2["synced"] == 0
    assert res2["unchanged"] == 3

    # .gdoc shortcut chunk points to real Google Docs URL
    gdoc_chunk = KnowledgeChunk.objects.get(title="Drive: handover.gdoc")
    assert gdoc_chunk.source_url == "https://docs.google.com/document/d/abc123"

    # Downloading synced local Drive file works safely with nosniff
    txt_asset = FileAsset.objects.get(source="gdrive", original_name="spec.txt")
    evil_asset = FileAsset.objects.create(
        source=FileAsset.Source.GDRIVE,
        external_id="evil",
        original_name="win.ini",
        stored_path="gdrive_local::../../../Windows/win.ini",
        mime_type="text/plain",
        size_bytes=10,
        uploaded_by_name="Google Drive",
        sha256_hash="f" * 64,
    )

    # Path traversal attempt via tampered gdrive_local:: path is blocked (403)
    bad_dl = client.get(evil_asset.download_url, **api_headers)
    assert bad_dl.status_code == 403

    dl = client.get(txt_asset.download_url, **api_headers)
    assert dl.status_code == 200
    assert dl["X-Content-Type-Options"] == "nosniff"
    dl.close()
