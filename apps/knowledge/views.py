"""Django MVT views for Ask AI and Daily Digest pages."""
from __future__ import annotations

from datetime import date

import bleach
import markdown
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from apps.knowledge.models import AskThread, DailyDigest, KnowledgeChunk
from apps.knowledge.services.ai_gateway import get_ai_gateway

ALLOWED_MD_TAGS = [
    "p",
    "br",
    "strong",
    "em",
    "ul",
    "ol",
    "li",
    "h1",
    "h2",
    "h3",
    "h4",
    "code",
    "pre",
    "blockquote",
    "a",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
]
ALLOWED_MD_ATTRS = {"a": ["href", "title", "target", "rel"]}


def _render_safe_markdown(text: str) -> str:
    raw_html = markdown.markdown(text or "", extensions=["tables", "fenced_code"])
    return bleach.clean(raw_html, tags=ALLOWED_MD_TAGS, attributes=ALLOWED_MD_ATTRS, strip=True)


def ask_page(request: HttpRequest) -> HttpResponse:
    gateway = get_ai_gateway()
    ai_status = gateway.get_status()
    chunk_count = KnowledgeChunk.objects.count()
    starter_prompts = [
        "สรุประบบบริหารการจัดเก็บขยะ เทศบาลท่าโพธิ์",
        "มีงานหรือมติอะไรบ้างจากสรุปรายวันล่าสุด",
        "ค้นหาเอกสารสเปกหรือแผนงานที่เกี่ยวข้อง",
    ]
    active_thread = None
    active_turns = []
    thread_id = (request.GET.get("thread") or "").strip()
    if thread_id:
        try:
            active_thread = AskThread.objects.filter(id=thread_id).first()
            if active_thread:
                active_turns = list(active_thread.turns.all())
        except Exception:
            active_thread = None

    return render(
        request,
        "knowledge/ask.html",
        {
            "ai_status": ai_status,
            "chunk_count": chunk_count,
            "starter_prompts": starter_prompts,
            "active_thread": active_thread,
            "active_turns": active_turns,
        },
    )


def digest_page(request: HttpRequest) -> HttpResponse:
    selected_date = (request.GET.get("date") or "").strip()
    selected_source = (request.GET.get("source") or "").strip()

    qs = DailyDigest.objects.all()
    if selected_date:
        try:
            qs = qs.filter(digest_date=date.fromisoformat(selected_date))
        except ValueError:
            selected_date = ""
    if selected_source:
        qs = qs.filter(source=selected_source)

    digests = []
    for d in qs[:30]:
        digests.append(
            {
                "obj": d,
                "html": _render_safe_markdown(d.summary_markdown),
            }
        )

    available_dates = [
        dt.isoformat()
        for dt in DailyDigest.objects.dates("digest_date", "day", order="DESC")[:14]
    ]
    return render(
        request,
        "knowledge/digest.html",
        {
            "digests": digests,
            "selected_date": selected_date,
            "selected_source": selected_source,
            "available_dates": available_dates,
        },
    )
