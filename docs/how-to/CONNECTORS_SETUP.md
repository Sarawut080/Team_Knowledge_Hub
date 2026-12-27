# คู่มือตั้งค่า External Connectors & LINE OA (1-Time Setup)

ทุกแหล่งข้อมูลตั้งค่าครั้งเดียวจบ จากนั้นให้ Windows Task Scheduler รัน `manage.py sync_all` อัตโนมัติ

## 1. ClickUp (API v2)
1. ไปที่ ClickUp Settings → Apps → สร้าง **Personal API Token** (หรือ OAuth Token)
2. หา `Team ID` (Workspace ID) จาก URL ของ ClickUp
3. ใส่ `CLICKUP_API_TOKEN` และ `CLICKUP_TEAM_ID` ใน `.env`
4. ทดสอบ: `.\.venv\Scripts\python.exe manage.py sync_clickup`

## 2. Google Drive (เลือกได้ 2 โหมด)

### โหมด A: โฟลเดอร์ Google Drive for Desktop บนเครื่อง (`G:\My Drive`) — แนะนำสำหรับเครื่องส่วนตัว/ทีมขนาดเล็ก
1. ตั้งค่าใน `.env` (อ่านอย่างเดียว 100% ไม่แก้ไฟล์ใน Drive):
   ```env
   GDRIVE_LOCAL_ROOT=G:\My Drive
   GDRIVE_LOCAL_DIRS=*
   GDRIVE_EXCLUDE_DIRS=VDO,wallpaper_engine,.git,node_modules,.venv,__pycache__
   GDRIVE_MAX_EXTRACT_MB=25
   ```
   - ไฟล์เอกสาร (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.txt`, `.md`) ≤ 25 MB จะถูกแกะข้อความและทำ Embedding เข้า RAG โดยไม่คัดลอกไฟล์ซ้ำ
   - ไฟล์ `.gdoc` / `.gsheet` / `.gslides` จะดึงลิงก์ Google Drive ต้นฉบับให้อัตโนมัติ
   - ไฟล์ใหญ่ (> 25 MB) หรือไฟล์ไบนารีจะสร้างเฉพาะ Metadata Chunk (0 bytes downloaded) เพื่อให้ AI ค้นหาตำแหน่งไฟล์เจอโดยไม่กินเน็ต/ดิสก์
2. ทดสอบซิงค์เฉพาะโฟลเดอร์หรือทั้งไดร์ฟ:
   ```powershell
   .\.venv\Scripts\python.exe manage.py sync_gdrive --dir 03_Smart_City
   .\.venv\Scripts\python.exe manage.py sync_gdrive   # ซิงค์ทุกโฟลเดอร์ (Incremental ข้ามไฟล์เดิมอัตโนมัติ)
   ```

### โหมด B: Service Account API (สำหรับเซิร์ฟเวอร์กลางให้ทุกคนแชร์โฟลเดอร์)
1. สร้าง Google Cloud Project → เปิด **Google Drive API** → สร้าง **Service Account** และดาวน์โหลด JSON Key ไว้ที่ `D:\team-hub\secrets\gdrive-sa.json` (อยู่นอก Git)
2. ติดตั้งแพ็กเกจ Google client เพิ่มเมื่อพร้อมใช้งานจริง:
   ```powershell
   uv pip install --python .\.venv\Scripts\python.exe google-api-python-client google-auth
   ```
3. ใส่ `GDRIVE_SERVICE_ACCOUNT_JSON` และ `GDRIVE_SERVICE_ACCOUNT_EMAIL` ใน `.env` (เว้น `GDRIVE_LOCAL_ROOT` ว่างไว้)
4. ให้สมาชิกในทีมกด **Share** โฟลเดอร์งานของตนให้อีเมล Service Account (สิทธิ์ **Viewer**) ครั้งเดียวจบ
5. ทดสอบ: `.\.venv\Scripts\python.exe manage.py sync_gdrive`

## 2.5 Local AI (Ollama: `gemma4:12b` + `bge-m3`)
1. เปิด Ollama Server (`ollama serve`) และดึงโมเดล Embedding `bge-m3` (`ollama pull bge-m3`)
2. ตั้งค่า 3 สล็อตใน `.env` ชี้มาที่ `http://127.0.0.1:11434/v1`:
   ```env
   CHAT_LLM_PRIMARY_BASE_URL=http://127.0.0.1:11434/v1
   CHAT_LLM_PRIMARY_API_KEY=ollama
   CHAT_LLM_PRIMARY_MODEL=gemma4:12b
   DIGEST_LLM_BASE_URL=http://127.0.0.1:11434/v1
   DIGEST_LLM_API_KEY=ollama
   DIGEST_LLM_MODEL=gemma4:12b
   EMBEDDING_BASE_URL=http://127.0.0.1:11434/v1
   EMBEDDING_API_KEY=ollama
   EMBEDDING_MODEL=bge-m3
   EMBEDDING_DIMENSIONS=1024
   ```

## 3. Discord (REST API v10 — ไม่ต้องเปิดบอทค้าง)
1. สร้าง App ใน Discord Developer Portal → แท็บ Bot → เปิด **`MESSAGE CONTENT INTENT`**
2. เชิญ Bot เข้า Server ด้วยสิทธิ์ `View Channels` และ `Read Message History`
3. คัดลอก Channel IDs ที่ต้องการดึงข้อความ (คั่นด้วย `,`)
4. ใส่ `DISCORD_BOT_TOKEN` และ `DISCORD_CHANNEL_IDS` ใน `.env`
5. ทดสอบ: `.\.venv\Scripts\python.exe manage.py sync_discord`

## 4. LINE OA (Messaging API)
1. สร้าง Messaging API Channel ใน LINE Developers Console
2. ปิด Auto-reply messages และเปิด Use webhook
3. ตั้ง Webhook URL เป็น `https://<your-tunnel-domain>/api/line/webhook/`
4. ใส่ `LINE_CHANNEL_SECRET`, `LINE_CHANNEL_ACCESS_TOKEN`, และ `LINE_BRIEFING_TARGET_ID` (User/Group ID สำหรับ Morning Briefing) ใน `.env`
5. กด Verify ใน LINE Console — ระบบตรวจ `X-Line-Signature` ด้วย HMAC-SHA256 อัตโนมัติ
