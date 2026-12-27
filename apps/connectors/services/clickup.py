"""ClickUp API v2 incremental sync service."""
from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

import httpx
from django.conf import settings
from django.utils import timezone

from apps.connectors.models import ExternalRawEvent, SyncCursor
from apps.knowledge.models import KnowledgeChunk
from apps.knowledge.services.ai_gateway import get_ai_gateway
from apps.knowledge.services.chunker import chunk_text

logger = logging.getLogger(__name__)


def sync_clickup_tasks(http_client: httpx.Client | None = None) -> dict[str, object]:
    cfg = getattr(settings, "CONNECTORS", {})
    token = cfg.get("CLICKUP_API_TOKEN", "")
    team_id = cfg.get("CLICKUP_TEAM_ID", "")
    if not token or not team_id:
        return {"status": "skipped", "reason": "CLICKUP_API_TOKEN or CLICKUP_TEAM_ID not configured", "synced": 0}

    cursor_obj, _ = SyncCursor.objects.get_or_create(
        connector=SyncCursor.Connector.CLICKUP,
        target_id=team_id,
        defaults={"target_name": f"ClickUp Workspace {team_id}"},
    )

    params: dict[str, object] = {"include_closed": "true", "subtasks": "true"}
    if cursor_obj.last_cursor:
        params["date_updated_gt"] = cursor_obj.last_cursor

    url = f"https://api.clickup.com/api/v2/team/{team_id}/task"
    headers = {"Authorization": token}
    own_client = http_client is None
    client = http_client or httpx.Client(timeout=20.0)

    try:
        resp = client.get(url, headers=headers, params=params)
        resp.raise_for_status()
        tasks = resp.json().get("tasks", [])

        gateway = get_ai_gateway()
        max_updated = cursor_obj.last_cursor
        synced = 0

        for task in tasks:
            task_id = str(task.get("id") or "")
            if not task_id:
                continue
            name = task.get("name") or "Untitled Task"
            status_name = (task.get("status") or {}).get("status", "")
            desc = (task.get("description") or task.get("text_content") or "").strip()
            assignees = ", ".join(a.get("username", "") for a in task.get("assignees", []) if a.get("username"))
            task_url = task.get("url") or ""
            updated_ms = str(task.get("date_updated") or "")

            body = (
                f"งาน ClickUp: {name}\n"
                f"สถานะ: {status_name or '-'}\n"
                f"ผู้รับผิดชอบ: {assignees or '-'}\n"
                f"รายละเอียด:\n{desc}"
            ).strip()

            event_dt = (
                datetime.fromtimestamp(int(updated_ms) / 1000, tz=UTC)
                if updated_ms.isdigit()
                else timezone.now()
            )
            ExternalRawEvent.objects.update_or_create(
                source=ExternalRawEvent.Source.CLICKUP,
                external_id=task_id,
                defaults={
                    "scope_name": (task.get("list") or {}).get("name", "ClickUp"),
                    "author_name": assignees or "ClickUp",
                    "content": body,
                    "source_url": task_url,
                    "event_time": event_dt,
                },
            )

            ref_uuid = uuid.uuid5(uuid.NAMESPACE_URL, f"clickup:{task_id}")
            KnowledgeChunk.objects.filter(
                source_type=KnowledgeChunk.SourceType.CLICKUP,
                ref_id=ref_uuid,
            ).delete()
            pieces = chunk_text(body)
            vectors = gateway.embed_texts(pieces)
            KnowledgeChunk.objects.bulk_create(
                [
                    KnowledgeChunk(
                        source_type=KnowledgeChunk.SourceType.CLICKUP,
                        ref_id=ref_uuid,
                        title=f"ClickUp: {name}",
                        content=piece,
                        source_url=task_url,
                        embedding_model=gateway.embedding_model,
                        embedding_json=vec,
                    )
                    for piece, vec in zip(pieces, vectors, strict=True)
                ]
            )

            if updated_ms.isdigit() and (not max_updated.isdigit() or int(updated_ms) > int(max_updated)):
                max_updated = updated_ms
            synced += 1

        cursor_obj.last_cursor = max_updated
        cursor_obj.last_status = SyncCursor.Status.OK
        cursor_obj.last_error = ""
        cursor_obj.last_run_at = timezone.now()
        cursor_obj.save()
        return {"status": "ok", "synced": synced, "cursor": max_updated}
    except Exception as exc:
        logger.exception("ClickUp sync failed: %s", exc)
        cursor_obj.last_status = SyncCursor.Status.ERROR
        cursor_obj.last_error = str(exc)[:1000]
        cursor_obj.last_run_at = timezone.now()
        cursor_obj.save()
        return {"status": "error", "error": str(exc), "synced": 0}
    finally:
        if own_client:
            client.close()
