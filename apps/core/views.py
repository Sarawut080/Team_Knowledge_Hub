"""Core views: home redirect, health check, WS ticket, and optional team passcode."""
from __future__ import annotations

import hmac
import json

from django.conf import settings
from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from apps.core.services.ws_ticket import issue_ws_ticket


def home_redirect(request: HttpRequest) -> HttpResponse:
    return redirect("/chat/general/")


@require_GET
def health_api(request: HttpRequest) -> JsonResponse:
    """System health probe for Local Server, PostgreSQL 17, and AI Gateway."""
    db_ok = False
    pg_trgm_enabled = False
    pgvector_enabled = False
    db_vendor = connection.vendor

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            db_ok = True
            if db_vendor == "postgresql":
                cursor.execute(
                    "SELECT extname FROM pg_extension WHERE extname IN ('pg_trgm', 'vector')"
                )
                exts = {row[0] for row in cursor.fetchall()}
                pg_trgm_enabled = "pg_trgm" in exts
                pgvector_enabled = "vector" in exts
    except Exception:
        db_ok = False

    from apps.knowledge.services.ai_gateway import get_ai_gateway

    gateway = get_ai_gateway()
    ai_status = gateway.get_status()

    return JsonResponse(
        {
            "status": "ok" if db_ok else "degraded",
            "db": "ok" if db_ok else "error",
            "db_vendor": db_vendor,
            "pg_trgm_enabled": pg_trgm_enabled,
            "pgvector_enabled": pgvector_enabled and bool(getattr(settings, "USE_PGVECTOR", False)),
            "local_ai_online": ai_status["local_ai_online"],
            "active_chat_model": ai_status["active_chat_model"],
            "embedding_model": ai_status["embedding_model"],
        }
    )


@csrf_exempt
@require_POST
def ws_ticket_api(request: HttpRequest) -> JsonResponse:
    """Issue a 30-second single-use WebSocket ticket for a channel."""
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        body = {}

    slug = (body.get("channel") or body.get("slug") or "general").strip()
    sender = (body.get("sender_name") or "").strip()
    data = issue_ws_ticket(channel_slug=slug, sender_name=sender)
    return JsonResponse(data)


def _safe_next_url(request: HttpRequest, raw_next: str | None) -> str:
    candidate = (raw_next or "").strip()
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return "/chat/general/"


def passcode_page(request: HttpRequest) -> HttpResponse:
    expected = getattr(settings, "TEAM_PASSCODE", "")
    next_url = _safe_next_url(request, request.POST.get("next") or request.GET.get("next"))
    if not expected or request.session.get("team_passcode_ok"):
        return redirect(next_url)

    error = ""
    if request.method == "POST":
        entered = (request.POST.get("passcode") or "").strip()
        if hmac.compare_digest(entered, expected):
            request.session["team_passcode_ok"] = True
            return redirect(next_url)
        error = "รหัสผ่านทีมไม่ถูกต้อง"

    return render(
        request,
        "core/passcode.html",
        {"error": error, "next_url": next_url},
    )


@csrf_exempt
@require_POST
def passcode_api(request: HttpRequest) -> JsonResponse:
    expected = getattr(settings, "TEAM_PASSCODE", "")
    if not expected:
        return JsonResponse({"ok": True})
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        body = {}
    entered = (body.get("passcode") or "").strip()
    if hmac.compare_digest(entered, expected):
        request.session["team_passcode_ok"] = True
        return JsonResponse({"ok": True})
    return JsonResponse({"ok": False, "error": "Invalid passcode"}, status=403)
