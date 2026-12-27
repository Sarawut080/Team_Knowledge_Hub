---
title: Team Knowledge Hub — Full-Stack Architecture & Team Handoff Blueprint
type: architecture-design
project: team-knowledge-hub
status: ready-for-handoff
updated: 2026-12-27
aliases:
  - Team Knowledge Hub Blueprint
  - Team RAG Full-Stack Design
tags:
  - architecture
  - full-stack
  - rag
  - django
  - nextjs
  - vercel
  - pgvector
  - local-ai
  - handoff
---
# Team Knowledge Hub — เอกสารออกแบบสถาปัตยกรรม Full-Stack (Team Handoff Blueprint)

> [!abstract] วัตถุประสงค์ของเอกสาร
> เอกสารฉบับนี้เป็น **พิมพ์เขียวทางวิศวกรรมฉบับสมบูรณ์ (Single Source of Truth)** สำหรับส่งต่อให้ทีมพัฒนาสร้างระบบ **Team Knowledge Hub** เพื่อแก้ปัญหางานและเอกสารที่กระจายอยู่ใน **ClickUp, LINE, Discord และ Google Drive** โดยรวมศูนย์เข้าสู่ระบบ **Daily-Updated RAG + Team Chat + File Sharing** ที่ใช้งานผ่าน **Vercel (Web)** และ **LINE OA** โดยมีฐานข้อมูลและไฟล์ทั้งหมดอยู่บนเครื่อง **Local (i5 Gen 4 + RAM 8 GB)** และรองรับการเสียบ **Local AI** แบบ Plug-and-Play

> [!info] ลิงก์โปรเจกต์
> กลับหน้าสารบัญโปรเจกต์: [[index|Team Knowledge Hub Index]] · อ้างอิงระบบ AI เดิม: [[projects/ai-system-architecture/index|AI System Architecture]]

---

