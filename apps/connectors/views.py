"""API and MVT views for External Connectors status & setup."""
from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.connectors.models import SyncCursor
from apps.knowledge.services.ai_gateway import get_ai_gateway


@require_GET
def connectors_status_api(request: HttpRequest) -> JsonResponse:
    cursors = SyncCursor.objects.all()
    data = [
        {
            "connector": c.connector,
            "target_id": c.target_id,
            "target_name": c.target_name,
            "last_status": c.last_status,
            "last_error": c.last_error,
            "last_run_at": c.last_run_at.isoformat() if c.last_run_at else None,
        }
        for c in cursors
    ]
    return JsonResponse(data, safe=False)


def connections_page(request: HttpRequest) -> HttpResponse:
    cfg = getattr(settings, "CONNECTORS", {})
    cursors = list(SyncCursor.objects.all())
    cursor_by_conn = {c.connector: c for c in cursors}

    sources = [
        {
            "key": "clickup",
            "label": "ClickUp",
            "configured": bool(cfg.get("CLICKUP_API_TOKEN") and cfg.get("CLICKUP_TEAM_ID")),
            "cursor": cursor_by_conn.get("clickup"),
            "desc": "ดึงงานและคอมเมนต์อัตโนมัติ",
        },
        {
            "key": "gdrive",
            "label": "Google Drive",
            "configured": bool(cfg.get("GDRIVE_SERVICE_ACCOUNT_JSON") or cfg.get("GDRIVE_LOCAL_ROOT")),
            "cursor": cursor_by_conn.get("gdrive"),
            "desc": f"ซิงค์จาก {cfg.get('GDRIVE_LOCAL_ROOT')}"
            if cfg.get("GDRIVE_LOCAL_ROOT")
            else "ซิงค์โฟลเดอร์ที่แชร์ให้บอทระบบ",
        },
        {
            "key": "discord",
            "label": "Discord",
            "configured": bool(cfg.get("DISCORD_BOT_TOKEN") and cfg.get("DISCORD_CHANNEL_IDS")),
            "cursor": cursor_by_conn.get("discord"),
            "desc": "ดึงข้อความห้องงานเพื่อทำสรุปรายวัน",
        },
        {
            "key": "line",
            "label": "LINE OA",
            "configured": bool(
                getattr(settings, "LINE_CHANNEL_SECRET", "")
                and getattr(settings, "LINE_CHANNEL_ACCESS_TOKEN", "")
            ),
            "cursor": None,
            "desc": "รับคำถาม AI และไฟล์แนบผ่าน LINE",
        },
    ]

    ai_status = get_ai_gateway().get_status()
    return render(
        request,
        "connectors/connections.html",
        {
            "sources": sources,
            "cursors": cursors,
            "gdrive_sa_email": cfg.get("GDRIVE_SERVICE_ACCOUNT_EMAIL", ""),
            "gdrive_local_root": cfg.get("GDRIVE_LOCAL_ROOT", ""),
            "ai_status": ai_status,
        },
    )
