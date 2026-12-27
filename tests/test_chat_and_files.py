"""Tests for Team Chat, Any-File-Type Upload, SHA-256 Deduplication, Path Traversal & Stored XSS."""
from __future__ import annotations

import pymupdf
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.chat.models import Channel, FileAsset
from apps.knowledge.models import KnowledgeChunk

pytestmark = pytest.mark.django_db


def _make_sample_pdf_bytes(text: str = "Team Knowledge Hub PDF Spec 2026") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_channel_and_message_lifecycle(client, api_headers):
    resp = client.post(
        "/api/chat/channels/",
        data={"name": "project-alpha", "description": "ห้องงาน Alpha"},
        content_type="application/json",
        **api_headers,
    )
    assert resp.status_code == 201
    slug = resp.json()["slug"]

    msg_resp = client.post(
        f"/api/chat/channels/{slug}/messages/",
        data={"sender_name": "ต้น", "content": "อัปเดตสเปกเรียบร้อยแล้ว"},
        **api_headers,
    )
    assert msg_resp.status_code == 201
    assert msg_resp.json()["sender_name"] == "ต้น"

    list_resp = client.get(f"/api/chat/channels/{slug}/messages/", **api_headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()["results"]) == 1


@pytest.mark.parametrize(
    ("filename", "content", "content_type", "expected_disposition", "expected_status"),
    [
        ("report.pdf", _make_sample_pdf_bytes(), "application/pdf", "inline", "indexed"),
        ("photo.png", b"\x89PNG\r\n\x1a\nfake", "image/png", "inline", "skipped"),
        ("notes.txt", "สรุปงานประจำสัปดาห์ ทีมเดฟ".encode(), "text/plain", "attachment", "indexed"),
        ("xss.html", b"<script>alert(1)</script>", "text/html", "attachment", "indexed"),
        ("vector.svg", b"<svg onload=alert(1)></svg>", "image/svg+xml", "attachment", "skipped"),
        ("archive.zip", b"PK\x03\x04fakezip", "application/zip", "attachment", "skipped"),
        ("plan.dwg", b"AC1027binarycad", "application/octet-stream", "attachment", "skipped"),
        ("README", b"no extension file content", "application/octet-stream", "attachment", "skipped"),
    ],
)
def test_any_file_type_upload_and_xss_headers(
    client,
    api_headers,
    filename,
    content,
    content_type,
    expected_disposition,
    expected_status,
):
    channel = Channel.objects.create(name="general", slug="general")
    upload = SimpleUploadedFile(filename, content, content_type=content_type)

    resp = client.post(
        f"/api/chat/channels/{channel.slug}/messages/",
        data={"sender_name": "มายด์", "content": f"ส่งไฟล์ {filename}", "file": upload},
        **api_headers,
    )
    assert resp.status_code == 201
    file_info = resp.json()["file"]
    assert file_info is not None

    asset = FileAsset.objects.get(id=file_info["id"])
    assert asset.extracted_status == expected_status
    # Every uploaded file (including binary/skipped) must be discoverable in KnowledgeChunk
    assert KnowledgeChunk.objects.filter(
        source_type=KnowledgeChunk.SourceType.FILE,
        ref_id=asset.id,
    ).exists()

    # Download & verify Stored XSS protection headers
    dl = client.get(asset.download_url, **api_headers)
    assert dl.status_code == 200
    assert dl["X-Content-Type-Options"] == "nosniff"
    assert expected_disposition in dl["Content-Disposition"]
    dl.close()


def test_sha256_deduplication_reuses_stored_path(client, api_headers):
    channel = Channel.objects.create(name="files", slug="files")
    payload = "เนื้อหาเอกสารชุดเดียวกันสำหรับทดสอบ SHA-256".encode()

    r1 = client.post(
        f"/api/chat/channels/{channel.slug}/messages/",
        data={
            "sender_name": "A",
            "content": "ครั้งที่ 1",
            "file": SimpleUploadedFile("spec_v1.txt", payload, content_type="text/plain"),
        },
        **api_headers,
    )
    r2 = client.post(
        f"/api/chat/channels/{channel.slug}/messages/",
        data={
            "sender_name": "B",
            "content": "ครั้งที่ 2",
            "file": SimpleUploadedFile("spec_copy.txt", payload, content_type="text/plain"),
        },
        **api_headers,
    )
    assert r1.status_code == 201 and r2.status_code == 201
    a1 = FileAsset.objects.get(id=r1.json()["file"]["id"])
    a2 = FileAsset.objects.get(id=r2.json()["file"]["id"])
    assert a1.sha256_hash == a2.sha256_hash
    assert a1.stored_path == a2.stored_path
    assert a2.extracted_status == FileAsset.ExtractedStatus.SKIPPED


def test_path_traversal_blocked_on_upload_and_download(client, api_headers):
    channel = Channel.objects.create(name="sec", slug="sec")
    evil_upload = SimpleUploadedFile("../../evil.txt", b"hello", content_type="text/plain")
    resp = client.post(
        f"/api/chat/channels/{channel.slug}/messages/",
        data={"sender_name": "Tester", "content": "check", "file": evil_upload},
        **api_headers,
    )
    assert resp.status_code == 201
    asset = FileAsset.objects.get(id=resp.json()["file"]["id"])
    assert ".." not in asset.stored_path
    assert ".." not in asset.original_name

    # Simulate tampered DB stored_path attempting path traversal
    asset.stored_path = "../../../Windows/win.ini"
    asset.save(update_fields=["stored_path"])
    dl = client.get(asset.download_url, **api_headers)
    assert dl.status_code == 403
