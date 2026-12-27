# Team Knowledge Hub

ศูนย์กลางความรู้และแชทงานองค์กรแบบ **Daily-Updated RAG + Team Chat + Any-File Sharing + LINE OA** สร้างด้วย **Django 5.2 Full-Stack** รันแบบ **Windows Native** บนเครื่อง Local (i5 Gen 4 / RAM 8 GB, ไม่ใช้ Docker / n8n / Redis)

## จุดเด่นของระบบ
- **แชททีม Real-time + อัปโหลดได้ทุกประเภทไฟล์:** ส่งข้อความสดผ่าน WebSocket (`django-channels` + `uvicorn --workers 1`) พร้อมลากวางไฟล์ได้ทุกชนิดลง `D:\team-hub-files\` (มี SHA-256 Deduplication, Path Traversal Guard, และ Stored XSS Protection)
- **ถาม AI พร้อมแหล่งอ้างอิง (RAG):** ค้นหาแบบ Hybrid Search (Vector 1024 dims + PostgreSQL `pg_trgm` `word_similarity` `<%` สำหรับภาษาไทย + RRF) ตอบแบบ Streaming พร้อมลิงก์ต้นฉบับและวันที่อัปเดต
- **Pluggable Local + Cloud AI Gateway:** แยก 3 สล็อตอิสระ (`CHAT_LLM`, `DIGEST_LLM`, `EMBEDDING 1024d`) เสียบ Local AI (`llama.cpp` / `Ollama` / `vLLM` / `bge-m3`) ได้ทันทีพร้อม Auto-Fallback ไป Cloud API เมื่อเครื่อง Local ออฟไลน์
- **Auto-Sync & Daily Digest:** ดึงข้อมูลจาก **ClickUp, Google Drive (รองรับทั้งโฟลเดอร์ `G:\My Drive` ในเครื่องและ Service Account API), Discord** และ **LINE OA** พร้อมสรุปงานรายวันทุกคืนและส่ง Morning Briefing ตอนเช้า

## โครงสร้างโปรเจกต์
```text
Team_Knowledge_Hub/
├── config/                  # Django 5.2 split settings, ASGI, middleware, URLs
├── apps/
│   ├── core/                # Lucide icon registry, WS tickets, /api/health/
│   ├── chat/                # Channel, ChatMessage, FileAsset, ChatConsumer, any-file storage
│   ├── knowledge/           # DailyDigest, KnowledgeChunk, AI Gateway, extractors, Hybrid Search, RAG
│   ├── connectors/          # ExternalRawEvent, SyncCursor, ClickUp / Drive / Discord sync
│   └── linebot/             # LINE OA Webhook (HMAC-SHA256), Reply/Push, file ingest
├── templates/ & static/     # WCAG 2.1 AA UI (4 เมนูหลัก, Lucide Icons, Zero Emoji)
├── tests/                   # Pytest suite ครบทุกโมดูลและเคสความปลอดภัย
├── docs/                    # เอกสารสถาปัตยกรรม, API Contract, UI/UX, Runbook, ADRs
└── scripts/                 # PostgreSQL setup, pg_dump backup, Windows Task Scheduler
```

## Quick Start (5 ขั้นตอน)
1. **คัดลอกไฟล์ตั้งค่า:**
   ```powershell
   Copy-Item .env.example .env
   # แก้ DATABASE_URL ให้ตรงกับ PostgreSQL 17 (พอร์ต 5433) และรหัสผ่านของคุณ
   ```
2. **สร้างฐานข้อมูล `team_hub` บน PostgreSQL 17:**
   ```powershell
   & "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h 127.0.0.1 -p 5433 -U postgres -c "CREATE DATABASE team_hub;"
   & "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h 127.0.0.1 -p 5433 -U postgres -d team_hub -f scripts\setup_postgres.sql
   ```
3. **ติดตั้ง Dependencies (Python 3.12 + `uv`):**
   ```powershell
   uv venv .venv --python 3.12
   uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
   ```
4. **รัน Migration:**
   ```powershell
   .\.venv\Scripts\python.exe manage.py migrate
   ```
5. **เปิดเซิร์ฟเวอร์ (ต้องใช้ `--workers 1` เมื่อใช้ `InMemoryChannelLayer`):**
   ```powershell
   .\.venv\Scripts\uvicorn.exe config.asgi:application --host 127.0.0.1 --port 8000 --workers 1
   ```
   เปิดเบราว์เซอร์ที่ `http://127.0.0.1:8000`

## คำสั่งตรวจสอบและทดสอบ
```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\pytest -v
.\.venv\Scripts\ruff check apps config tests
```

## สารบัญเอกสารสำหรับทีมพัฒนา
- **การติดตั้งบน Windows Native:** [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md)
- **มาตรฐานการเขียนโค้ด & PR:** [CONTRIBUTING.md](CONTRIBUTING.md)
- **สถาปัตยกรรมระบบ (ฉบับตรงโค้ดจริง):** [docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md)
- **พิมพ์เขียวออกแบบระบบต้นฉบับ (+ ภาคผนวก v2):** [docs/architecture/01-full-stack-architecture-design.md](docs/architecture/01-full-stack-architecture-design.md)
- **API & WebSocket Contract:** [docs/reference/API_CONTRACT.md](docs/reference/API_CONTRACT.md)
- **มาตรฐาน UI/UX (NN/g + WCAG 2.1 AA):** [docs/reference/UI_UX_GUIDELINES.md](docs/reference/UI_UX_GUIDELINES.md)
- **ตั้งค่า ClickUp / Drive / Discord / LINE OA:** [docs/how-to/CONNECTORS_SETUP.md](docs/how-to/CONNECTORS_SETUP.md)
- **คู่มือ Production บน Windows (NSSM + Cloudflare + Backup):** [docs/how-to/WINDOWS_OPS_RUNBOOK.md](docs/how-to/WINDOWS_OPS_RUNBOOK.md)
- **บันทึกการตัดสินใจ (ADRs):** [docs/decisions/](docs/decisions/)
- **แผนส่งต่อทีมพัฒนา:** [docs/HANDOFF_ROADMAP.md](docs/HANDOFF_ROADMAP.md)
