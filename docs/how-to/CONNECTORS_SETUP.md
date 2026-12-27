# คู่มือตั้งค่า External Connectors & LINE OA (1-Time Setup)

ทุกแหล่งข้อมูลตั้งค่าครั้งเดียวจบ จากนั้นให้ Windows Task Scheduler รัน `manage.py sync_all` อัตโนมัติ

## 1. ClickUp (API v2)
1. ไปที่ ClickUp Settings → Apps → สร้าง **Personal API Token** (หรือ OAuth Token)
2. หา `Team ID` (Workspace ID) จาก URL ของ ClickUp
3. ใส่ `CLICKUP_API_TOKEN` และ `CLICKUP_TEAM_ID` ใน `.env`
4. ทดสอบ: `.\.venv\Scripts\python.exe manage.py sync_clickup`

## 2. Google Drive (Service Account — ทุกคนในทีมแชร์โฟลเดอร์ได้เอง)
1. สร้าง Google Cloud Project → เปิด **Google Drive API** → สร้าง **Service Account** และดาวน์โหลด JSON Key ไว้ที่ `D:\team-hub\secrets\gdrive-sa.json` (อยู่นอก Git)
2. ติดตั้งแพ็กเกจ Google client เพิ่มเมื่อพร้อมใช้งานจริง:
   ```powershell
   uv pip install --python .\.venv\Scripts\python.exe google-api-python-client google-auth
   ```
3. ใส่ `GDRIVE_SERVICE_ACCOUNT_JSON` และ `GDRIVE_SERVICE_ACCOUNT_EMAIL` ใน `.env`
4. ให้สมาชิกในทีมกด **Share** โฟลเดอร์งานของตนให้อีเมล Service Account (สิทธิ์ **Viewer**) ครั้งเดียวจบ
5. ทดสอบ: `.\.venv\Scripts\python.exe manage.py sync_gdrive`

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
