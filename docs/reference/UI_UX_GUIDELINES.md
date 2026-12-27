# UI/UX Guidelines — Team Knowledge Hub

มาตรฐานนี้อ้างอิงจาก **Nielsen Norman Group (NN/g)** และ **W3C WCAG 2.1 Level AA** เพื่อให้ทีมออกแบบหน้าใหม่ได้สม่ำเสมอและน่าใช้งานจริง

## 1. หลักการออกแบบหลัก
1. **Visibility of System Status (NN/g #1):** แสดงสถานะจริงสั้นชัด (`เชื่อมต่อสดแล้ว`, `กำลังค้นข้อมูลในระบบ...`, `Local AI พร้อมใช้งาน`) แทน spinner ลอย ๆ
2. **Match Real World (NN/g #2):** ใช้ภาษาคนทำงาน (`แชททีม`, `ถาม AI`, `สรุปรายวัน`, `แหล่งข้อมูล`) ห้ามหลุดศัพท์ Dev (`pgvector`, `RRF`, `chunk`, `SyncCursor`) บนหน้าผู้ใช้
3. **Minimalist & Concise Microcopy (NN/g #8):** ไม่มี Hero Banner ต้อนรับหรือคำอธิบายยืดยาว ปุ่มใช้คำกริยา 1–2 คำ (`ส่ง`, `ถาม`, `หยุด`, `คัดลอก`, `ดาวน์โหลด`)
4. **Explainable AI & Trust Calibration (NN/g AI UX):**
   - มีปุ่มคำถามตัวอย่าง (Starter Prompts) เพื่อลด Prompt Paralysis
   - แสดงคำตอบแบบ **Verdict-first** พร้อมปุ่มหยุด Streaming
   - แสดง Citation พร้อมวันที่อัปเดตและลิงก์เปิดต้นฉบับเฉพาะเมื่อมีข้อมูลจริง ถ้าไม่พบให้ตอบ *"ยังไม่พบข้อมูลเรื่องนี้ในระบบ"*

## 2. Design Tokens (WCAG 2.1 Level AA)
| Token | Hex | การใช้งาน & Contrast |
|---|---|---|
| `--bg-canvas` | `#F8FAFC` | พื้นหลังหลัก |
| `--bg-surface` | `#FFFFFF` | การ์ด, Sidebar, Topbar |
| `--ink-primary` | `#0F172A` | ข้อความหลัก (> 15:1 บนขาว) |
| `--ink-secondary` | `#475569` | ข้อความรอง (> 7:1 บนขาว) |
| `--accent` | `#1D4ED8` | ปุ่มหลัก, Active state (6.7:1 กับข้อความขาว) |
| `--border-strong` | `#94A3B8` | กรอบ Input / ปุ่มรอง (≥ 3:1) |

- **Keyboard & Focus:** ทุกปุ่ม/ลิงก์/อินพุตต้องเห็น `:focus-visible` (`2px solid #1D4ED8`) และรองรับ `Esc` ปิด Modal
- **Target Size:** บนมือถือ (`≤ 820px`) ปุ่มและ icon-button ขั้นต่ำ `44×44 px`

## 3. มาตรฐานไอคอน (Lucide Icons — Zero Emoji)
- **ห้ามใช้ Emoji ใน UI เด็ดขาด**
- ใช้ `{% lucide_icon "name" size=18 %}` จาก `apps/core/icons.py` (`stroke-width="1.75"`)
- ปุ่มที่มีข้อความคู่กันให้คง `aria-hidden="true"` (ค่าเริ่มต้น); ปุ่ม icon-only ต้องใส่ `aria-label` เสมอ
