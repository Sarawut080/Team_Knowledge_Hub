# Team Handoff Roadmap — Team Knowledge Hub

## สิ่งที่สร้างเสร็จและผ่านการทดสอบแล้วใน MVP (Phase 1–4 Core)
- [x] โครงสร้าง Django 5.2 Split Settings + PostgreSQL 17 (`127.0.0.1:5433`) + `pg_trgm`
- [x] ระบบแชทสด WebSocket (`ChatConsumer` + `TimestampSigner` single-use ticket + Auto-reconnect)
- [x] อัปโหลดไฟล์ได้ทุกประเภทลง `D:\team-hub-files\` + SHA-256 Deduplication + Path Traversal Guard + Stored XSS Guard (`nosniff` + MIME allowlist)
- [x] Pluggable AI Gateway 3 สล็อต (`CHAT_LLM`, `DIGEST_LLM`, `EMBEDDING 1024d`) + Local→Cloud 3s Auto-Fallback + ASGI Async SSE Streaming
- [x] Dual-Mode Hybrid Search (`pgvector` HNSW พร้อมใช้ + PG17 `pg_trgm` `<%` fallback) + กรอง `embedding_model`
- [x] File Extractors (PDF, DOCX, XLSX, CSV, Text/Code, Vision OCR hook, และ Metadata Chunk สำหรับไฟล์ไบนารีทุกชนิด)
- [x] Daily Digest (`build_daily_digest`, `send_morning_briefing`) + Recovery (`process_pending_files`) + Reindex (`reindex_embeddings`)
- [x] External Connectors (`sync_clickup`, `sync_gdrive`, `sync_discord`, `sync_all`) + LINE OA Webhook (HMAC-SHA256 + File Ingest)
- [x] หน้าเว็บ WCAG 2.1 AA 4 เมนูหลัก + Lucide Icons (Zero Emoji) + Django Admin (พร้อม Retry Extract Action)

## งานต่อยอดสำหรับทีมพัฒนา (Next Steps)
1. **เสียบ Credentials จริงใน `.env`:** ใส่ Gemini/Local LLM key, ClickUp token, Discord bot token, Google Drive Service Account JSON, และ LINE OA secret
2. **ติดตั้ง Production บนเครื่อง i5/8GB:** ทำตาม [WINDOWS_OPS_RUNBOOK.md](how-to/WINDOWS_OPS_RUNBOOK.md) (จูน `postgresql.conf`, ตั้ง NSSM Service, ลงทะเบียน Task Scheduler 5 งาน, เปิด Cloudflare Tunnel `--protocol http2`)
3. **(Optional) เปิด `pgvector` HNSW เต็มรูปแบบ:** เมื่อจำนวน chunk เกิน 5,000 แถว ให้คอมไพล์ `pgvector` สำหรับ PG17 x64, รัน SQL ใน `apps/knowledge/pgvector_sql.py`, ตั้ง `USE_PGVECTOR=True`, แล้วรัน `manage.py reindex_embeddings`
4. **เพิ่มฟีเจอร์เสริมตามความต้องการทีม:** เช่น `@AI` ตอบกลับอัตโนมัติในห้องแชท, ประวัติการถาม AI ย้อนหลัง, หรือเชื่อมต่อ Frontend แยกบนมือถือผ่าน `/api/*`
