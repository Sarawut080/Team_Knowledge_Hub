"""Global template context for sidebar navigation and workspace settings."""
from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest


def hub_context(request: HttpRequest) -> dict:
    from apps.chat.models import Channel

    try:
        channels = list(Channel.objects.all().order_by("created_at")[:50])
    except Exception:
        channels = []

    return {
        "sidebar_channels": channels,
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
