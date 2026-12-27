"""Django MVT views for Team Chat UI."""
from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from apps.chat.models import Channel, ChatMessage


def ensure_default_channels() -> Channel:
    general, _ = Channel.objects.get_or_create(
        slug="general",
        defaults={"name": "general", "description": "ห้องคุยงานหลักของทีม"},
    )
    Channel.objects.get_or_create(
        slug="announcements",
        defaults={"name": "announcements", "description": "ประกาศสำคัญและมติทีม"},
    )
    Channel.objects.get_or_create(
        slug="dev",
        defaults={"name": "dev", "description": "งานเทคนิคและพัฒนาซอฟต์แวร์"},
    )
    return general


def chat_index(request: HttpRequest) -> HttpResponse:
    general = ensure_default_channels()
    return redirect("chat_room", slug=general.slug)


def chat_room(request: HttpRequest, slug: str) -> HttpResponse:
    if slug == "general" and not Channel.objects.filter(slug="general").exists():
        ensure_default_channels()

    channel = get_object_or_404(Channel, slug=slug)
    recent_messages = list(
        ChatMessage.objects.filter(channel=channel)
        .select_related("file_asset")
        .order_by("-created_at")[:60]
    )
    recent_messages.reverse()

    return render(
        request,
        "chat/room.html",
        {
            "channel": channel,
            "messages": recent_messages,
        },
    )


@require_POST
def create_channel_view(request: HttpRequest) -> HttpResponse:
    name = (request.POST.get("name") or "").strip()[:120]
    description = (request.POST.get("description") or "").strip()[:300]
    if not name:
        return redirect("chat_index")

    base_slug = slugify(name, allow_unicode=False) or "channel"
    slug = base_slug
    idx = 2
    while Channel.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{idx}"
        idx += 1

    channel = Channel.objects.create(name=name, slug=slug, description=description)
    return redirect("chat_room", slug=channel.slug)
