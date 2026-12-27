"""Discord REST API v10 incremental pull service (no persistent gateway bot required)."""
from __future__ import annotations

import logging
from datetime import datetime

import httpx
from django.conf import settings
from django.utils import timezone

from apps.connectors.models import ExternalRawEvent, SyncCursor

logger = logging.getLogger(__name__)


def sync_discord_channels(http_client: httpx.Client | None = None) -> dict[str, object]:
    cfg = getattr(settings, "CONNECTORS", {})
    bot_token = cfg.get("DISCORD_BOT_TOKEN", "")
    channel_ids: list[str] = cfg.get("DISCORD_CHANNEL_IDS", [])
    if not bot_token or not channel_ids:
        return {"status": "skipped", "reason": "DISCORD_BOT_TOKEN or DISCORD_CHANNEL_IDS not configured", "synced": 0}

    headers = {"Authorization": f"Bot {bot_token}"}
    own_client = http_client is None
    client = http_client or httpx.Client(timeout=20.0)
    total_synced = 0
    errors: list[str] = []

    try:
        for ch_id in channel_ids:
            cursor_obj, _ = SyncCursor.objects.get_or_create(
                connector=SyncCursor.Connector.DISCORD,
                target_id=ch_id,
                defaults={"target_name": f"Discord #{ch_id}"},
            )
            params: dict[str, object] = {"limit": 100}
            if cursor_obj.last_cursor:
                params["after"] = cursor_obj.last_cursor

            try:
                resp = client.get(
                    f"https://discord.com/api/v10/channels/{ch_id}/messages",
                    headers=headers,
                    params=params,
                )
                resp.raise_for_status()
                messages = resp.json()

                max_id = cursor_obj.last_cursor
                for msg in messages:
                    msg_id = str(msg.get("id") or "")
                    content = (msg.get("content") or "").strip()
                    if not msg_id or not content:
                        continue
                    author = (msg.get("author") or {}).get("username", "Discord User")
                    ts_raw = msg.get("timestamp") or ""
                    try:
                        event_dt = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                    except ValueError:
                        event_dt = timezone.now()

                    ExternalRawEvent.objects.update_or_create(
                        source=ExternalRawEvent.Source.DISCORD,
                        external_id=msg_id,
                        defaults={
                            "scope_name": cursor_obj.target_name or f"Discord #{ch_id}",
                            "author_name": author[:150],
                            "content": content,
                            "source_url": f"https://discord.com/channels/@me/{ch_id}/{msg_id}",
                            "event_time": event_dt,
                        },
                    )
                    if msg_id.isdigit() and (not max_id.isdigit() or int(msg_id) > int(max_id)):
                        max_id = msg_id
                    total_synced += 1

                cursor_obj.last_cursor = max_id
                cursor_obj.last_status = SyncCursor.Status.OK
                cursor_obj.last_error = ""
                cursor_obj.last_run_at = timezone.now()
                cursor_obj.save()
            except Exception as exc:
                logger.exception("Discord sync failed for channel %s: %s", ch_id, exc)
                cursor_obj.last_status = SyncCursor.Status.ERROR
                cursor_obj.last_error = str(exc)[:1000]
                cursor_obj.last_run_at = timezone.now()
                cursor_obj.save()
                errors.append(f"{ch_id}: {exc}")
    finally:
        if own_client:
            client.close()

    return {
        "status": "error" if errors else "ok",
        "synced": total_synced,
        "errors": errors,
    }
