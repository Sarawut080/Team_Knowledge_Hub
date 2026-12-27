# Architecture — Team Knowledge Hub (As-Built)

เอกสารนี้สรุปสถาปัตยกรรมที่ตรงกับโค้ดจริง 100% (Django 5.2 Full-Stack + PostgreSQL 17 + Any-File Local Storage + Pluggable AI Gateway) สำหรับพิมพ์เขียวเต็มและประวัติการปรับแก้ดูที่ [01-full-stack-architecture-design.md](01-full-stack-architecture-design.md)

## 1. System Diagram
```mermaid
flowchart TB
    subgraph Clients["Clients (No-Login: Nickname + Optional Passcode)"]
        WEB["Web UI (Django MVT + Tailwind/CSS + Lucide + Vanilla JS)"]
        LINE["LINE OA Bot (Webhook + Reply/Push + File Ingest)"]
        API["External Clients (/api/* + X-API-KEY)"]
    end

    subgraph Edge["Edge"]
        CF["Cloudflare Tunnel (cloudflared --protocol http2)"]
    end

    subgraph Local["Local Windows Native (i5 Gen 4 / 8 GB RAM / No Docker / No Redis)"]
        DJ["Django 5.2 + DRF + Channels (uvicorn --workers 1 + InMemoryChannelLayer)"]
        PG[("PostgreSQL 17 (:5433) + pg_trgm + Optional pgvector(1024)")]
        DISK[("Local Disk: D:\\team-hub-files\\ (Any File Type)")]
        SCHED["Windows Task Scheduler (sync_all / build_daily_digest / process_pending_files / pg_dump / morning_briefing)"]
    end

    subgraph AI["Pluggable AI Gateway (OpenAI-Compatible, 3 Slots)"]
        LOCAL["Local AI (llama.cpp / Ollama / vLLM + bge-m3 1024d)"]
        CLOUD["Cloud API Fallback (Gemini 2.5 Flash / gemini-embedding-001 1024d)"]
    end

    WEB <--> CF
    LINE <--> CF
    API -.-> CF
    CF <--> DJ
    DJ <--> PG
    DJ <--> DISK
    SCHED --> DJ
    DJ -->|"Primary (3s timeout)"| LOCAL
    DJ -.->|"Auto-Fallback"| CLOUD
```

## 2. Data Model (7 Tables)
| แอป | โมเดล | ตาราง DB | หน้าที่ |
|---|---|---|---|
| `apps.chat` | `Channel` | `channels` | ห้องแชททีม (`#general`, `#announcements`, `#dev`, ฯลฯ) |
| `apps.chat` | `FileAsset` | `file_assets` | เมตาดาต้าไฟล์แนบทุกประเภท + SHA-256 + สถานะการแกะเข้า RAG |
| `apps.chat` | `ChatMessage` | `chat_messages` | ข้อความแชทบนเว็บ + ลิงก์ไฟล์แนบ + flag `is_digested` |
| `apps.connectors` | `ExternalRawEvent` | `external_raw_events` | ข้อมูลดิบจาก ClickUp / Discord / LINE Group |
| `apps.connectors` | `SyncCursor` | `sync_cursors` | จำจุดซิงค์ล่าสุดและสถานะของแต่ละ Connector |
| `apps.knowledge` | `DailyDigest` | `daily_digests` | สรุปรายวัน Markdown 4 หัวข้อ + `action_items` JSON |
| `apps.knowledge` | `KnowledgeChunk` | `knowledge_chunks` | เนื้อหาที่ตัด Chunk + `embedding_model` + `embedding_json` (+ `vector(1024)` เมื่อเปิด `USE_PGVECTOR`) |

## 3. Core Flows
1. **Any-File Upload -> Safe Storage -> Auto-Index:**
   - รับไฟล์ทุกประเภท (ไม่บล็อกนามสกุล) ตรวจขนาด ≤ `MAX_UPLOAD_FILE_BYTES` (ค่าเริ่มต้น 100 MB)
   - คำนวณ SHA-256 แบบ streaming -> deduplicate หากมีไฟล์เดิมอยู่แล้ว -> บันทึกเป็น `<source>/YYYY/MM/<uuid>.<safe_ext>` ภายใต้ `MEDIA_ROOT`
   - ไฟล์ที่แกะข้อความได้ (PDF, DOCX, XLSX, CSV, Text/Code, รูปภาพผ่าน Vision) ถูกแกะเป็น `KnowledgeChunk` (`indexed`); ไฟล์ไบนารีอื่นเก็บเป็น `skipped` + สร้าง Metadata Chunk ให้ค้นหาชื่อไฟล์และดาวน์โหลดเจอผ่าน AI
   - ดาวน์โหลดผ่าน `/api/files/<uuid>/` พร้อม `X-Content-Type-Options: nosniff` และจำกัด `inline` เฉพาะ `PDF/PNG/JPEG/WebP` ที่เหลือบังคับ `attachment`
2. **Hybrid Search + Streaming RAG:**
   - `SearchBackend` ใช้ `word_similarity` (`<%`) + `tsvector` + Cosine Similarity ภายใต้ `WHERE embedding_model = %s` รวมคะแนนด้วย RRF (`0.7 * vec + 0.3 * kw`, `k=60`)
   - `/api/rag/ask/` สตรีมด้วย async generator บน ASGI `StreamingHttpResponse` (`meta`, `token`, `citations`, `done`) และตอบตรง ๆ *"ยังไม่พบข้อมูลเรื่องนี้ในระบบ"* เมื่อไม่พบหลักฐาน
