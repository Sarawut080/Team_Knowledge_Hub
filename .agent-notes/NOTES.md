# Agent Notes — Team Knowledge Hub

> Shared working memory for Orchestrator, Worker, and Advisor (`dev-workflow`). Never store passwords, API keys, or secrets in this file.

## Architecture Decisions (Locked 2026-12-27)
- **Web Stack:** Django 5.2 Full-Stack (MVT + HTMX + Tailwind CSS + Lucide Icons Zero Emoji + DRF `/api/*` + Django Channels `InMemoryChannelLayer` + `uvicorn --workers 1`).
- **Database:** Local PostgreSQL 17 (`127.0.0.1:5433`, DB `team_hub`) with `pgcrypto` + `pg_trgm` enabled. Dual-mode `SearchBackend`:
  - `USE_PGVECTOR=True`: `pgvector(1024)` + HNSW + `content <% %s` (`word_similarity`) + `to_tsvector` + `WHERE embedding_model = %s` RRF.
  - `USE_PGVECTOR=False` (default before Windows `pgvector` DLL build): PG17 `pg_trgm` `<%` + `icontains` + pure-Python cosine similarity over `embedding_json` with identical RRF scoring.
- **File Storage (`D:\team-hub-files\`):**
  - Accepts **any file type** (no restrictive extension blocklist; max size configurable via `MAX_UPLOAD_FILE_BYTES`, default 100 MB).
  - Path Traversal Guard: stores strictly as `<source>/YYYY/MM/<uuid>.<safe_ext>` (`bin` fallback) and checks `is_relative_to(MEDIA_ROOT.resolve())`.
  - Stored XSS Guard: always sets `X-Content-Type-Options: nosniff`; `inline` ONLY for `application/pdf`, `image/png`, `image/jpeg`, `image/webp`; all other MIME types forced to `attachment`.
  - SHA-256 deduplication; binary/unextractable files marked `skipped` + indexed with a searchable metadata `KnowledgeChunk` so AI Ask can discover and link to them.
- **UI/UX Standards (Advisor-Verified):** NN/g 10 Heuristics + AI Chat Citations + Concise Microcopy + W3C WCAG 2.1 AA + Lucide Icons (Zero Emoji, zero dev jargon in UI).
- **Ops Fixes from Advisor:**
  - `postgresql.conf` RAM 8GB tuning: `shared_buffers=256MB`, `max_connections=25`, `work_mem=8MB`, `maintenance_work_mem=64MB`.
  - Cloudflare Tunnel `--protocol http2` + `SECURE_PROXY_SSL_HEADER` + `Referrer-Policy: same-origin` + `CSRF_TRUSTED_ORIGINS`.
  - WebSocket ticket via `TimestampSigner(max_age=30)` + single-use nonce.
  - Recovery command `manage.py process_pending_files` for interrupted background extraction.

## Progress Log
- [x] Phase 0: Advisor audit + Context7 verification (`/django/django`, `/django/channels`, `/pgvector/pgvector-python`, `/encode/django-rest-framework`, `/bigskysoftware/htmx`)
- [x] Step 1: Bootstrap workspace, venv (Python 3.12 + `uv`), PostgreSQL 17 DB `team_hub` (`127.0.0.1:5433`, `pgcrypto` + `pg_trgm`)
- [x] Step 2–6: Core, Chat (WS + any-file storage + Stored XSS/Path Traversal guards), Knowledge/RAG (Pluggable AI Gateway + Dual-mode Hybrid Search + Daily Digest), Connectors, LINE OA, WCAG 2.1 AA UI
- [x] Step 7: Diátaxis Docs, Architecture Blueprint (+ Revision v2 Addendum), ADRs 001–004, Ops Scripts
- [x] Step 8–9: 22/22 `pytest` PASS on PG17, `ruff` 0 errors, Browser QA PASS (Desktop `1440x900` & Mobile `390x844`, 0 console errors, 0 overflow, 0 emoji)
- [x] Step 10: Advisor final audit fixes applied (`transaction.atomic()` around `SET LOCAL`, passcode enforcement on `/api/*`, safe `next` redirect), GitHub Push (`Sarawut080/Team_Knowledge_Hub`), Second Brain Sync
