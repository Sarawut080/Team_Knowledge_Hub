"""LINE Messaging API services: HMAC-SHA256 verification, Reply/Push, and Content download."""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)


def verify_line_signature(body: bytes, signature: str, channel_secret: str) -> bool:
    """Verify LINE X-Line-Signature header using HMAC-SHA256 + constant-time comparison."""
    if not channel_secret or not signature:
        return False
    digest = hmac.new(channel_secret.encode("utf-8"), body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, signature.strip())


def reply_line_message(reply_token: str, text: str, http_client: httpx.Client | None = None) -> bool:
    access_token = getattr(settings, "LINE_CHANNEL_ACCESS_TOKEN", "")
    if not access_token or not reply_token:
        return False
    own = http_client is None
    client = http_client or httpx.Client(timeout=15.0)
    try:
        resp = client.post(
            "https://api.line.me/v2/bot/message/reply",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json={
                "replyToken": reply_token,
                "messages": [{"type": "text", "text": text[:4900]}],
            },
        )
        return resp.status_code < 300
    except Exception as exc:
        logger.warning("LINE reply failed: %s", exc)
        return False
    finally:
        if own:
            client.close()


def push_line_message(target_id: str, text: str, http_client: httpx.Client | None = None) -> bool:
    access_token = getattr(settings, "LINE_CHANNEL_ACCESS_TOKEN", "")
    if not access_token or not target_id:
        return False
    own = http_client is None
    client = http_client or httpx.Client(timeout=15.0)
    try:
        resp = client.post(
            "https://api.line.me/v2/bot/message/push",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json={
                "to": target_id,
                "messages": [{"type": "text", "text": text[:4900]}],
            },
        )
        return resp.status_code < 300
    except Exception as exc:
        logger.warning("LINE push failed: %s", exc)
        return False
    finally:
        if own:
            client.close()


def download_line_content(
    message_id: str,
    http_client: httpx.Client | None = None,
) -> tuple[bytes, str]:
    """Download file/image binary from LINE Data API."""
    access_token = getattr(settings, "LINE_CHANNEL_ACCESS_TOKEN", "")
    own = http_client is None
    client = http_client or httpx.Client(timeout=30.0)
    try:
        resp = client.get(
            f"https://api-data.line.me/v2/bot/message/{message_id}/content",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        mime = resp.headers.get("content-type", "application/octet-stream").split(";")[0].strip()
        return resp.content, mime
    finally:
        if own:
            client.close()
