# API & WebSocket Contract — Team Knowledge Hub

## การยืนยันตัวตน (Authentication)
- **หน้าเว็บ Django MVT:** อนุญาต same-origin request (`Sec-Fetch-Site: same-origin` หรือ `Origin`/`Referer` ตรง host) + Optional `TEAM_PASSCODE` session
- **External Client / Future Next.js:** ส่ง Header `X-API-KEY: <BACKEND_API_KEY>` (หากขาดหรือผิดคืน `401 Unauthorized`)
- **ข้อยกเว้น:** `/api/health/` (public read-only), `/api/line/webhook/` (ตรวจ HMAC-SHA256 `X-Line-Signature`, ผิดคืน `403 Forbidden`), `/api/passcode/`

## REST & SSE Endpoints
| Method & Path | หน้าที่ | Request / Query | Response |
|---|---|---|---|
| `GET /api/health/` | ตรวจสถานะ DB, `pg_trgm`, `pgvector`, Local AI | — | `{ status, db, db_vendor, pg_trgm_enabled, pgvector_enabled, local_ai_online, active_chat_model, embedding_model }` |
| `POST /api/ws-ticket/` | ออก Ticket WebSocket อายุ 30 วิ (ใช้ครั้งเดียว) | `{ channel, sender_name }` | `{ ticket, expires_in: 30 }` |
| `POST /api/passcode/` | ตรวจรหัสผ่านกลางของทีม | `{ passcode }` | `{ ok: true }` หรือ `403` |
| `GET /api/chat/channels/` | ดึงรายชื่อห้องแชท | — | `[{ id, name, slug, description, created_at }]` |
| `POST /api/chat/channels/` | สร้างห้องแชทใหม่ | `{ name, slug?, description? }` | `201 Created` |
| `GET /api/chat/channels/<slug>/messages/` | ดึงประวัติข้อความ (Cursor pagination) | `?limit=50&before=<uuid>` | `{ results: [...], next_before }` |
| `POST /api/chat/channels/<slug>/messages/` | ส่งข้อความ + แนบไฟล์ (รับทุกประเภทไฟล์) | Multipart: `sender_name`, `content`, `file?` | `201 Created` + Broadcast WebSocket + Index RAG |
| `GET /api/files/<uuid>/` | เปิดดูหรือดาวน์โหลดไฟล์จาก Local Disk | `?download=1` (optional) | Binary `FileResponse` + `X-Content-Type-Options: nosniff` (`inline` เฉพาะ PDF/PNG/JPEG/WebP, ที่เหลือ `attachment`) |
| `POST /api/rag/ask/` | ถามคำถาม AI พร้อม Citation | `{ question, source_filter?, date_from?, stream?: true }` | SSE (`event: meta`, `token`, `citations`, `done`) หรือ JSON `{ answer, citations, provider_used, model }` |
| `GET /api/digests/` | ดึงสรุปรายวัน | `?date=YYYY-MM-DD&source=` | `[{ id, digest_date, source, scope_name, summary_markdown, action_items }]` |
| `GET /api/connectors/status/` | ดูสถานะซิงค์ของ ClickUp / Drive / Discord | — | `[{ connector, target_id, target_name, last_status, last_error, last_run_at }]` |
| `POST /api/line/webhook/` | รับ Event จาก LINE OA | LINE JSON + `X-Line-Signature` | `200 OK` (`{ ok: true, processed }`) หรือ `403` |

## WebSocket Protocol
- **URL:** `ws(s)://<host>/ws/chat/<slug>/?ticket=<ticket>` (หรือส่งผ่าน `Sec-WebSocket-Protocol: ticket.<value>`)
- **Ticket ผิด/หมดอายุ/ใช้ซ้ำ:** ปิดการเชื่อมต่อทันทีด้วย code `4401`
- **Heartbeat:** Client ส่ง `{"type": "ping"}` → Server ตอบ `{"type": "pong"}`
- **Broadcast:** Server ส่ง `{"type": "message", "data": { id, channel_slug, sender_name, content, file, created_at }}`
