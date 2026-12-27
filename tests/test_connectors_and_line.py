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
