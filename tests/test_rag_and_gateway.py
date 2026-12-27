"""Tests for Thai Hybrid Search (<%), model isolation, AI Gateway fallback, SSE & Daily Digest."""
from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

import httpx
import pytest
from django.core.management import call_command

from apps.chat.models import Channel, ChatMessage, FileAsset
from apps.knowledge.models import DailyDigest, KnowledgeChunk
from apps.knowledge.services.ai_gateway import AIGateway, deterministic_hash_embedding
from apps.knowledge.services.rag import NOT_FOUND_MESSAGE, ask_sync

pytestmark = pytest.mark.django_db


def test_thai_hybrid_search_and_embedding_model_isolation():
    target_model = "gemini-embedding-001"
    other_model = "old-model-v0"

    thai_text = (
        "รายงานสรุปการประชุมคณะทำงานระบบแผนที่ภาษีสามมิติประจำเดือนธันวาคม "
        "มติให้ปรับปรุงระบบสำรวจภาคสนามและเชื่อมฐานข้อมูลกลางของเทศบาลตำบลท่าโพธิ์ภายในสัปดาห์หน้า "
        + ("รายละเอียดเพิ่มเติมเกี่ยวกับการตรวจสอบแปลงที่ดินและสิ่งปลูกสร้าง " * 8)
    )
    chunk_ok = KnowledgeChunk.objects.create(
        source_type=KnowledgeChunk.SourceType.FILE,
        ref_id=uuid.uuid4(),
        title="สรุปประชุมแผนที่ภาษี.pdf",
        content=thai_text,
        source_url="/api/files/1111/",
        embedding_model=target_model,
        embedding_json=deterministic_hash_embedding(thai_text),
    )
    # Chunk with different embedding_model must NEVER leak into search results
    KnowledgeChunk.objects.create(
        source_type=KnowledgeChunk.SourceType.FILE,
        ref_id=uuid.uuid4(),
        title="ข้อมูลโมเดลเก่า",
        content="แผนที่ภาษีสามมิติ ท่าโพธิ์",
        source_url="/api/files/2222/",
        embedding_model=other_model,
        embedding_json=deterministic_hash_embedding("แผนที่ภาษีสามมิติ ท่าโพธิ์"),
    )

    res = ask_sync("แผนที่ภาษีสามมิติ ท่าโพธิ์")
    assert res.citations
    returned_ids = {c["id"] for c in res.citations}
    assert str(chunk_ok.id) in returned_ids
    assert len(returned_ids) == 1


def test_rag_empty_context_returns_honest_not_found():
    res = ask_sync("คำถามที่ไม่มีข้อมูลในระบบเลย xyz987654")
    assert res.answer == NOT_FOUND_MESSAGE
    assert res.citations == []


def test_ai_gateway_local_timeout_auto_fallback_to_cloud():
    gateway = AIGateway(
        config={
            "CHAT_PRIMARY_BASE_URL": "http://192.168.1.50:18434/v1",
            "CHAT_PRIMARY_API_KEY": "local-no-key",
            "CHAT_PRIMARY_MODEL": "Qwen3.6-35B",
            "CHAT_FALLBACK_BASE_URL": "https://generativelanguage.googleapis.com/v1beta/openai/",
            "CHAT_FALLBACK_API_KEY": "fake-cloud-key",
            "CHAT_FALLBACK_MODEL": "gemini-2.5-flash",
            "LOCAL_CONNECT_TIMEOUT": 0.5,
        }
    )

    cloud_resp = MagicMock()
    cloud_resp.choices = [MagicMock(message=MagicMock(content="คำตอบจาก Cloud Fallback [1]"))]

    def fake_make_client(base_url, api_key, *, is_local):
        mock_client = MagicMock()
        if is_local:
            mock_client.chat.completions.create.side_effect = httpx.ConnectTimeout("local offline")
        else:
            mock_client.chat.completions.create.return_value = cloud_resp
        return mock_client

    with patch.object(gateway, "_make_sync_client", side_effect=fake_make_client):
        result = gateway.chat_complete([{"role": "user", "content": "สวัสดี"}])

    assert result.provider_used == "cloud_fallback"
    assert result.model == "gemini-2.5-flash"
    assert "Cloud Fallback" in result.text


def test_rag_ask_api_sse_stream_and_json(client, api_headers):
    KnowledgeChunk.objects.create(
        source_type=KnowledgeChunk.SourceType.CLICKUP,
        ref_id=uuid.uuid4(),
        title="ClickUp: Deploy v2",
        content="กำหนดเปิดใช้งานระบบ Deploy v2 วันที่ 30 ธันวาคม 2026",
        source_url="https://app.clickup.com/t/abc",
        embedding_model="gemini-embedding-001",
        embedding_json=deterministic_hash_embedding("กำหนดเปิดใช้งานระบบ Deploy v2"),
    )

    resp_json = client.post(
        "/api/rag/ask/",
        data={"question": "Deploy v2", "stream": False},
        content_type="application/json",
        **api_headers,
    )
    assert resp_json.status_code == 200
    body = resp_json.json()
    assert len(body["citations"]) >= 1

    resp_sse = client.post(
        "/api/rag/ask/",
        data={"question": "Deploy v2", "stream": True},
        content_type="application/json",
        **api_headers,
    )
    assert resp_sse.status_code == 200
    assert "text/event-stream" in resp_sse["Content-Type"]


