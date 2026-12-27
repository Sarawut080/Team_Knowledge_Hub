"""Nightly Daily Digest builder: summarizes undigested chat & external events into Markdown + RAG."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date

from django.utils import timezone

from apps.chat.models import ChatMessage
from apps.connectors.models import ExternalRawEvent
from apps.knowledge.models import DailyDigest, KnowledgeChunk
from apps.knowledge.services.ai_gateway import get_ai_gateway
from apps.knowledge.services.chunker import chunk_text

DIGEST_SYSTEM_PROMPT = (
    "อ่านประวัติแชทและกิจกรรมงานของวันนี้ แล้วคัดกรองเฉพาะสาระสำคัญทางงาน "
    "ตัดข้อความทักทาย/สติ๊กเกอร์/รับทราบออก ตอบเป็น JSON 2 ฟิลด์เท่านั้น:\n"
    '{"summary_markdown": "Markdown 4 หัวข้อ: (1) สรุปประเด็นสำคัญ (2) มติที่ตกลงกัน '
    '(3) งานที่มอบหมายและผู้รับผิดชอบ (4) ปัญหา/ลิงก์/ไฟล์สำคัญ", '
    '"action_items": [{"task": "...", "owner": "..."}]}'
)


def _rule_based_digest(scope_name: str, lines: list[str]) -> tuple[str, list[dict]]:
    bullet_lines = [f"- {line[:180]}" for line in lines[:12]]
    summary = (
        f"### สรุปประเด็นสำคัญ ({scope_name})\n"
        + "\n".join(bullet_lines)
        + "\n\n### มติที่ตกลงกัน\n- ยังไม่มีมติที่ระบุชัดเจน\n\n"
        + "### งานที่มอบหมาย\n- ตรวจสอบรายละเอียดจากข้อความด้านบน\n\n"
        + "### ปัญหาและไฟล์สำคัญ\n- อ้างอิงไฟล์แนบในห้องแชท"
    )
    return summary, []


def _summarize_lines(scope_name: str, lines: list[str]) -> tuple[str, list[dict]]:
    gateway = get_ai_gateway()
    transcript = "\n".join(lines)[:12000]
    res = gateway.chat_complete(
        [
            {"role": "system", "content": DIGEST_SYSTEM_PROMPT},
            {"role": "user", "content": f"ห้อง/แหล่งข้อมูล: {scope_name}\n\n{transcript}"},
        ],
        temperature=0.2,
        slot="digest",
    )
    if res.text:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", res.text.strip(), flags=re.DOTALL)
        try:
            parsed = json.loads(cleaned)
            summary = str(parsed.get("summary_markdown") or "").strip()
            actions = parsed.get("action_items")
            if summary:
                return summary, actions if isinstance(actions, list) else []
        except json.JSONDecodeError:
            return res.text, []
    return _rule_based_digest(scope_name, lines)


def build_daily_digests(target_date: date | None = None, *, dry_run: bool = False) -> list[DailyDigest]:
    """Summarize all undigested ChatMessages & ExternalRawEvents grouped by (source, scope)."""
    digest_date = target_date or timezone.localdate()
    grouped_lines: dict[tuple[str, str], list[str]] = defaultdict(list)
    chat_ids_by_group: dict[tuple[str, str], list] = defaultdict(list)
    ext_ids_by_group: dict[tuple[str, str], list] = defaultdict(list)

    for msg in (
        ChatMessage.objects.filter(is_digested=False)
        .select_related("channel", "file_asset")
        .order_by("created_at")
    ):
        key = ("web_chat", f"#{msg.channel.slug}")
        entry = f"[{msg.created_at.strftime('%H:%M')}] {msg.sender_name}: {msg.content}"
        if msg.file_asset:
            entry += f" (แนบไฟล์: {msg.file_asset.original_name})"
        grouped_lines[key].append(entry.strip())
        chat_ids_by_group[key].append(msg.id)

    for ev in ExternalRawEvent.objects.filter(is_digested=False).order_by("event_time"):
        key = (ev.source, ev.scope_name)
        entry = f"[{ev.event_time.strftime('%H:%M')}] {ev.author_name}: {ev.content}"
        grouped_lines[key].append(entry.strip())
        ext_ids_by_group[key].append(ev.id)

    if dry_run or not grouped_lines:
        return []

    gateway = get_ai_gateway()
    created: list[DailyDigest] = []

    for (source, scope_name), lines in grouped_lines.items():
        summary_md, action_items = _summarize_lines(scope_name, lines)
        digest, _ = DailyDigest.objects.update_or_create(
            digest_date=digest_date,
            source=source,
            scope_name=scope_name,
            defaults={
                "summary_markdown": summary_md,
                "action_items": action_items,
            },
        )
        created.append(digest)

        # Index digest into KnowledgeChunk
        KnowledgeChunk.objects.filter(
            source_type=KnowledgeChunk.SourceType.DIGEST,
            ref_id=digest.id,
        ).delete()
        pieces = chunk_text(summary_md)
        vectors = gateway.embed_texts(pieces)
        KnowledgeChunk.objects.bulk_create(
            [
                KnowledgeChunk(
                    source_type=KnowledgeChunk.SourceType.DIGEST,
                    ref_id=digest.id,
                    title=f"สรุปรายวัน {digest_date.isoformat()} — {scope_name}",
                    content=piece,
                    source_url=f"/digest/?date={digest_date.isoformat()}&source={source}",
                    embedding_model=gateway.embedding_model,
                    embedding_json=vec,
                )
                for piece, vec in zip(pieces, vectors, strict=True)
            ]
        )

        if chat_ids_by_group[(source, scope_name)]:
            ChatMessage.objects.filter(id__in=chat_ids_by_group[(source, scope_name)]).update(
                is_digested=True
            )
        if ext_ids_by_group[(source, scope_name)]:
            ExternalRawEvent.objects.filter(id__in=ext_ids_by_group[(source, scope_name)]).update(
                is_digested=True
            )

    return created
