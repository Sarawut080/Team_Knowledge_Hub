"""RAG Question-Answering Engine (Sync for LINE/JSON + Async SSE Generator for ASGI)."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date

from asgiref.sync import sync_to_async

from apps.knowledge.services.ai_gateway import get_ai_gateway
from apps.knowledge.services.search_backend import SearchHit, get_search_backend

NOT_FOUND_MESSAGE = "ยังไม่พบข้อมูลเรื่องนี้ในระบบ"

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


def _build_messages(question: str, hits: list[SearchHit]) -> list[dict[str, str]]:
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
    user_prompt = (
        "Context จากฐานข้อมูลองค์กร:\n\n"
        + "\n\n---\n\n".join(context_blocks)
        + f"\n\nคำถามของทีม: {question}"
    )
    return [
        {"role": "system", "content": RAG_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def _extractive_fallback_answer(hits: list[SearchHit]) -> str:
    lines = ["พบข้อมูลที่เกี่ยวข้องในระบบดังนี้:"]
    for idx, hit in enumerate(hits[:3], start=1):
        snippet = " ".join(hit.content.split())[:220]
        lines.append(f"- **{hit.title}** [{idx}]: {snippet}")
    return "\n".join(lines)


def retrieve_hits(
    question: str,
    *,
    source_filter: str | None = None,
    date_from: date | None = None,
    top_k: int = 5,
) -> list[SearchHit]:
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
    # Deduplicate near-identical snippets (e.g., V4 vs V5 copies) to keep local prompts fast
    seen_prefixes: set[str] = set()
    unique_hits: list[SearchHit] = []
    for hit in raw_hits:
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
) -> RAGResponse:
    clean_q = (question or "").strip()
    if not clean_q:
        return RAGResponse(
            answer=NOT_FOUND_MESSAGE,
            citations=[],
            provider_used="none",
            model="none",
        )

    hits = retrieve_hits(clean_q, source_filter=source_filter, date_from=date_from, top_k=top_k)
    if not hits:
        return RAGResponse(
            answer=NOT_FOUND_MESSAGE,
            citations=[],
            provider_used="none",
            model="none",
        )

    citations = _format_citations(hits)
    messages = _build_messages(clean_q, hits)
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
) -> AsyncIterator[str]:
    """Async SSE generator safe for Django 5.2 ASGI StreamingHttpResponse."""
    clean_q = (question or "").strip()
    if not clean_q:
        yield _sse("meta", {"provider": "none", "model": "none"})
        yield _sse("token", {"text": NOT_FOUND_MESSAGE})
        yield _sse("citations", {"citations": []})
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
        yield _sse("done", {"ok": True})
        return

    citations = _format_citations(hits)
    messages = _build_messages(clean_q, hits)
    gateway = get_ai_gateway()

    emitted_tokens = False
    async for evt, val in gateway.stream_chat_complete(messages):
        if evt == "meta":
            provider, _, model = val.partition(":")
            yield _sse("meta", {"provider": provider, "model": model})
        elif evt == "token":
            emitted_tokens = True
            yield _sse("token", {"text": val})

    if not emitted_tokens:
        yield _sse("token", {"text": _extractive_fallback_answer(hits)})

    yield _sse("citations", {"citations": citations})
    yield _sse("done", {"ok": True})
