# ADR-001: Django 5.2 Full-Stack Monolith แทนแยก Next.js บน Vercel

- **สถานะ:** Accepted (2026-12-27)
- **บริบท:** พิมพ์เขียวเดิมแยก Frontend เป็น Next.js บน Vercel Hobby ที่ส่งคำขอผ่าน BFF Proxy (`/api/proxy/*`) มายัง Local Django แต่ Vercel Hobby Serverless Functions มี Hard Limit **4.5 MB** ทั้ง Request และ Response ทำให้การอัปโหลด/ดาวน์โหลดไฟล์ขนาดใหญ่ติด `413 Payload Too Large` และทีมต้องดูแล 2 ภาษา/2 deploy pipeline
- **การตัดสินใจ:** ใช้ **Django 5.2 Full-Stack (MVT + Tailwind/CSS + Lucide Icons + DRF API + Django Channels)** ในโปรเจกต์เดียว โดยยังคง REST API `/api/*` + WebSocket Contract ครบถ้วน
- **ผลลัพธ์:**
  - อัปโหลดไฟล์ได้ทุกประเภทและไม่ติดเพดาน 4.5 MB ของ Vercel (รับตรงเข้า Local Disk `D:\team-hub-files\`)
  - ทีมที่คุ้นเคย Django สามารถพัฒนาและทดสอบในโปรเจกต์เดียวได้ทันที
  - หากอนาคตต้องการทำ Next.js หรือ Mobile App สามารถต่อเข้า `/api/*` (`X-API-KEY`) ได้ทันทีโดยไม่ต้องรื้อ Backend
