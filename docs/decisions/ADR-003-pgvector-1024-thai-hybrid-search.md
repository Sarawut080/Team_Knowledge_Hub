# ADR-003: Dual-Mode Hybrid Search (`pgvector(1024)` + PG17 `pg_trgm` `<%`)

- **สถานะ:** Accepted (2026-12-27)
- **บริบท:**
  1. ภาษาไทยไม่มีเว้นวรรคระหว่างคำ การใช้ `content % %s` (`similarity`) ในพิมพ์เขียวเดิมจะคืน 0 แถวกับ chunk ยาว 500–800 ตัวอักษร
  2. `pgvector` ไม่มี Official Prebuilt Binary บน Windows Native ทำให้เครื่องพัฒนาบางเครื่องอาจยังไม่ได้คอมไพล์ `pgvector` DLL สำหรับ PG17
- **การตัดสินใจ:**
  1. หุ้มระบบค้นหาไว้หลัง `SearchBackend` interface (`PgVectorHybridBackend` เมื่อ `USE_PGVECTOR=True`, และ `PostgresFallbackSearchBackend` ใช้ PG17 `pg_trgm` + pure-Python cosine บน `embedding_json` เมื่อ `USE_PGVECTOR=False`)
  2. ใช้ **`word_similarity` (`<%`)** แทน `%` และบังคับกรอง **`WHERE embedding_model = %s`** ทุก query เพื่อไม่ให้เวกเตอร์คนละโมเดลปนกัน
  3. ล็อกมิติ `1024 dims` ให้ตรงกันระหว่าง `gemini-embedding-001`, `text-embedding-3-small`, และ Local `BAAI/bge-m3`
