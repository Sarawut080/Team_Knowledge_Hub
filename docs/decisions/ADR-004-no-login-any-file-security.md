# ADR-004: No-Login Mode & Any-File-Type Upload Security Model

- **สถานะ:** Accepted (2026-12-27)
- **บริบท:** ทีมต้องการใช้งานเร็วแบบไม่ต้องสมัครสมาชิก (No-Login) และต้องการส่งไฟล์งานได้ทุกประเภท (PDF, Office, รูปภาพ, ZIP, CAD, โค้ด ฯลฯ)
- **การตัดสินใจ:**
  1. หน้าเว็บใช้ชื่อเล่นเก็บใน `localStorage` + Optional `TEAM_PASSCODE` 1 ชุด; API ภายนอกใช้ `X-API-KEY` และ WebSocket ใช้ `TimestampSigner(max_age=30)` + single-use nonce
  2. **รองรับอัปโหลดไฟล์ทุกประเภท** (ไม่บล็อกนามสกุล) แต่บังคับควบคุมความปลอดภัย 4 ชั้น:
     - จำกัดขนาดไฟล์ผ่าน `MAX_UPLOAD_FILE_BYTES` (ค่าเริ่มต้น 100 MB)
     - **Path Traversal Guard:** บันทึกเป็น `<source>/YYYY/MM/<uuid>.<safe_ext>` และตรวจ `resolved.is_relative_to(MEDIA_ROOT.resolve())` ทั้งขาบันทึกและขาดาวน์โหลด
     - **Stored XSS Guard:** ส่ง `X-Content-Type-Options: nosniff` เสมอ และอนุญาต `Content-Disposition: inline` เฉพาะ `application/pdf`, `image/png`, `image/jpeg`, `image/webp` ที่เหลือทุกชนิดบังคับ `attachment`
     - ไฟล์ไบนารีที่แกะข้อความไม่ได้เก็บสถานะ `skipped` + สร้าง Metadata `KnowledgeChunk` ให้ค้นหาชื่อไฟล์และดาวน์โหลดเจอผ่าน AI