## สารบัญ (Table of Contents)
1. [[#1. Executive Summary, Constraints & Resource Budget]]
2. [[#2. Full-Stack Architecture & Deployment Diagram]]
3. [[#3. Complete UML Suite (Use Case, Class, Sequence, State)]]
4. [[#4. Frontend Stack (Next.js App Router บน Vercel)]]
5. [[#5. Backend Stack (Local Django 5 + DRF + Channels)]]
6. [[#6. Database & Local Storage Stack (PostgreSQL + pgvector + D:\team-hub-files\)]]
7. [[#7. RAG Engine, Pluggable AI Gateway (Cloud + Local AI Ready) & Daily Digest]]
8. [[#8. External Connectors & LINE OA (1-Time Setup Checklist)]]
9. [[#9. Local Infrastructure, Tuning & Operations (Windows Native — i5 Gen 4 / 8 GB RAM)]]
10. [[#10. Team Handoff Roadmap, Task Split & Verification Plan]]

---

## 1. Executive Summary, Constraints & Resource Budget

### 1.1 ปัญหาและเป้าหมาย
- **ปัญหา:** ข้อมูลงาน มติที่ประชุม และไฟล์เอกสารของทีมกระจายอยู่ 4 ที่ (ClickUp, LINE, Discord, Google Drive) ทำให้ค้นหาย้อนหลังยาก ถามงานซ้ำ และไฟล์ตกหล่น
- **เป้าหมาย:**
  1. ย้ายการคุยงานและส่งไฟล์หลักมาไว้ใน **เว็บแชทขององค์กร (Vercel)** ที่ส่งไฟล์แล้วถูกแกะเนื้อหาเข้า RAG อัตโนมัติทันที
  2. ดึงข้อมูลจาก **ClickUp, Google Drive ของสมาชิกแต่ละคน และ Discord** เข้ามารวมศูนย์อัตโนมัติทุกวันแบบ **ตั้งค่าครั้งเดียวจบ (Set-and-Forget)**
  3. เปิดให้ทีมถามข้อมูลองค์กรพร้อม **ลิงก์อ้างอิงต้นทาง (Citation)** ได้ทั้งผ่าน **หน้าเว็บ Vercel** และ **LINE OA Bot**
  4. สรุปแชททั้งวันเป็น **Daily Digest** ทุกคืน เพื่อไม่ให้ข้อความแชทสั้นๆ ทำให้ RAG เพี้ยน

### 1.2 กฎเหล็กและข้อจำกัดของระบบ (Hard Constraints)
> [!warning] ข้อกำหนดบังคับที่ทีมพัฒนาห้ามละเมิด
> 1. **No-Login Mode:** ไม่มีระบบสมัครสมาชิก ล็อกอินรายคน หรือ RBAC ซับซ้อน (หน้าเว็บใช้ชื่อเล่นเก็บใน `localStorage` + Optional Team Passcode 1 ชุด และ `X-API-KEY` ลับระหว่าง Vercel กับ Django)
> 2. **Zero Heavy Containers:** เครื่อง Local สเปก **Intel Core i5 Gen 4 + RAM 8 GB (Windows)** — **ห้ามลง Docker, ห้ามลง n8n, ห้ามลง Redis** ให้ติดตั้งทุกอย่างแบบ Native Windows
> 3. **Local Data 100%:** ฐานข้อมูลใช้ **Local PostgreSQL + `pgvector`** และเก็บไฟล์แนบทั้งหมดบนฮาร์ดดิสก์เครื่องที่ **`D:\team-hub-files\`** (ไม่ใช้ Supabase Free Tier)
> 4. **Pluggable Local AI Ready:** ระบบต้องพร้อมเสียบ **Local AI** (`llama.cpp` / `Ollama` / `vLLM` / `bge-m3`) สลับกับ **Cloud API** ได้ทันทีผ่าน `.env` โดยไม่ต้องแก้โค้ดธุรกิจ

### 1.3 งบประมาณทรัพยากรเครื่อง Local (i5 Gen 4 + RAM 8 GB) และค่าใช้จ่าย

| โปรเซสบนเครื่อง Local (Native Windows) | หน้าที่ | RAM ที่ใช้จริง | ค่าใช้จ่าย/เดือน |
|---|---|---|---|
| **PostgreSQL 16/17 + `pgvector` + `pg_trgm`** | ฐานข้อมูลหลัก + Vector + Full-Text Search | ~250–350 MB | ฟรี |
| **Django 5 + Uvicorn/Daphne (`--workers 1`)** | REST API + WebSocket Chat + File Server + LINE Webhook | ~120–180 MB | ฟรี |
| **Cloudflare Tunnel (`cloudflared`)** | เชื่อม HTTPS/WSS จาก Local ออกเน็ต | ~30–50 MB | ฟรี |
| **Windows Task Scheduler** | รัน `manage.py sync_all` / `build_daily_digest` / `pg_dump` | ~80 MB *(เฉพาะตอนรัน)* | ฟรี |
| **รวมทรัพยากรเครื่อง Local** | **ทำงาน 24 ชม. (NSSM Windows Service)** | **~450–600 MB** | **0 บาท** |
| **Vercel (Hobby) + LINE OA (Reply Token)** | หน้าเว็บ Next.js + บอท LINE | — | **ฟรี** |
| **AI Engine (Cloud API หรือ Local GPU LAN)** | Gemini 2.5 Flash (Paid API ไม่เทรน) / หรือเสียบ Local LLM | — | **0 – 300 บาท** |

---

## 2. Full-Stack Architecture & Deployment Diagram

```mermaid
flowchart TB
    subgraph Clients["1. Client Layer (No-Login Mode)"]
        WEB["Next.js App Router on Vercel (Team Chat + File Upload + Ask AI + Daily Digest)"]
        LINE["LINE OA Bot (Ask AI + Send Files + Morning Briefing)"]
    end

    subgraph Edge["2. Edge & Tunnel Layer"]
        CF["Cloudflare Tunnel (HTTPS + WSS -> 127.0.0.1:8000)"]
    end

    subgraph LocalServer["3. Local Server: Windows Native (i5 Gen 4 / 8 GB RAM / No Docker)"]
        DJ["Django 5 + DRF + Channels (Uvicorn 1 Worker + InMemoryChannelLayer)"]
        SCHED["Windows Task Scheduler (sync_all / build_daily_digest / pg_dump)"]
        PG[("PostgreSQL 16/17 + pgvector(1024) + pg_trgm")]
        DISK[("Local Disk: D:\\team-hub-files\\ (chat / line / gdrive_cache / backups)")]
    end

    subgraph AILayer["4. Pluggable AI Gateway (OpenAI-Compatible)"]
        LOCALAI["Local AI Node on LAN/Tailscale (llama.cpp / Ollama / vLLM + bge-m3)"]
        CLOUDAI["Cloud AI API Fallback (Gemini 2.5 Flash / Claude / OpenAI)"]
    end

    subgraph External["5. External Work Sources (1-Time Setup)"]
        CU["ClickUp API v2"]
        GD["Google Drive API (Service Account Shared Folders)"]
        DC["Discord REST API v10 (Bot Token Pull)"]
    end

    WEB <-->|"HTTPS / WSS + X-API-KEY"| CF
    LINE <-->|"Webhook + X-Line-Signature"| CF
    CF <--> DJ
    DJ <--> PG
    DJ <--> DISK
    SCHED -->|"Django Management Commands"| DJ
    SCHED -->|"Incremental REST Pull"| CU
    SCHED -->|"changes.list"| GD
    SCHED -->|"GET messages?after="| DC
    DJ -->|"Primary (when online)"| LOCALAI
    DJ -.->|"Auto-Fallback (if Local offline)"| CLOUDAI
```

---

## 3. Complete UML Suite (Use Case, Class, Sequence, State)

### 3.1 UML Use Case Diagram

```mermaid
flowchart LR
    Member(["คนในทีม (Team Member)"])
    Admin(["ผู้ดูแลระบบ (Django Admin)"])
    Cron(["ตัวตั้งเวลา (Windows Task Scheduler)"])
    Ext(["ระบบภายนอก (ClickUp / Drive / Discord / AI)"])

    subgraph System["Team Knowledge Hub (No-Login Mode)"]
        UC1(["UC-01: ตั้งชื่อเล่นและเข้าใช้งานเว็บ"])
        UC2(["UC-02: แชททีมแยกห้องและส่งไฟล์แนบ"])
        UC3(["UC-03: ถามคำถามองค์กรผ่าน AI (Web / LINE)"])
        UC4(["UC-04: ดูสรุปงานประจำวัน (Daily Digest)"])
        UC5(["UC-05: เปิดหรือดาวน์โหลดไฟล์จาก Local Disk"])
        UC6(["UC-06: แชร์โฟลเดอร์ Google Drive ให้บอทระบบ"])
        UC7(["UC-07: สร้างห้องแชท ตรวจไฟล์ และสั่ง Sync/Reindex"])
        UC8(["UC-08: ดึงข้อมูลอัตโนมัติ (ClickUp / Drive / Discord)"])
        UC9(["UC-09: สรุปแชทรายวันและสร้าง Vector Index"])
    end

    Member --- UC1
    Member --- UC2
    Member --- UC3
    Member --- UC4
    Member --- UC5
    Member --- UC6
    Admin --- UC7
    Cron --- UC8
    Cron --- UC9
    UC3 --- Ext
    UC8 --- Ext
    UC9 --- Ext
```

| รหัส | Use Case | ผู้ใช้งาน | ผลลัพธ์ที่คาดหวัง (Success Criteria) |
|---|---|---|---|
| **UC-01** | ตั้งชื่อเล่นและเข้าเว็บ | Team Member | พิมพ์ชื่อเล่น (และ Team Passcode ถ้าเปิดใช้) เก็บลง `localStorage` เข้าห้องแชทได้ใน < 5 วินาที |
| **UC-02** | แชททีมและส่งไฟล์แนบ | Team Member | ข้อความกระจายแบบ Real-time ผ่าน WebSocket; ไฟล์ลง `D:\team-hub-files\chat\` และถูกแกะเข้า RAG อัตโนมัติ |
| **UC-03** | ถาม AI (Web / LINE) | Team Member | ได้คำตอบภาษาไทยที่อ้างอิงจากข้อมูลจริงพร้อมลิงก์ Citation ทุกประเด็น (ห้ามมั่วเมื่อไม่พบข้อมูล) |
| **UC-04** | ดูสรุปงานประจำวัน | Team Member | อ่านสรุปความเคลื่อนไหวเมื่อวานแยกตามห้องแชท/Discord/ClickUp/Drive ได้ในหน้าเดียวและทาง LINE ตอนเช้า |
| **UC-05** | เปิด/ดาวน์โหลดไฟล์ | Team Member | ดาวน์โหลดไฟล์ต้นฉบับผ่าน `/api/files/<uuid>/` ได้ตรงชื่อเดิม รองรับ PDF/รูปภาพ/Office |
| **UC-06** | แชร์โฟลเดอร์ Drive | Team Member | กด Share โฟลเดอร์งานให้อีเมล Service Account ครั้งเดียว ระบบดูดไฟล์ใหม่/ไฟล์แก้ให้อัตโนมัติทุกวัน |
| **UC-07** | จัดการระบบ (Admin) | Team Admin | สร้าง/ลบห้อง, ดูสถานะไฟล์ที่แกะพังแล้วกด Retry, ดู SyncCursor, และสั่ง Reindex ผ่าน `/admin/` |
| **UC-08** | Auto-Sync รายวัน | Task Scheduler | รัน `manage.py sync_all` ดึงเฉพาะของใหม่ (Incremental) โดยไม่ดึงซ้ำและไม่ชน Rate Limit |
| **UC-09** | Daily Digest & Index | Task Scheduler | รัน `manage.py build_daily_digest` ทุกคืน 02:00 น. สรุปแชททั้งวันเป็น Markdown แล้ว Embed ลง `pgvector` |

---

### 3.2 UML Class Diagram (7 Django Models)

```mermaid
classDiagram
    class Channel {
        +UUID id
        +String name
        +String slug
        +String description
        +DateTime created_at
    }

    class ChatMessage {
        +UUID id
        +String sender_name
        +Text content
        +DateTime created_at
        +bool is_digested
    }

    class FileAsset {
        +UUID id
        +String source
        +String external_id
        +String original_name
        +String stored_path
        +String mime_type
        +BigInt size_bytes
        +String uploaded_by_name
        +String sha256_hash
        +String extracted_status
        +Text error_message
        +DateTime created_at
        +stream_response() FileResponse
    }

    class ExternalRawEvent {
        +UUID id
        +String source
        +String external_id
        +String scope_name
        +String author_name
        +Text content
        +String source_url
        +DateTime event_time
        +bool is_digested
    }

    class DailyDigest {
        +UUID id
        +Date digest_date
        +String source
        +String scope_name
        +Text summary_markdown
        +JSON action_items
        +DateTime created_at
    }

    class KnowledgeChunk {
        +UUID id
        +String source_type
        +UUID ref_id
        +String title
        +Text content
        +String source_url
        +String embedding_model
        +Vector1024 embedding
        +TSVector search_tsv
        +DateTime updated_at
        +hybrid_search(query_text, query_vec, top_k) List
    }

    class SyncCursor {
        +UUID id
        +String connector
        +String target_id
        +String target_name
        +String last_cursor
        +String last_status
        +Text last_error
        +DateTime last_run_at
    }

    Channel "1" --> "0..*" ChatMessage : contains
    Channel "1" --> "0..*" FileAsset : stores
    ChatMessage "0..1" --> "0..1" FileAsset : attaches
    FileAsset "1" --> "0..*" KnowledgeChunk : indexed_as
    DailyDigest "1" --> "0..*" KnowledgeChunk : indexed_as
    ExternalRawEvent "0..*" ..> "1" DailyDigest : summarized_into
    ChatMessage "0..*" ..> "1" DailyDigest : summarized_into
```

---

### 3.3 UML Sequence Diagrams (4 เส้นทางหลัก)

#### เส้นทาง A: แชททีม + ส่งไฟล์ลง `D:\team-hub-files\` -> Auto-Index เข้า RAG

```mermaid
sequenceDiagram
    actor Member as พนักงาน (Vercel Web)
    participant Next as Next.js Proxy (Vercel)
    participant DJ as Local Django + Channels
    participant Disk as D:\team-hub-files\
    participant PG as Local PostgreSQL + pgvector
    participant AI as Pluggable AI Gateway

    Member->>Next: พิมพ์ข้อความ + แนบไฟล์ PDF/รูป (พร้อม sender_name)
    Next->>DJ: POST /api/chat/channels/{slug}/messages/ (X-API-KEY)
    DJ->>DJ: คำนวณ SHA-256 + ตรวจนามสกุล/ขนาดไฟล์
    DJ->>Disk: บันทึกไฟล์เป็น chat/YYYY/MM/{uuid}.{ext}
    DJ->>PG: INSERT FileAsset + ChatMessage
    DJ-->>Member: Broadcast ข้อความผ่าน WebSocket (WSS) ทันที

    Note over DJ,AI: Background Thread (ไม่บล็อกหน้าแชท)
    DJ->>Disk: อ่านไฟล์ -> แกะข้อความ (PyMuPDF/Docx/Excel/Vision)
    DJ->>AI: ขอ Embedding Vector (1024 dims) ผ่าน Local หรือ Cloud
    AI-->>DJ: คืนค่า Vector(1024)
    DJ->>PG: INSERT KnowledgeChunk + UPDATE extracted_status=indexed
```

#### เส้นทาง B: ถามคำถาม AI (ผ่านเว็บ Vercel หรือ LINE OA)

```mermaid
sequenceDiagram
    actor Member as พนักงาน (Web หรือ LINE)
    participant Edge as Vercel / LINE Platform
    participant DJ as Django RAG Engine
    participant PG as PostgreSQL + pgvector
    participant AI as Pluggable AI Gateway (Local -> Cloud Fallback)

    Member->>Edge: ถามคำถาม ("สรุปสเปกงานโปรเจกต์ A ล่าสุด")
    Edge->>DJ: POST /api/rag/ask/ (Streaming) หรือ /api/line/webhook/
    DJ->>AI: Embed คำถามเป็น Vector(1024)
    AI-->>DJ: คืนค่า query_vec
    DJ->>PG: Hybrid Search (Vector Cosine + pg_trgm + tsvector -> RRF Top 8)
    PG-->>DJ: คืน Chunks + title + source_url + updated_at
    DJ->>AI: ส่ง System Prompt (บังคับ Citation) + Chunks + คำถาม
    AI-->>DJ: ตอบกลับแบบ Streaming (Web) หรือข้อความสรุป (LINE)
    DJ-->>Edge: ส่งคำตอบพร้อมลิงก์อ้างอิง [ชื่อแหล่งที่มา](url)
    Edge-->>Member: แสดงคำตอบ + กดคลิกเปิดไฟล์/ClickUp/ห้องแชทได้ทันที
```

#### เส้นทาง C: Auto-Sync รายวัน (ClickUp + Google Drive + Discord)

```mermaid
sequenceDiagram
    participant Sched as Windows Task Scheduler
    participant Cmd as manage.py sync_all
    participant PG as PostgreSQL (SyncCursor)
    participant Ext as ClickUp / Google Drive / Discord
    participant Disk as D:\team-hub-files\gdrive_cache\
    participant AI as Pluggable AI Gateway

    Sched->>Cmd: ปลุกทำงานทุก 2 ชม. (หรือ 01:30 น.)
    Cmd->>PG: อ่าน SyncCursor ล่าสุดของแต่ละแหล่ง
    Cmd->>Ext: ดึงเฉพาะของใหม่ (ClickUp date_updated / Drive changes.list / Discord after=id)
    Ext-->>Cmd: คืนรายการ Tasks, Files, Messages ใหม่
    Cmd->>Disk: โหลดไฟล์ Drive ที่แก้ใหม่มาแคชชั่วคราว + เช็ก SHA-256
    Cmd->>AI: สร้าง Embedding สำหรับ ClickUp Tasks & Drive Files
    Cmd->>PG: UPSERT ExternalRawEvent / FileAsset / KnowledgeChunk
    Cmd->>PG: อัปเดต SyncCursor (last_cursor + last_status=ok)
```

#### เส้นทาง D: Nightly Daily Digest (ทุกคืน 02:00 น.) + Morning Briefing (08:30 น.)

```mermaid
sequenceDiagram
    participant Sched as Windows Task Scheduler
    participant Cmd as manage.py build_daily_digest
    participant PG as PostgreSQL
    participant AI as DIGEST_LLM (Local Qwen หรือ Gemini Flash)
    participant LINE as LINE Messaging API

    Sched->>Cmd: รันทุกคืน 02:00 น.
    Cmd->>PG: ดึง ChatMessage + ExternalRawEvent ที่ is_digested=false (แยกตามห้อง)
    Cmd->>AI: ส่งแชททั้งวันให้สกัดเฉพาะ (มติ / งานที่สั่ง / ปัญหา / ลิงก์)
    AI-->>Cmd: คืนค่า Markdown Summary + JSON action_items
    Cmd->>PG: INSERT DailyDigest + สร้าง Embedding ลง KnowledgeChunk
    Cmd->>PG: UPDATE is_digested=true
    Note over Sched,LINE: ตอนเช้า 08:30 น. รัน manage.py send_morning_briefing
    Cmd->>LINE: Push สรุปงานสั้นๆ พร้อมลิงก์เปิดดูฉบับเต็มบนเว็บ Vercel
```

---

### 3.4 UML State Diagram (วงจรชีวิตไฟล์และ Knowledge)

```mermaid
stateDiagram-v2
    [*] --> Received: อัปโหลดในแชท / LINE / Sync จาก Drive
    Received --> Deduplicating: คำนวณ SHA-256 Hash
    Deduplicating --> Skipped: พบ Hash ซ้ำ (ไม่ต้องเสียค่า AI ซ้ำ)
    Deduplicating --> Extracting: ไฟล์ใหม่หรือเวอร์ชันอัปเดต
    Extracting --> Failed: ไฟล์เสีย / อ่านไม่ได้ / API Error
    Extracting --> Chunking: แกะข้อความสำเร็จ (PDF / Office / OCR)
    Chunking --> Embedding: ตัด Chunk + แนบ Metadata (source_url, date)
    Embedding --> Indexed: บันทึกลง knowledge_chunks (พร้อมค้นหา)
    Failed --> Extracting: Admin กด Retry ใน Django Admin
    Indexed --> ReIndexing: เปลี่ยน Embedding Model หรือไฟล์อัปเดต
    ReIndexing --> Embedding
    Skipped --> [*]
```

---

## 4. Frontend Stack (Next.js App Router บน Vercel)

### 4.1 Tech Stack ฝั่งหน้าบ้าน
- **Framework:** Next.js 15 (App Router, TypeScript, Tailwind CSS)
- **UI Components:** shadcn/ui + Lucide Icons + `react-markdown` (รองรับตารางและลิงก์ Citation)
- **Streaming Chat:** Native `fetch` SSE Reader หรือ Vercel AI SDK (`@ai-sdk/react`)
- **Realtime Chat:** Native Browser `WebSocket` (เชื่อมผ่าน `wss://api.yourdomain.com/ws/chat/<slug>/`) พร้อม Exponential Backoff Auto-Reconnect

### 4.2 โครงสร้างโฟลเดอร์ `frontend/`
```text
frontend/
├── src/
│   ├── app/
│   │   ├── layout.tsx                 # Sidebar (Channels + เมนูหลัก + ชื่อเล่น)
│   │   ├── page.tsx                   # Redirect ไป /chat/general
│   │   ├── chat/[slug]/page.tsx       # ห้องแชทสด + แนบไฟล์ + พิมพ์ @AI
│   │   ├── ask/page.tsx               # หน้าถาม AI องค์กร (Streaming + Citation Cards)
│   │   ├── digest/page.tsx            # ฟีดสรุปงานประจำวัน (เลือกวันที่/แหล่งข้อมูล)
│   │   ├── connections/page.tsx       # สถานะ Auto-Sync (ClickUp/Drive/Discord) + คู่มือแชร์ Drive
│   │   └── api/proxy/[...path]/route.ts  # BFF Proxy แนบ X-API-KEY ลับ (ไม่หลุดไปที่ Browser)
│   ├── components/
│   │   ├── NicknameModal.tsx          # Modal ใส่ชื่อเล่น (+ Optional Passcode) เก็บใน localStorage
│   │   ├── ChatRoom.tsx               # ข้อความสด + Drag & Drop อัปโหลดไฟล์
│   │   ├── AskAIChat.tsx              # ช่องถาม AI + Source Citation Badges
│   │   └── FilePreviewCard.tsx        # การ์ดแสดงไฟล์ PDF/รูป/Office + ปุ่มดาวน์โหลด
│   └── lib/
│       ├── api.ts                     # HTTP client เรียกผ่าน /api/proxy/*
│       └── ws.ts                      # WebSocket manager + reconnect
├── .env.local.example
└── package.json
```

> [!tip] กฎความปลอดภัยสำคัญของ Next.js บน Vercel (BFF Proxy Pattern)
> ห้ามใส่ `BACKEND_API_KEY` ขึ้นต้นด้วย `NEXT_PUBLIC_` เด็ดขาด! ให้ Client เรียกมาที่ `/api/proxy/*` ของ Next.js Server บน Vercel แล้วให้ Route Handler เติม Header `X-API-KEY` ส่งต่อไปยัง Local Django ผ่าน Cloudflare Tunnel แทน (ส่วน WebSocket ใช้ Short-lived Ticket ที่ขอจาก `/api/proxy/ws-ticket/` อายุ 30 วินาที)

### 4.3 Environment Variables บน Vercel
```env
BACKEND_API_URL=https://api.yourdomain.com
BACKEND_API_KEY=change-me-strong-random-64-chars
NEXT_PUBLIC_WS_URL=wss://api.yourdomain.com
TEAM_PASSCODE=                 # ว่างไว้ = เปิดเข้าเลย / ใส่ค่า = ถามรหัสผ่านกลาง 1 ครั้ง
```

---

## 5. Backend Stack (Local Django 5 + DRF + Channels)

### 5.1 โครงสร้างโฟลเดอร์ `backend/` (4 Apps)
```text
backend/
├── config/
│   ├── settings.py            # PostgreSQL, MEDIA_ROOT=D:\team-hub-files, Channels InMemory
│   ├── asgi.py                # ProtocolTypeRouter (http + websocket)
│   ├── urls.py
│   └── middleware.py          # X-API-KEY Guard (ยกเว้น /api/line/webhook/ และ /admin/)
├── chat/                      # App 1: ห้องแชท, ข้อความ, อัปโหลด/ส่งไฟล์ Local
│   ├── models.py              # Channel, ChatMessage, FileAsset
│   ├── consumers.py           # AsyncWebsocketConsumer (InMemoryChannelLayer)
│   ├── views.py               # REST + Protected FileResponse Streaming
│   └── routing.py             # ws/chat/<slug>/
├── connectors/                # App 2: ซิงค์ข้อมูลภายนอก
│   ├── models.py              # ExternalRawEvent, SyncCursor
│   ├── services/
│   │   ├── clickup.py         # ClickUp API v2 Incremental Sync
│   │   ├── gdrive.py          # Google Drive Service Account + changes.list
│   │   └── discord.py         # Discord REST API v10 Pull
│   └── management/commands/
│       ├── sync_all.py        # รันทุก Connector ตามลำดับ
│       ├── sync_clickup.py
│       ├── sync_gdrive.py
│       └── sync_discord.py
├── knowledge/                 # App 3: แกะไฟล์, RAG Engine, Pluggable AI Gateway, Daily Digest
│   ├── models.py              # DailyDigest, KnowledgeChunk (pgvector 1024)
│   ├── ai_gateway.py          # Unified OpenAI-Compatible Adapter (Local + Cloud + Fallback)
│   ├── extractors.py          # PyMuPDF, python-docx, openpyxl, Vision OCR
│   ├── chunker.py             # Semantic Chunking (500-800 chars, overlap 100)
│   ├── rag.py                 # Hybrid Search (Vector + Trigram/FTS + RRF) + Citation Prompt
│   ├── views.py               # /api/rag/ask/ (SSE Streaming), /api/digests/
│   └── management/commands/
│       ├── build_daily_digest.py
│       ├── reindex_embeddings.py   # รันเมื่อสลับ Cloud <-> Local Embedding
│       └── send_morning_briefing.py
├── linebot/                   # App 4: LINE OA Webhook & File Receiver
│   ├── views.py               # /api/line/webhook/ (ตรวจ X-Line-Signature)
│   └── services.py            # Reply/Push + ดาวน์โหลดไฟล์จาก LINE Content API
├── manage.py
└── requirements.txt
```

### 5.2 API Contract (ครบทุก Endpoint)

| Method & Endpoint | หน้าที่ | Request / Query หลัก | Response หลัก |
|---|---|---|---|
| `GET /api/health/` | เช็กสถานะเซิร์ฟเวอร์ + DB + Local AI | — | `{ status, db, local_ai_online, active_chat_model }` |
| `POST /api/ws-ticket/` | ออก Ticket ชั่วคราว 30 วิ สำหรับเปิด WebSocket | — | `{ ticket, expires_in: 30 }` |
| `GET /api/chat/channels/` | ดึงรายชื่อห้องแชททั้งหมด | — | `[{ id, name, slug, description }]` |
| `GET /api/chat/channels/{slug}/messages/` | ดึงประวัติแชทในห้อง (Pagination) | `?limit=50&before=<id>` | `{ results: [...], next_before }` |
| `POST /api/chat/channels/{slug}/messages/` | ส่งข้อความ + อัปโหลดไฟล์แนบ (Multipart) | `sender_name`, `content`, `file` (optional) | `201 Created` + Broadcast WebSocket + Trigger Indexing |
| `GET /api/files/{uuid}/` | Stream/ดาวน์โหลดไฟล์จาก `D:\team-hub-files\` | `?download=1` (optional) | Binary `FileResponse` (ตั้ง `Content-Disposition` ปลอดภัย) |
| `POST /api/rag/ask/` | ถามคำถามองค์กร (SSE Streaming) | `{ question, source_filter?, date_from?, stream: true }` | `text/event-stream` (`token` events + `citations` event) |
| `GET /api/digests/` | ดึงสรุปงานประจำวัน | `?date=YYYY-MM-DD&source=` | `[{ digest_date, source, scope_name, summary_markdown, action_items }]` |
| `GET /api/connectors/status/` | ดูสถานะการซิงค์ล่าสุดของทุกแหล่ง | — | `[{ connector, target_name, last_status, last_run_at }]` |
| `POST /api/line/webhook/` | รับ Event จาก LINE OA | LINE Webhook JSON + `X-Line-Signature` | `200 OK` (ตอบกลับผ่าน LINE Reply API) |
| `WS /ws/chat/{slug}/?ticket=...` | ช่องแชทสด Real-time | JSON `{ type: "ping" }` | JSON `{ type: "message", data: { id, sender_name, content, file, created_at } }` |

### 5.3 การตั้งค่า Channels แบบไม่ใช้ Redis (`config/settings.py`)
```python
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}
# สำคัญ: รัน uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --workers 1
# (ต้องเป็น 1 worker เท่านั้น เพื่อให้ทุก WebSocket connection แชร์ memory เดียวกัน)
```

---

## 6. Database & Local Storage Stack (PostgreSQL + `pgvector` + `D:\team-hub-files\`)

### 6.1 Full SQL DDL (PostgreSQL 16/17)
```sql
-- 1. เปิด Extensions ที่จำเป็น (รันครั้งเดียวในฐานข้อมูล team_hub)
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- 2. ห้องแชททีม
CREATE TABLE channels (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(120) NOT NULL,
    slug VARCHAR(120) UNIQUE NOT NULL,
    description TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. ไฟล์แนบทั้งหมด (อ้างอิงไฟล์จริงใน D:\team-hub-files\)
CREATE TABLE file_assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source VARCHAR(20) NOT NULL CHECK (source IN ('chat', 'line', 'gdrive')),
    external_id VARCHAR(255),
    channel_id UUID REFERENCES channels(id) ON DELETE SET NULL,
    original_name VARCHAR(500) NOT NULL,
    stored_path VARCHAR(1000) NOT NULL,
    mime_type VARCHAR(150) NOT NULL,
    size_bytes BIGINT NOT NULL DEFAULT 0,
    uploaded_by_name VARCHAR(120) NOT NULL DEFAULT 'Unknown',
    sha256_hash CHAR(64) NOT NULL,
    extracted_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (extracted_status IN ('pending', 'indexed', 'skipped', 'failed')),
    error_message TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_file_assets_sha256 ON file_assets(sha256_hash);
CREATE INDEX idx_file_assets_source_ext ON file_assets(source, external_id);

-- 4. ข้อความแชทบนเว็บ
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    channel_id UUID NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    sender_name VARCHAR(120) NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    file_asset_id UUID REFERENCES file_assets(id) ON DELETE SET NULL,
    is_digested BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_chat_messages_channel_time ON chat_messages(channel_id, created_at DESC);
CREATE INDEX idx_chat_messages_undigested ON chat_messages(is_digested) WHERE is_digested = FALSE;

-- 5. ข้อมูลดิบจากภายนอก (Discord / LINE Group / ClickUp Comments)
CREATE TABLE external_raw_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source VARCHAR(30) NOT NULL CHECK (source IN ('clickup', 'discord', 'line_group')),
    external_id VARCHAR(255) NOT NULL,
    scope_name VARCHAR(255) NOT NULL,
    author_name VARCHAR(150) NOT NULL DEFAULT 'Unknown',
    content TEXT NOT NULL,
    source_url TEXT DEFAULT '',
    event_time TIMESTAMPTZ NOT NULL,
    is_digested BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source, external_id)
);
CREATE INDEX idx_ext_events_undigested ON external_raw_events(is_digested) WHERE is_digested = FALSE;

-- 6. บทสรุปรายวัน (Daily Digest)
CREATE TABLE daily_digests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    digest_date DATE NOT NULL,
    source VARCHAR(30) NOT NULL,
    scope_name VARCHAR(255) NOT NULL,
    summary_markdown TEXT NOT NULL,
    action_items JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (digest_date, source, scope_name)
);

-- 7. ตารางหัวใจของ RAG (Vector 1024 dims + Keyword/Trigram Hybrid Search)
CREATE TABLE knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_type VARCHAR(20) NOT NULL CHECK (source_type IN ('file', 'clickup', 'digest')),
    ref_id UUID NOT NULL,
    title VARCHAR(500) NOT NULL,
    content TEXT NOT NULL,
    source_url TEXT DEFAULT '',
    embedding_model VARCHAR(120) NOT NULL,
    embedding vector(1024) NOT NULL,
    search_tsv tsvector GENERATED ALWAYS AS (
        to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(content, ''))
    ) STORED,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index สำหรับ Hybrid Search (เร็วแม้มีหลายแสน Chunks)
CREATE INDEX idx_chunks_embedding_hnsw ON knowledge_chunks
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX idx_chunks_tsv_gin ON knowledge_chunks USING gin (search_tsv);
CREATE INDEX idx_chunks_content_trgm ON knowledge_chunks USING gin (content gin_trgm_ops);
CREATE INDEX idx_chunks_ref ON knowledge_chunks (source_type, ref_id);

-- 8. Cursor จำจุดซิงค์ล่าสุด
CREATE TABLE sync_cursors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    connector VARCHAR(30) NOT NULL CHECK (connector IN ('clickup', 'gdrive', 'discord')),
    target_id VARCHAR(255) NOT NULL,
    target_name VARCHAR(255) NOT NULL DEFAULT '',
    last_cursor TEXT DEFAULT '',
    last_status VARCHAR(20) NOT NULL DEFAULT 'idle',
    last_error TEXT DEFAULT '',
    last_run_at TIMESTAMPTZ,
    UNIQUE (connector, target_id)
);
```

### 6.2 โครงสร้างโฟลเดอร์ไฟล์ Local (`D:\team-hub-files\`)
```text
D:\team-hub-files\
├── chat\YYYY\MM\<uuid>.<ext>          # ไฟล์ที่ทีมส่งในแชทเว็บ
├── line\YYYY\MM\<uuid>.<ext>          # ไฟล์/รูปที่ส่งผ่าน LINE Bot (โหลดเก็บทันที)
├── gdrive_cache\<file_id>_<hash>.<ext># แคชไฟล์ Drive (ลบอัตโนมัติหลังแกะข้อความเสร็จได้)
└── backups\pg_YYYY-MM-DD.sql.gz       # แบ็กอัป Postgres อัตโนมัติทุกคืน (เก็บ 14 วัน)
```
- **Path Traversal Guard:** ห้ามใช้ชื่อไฟล์ที่ผู้ใช้ส่งมาตั้งเป็น path บนดิสก์ ให้บันทึกด้วย `<uuid>.<safe_ext>` เสมอ และเก็บชื่อจริงใน `file_assets.original_name` เพื่อส่งกลับผ่าน Header `Content-Disposition: inline; filename*=UTF-8''...`
- **SHA-256 Deduplication:** ถ้ามีคนส่งไฟล์เดิมซ้ำ ให้ชี้ไปที่ `stored_path` เดิมหรือข้ามขั้นตอนแกะข้อความ/Embedding เพื่อประหยัดพื้นที่และค่า AI

---

## 7. RAG Engine, Pluggable AI Gateway (Cloud + Local AI Ready) & Daily Digest

### 7.1 Pluggable AI Gateway (พร้อมเสียบ Local AI สลับกับ Cloud ได้ทันที)
ออกแบบ `knowledge/ai_gateway.py` ให้ใช้มาตรฐาน **OpenAI-Compatible HTTP Client (`openai` Python SDK)** ครอบทั้ง Cloud และ Local โดยแยก **3 สล็อตอิสระ** ใน `.env`:

| สล็อตใน `.env` | หน้าที่ | ตัวอย่างค่าแบบ **Cloud เริ่มต้น** | ตัวอย่างค่าแบบ **เสียบ Local AI** |
|---|---|---|---|
| **`CHAT_LLM_*`** | ตอบคำถามทีมหน้าบ้าน (เว็บ/LINE) | Gemini 2.5 Flash / Claude Sonnet | `http://192.168.1.50:18434/v1` (`Qwen3.6-35B` บน `llama.cpp` / `vLLM` / `Ollama`) |
| **`DIGEST_LLM_*`** | สรุปแชทรายวัน + อธิบายรูปภาพ | Gemini 2.5 Flash | Local Qwen / Gemma บนเครื่อง GPU ใน LAN |
| **`EMBEDDING_*`** | แปลงเอกสารเป็น **`vector(1024)`** | `gemini-embedding-001` (`dimensions=1024`) หรือ `text-embedding-3-small` (`dimensions=1024`) | Local `BAAI/bge-m3` (`1024 dims` บน `Ollama` / `llama.cpp` / `infinity`) |

> [!tip] ทำไมต้องล็อก `vector(1024)` + มี `Auto-Fallback`?
> 1. **มิติเวกเตอร์ตรงกัน 100%:** `BAAI/bge-m3` (Local ที่เก่งภาษาไทยที่สุด) มีขนาด `1024 dims` ซึ่งตรงกับ `gemini-embedding-001` และ `text-embedding-3-small` เมื่อส่งพารามิเตอร์ `dimensions=1024` ทำให้สลับ Cloud ↔ Local ได้โดยไม่ต้อง Alter Table! (แค่รัน `python manage.py reindex_embeddings` 1 คำสั่งเพื่อให้เวกเตอร์ทั้งตารางใช้โมเดลเดียวกัน)
> 2. **Auto-Fallback อัตโนมัติ:** ใน `ai_gateway.py` ให้ยิงเช็ก `PRIMARY_BASE_URL` ด้วย `connect_timeout=3s` — ถ้าเครื่อง GPU Local เปิดอยู่จะใช้ Local ฟรีทันที แต่ถ้าปิดเครื่องหรือหลุดเน็ต ให้สลับไปใช้ `FALLBACK_BASE_URL` (Cloud API) อัตโนมัติ ระบบทีมไม่ล่ม!

### 7.2 เครื่องมือแกะไฟล์ (File Extraction Matrix)

| ประเภทไฟล์ | ไลบรารี / วิธีแกะข้อความ (รันบน i5 เจน 4 ได้สบาย) |
|---|---|
| **PDF (Text-based)** | `PyMuPDF (fitz)` + `pdfplumber` (สำหรับตาราง) |
| **PDF สแกน / รูปภาพ (`.png`, `.jpg`)** | ส่งเข้า **Vision LLM** (`DIGEST_LLM` เช่น Gemini Flash หรือ Local Qwen-VL) ให้ถอดข้อความ + สรุปตารางเป็น Markdown |
| **Word (`.docx`)** | `python-docx` (ดึงทั้งย่อหน้าและตาราง) |
| **Excel / CSV (`.xlsx`, `.csv`)** | `openpyxl` / `csv` แปลงแต่ละ Sheet เป็น Markdown Table |
| **Google Docs / Sheets** | Export ผ่าน Drive API เป็น `text/markdown` หรือ `text/csv` โดยตรง |

### 7.3 Hybrid Search SQL (Vector + Trigram/FTS + Reciprocal Rank Fusion)
ภาษาไทยไม่มีเว้นวรรคระหว่างคำ ดังนั้นต้องผสม **Vector Similarity + `pg_trgm` (Substring matching) + `tsvector`** แล้วรวมคะแนนด้วย **RRF (`k = 60`)**:

```sql
WITH vec_search AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS rank_vec
    FROM knowledge_chunks
    ORDER BY embedding <=> %s::vector
    LIMIT 25
),
kw_search AS (
    SELECT id, ROW_NUMBER() OVER (
        ORDER BY (similarity(content, %s) + ts_rank(search_tsv, plainto_tsquery('simple', %s))) DESC
    ) AS rank_kw
    FROM knowledge_chunks
    WHERE content % %s OR search_tsv @@ plainto_tsquery('simple', %s)
    LIMIT 25
),
rrf AS (
    SELECT
        COALESCE(v.id, k.id) AS id,
        COALESCE(1.0 / (60 + v.rank_vec), 0.0) * 0.7 +
        COALESCE(1.0 / (60 + k.rank_kw), 0.0) * 0.3 AS score
    FROM vec_search v
    FULL OUTER JOIN kw_search k ON v.id = k.id
)
SELECT c.id, c.source_type, c.title, c.content, c.source_url, c.updated_at, r.score
FROM rrf r
JOIN knowledge_chunks c ON c.id = r.id
ORDER BY r.score DESC
LIMIT 8;
```

### 7.4 Prompt Templates มาตรฐาน
- **RAG System Prompt (บังคับ Citation):**
  > *"คุณคือผู้ช่วยข้อมูลกลางของทีม ตอบคำถามเป็นภาษาไทยโดยอ้างอิงจาก Context ที่ให้เท่านั้น ห้ามคาดเดาหรือแต่งข้อมูลเอง ทุกข้อเท็จจริงต้องแนบแหล่งอ้างอิงรูปแบบ `[ชื่อเอกสาร/ห้อง/งาน](source_url)` พร้อมวันที่อัปเดต หากไม่มีข้อมูลใน Context ให้ตอบตรงๆ ว่า 'ยังไม่พบข้อมูลเรื่องนี้ในระบบ'"*
- **Nightly Daily Digest Prompt:**
  > *"อ่านประวัติแชทของวันนี้ แล้วคัดกรองเฉพาะสาระสำคัญทางงาน ตัดข้อความทักทาย/สติ๊กเกอร์/รับทราบออก สรุปเป็น Markdown 4 หัวข้อ: (1) สรุปประเด็นสำคัญ (2) มติที่ตกลงกัน (3) งานที่มอบหมายและผู้รับผิดชอบ (4) ปัญหา/ลิงก์/ไฟล์สำคัญ และส่ง JSON array ของ `action_items`"*

---

## 8. External Connectors & LINE OA (1-Time Setup Checklist)

ทุกแหล่งข้อมูลตั้งค่า **ครั้งเดียวจบ** ไม่ต้องกดซิงค์เองทุกวัน:

| แหล่งข้อมูล | สิ่งที่ต้องตั้งค่าครั้งเดียว (1-Time Setup) | วิธีซิงค์อัตโนมัติ (Incremental) |
|---|---|---|
| **ClickUp** | 1. สร้าง Personal API Token (หรือ OAuth App) ใน ClickUp Settings<br>2. ใส่ `CLICKUP_API_TOKEN` และ `CLICKUP_TEAM_ID` ใน `.env` | `GET /api/v2/team/{id}/task?date_updated_gt={last_cursor}` + ดึง Comments & Docs |
| **Google Drive (ของทุกคนในทีม)** | 1. สร้าง Google Cloud Project -> เปิด Google Drive API -> สร้าง **Service Account** และโหลดไฟล์ `gdrive-sa.json`<br>2. ส่งอีเมล Service Account (`bot@xxx.iam.gserviceaccount.com`) ให้ทุกคนในทีม **กด Share โฟลเดอร์งานของตนให้ (สิทธิ์ Viewer)** แค่ครั้งเดียว | เรียก `drive.changes().list(pageToken=last_cursor)` ดึงเฉพาะไฟล์ที่เพิ่ม/แก้ไขใหม่ |
| **Discord** | 1. สร้าง App ใน Discord Developer Portal -> เปิด **`MESSAGE CONTENT INTENT`**<br>2. เชิญ Bot เข้า Server (สิทธิ์ `View Channel` + `Read Message History`)<br>3. ใส่ `DISCORD_BOT_TOKEN` และ `DISCORD_CHANNEL_IDS` ใน `.env` | **ไม่ต้องเปิดบอทค้าง!** ยิง REST `GET /api/v10/channels/{id}/messages?after={last_id}&limit=100` |
| **LINE OA** | 1. สร้าง LINE Messaging API Channel ใน LINE Developers Console<br>2. ตั้ง Webhook URL = `https://api.yourdomain.com/api/line/webhook/` และปิด Auto-reply<br>3. ใส่ `LINE_CHANNEL_SECRET` + `LINE_CHANNEL_ACCESS_TOKEN` ใน `.env` | รับ Real-time Webhook -> ถ้าส่งข้อความถามให้ตอบ RAG ผ่าน `Reply Token`; ถ้าส่งไฟล์ให้โหลดเก็บใน `D:\team-hub-files\line\` ทันที |

---

## 9. Local Infrastructure, Tuning & Operations (Windows Native — i5 Gen 4 / 8 GB RAM)

### 9.1 จูน `postgresql.conf` สำหรับ RAM 8 GB
```ini
# C:\Program Files\PostgreSQL\16\data\postgresql.conf
listen_addresses = 'localhost'
max_connections = 50
shared_buffers = 512MB
effective_cache_size = 2GB
work_mem = 16MB
maintenance_work_mem = 128MB
```

### 9.2 ตั้งค่า Cloudflare Tunnel (`C:\cloudflared\config.yml`)
```yaml
tunnel: <YOUR-TUNNEL-UUID>
credentials-file: C:\cloudflared\<YOUR-TUNNEL-UUID>.json

ingress:
  - hostname: api.yourdomain.com
    service: http://127.0.0.1:8000
  - service: http_status:404
```

### 9.3 รันเป็น Windows Service 24 ชม. ด้วย NSSM (เปิดเครื่องติดเอง หลุดรีสตาร์ทเอง)
```powershell
# 1. ลง Service สำหรับ Django ASGI (1 worker เท่านั้น เพื่อให้ InMemoryChannelLayer ทำงานถูกต้อง)
nssm install TeamHubDjango "D:\team-hub\backend\.venv\Scripts\uvicorn.exe" "config.asgi:application --host 127.0.0.1 --port 8000 --workers 1"
nssm set TeamHubDjango AppDirectory "D:\team-hub\backend"
nssm set TeamHubDjango AppStdout "D:\team-hub-files\logs\django.log"
nssm set TeamHubDjango AppStderr "D:\team-hub-files\logs\django-err.log"
nssm start TeamHubDjango

# 2. ลง Service สำหรับ Cloudflare Tunnel
cloudflared service install
```

### 9.4 ตาราง Windows Task Scheduler (งานอัตโนมัติประจำวัน)

| ชื่อ Task | เวลาทำงาน | คำสั่งที่รัน |
|---|---|---|
| `TeamHub-SyncAll` | ทุก 2 ชั่วโมง (08:00–22:00) และ 01:30 น. | `D:\team-hub\backend\.venv\Scripts\python.exe manage.py sync_all` |
| `TeamHub-DailyDigest` | ทุกคืน 02:00 น. | `D:\team-hub\backend\.venv\Scripts\python.exe manage.py build_daily_digest` |
| `TeamHub-PgBackup` | ทุกคืน 03:00 น. | สคริปต์ PowerShell รัน `pg_dump -Fc team_hub` บีบอัดลง `D:\team-hub-files\backups\` (ลบไฟล์เก่ากว่า 14 วัน + ซิงค์ขึ้น Drive/HDD แยก) |
| `TeamHub-MorningBrief` | จันทร์–ศุกร์ 08:30 น. | `D:\team-hub\backend\.venv\Scripts\python.exe manage.py send_morning_briefing` |

### 9.5 ไฟล์ `.env` ฉบับเต็มของ Backend (`backend/.env.example`)
```env
# --- Django Core ---
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=False
ALLOWED_HOSTS=127.0.0.1,localhost,api.yourdomain.com
CORS_ALLOWED_ORIGINS=https://your-app.vercel.app
BACKEND_API_KEY=change-me-strong-random-64-chars
MEDIA_ROOT=D:\team-hub-files

# --- Local PostgreSQL ---
DATABASE_URL=postgres://teamhub:strongpass@127.0.0.1:5432/team_hub

# --- Pluggable AI Gateway (Slot 1: Chat LLM) ---
CHAT_LLM_PRIMARY_BASE_URL=http://192.168.1.50:18434/v1   # เสียบ Local AI (llama.cpp/Ollama/vLLM)
CHAT_LLM_PRIMARY_API_KEY=local-no-key
CHAT_LLM_PRIMARY_MODEL=Qwen3.6-35B
CHAT_LLM_FALLBACK_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
CHAT_LLM_FALLBACK_API_KEY=your-gemini-api-key
CHAT_LLM_FALLBACK_MODEL=gemini-2.5-flash

# --- Pluggable AI Gateway (Slot 2: Daily Digest & Vision) ---
DIGEST_LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
DIGEST_LLM_API_KEY=your-gemini-api-key
DIGEST_LLM_MODEL=gemini-2.5-flash

# --- Pluggable AI Gateway (Slot 3: Embedding — vector(1024)) ---
EMBEDDING_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
EMBEDDING_API_KEY=your-gemini-api-key
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=1024
# ตัวอย่างเมื่อสลับเป็น Local bge-m3:
# EMBEDDING_BASE_URL=http://192.168.1.50:11434/v1
# EMBEDDING_MODEL=bge-m3

# --- External Connectors ---
CLICKUP_API_TOKEN=
CLICKUP_TEAM_ID=
GDRIVE_SERVICE_ACCOUNT_JSON=D:\team-hub\secrets\gdrive-sa.json
DISCORD_BOT_TOKEN=
DISCORD_CHANNEL_IDS=1234567890,0987654321
LINE_CHANNEL_SECRET=
LINE_CHANNEL_ACCESS_TOKEN=
LINE_BRIEFING_TARGET_ID=
```

### 9.6 Troubleshooting Runbook (คู่มือแก้ปัญหาด่วน)
- **เว็บ Vercel ขึ้น 502 Bad Gateway:** เช็ก Service `TeamHubDjango` และ `cloudflared` ใน `services.msc` + ดู Log ที่ `D:\team-hub-files\logs\django-err.log`
- **แชทสดไม่เด้ง (WebSocket หลุด):** ตรวจว่า `uvicorn` รันด้วย `--workers 1` (ห้ามมากกว่า 1 เมื่อใช้ `InMemoryChannelLayer`) และตรวจว่า `wss://` ผ่าน Cloudflare Tunnel ไม่โดนบล็อก
- **ไฟล์ PDF สแกนค้นไม่เจอ:** เปิด `/admin/chat/fileasset/` กรอง `extracted_status=failed` ดู `error_message` แล้วกด Action **Retry Extract**
- **เปลี่ยนจาก Cloud Embedding เป็น Local `bge-m3`:** แก้ `.env` สล็อต `EMBEDDING_*` -> รีสตาร์ท `TeamHubDjango` -> รัน `python manage.py reindex_embeddings`

---

## 10. Team Handoff Roadmap, Task Split & Verification Plan

### 10.1 แผนพัฒนา 4 เฟส (แบ่งงานชัดเจนสำหรับทีม)

| เฟส | ระยะเวลา | Backend / Infra (Django + Local) | Frontend (Next.js / Vercel) | Definition of Done (เกณฑ์ผ่าน) |
|---|---|---|---|---|
| **Phase 1: Foundation** | สัปดาห์ 1 | ติดตั้ง Postgres + `pgvector`, สร้าง Django 5 + 7 Models, ตั้ง `D:\team-hub-files\`, รัน `cloudflared` + `/api/health/` | ขึ้นโครง Next.js บน Vercel, `NicknameModal` (+ Optional Passcode), `/api/proxy/*` | หน้าเว็บ Vercel เรียก `/api/health/` จากเครื่อง Local i5 ผ่าน HTTPS ได้ `200 OK` |
| **Phase 2: Chat + File RAG** | สัปดาห์ 2 | ทำ WebSocket `ChatConsumer`, อัปโหลด/Stream ไฟล์ Local, `extractors.py`, `ai_gateway.py` (Local+Cloud Fallback), `/api/rag/ask/` | ทำหน้า `/chat/[slug]` (แชทสด + แนบไฟล์) และหน้า `/ask` (Streaming + Citation Cards) | อัปโหลด PDF ภาษาไทยในแชท -> ถามใน `/ask` ได้คำตอบตรงเนื้อหาพร้อมลิงก์กดเปิดไฟล์ |
| **Phase 3: Auto-Sync + Digest** | สัปดาห์ 3 | ทำ `sync_clickup`, `sync_gdrive`, `sync_discord`, `build_daily_digest` + ตั้ง Windows Task Scheduler | ทำหน้า `/digest` (ฟีดสรุปรายวัน) และ `/connections` (สถานะ Sync) | แก้การ์ด ClickUp / วางไฟล์ Drive / พิมพ์ Discord -> รัน `sync_all` -> ถาม AI เจอทั้งหมด |
| **Phase 4: LINE OA & Production** | สัปดาห์ 4 | ทำ `/api/line/webhook/` (ถาม AI + โหลดไฟล์จาก LINE), `send_morning_briefing`, ตั้ง NSSM Service + `pg_dump` Backup | ปรับ UX มือถือ, Loading/Error states, ทดสอบ End-to-End | ถามและส่งไฟล์ผ่าน LINE ได้จริง + ทดสอบถอดสาย Local AI แล้ว Fallback ไป Cloud อัตโนมัติ |

### 10.2 แผนทดสอบก่อนเปิดใช้งานจริง (Verification Checklist)
- **Automated Tests (`pytest` บน Django):**
  - ทดสอบ `FileAsset` Upload + SHA-256 Deduplication + Path Traversal Guard (`../` ต้องถูกปฏิเสธ)
  - ทดสอบ `Hybrid Search` (คำภาษาไทยไม่มีเว้นวรรค + คำอังกฤษ/รหัสงาน)
  - ทดสอบ `ai_gateway.py` Mock กรณี Local AI Timeout -> Fallback ไป Cloud API สำเร็จ
  - ทดสอบ LINE Webhook Signature Verification (Signature ผิดต้องคืน `403 Forbidden`)
- **Hardware Stress Test (บนเครื่อง i5 เจน 4 + RAM 8 GB):**
  - เปิดจำลองทีม 10 คนคุยแชท + ถาม AI พร้อมกัน -> ตรวจ Task Manager ว่ารวม RAM ของ Postgres + Uvicorn + Cloudflared ไม่เกิน **800 MB** และไม่เกิด Disk Swap


---

## ภาคผนวก Revision v2 (2026-12-27 — ผลตรวจจาก Advisor และการพัฒนาจริง)

หลังตรวจสอบพิมพ์เขียวกับเครื่องจริงและมาตรฐานความปลอดภัยโดย **Advisor** และยืนยันมติกับเจ้าของโปรเจกต์ ได้ปรับสเปกในโค้ดจริงดังนี้ (ดูรายละเอียดครบใน `docs/architecture/ARCHITECTURE.md` และ `docs/decisions/ADR-001`–`ADR-004`):

1. **Web Stack (ADR-001):** เปลี่ยนจากแยก Next.js บน Vercel (ติด Hard Limit 4.5 MB ของ Serverless Proxy) เป็น **Django 5.2 Full-Stack Monolith (MVT + Tailwind/CSS + Lucide Icons Zero Emoji + DRF `/api/*` + Channels)** โดยคง REST API Contract ครบสำหรับ LINE OA และ Client ในอนาคต
2. **Database & Hybrid Search (ADR-003):** เชื่อม **PostgreSQL 17 (`127.0.0.1:5433`)** + `pg_trgm`, แก้ SQL ภาษาไทยจาก `content % %s` เป็น **`content <% %s` (`word_similarity`)** และเพิ่ม **`WHERE embedding_model = %s`**, พร้อม `SearchBackend` Dual-Mode (`USE_PGVECTOR=True` ใช้ `pgvector(1024)` + HNSW, `USE_PGVECTOR=False` ใช้ `pg_trgm` + Python Cosine RRF)
3. **Any-File Upload & Stored XSS Guard (ADR-004):** เปิดรับอัปโหลด **ไฟล์ทุกประเภท** (ไม่บล็อกนามสกุล, จำกัดขนาด 100 MB ผ่าน `.env`), บังคับ `X-Content-Type-Options: nosniff` และ `inline` เฉพาะ `PDF/PNG/JPEG/WebP` ที่เหลือบังคับ `attachment`; ไฟล์ไบนารีที่แกะไม่ได้เก็บสถานะ `skipped` พร้อมสร้าง Metadata Chunk ให้ค้นหาด้วย AI เจอ
4. **Windows Native Tuning & Recovery (ADR-002):** ปรับ `postgresql.conf` เป็น `shared_buffers = 256MB`, `max_connections = 25`, `work_mem = 8MB`, `maintenance_work_mem = 64MB`; เพิ่ม `manage.py process_pending_files`; ตั้ง `cloudflared --protocol http2` และ `SECURE_REFERRER_POLICY = "same-origin"`
5. **Repository:** `https://github.com/Sarawut080/Team_Knowledge_Hub`
