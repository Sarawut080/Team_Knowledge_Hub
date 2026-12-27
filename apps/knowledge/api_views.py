"""API views for Multi-turn RAG Ask (SSE Streaming + File Attach + Threads) and Daily Digests."""
from __future__ import annotations

import json
from datetime import date

from asgiref.sync import sync_to_async
from django.http import HttpRequest, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.chat.models import FileAsset
from apps.chat.services.storage import save_uploaded_file
from apps.knowledge.models import AskThread, AskTurn, DailyDigest
from apps.knowledge.services.extractors import index_file_asset
from apps.knowledge.services.rag import ask_stream_async, ask_sync


def _prepare_thread_and_turn(
    *,
    thread_id: str | None,
    question: str,
    sender_name: str,
    uploaded_file=None,
) -> tuple[AskThread, list[dict[str, str]], str]:
    """Create or load AskThread, optionally index an attached file, and persist the user turn."""
    attached_note = ""
    if uploaded_file is not None:
        asset, is_dup = save_uploaded_file(
            uploaded_file,
            source=FileAsset.Source.CHAT,
            uploaded_by_name=sender_name or "สมาชิกทีม",
        )
        if not is_dup:
            index_file_asset(asset)
        attached_note = f" (แนบไฟล์: {asset.original_name})"

    thread = None
    if thread_id:
        thread = AskThread.objects.filter(id=thread_id).first()

    if thread is None:
        title_src = (question or attached_note.strip() or "แชท AI ใหม่")[:80]
        thread = AskThread.objects.create(
            title=title_src,
            owner_name=(sender_name or "สมาชิกทีม")[:120],
        )

    history = [
        {"role": t.role, "content": t.content}
        for t in thread.turns.order_by("created_at")
    ]

    effective_question = question or f"สรุปเนื้อหาจากไฟล์{attached_note}"
    AskTurn.objects.create(
        thread=thread,
        role=AskTurn.Role.USER,
        content=f"{question}{attached_note}".strip() or effective_question,
    )
    thread.save(update_fields=["updated_at"])
    return thread, history, effective_question


def _save_assistant_turn(
    thread_id,
    answer: str,
    citations: list[dict],
    provider_used: str,
    model_name: str,
) -> None:
    thread = AskThread.objects.filter(id=thread_id).first()
    if not thread:
        return
    AskTurn.objects.create(
        thread=thread,
        role=AskTurn.Role.ASSISTANT,
        content=answer,
        citations=citations,
        provider_used=provider_used[:40],
        model_name=model_name[:120],
    )
    thread.save(update_fields=["updated_at"])


@csrf_exempt
@require_POST
async def rag_ask_api(request: HttpRequest):
    """POST /api/rag/ask/ — supports JSON or Multipart (with file attach), SSE streaming, and threads."""
    content_type = (request.content_type or "").lower()
    uploaded_file = None

    if "multipart/form-data" in content_type:
        question = (request.POST.get("question") or "").strip()
        source_filter = (request.POST.get("source_filter") or "").strip() or None
        date_from_raw = (request.POST.get("date_from") or "").strip()
        thread_id = (request.POST.get("thread_id") or "").strip() or None
        sender_name = (request.POST.get("sender_name") or "สมาชิกทีม").strip()
        stream = (request.POST.get("stream") or "true").lower() != "false"
        uploaded_file = request.FILES.get("file")
    else:
        try:
            body = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON body"}, status=400)
        question = (body.get("question") or "").strip()
        source_filter = (body.get("source_filter") or "").strip() or None
        date_from_raw = (body.get("date_from") or "").strip()
        thread_id = (body.get("thread_id") or "").strip() or None
        sender_name = (body.get("sender_name") or "สมาชิกทีม").strip()
        stream = bool(body.get("stream", True))

    if not question and uploaded_file is None:
        return JsonResponse({"error": "กรุณาระบุคำถาม"}, status=400)

    date_from = None
    if date_from_raw:
        try:
            date_from = date.fromisoformat(date_from_raw)
        except ValueError:
            return JsonResponse({"error": "รูปแบบวันที่ต้องเป็น YYYY-MM-DD"}, status=400)

    thread, history, effective_q = await sync_to_async(_prepare_thread_and_turn)(
        thread_id=thread_id,
        question=question,
        sender_name=sender_name,
        uploaded_file=uploaded_file,
    )
    thread_meta = {"thread_id": str(thread.id), "title": thread.title}

    async def _on_complete(answer, citations, provider, model):
        await sync_to_async(_save_assistant_turn)(thread.id, answer, citations, provider, model)

    if stream:
        resp = StreamingHttpResponse(
            ask_stream_async(
                effective_q,
                source_filter=source_filter,
                date_from=date_from,
                history=history,
                thread_meta=thread_meta,
                on_complete=_on_complete,
            ),
            content_type="text/event-stream; charset=utf-8",
        )
        resp["Cache-Control"] = "no-cache"
        resp["X-Accel-Buffering"] = "no"
        return resp

    result = await sync_to_async(ask_sync)(
        effective_q,
        source_filter=source_filter,
        date_from=date_from,
        history=history,
    )
    await _on_complete(result.answer, result.citations, result.provider_used, result.model)
    return JsonResponse(
        {
            "thread_id": str(thread.id),
            "title": thread.title,
            "answer": result.answer,
            "citations": result.citations,
            "provider_used": result.provider_used,
            "model": result.model,
        }
    )


@require_GET
def ask_threads_api(request: HttpRequest) -> JsonResponse:
    """GET /api/rag/threads/ — list recent Ask AI threads."""
    threads = [
        {
            "id": str(t.id),
            "title": t.title,
            "owner_name": t.owner_name,
            "updated_at": t.updated_at.isoformat(),
        }
        for t in AskThread.objects.all()[:20]
    ]
    return JsonResponse(threads, safe=False)


@csrf_exempt
@require_http_methods(["GET", "DELETE"])
def ask_thread_detail_api(request: HttpRequest, thread_id) -> JsonResponse:
    """GET or DELETE /api/rag/threads/<uuid>/"""
    thread = get_object_or_404(AskThread, id=thread_id)
    if request.method == "DELETE":
        thread.delete()
        return JsonResponse({"ok": True})

    turns = [
        {
            "id": str(turn.id),
            "role": turn.role,
            "content": turn.content,
            "citations": turn.citations,
            "provider_used": turn.provider_used,
            "model_name": turn.model_name,
            "created_at": turn.created_at.isoformat(),
        }
        for turn in thread.turns.all()
    ]
    return JsonResponse(
        {
            "id": str(thread.id),
            "title": thread.title,
            "turns": turns,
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
