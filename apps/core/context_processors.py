"""Global template context for sidebar navigation, AI threads, and workspace settings."""
from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest


def hub_context(request: HttpRequest) -> dict:
    from apps.chat.models import Channel
    from apps.knowledge.models import AskThread

    try:
        channels = list(Channel.objects.all().order_by("created_at")[:50])
    except Exception:
        channels = []

    try:
        ask_threads = list(AskThread.objects.all().order_by("-updated_at")[:15])
    except Exception:
        ask_threads = []

    return {
        "sidebar_channels": channels,
        "sidebar_ask_threads": ask_threads,
        "team_passcode_required": bool(getattr(settings, "TEAM_PASSCODE", "")),
        "max_upload_mb": int(getattr(settings, "MAX_UPLOAD_FILE_BYTES", 104857600) / (1024 * 1024)),
        "active_nav": _resolve_active_nav(request.path),
    }


def _resolve_active_nav(path: str) -> str:
    if path.startswith("/ask"):
        return "ask"
    if path.startswith("/digest"):
        return "digest"
    if path.startswith("/connections"):
        return "connections"
    return "chat"