def test_build_daily_digest_and_process_pending_files(tmp_path):
    ch = Channel.objects.create(name="general", slug="general")
    ChatMessage.objects.create(channel=ch, sender_name="ต้น", content="สรุปให้ส่งงานวันศุกร์นี้")

    call_command("build_daily_digest")
    assert DailyDigest.objects.count() == 1
    assert ChatMessage.objects.filter(is_digested=False).count() == 0
    assert KnowledgeChunk.objects.filter(source_type=KnowledgeChunk.SourceType.DIGEST).exists()

    # Pending file recovery command
    rel = "chat/2026/12/pending-test.txt"
    full = tmp_path / "team-hub-files" / rel
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text("เอกสารค้างประมวลผลหลังรีสตาร์ท", encoding="utf-8")
    asset = FileAsset.objects.create(
        source=FileAsset.Source.CHAT,
        channel=ch,
        original_name="pending.txt",
        stored_path=rel,
        mime_type="text/plain",
        size_bytes=50,
        uploaded_by_name="ต้น",
        sha256_hash="a" * 64,
        extracted_status=FileAsset.ExtractedStatus.PENDING,
    )

    call_command("process_pending_files")
    asset.refresh_from_db()
    assert asset.extracted_status == FileAsset.ExtractedStatus.INDEXED


def test_greeting_skips_citations():
    KnowledgeChunk.objects.create(
        source_type=KnowledgeChunk.SourceType.FILE,
        ref_id=uuid.uuid4(),
        title="ใบเสนอราคา.pdf",
        content="รายละเอียดใบเสนอราคาอุปกรณ์อิเล็กทรอนิกส์",
        source_url="/api/files/9999/",
        embedding_model="gemini-embedding-001",
        embedding_json=deterministic_hash_embedding("รายละเอียดใบเสนอราคา"),
    )
    res = ask_sync("สวัสดี")
    assert res.provider_used == "small_talk"
    assert res.citations == []
    assert "สวัสดี" in res.answer


def test_ask_thread_persistence_and_crud(client, api_headers):
    from apps.knowledge.models import AskThread

    r1 = client.post(
        "/api/rag/ask/",
        data={"question": "สวัสดีครับ", "stream": False, "sender_name": "ต้น"},
        content_type="application/json",
        **api_headers,
    )
    assert r1.status_code == 200
    data1 = r1.json()
    thread_id = data1["thread_id"]
    assert data1["citations"] == []

    # Follow-up in same thread
    r2 = client.post(
        "/api/rag/ask/",
        data={"question": "ขอบคุณครับ", "thread_id": thread_id, "stream": False},
        content_type="application/json",
        **api_headers,
    )
    assert r2.status_code == 200
    assert r2.json()["thread_id"] == thread_id

    list_resp = client.get("/api/rag/threads/", **api_headers)
    assert list_resp.status_code == 200
    assert any(t["id"] == thread_id for t in list_resp.json())

    detail = client.get(f"/api/rag/threads/{thread_id}/", **api_headers)
    assert detail.status_code == 200
    assert len(detail.json()["turns"]) == 4

    del_resp = client.delete(f"/api/rag/threads/{thread_id}/", **api_headers)
    assert del_resp.status_code == 200
    assert not AskThread.objects.filter(id=thread_id).exists()


def test_extract_xlsx_drops_empty_columns(tmp_path):
    import openpyxl

    from apps.knowledge.services.extractors import extract_text_from_file

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Budget"
    ws.append(["รายการ", None, None, "งบประมาณ", None, None, None])
    ws.append(["ระบบขยะ", None, None, "150000", None, None, None])
    xlsx_path = tmp_path / "budget.xlsx"
    wb.save(xlsx_path)

    text, status = extract_text_from_file(xlsx_path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "budget.xlsx")
    assert status == "indexed"
    assert text is not None
    assert "||||" not in text
    assert "| รายการ | งบประมาณ |" in text


def test_rag_searches_live_undigested_team_chat():
    ch = Channel.objects.create(name="general", slug="general")
    ChatMessage.objects.create(channel=ch, sender_name="TLE", content="กาเหว่า", is_digested=False)

    # Direct keyword search hits live team chat immediately
    res_kw = ask_sync("กาเหว่า")
    assert res_kw.citations
    assert res_kw.citations[0]["source_url"] == "/chat/general/"
    assert "กาเหว่า" in res_kw.citations[0]["snippet"]

    # Overview question about team chat includes recent transcript
    res_recap = ask_sync("ในแชททีมคุยอะไรกันวันนี้")
    assert any(c["source_url"] == "/chat/general/" for c in res_recap.citations)

    # Explicit source_filter="chat" returns only live chat citations
    res_filter = ask_sync("มีอะไรบ้าง", source_filter="chat")
    assert res_filter.citations
    assert all(c["source_type"] == "chat" for c in res_filter.citations)
