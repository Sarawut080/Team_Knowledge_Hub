"""LINE OA Webhook endpoint (/api/line/webhook/)."""
from __future__ import annotations

import json
import logging

from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.chat.models import FileAsset
from apps.chat.services.messaging import trigger_file_indexing
from apps.chat.services.storage import save_bytes_file
from apps.knowledge.services.rag import ask_sync
from apps.linebot.services import (
    download_line_content,
    reply_line_message,
    verify_line_signature,
)

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def line_webhook_view(request: HttpRequest) -> JsonResponse:
    channel_secret = getattr(settings, "LINE_CHANNEL_SECRET", "")
    signature = request.headers.get("X-Line-Signature", "")
    if not verify_line_signature(request.body, signature, channel_secret):
        return JsonResponse({"error": "Invalid LINE signature"}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    processed = 0
    base_url = getattr(settings, "PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

    for event in payload.get("events", []):
        if event.get("type") != "message":
            continue
        reply_token = event.get("replyToken", "")
        message = event.get("message") or {}
        msg_type = message.get("type", "")
        msg_id = str(message.get("id") or "")
        sender_id = (event.get("source") or {}).get("userId", "LINE User")

        if msg_type == "text":
            question = (message.get("text") or "").strip()
            if question:
                result = ask_sync(question)
                lines = [result.answer]
                if result.citations:
                    lines.append("\nแหล่งอ้างอิง:")
                    for c in result.citations[:3]:
                        url = c["source_url"]
                        if url.startswith("/"):
                            url = f"{base_url}{url}"
                        lines.append(f"[{c['index']}] {c['title']} ({url})")
                reply_line_message(reply_token, "\n".join(lines))
                processed += 1
        elif msg_type in {"file", "image"} and msg_id:
            try:
                raw_bytes, mime = download_line_content(msg_id)
                filename = message.get("fileName") or f"line_{msg_id}.{'jpg' if msg_type == 'image' else 'bin'}"
                asset, is_dup = save_bytes_file(
                    raw_bytes,
                    original_name=filename,
                    mime_type=mime,
                    source=FileAsset.Source.LINE,
                    uploaded_by_name=f"LINE:{sender_id[:16]}",
                    external_id=msg_id,
                )
                if not is_dup:
                    trigger_file_indexing(asset)
                reply_line_message(
                    reply_token,
                    f"บันทึกไฟล์ '{asset.original_name}' เข้าระบบแล้ว\nดาวน์โหลด: {base_url}{asset.download_url}",
                )
                processed += 1
            except Exception as exc:
                logger.exception("Failed handling LINE file %s: %s", msg_id, exc)
                reply_line_message(reply_token, "ไม่สามารถบันทึกไฟล์ได้ กรุณาลองใหม่อีกครั้ง")

    return JsonResponse({"ok": True, "processed": processed})
