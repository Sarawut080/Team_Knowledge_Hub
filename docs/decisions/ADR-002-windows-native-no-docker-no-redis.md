# ADR-002: Windows Native Runtime (No Docker, No n8n, No Redis)

- **สถานะ:** Accepted (2026-12-27)
- **บริบท:** เครื่องเซิร์ฟเวอร์ Local มีสเปก Intel Core i5 Gen 4 + RAM 8 GB (Windows OS ใช้ไปแล้ว ~2.5–3.5 GB) การลง Docker Desktop/WSL2 + Redis + n8n จะกิน RAM เกินงบและเกิด Disk Swap
- **การตัดสินใจ:** รัน Native Windows 100% ด้วย PostgreSQL 17 (`shared_buffers=256MB`, `max_connections=25`), `uvicorn --workers 1` + `InMemoryChannelLayer`, `cloudflared --protocol http2`, และ Windows Task Scheduler
- **การลดความเสี่ยง:**
  - เพิ่ม `manage.py process_pending_files` รันทุก 10 นาที เพื่อกู้ `FileAsset` ที่ค้าง `pending` หาก Service รีสตาร์ทระหว่างแกะไฟล์
  - ระบุข้อจำกัดชัดเจนว่า `manage.py` CLI process แยกไม่สามารถ broadcast เข้า `InMemoryChannelLayer` ได้โดยตรง (แชทสดทำงานผ่านโปรเซส `uvicorn --workers 1` เดียว)
