"""Template tags for Lucide icons and human-readable file formatting."""
from __future__ import annotations

from django import template
from django.utils.safestring import SafeString

from apps.core.icons import render_lucide_icon

register = template.Library()


@register.simple_tag
def lucide_icon(
    name: str,
    size: int = 18,
    css_class: str = "",
    aria_label: str = "",
) -> SafeString:
    return render_lucide_icon(name=name, size=size, css_class=css_class, aria_label=aria_label)


@register.filter
def filesize_compact(num_bytes: int | None) -> str:
    if not num_bytes:
        return "0 B"
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} GB"


@register.filter
def file_icon_name(mime_type: str | None) -> str:
    mime = (mime_type or "").lower()
    if mime.startswith("image/"):
        return "image"
    if any(k in mime for k in ("zip", "rar", "tar", "gzip", "7z", "compressed")):
        return "file-archive"
    if any(k in mime for k in ("pdf", "word", "document", "text", "csv", "sheet", "excel")):
        return "file-text"
    return "file"
