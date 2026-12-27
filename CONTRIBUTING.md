# Contributing Guide — Team Knowledge Hub

## โครงสร้างและมาตรฐานโค้ด
1. **2-Layer MVT + Service Layer:** แยก Business Logic ไว้ใน `apps/<app>/services/` ไม่ยัด logic หนักใน `views.py` หรือ `models.py`
2. **ห้ามเขียน Secret ลง Git เด็ดขาด:** `.env`, `gdrive-sa.json`, และ API keys ต้องอยู่นอก Git เสมอ (อัปเดตเฉพาะ `.env.example` ด้วยค่า placeholder)
3. **Encoding:** ทุกไฟล์ `.py`, `.html`, `.md`, `.sql`, `.ps1` ต้องเป็น **UTF-8 (no BOM)**

## กฎ UI/UX (บังคับทุกหน้าใหม่)
- **Zero Emoji:** ห้ามใช้ Emoji ใน UI — ใช้ `{% lucide_icon "name" %}` จาก `apps/core/icons.py` เท่านั้น
- **ไม่มีคำฟุ่มเฟือย / ไม่มีศัพท์ Dev:** ใช้ภาษาคนทำงานจริง ตัดข้อความเกริ่นนำที่ไม่จำเป็น
- **WCAG 2.1 Level AA:** Contrast ข้อความ ≥ 4.5:1, ปุ่ม/กรอบ ≥ 3:1, ใช้งานด้วยคีย์บอร์ดและเห็น `focus-visible` ring ครบ, ปุ่ม icon-only ต้องมี `aria-label`

## เงื่อนไขก่อนเปิด Pull Request / Merge
ต้องรันคำสั่งทั้ง 4 ชุดให้ผ่าน 100%:
```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\pytest -v
.\.venv\Scripts\ruff check apps config tests
```
