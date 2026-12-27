# Windows Native Operations Runbook (i5 Gen 4 / 8 GB RAM)

คู่มือรัน Production 24 ชม. แบบ **No Docker / No n8n / No Redis**

## 1. จูน `postgresql.conf` สำหรับ RAM 8 GB
ไฟล์ `C:\Program Files\PostgreSQL\17\data\postgresql.conf`:
```ini
listen_addresses = 'localhost'
port = 5433
max_connections = 25
shared_buffers = 256MB
effective_cache_size = 2GB
work_mem = 8MB
maintenance_work_mem = 64MB
```
รีสตาร์ท Service: `Restart-Service postgresql-x64-17`

## 2. ตั้งค่า Cloudflare Tunnel (`--protocol http2`)
ไฟล์ `C:\cloudflared\config.yml`:
```yaml
tunnel: <YOUR-TUNNEL-UUID>
credentials-file: C:\cloudflared\<YOUR-TUNNEL-UUID>.json
protocol: http2

ingress:
  - hostname: hub.yourdomain.com
    service: http://127.0.0.1:8000
  - service: http_status:404
```
> ระบุ `protocol: http2` เสมอเพื่อหลีกเลี่ยงเครือข่ายองค์กร/มหาลัยที่บล็อก UDP/QUIC และตั้ง `CSRF_TRUSTED_ORIGINS=https://hub.yourdomain.com` ใน `.env` (ระบบตั้ง `SECURE_PROXY_SSL_HEADER` และ `SECURE_REFERRER_POLICY = "same-origin"` ไว้แล้ว)

## 3. รัน Django ASGI เป็น Windows Service 24 ชม. ด้วย NSSM
```powershell
nssm install TeamHubDjango "D:\DocumentMaster's Degree\07_โปรแกรมและเครื่องมือ\Team_Knowledge_Hub\.venv\Scripts\uvicorn.exe" "config.asgi:application --host 127.0.0.1 --port 8000 --workers 1"
nssm set TeamHubDjango AppDirectory "D:\DocumentMaster's Degree\07_โปรแกรมและเครื่องมือ\Team_Knowledge_Hub"
nssm set TeamHubDjango AppEnvironmentExtra "DJANGO_SETTINGS_MODULE=config.settings.production"
nssm set TeamHubDjango AppStdout "D:\team-hub-files\logs\django.log"
nssm set TeamHubDjango AppStderr "D:\team-hub-files\logs\django-err.log"
nssm start TeamHubDjango
```
> **สำคัญ:** ต้องใช้ `--workers 1` เท่านั้น เพื่อให้ `InMemoryChannelLayer` กระจาย WebSocket ถึงทุกการเชื่อมต่อ

## 4. ลงทะเบียน Windows Task Scheduler (5 งานอัตโนมัติ)
รัน PowerShell แบบ Administrator ในโฟลเดอร์โปรเจกต์:
```powershell
.\scripts\register_tasks.ps1
```
จะลงทะเบียน 5 งาน: `TeamHub-SyncAll` (ทุก 2 ชม.), `TeamHub-PendingFiles` (ทุก 10 นาที กู้ไฟล์ค้าง `pending`), `TeamHub-DailyDigest` (02:00 น.), `TeamHub-PgBackup` (03:00 น. เก็บ 14 วัน), และ `TeamHub-MorningBrief` (จ.–ศ. 08:30 น.)

## 5. Troubleshooting ด่วน
- **502 Bad Gateway:** เช็ก Service `TeamHubDjango` และ `cloudflared` + อ่าน `D:\team-hub-files\logs\django-err.log`
- **403 CSRF Failed ผ่าน Cloudflare:** ตรวจ `CSRF_TRUSTED_ORIGINS` ใน `.env` ว่าใส่ `https://...` ตรงโดเมนจริง
- **ไฟล์ค้างสถานะ `pending`:** รัน `.\.venv\Scripts\python.exe manage.py process_pending_files` หรือเข้า `/admin/chat/fileasset/` กด Action **Retry Extract**
- **สลับ Cloud Embedding ↔ Local `bge-m3`:** แก้ `EMBEDDING_*` ใน `.env` → รีสตาร์ท Service → รัน `.\.venv\Scripts\python.exe manage.py reindex_embeddings`
