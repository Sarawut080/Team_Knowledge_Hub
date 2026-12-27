"""API views for RAG Ask (Async SSE Streaming + JSON) and Daily Digests."""
from __future__ import annotations

import json
from datetime import date

from asgiref.sync import sync_to_async
from django.http import HttpRequest, JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from apps.knowledge.models import DailyDigest
from apps.knowledge.services.rag import ask_stream_async, ask_sync


@csrf_exempt
@require_POST
async def rag_ask_api(request: HttpRequest):
    """POST /api/rag/ask/ — supports SSE streaming (async generator for ASGI) and JSON."""
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body"}, status=400)

    question = (body.get("question") or "").strip()
    if not question:
        return JsonResponse({"error": "กรุณาระบุคำถาม"}, status=400)

    source_filter = (body.get("source_filter") or "").strip() or None
    date_from_raw = (body.get("date_from") or "").strip()
    date_from = None
    if date_from_raw:
        try:
            date_from = date.fromisoformat(date_from_raw)
        except ValueError:
            return JsonResponse({"error": "รูปแบบวันที่ต้องเป็น YYYY-MM-DD"}, status=400)

    stream = body.get("stream", True)
    if stream:
        resp = StreamingHttpResponse(
            ask_stream_async(question, source_filter=source_filter, date_from=date_from),
            content_type="text/event-stream; charset=utf-8",
        )
        resp["Cache-Control"] = "no-cache"
        resp["X-Accel-Buffering"] = "no"
        return resp

    result = await sync_to_async(ask_sync)(
        question,
        source_filter=source_filter,
        date_from=date_from,
    )
    return JsonResponse(
        {
            "answer": result.answer,
            "citations": result.citations,
            "provider_used": result.provider_used,
            "model": result.model,
        }
    )


@require_GET
def digests_api(request: HttpRequest) -> JsonResponse:
    """GET /api/digests/?date=YYYY-MM-DD&source="""
    qs = DailyDigest.objects.all()
    date_raw = (request.GET.get("date") or "").strip()
    source = (request.GET.get("source") or "").strip()

    if date_raw:
        try:
            qs = qs.filter(digest_date=date.fromisoformat(date_raw))
        except ValueError:
            return JsonResponse({"error": "รูปแบบวันที่ต้องเป็น YYYY-MM-DD"}, status=400)
    if source:
        qs = qs.filter(source=source)

    data = [
        {
            "id": str(d.id),
            "digest_date": d.digest_date.isoformat(),
            "source": d.source,
            "scope_name": d.scope_name,
            "summary_markdown": d.summary_markdown,
            "action_items": d.action_items,
            "created_at": d.created_at.isoformat(),
        }
        for d in qs[:50]
    ]
    return JsonResponse(data, safe=False)
