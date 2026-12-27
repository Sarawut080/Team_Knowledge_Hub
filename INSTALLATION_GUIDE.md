# คู่มือติดตั้ง Team Knowledge Hub (Windows Native — No Docker / No Redis)

คู่มือนี้ครอบคลุมการติดตั้งบนเครื่อง Windows 10/11 (รวมถึงเครื่องสเปก i5 Gen 4 + RAM 8 GB)

## สิ่งที่ต้องมีล่วงหน้า
- **Python 3.12** และ **`uv`** (หรือ `pip`)
- **PostgreSQL 17** (พอร์ต `5433` หรือปรับใน `.env` ให้ตรงเครื่องจริง)
- **พื้นที่จัดเก็บไฟล์:** โฟลเดอร์ `D:\team-hub-files\` (เปลี่ยนได้ผ่าน `MEDIA_ROOT` ใน `.env`)
- *(สำหรับออกอินเทอร์เน็ต)* **Cloudflare Tunnel (`cloudflared`)** และ **NSSM**

---

## ขั้นที่ 1: โคลนโปรเจกต์และสร้างโฟลเดอร์เก็บไฟล์
```powershell
git clone https://github.com/Sarawut080/Team_Knowledge_Hub.git
cd Team_Knowledge_Hub

$dirs = @("D:\team-hub-files\chat", "D:\team-hub-files\line", "D:\team-hub-files\gdrive_cache", "D:\team-hub-files\backups", "D:\team-hub-files\logs")
foreach ($d in $dirs) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
```

## ขั้นที่ 2: ตั้งค่า PostgreSQL 17 (`127.0.0.1:5433`)
1. สร้างฐานข้อมูล `team_hub` และเปิด `pgcrypto` + `pg_trgm`:
   ```powershell
   & "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h 127.0.0.1 -p 5433 -U postgres -c "CREATE DATABASE team_hub;"
   & "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h 127.0.0.1 -p 5433 -U postgres -d team_hub -f scripts\setup_postgres.sql
   ```
2. **จูน RAM สำหรับเครื่อง 8 GB** ใน `C:\Program Files\PostgreSQL\17\data\postgresql.conf` แล้วรีสตาร์ท Service `postgresql-x64-17`:
   ```ini
   listen_addresses = 'localhost'
   max_connections = 25
   shared_buffers = 256MB
   effective_cache_size = 2GB
   work_mem = 8MB
   maintenance_work_mem = 64MB
   ```
3. *(ตัวเลือก — เมื่อต้องการเปิด `pgvector` HNSW จริง)* คอมไพล์ `pgvector` สำหรับ PostgreSQL 17 x64 ด้วย Visual Studio C++ (`nmake /F Makefile.win`), รัน SQL ใน `apps/knowledge/pgvector_sql.py`, ตั้ง `USE_PGVECTOR=True` ใน `.env`, แล้วรัน `python manage.py reindex_embeddings`
   - ระหว่างที่ยังไม่ได้คอมไพล์ `pgvector` DLL ให้คง `USE_PGVECTOR=False` — ระบบจะใช้ `pg_trgm` (`word_similarity` `<%`) + Python Cosine RRF ทำงานได้ทันทีโดยไม่พัง

## ขั้นที่ 3: สร้าง Virtualenv และติดตั้งแพ็กเกจ
```powershell
uv venv .venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
```

## ขั้นที่ 4: ตั้งค่า `.env` และรัน Migration
```powershell
Copy-Item .env.example .env
# เปิด .env แล้วตั้งค่า DATABASE_URL, DJANGO_SECRET_KEY, BACKEND_API_KEY และ AI Keys
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser   # สำหรับเข้า /admin/
```

## ขั้นที่ 5: ทดสอบและรันใช้งานจริง
```powershell
# ทดสอบระบบทั้งหมด
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\pytest -v

# เปิดเซิร์ฟเวอร์ ASGI (ต้องเป็น --workers 1 เสมอเมื่อใช้ InMemoryChannelLayer)
.\.venv\Scripts\uvicorn.exe config.asgi:application --host 127.0.0.1 --port 8000 --workers 1
```
สำหรับติดตั้งเป็น Windows Service 24 ชม., Cloudflare Tunnel และ Task Scheduler อ่านต่อที่ [docs/how-to/WINDOWS_OPS_RUNBOOK.md](docs/how-to/WINDOWS_OPS_RUNBOOK.md)
