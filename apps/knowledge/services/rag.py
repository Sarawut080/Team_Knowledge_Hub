"""RAG Question-Answering Engine (Multi-turn + Small-talk Fast Path + Async SSE Generator)."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date

from asgiref.sync import sync_to_async
from django.db.models import Q

from apps.chat.models import ChatMessage
from apps.knowledge.services.ai_gateway import get_ai_gateway
from apps.knowledge.services.search_backend import SearchHit, get_search_backend

NOT_FOUND_MESSAGE = "ยังไม่พบข้อมูลเรื่องนี้ในระบบ"

SMALL_TALK_REPLY = "สวัสดีครับ มีเรื่องงาน เอกสาร หรือข้อมูลในไดร์ฟส่วนไหนให้ช่วยค้นหาไหมครับ"
THANKS_REPLY = "ยินดีครับ หากต้องการค้นหาเอกสารหรือสรุปงานเพิ่มเติม พิมพ์ถามได้เลยครับ"

_GREETING_RE = re.compile(
    r"^(?:สวัสดี(?:ครับ|ค่ะ|จ้า|นะ|ทุกคน)?|หวัดดี(?:ครับ|ค่ะ)?|ดี(?:ครับ|ค่ะ)|ทักทาย|"
    r"hi|hello|hey|good\s*(?:morning|afternoon|evening)|ทดสอบ|test)[\s!?.ๆ]*$",
    re.IGNORECASE,
)
_THANKS_RE = re.compile(
    r"^(?:ขอบคุณ(?:ครับ|ค่ะ|มาก|นะครับ|นะคะ)?|ขอบใจ|โอเค(?:ครับ|ค่ะ)?|รับทราบ(?:ครับ|ค่ะ)?|"
    r"ok|okay|thanks|thank\s*you)[\s!?.ๆ]*$",
    re.IGNORECASE,
)

RAG_SYSTEM_PROMPT = (
    "คุณคือผู้ช่วยข้อมูลกลางของทีม ตอบคำถามเป็นภาษาไทยแบบกระชับ ตรงประเด็น (Verdict-first) "
    "โดยอ้างอิงจาก Context ที่ให้เท่านั้น ห้ามคาดเดาหรือแต่งข้อมูลเอง "
    "ทุกข้อเท็จจริงต้องแนบแหล่งอ้างอิงรูปแบบ [หมายเลข] ที่ตรงกับรายการ Context "
    "หากไม่มีข้อมูลใน Context ให้ตอบตรง ๆ ว่า 'ยังไม่พบข้อมูลเรื่องนี้ในระบบ'"
)


@dataclass
class RAGResponse:
    answer: str
    citations: list[dict]
    provider_used: str
    model: str


def _detect_small_talk(question: str) -> str | None:
    clean = " ".join((question or "").strip().split())
    if not clean or len(clean) > 40:
        return None
    if _GREETING_RE.match(clean):
        return SMALL_TALK_REPLY
    if _THANKS_RE.match(clean):
        return THANKS_REPLY
    return None


def _format_citations(hits: list[SearchHit]) -> list[dict]:
    citations: list[dict] = []
    for idx, hit in enumerate(hits, start=1):
        updated_str = (
            hit.updated_at.strftime("%Y-%m-%d %H:%M")
            if hasattr(hit.updated_at, "strftime")
            else str(hit.updated_at)
        )
        citations.append(
            {
                "index": idx,
                "id": hit.id,
                "source_type": hit.source_type,
                "title": hit.title,
                "source_url": hit.source_url,
                "snippet": hit.content[:260].strip(),
                "updated_at": updated_str,
                "score": hit.score,
            }
        )
    return citations


def _build_messages(
    question: str,
    hits: list[SearchHit],
    history: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    context_blocks = []
    for idx, hit in enumerate(hits, start=1):
        updated = (
            hit.updated_at.strftime("%Y-%m-%d")
            if hasattr(hit.updated_at, "strftime")
            else str(hit.updated_at)
        )
        context_blocks.append(
            f"[{idx}] {hit.title} (ประเภท: {hit.source_type}, อัปเดต: {updated}, URL: {hit.source_url})\n"
            f"{hit.content}"
        )

    messages: list[dict[str, str]] = [{"role": "system", "content": RAG_SYSTEM_PROMPT}]
    if history:
        for turn in history[-4:]:
            role = turn.get("role")
            content = (turn.get("content") or "").strip()
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content[:800]})

    user_prompt = (
        "Context จากฐานข้อมูลองค์กร:\n\n"
        + "\n\n---\n\n".join(context_blocks)
        + f"\n\nคำถามของทีม: {question}"
    )
    messages.append({"role": "user", "content": user_prompt})
    return messages


def _extractive_fallback_answer(hits: list[SearchHit]) -> str:
    lines = ["พบข้อมูลที่เกี่ยวข้องในระบบดังนี้:"]
    for idx, hit in enumerate(hits[:3], start=1):
        snippet = " ".join(hit.content.split())[:220]
        lines.append(f"- **{hit.title}** [{idx}]: {snippet}")
    return "\n".join(lines)


_CHAT_RECAP_CUES = (
    "แชท",
    "คุยอะไร",
    "ข้อความล่าสุด",
    "ห้องแชท",
    "general",
    "announcements",
    "chat",
    "ใครพิมพ์",
    "ส่งอะไร",
)


def _search_live_team_chat(
    question: str,
    *,
    date_from: date | None = None,
    force_recent: bool = False,
    limit: int = 5,
) -> list[SearchHit]:
    """Search live undigested ChatMessages in real time (before 02:00 AM Daily Digest)."""
    qs = ChatMessage.objects.filter(is_digested=False).select_related("channel", "file_asset")
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)

    clean_q = (question or "").strip()
    lower_q = clean_q.lower()
    hits: list[SearchHit] = []
    matched_ids: set = set()

    # 1. Direct keyword / sender / channel match on live messages
    if clean_q:
        tokens = [t for t in re.split(r"\s+", clean_q) if len(t) >= 2][:6]
        q_filter = (
            Q(content__icontains=clean_q)
            | Q(sender_name__icontains=clean_q)
            | Q(channel__name__icontains=clean_q)
            | Q(channel__slug__icontains=clean_q)
        )
        for tok in tokens:
            q_filter |= Q(content__icontains=tok) | Q(sender_name__icontains=tok)

        for msg in qs.filter(q_filter).order_by("-created_at")[:limit]:
            matched_ids.add(msg.id)
            ts = msg.created_at.strftime("%Y-%m-%d %H:%M")
            body = f"[{ts}] {msg.sender_name} ใน #{msg.channel.slug}: {msg.content}"
            if msg.file_asset:
                body += f" (แนบไฟล์: {msg.file_asset.original_name})"
            hits.append(
                SearchHit(
                    id=f"chat-{msg.id}",
                    source_type="chat",
                    ref_id=str(msg.id),
                    title=f"แชททีม #{msg.channel.slug} ({msg.sender_name})",
                    content=body,
                    source_url=f"/chat/{msg.channel.slug}/",
                    updated_at=msg.created_at,
                    score=0.95,
                )
            )

    # 2. Recap / overview transcript when asking about team chat or filtering by chat
    wants_recap = force_recent or any(cue in lower_q for cue in _CHAT_RECAP_CUES)
    if wants_recap:
        recent_msgs = list(qs.order_by("-created_at")[:25])
        if recent_msgs:
            by_channel: dict[str, list[ChatMessage]] = defaultdict(list)
            for msg in reversed(recent_msgs):
                by_channel[msg.channel.slug].append(msg)
            for slug, msgs in by_channel.items():
                lines = []
                for m in msgs:
                    ts = m.created_at.strftime("%H:%M")
                    line = f"[{ts}] {m.sender_name}: {m.content}"
                    if m.file_asset:
                        line += f" (แนบไฟล์: {m.file_asset.original_name})"
                    lines.append(line)
                latest = msgs[-1]
                hits.append(
                    SearchHit(
                        id=f"chat-recap-{slug}",
                        source_type="chat",
                        ref_id=str(latest.channel_id),
                        title=f"ข้อความล่าสุดในห้อง #{slug}",
                        content="\n".join(lines),
                        source_url=f"/chat/{slug}/",
                        updated_at=latest.created_at,
                        score=0.90,
                    )
                )

    return hits[:limit]


def retrieve_hits(
    question: str,
    *,
    source_filter: str | None = None,
    date_from: date | None = None,
    top_k: int = 5,
) -> list[SearchHit]:
    if source_filter == "chat":
        return _search_live_team_chat(
            question,
            date_from=date_from,
            force_recent=True,
            limit=top_k,
        )

    live_chat_hits: list[SearchHit] = []
    if not source_filter:
        live_chat_hits = _search_live_team_chat(
            question,
            date_from=date_from,
            force_recent=False,
            limit=3,
        )

    gateway = get_ai_gateway()
    vectors = gateway.embed_texts([question])
    query_vec = vectors[0] if vectors else None
    backend = get_search_backend()
    raw_hits = backend.hybrid_search(
        query_text=question,
        query_vec=query_vec,
        embedding_model=gateway.embedding_model,
        source_filter=source_filter or None,
        date_from=date_from,
        top_k=top_k * 2,
    )

    combined = sorted(live_chat_hits + raw_hits, key=lambda h: h.score, reverse=True)
    seen_prefixes: set[str] = set()
    unique_hits: list[SearchHit] = []
    for hit in combined:
        key = " ".join(hit.content.split())[:140]
        if key in seen_prefixes:
            continue
        seen_prefixes.add(key)
        unique_hits.append(hit)
        if len(unique_hits) >= top_k:
            break
    return unique_hits


def ask_sync(
    question: str,
    *,
    source_filter: str | None = None,
    date_from: date | None = None,
    top_k: int = 5,
    history: list[dict[str, str]] | None = None,
) -> RAGResponse:
    clean_q = (question or "").strip()
    if not clean_q:
        return RAGResponse(answer=NOT_FOUND_MESSAGE, citations=[], provider_used="none", model="none")

    small_talk = _detect_small_talk(clean_q)
    if small_talk is not None:
        return RAGResponse(
            answer=small_talk,
            citations=[],
            provider_used="small_talk",
            model="assistant",
        )

    hits = retrieve_hits(clean_q, source_filter=source_filter, date_from=date_from, top_k=top_k)
    if not hits:
        return RAGResponse(answer=NOT_FOUND_MESSAGE, citations=[], provider_used="none", model="none")

    citations = _format_citations(hits)
    messages = _build_messages(clean_q, hits, history=history)
    gateway = get_ai_gateway()
    result = gateway.chat_complete(messages, slot="chat")
    answer = result.text or _extractive_fallback_answer(hits)

    return RAGResponse(
        answer=answer,
        citations=citations,
        provider_used=result.provider_used,
        model=result.model,
    )


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def ask_stream_async(
    question: str,
    *,
    source_filter: str | None = None,
    date_from: date | None = None,
    top_k: int = 5,
    history: list[dict[str, str]] | None = None,
    thread_meta: dict | None = None,
    on_complete=None,
) -> AsyncIterator[str]:
    """Async SSE generator safe for Django 5.2 ASGI StreamingHttpResponse."""
    if thread_meta:
        yield _sse("thread", thread_meta)

    clean_q = (question or "").strip()
    if not clean_q:
        yield _sse("meta", {"provider": "none", "model": "none"})
        yield _sse("token", {"text": NOT_FOUND_MESSAGE})
        yield _sse("citations", {"citations": []})
        if on_complete:
            await on_complete(NOT_FOUND_MESSAGE, [], "none", "none")
        yield _sse("done", {"ok": True})
        return

    small_talk = _detect_small_talk(clean_q)
    if small_talk is not None:
        yield _sse("meta", {"provider": "small_talk", "model": "assistant"})
        yield _sse("token", {"text": small_talk})
        yield _sse("citations", {"citations": []})
        if on_complete:
            await on_complete(small_talk, [], "small_talk", "assistant")
        yield _sse("done", {"ok": True})
        return

    hits = await sync_to_async(retrieve_hits)(
        clean_q,
        source_filter=source_filter,
        date_from=date_from,
        top_k=top_k,
    )
    if not hits:
        yield _sse("meta", {"provider": "none", "model": "none"})
        yield _sse("token", {"text": NOT_FOUND_MESSAGE})
        yield _sse("citations", {"citations": []})
        if on_complete:
            await on_complete(NOT_FOUND_MESSAGE, [], "none", "none")
        yield _sse("done", {"ok": True})
        return

    citations = _format_citations(hits)
    messages = _build_messages(clean_q, hits, history=history)
    gateway = get_ai_gateway()

    provider_used = "none"
    model_used = "none"
    chunks_out: list[str] = []

    async for evt, val in gateway.stream_chat_complete(messages):
        if evt == "meta":
            provider_used, _, model_used = val.partition(":")
            yield _sse("meta", {"provider": provider_used, "model": model_used})
        elif evt == "token":
            chunks_out.append(val)
            yield _sse("token", {"text": val})

    if not chunks_out:
        fallback_text = _extractive_fallback_answer(hits)
        chunks_out.append(fallback_text)
        yield _sse("token", {"text": fallback_text})

    full_answer = "".join(chunks_out)
    yield _sse("citations", {"citations": citations})
    if on_complete:
        await on_complete(full_answer, citations, provider_used, model_used)
    yield _sse("done", {"ok": True})
