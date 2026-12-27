"""File extraction and RAG indexing for ANY uploaded file type."""
from __future__ import annotations

import csv
import io
import logging
from pathlib import Path

from apps.chat.models import FileAsset
from apps.chat.services.storage import resolve_stored_path
from apps.knowledge.models import KnowledgeChunk
from apps.knowledge.services.ai_gateway import get_ai_gateway
from apps.knowledge.services.chunker import chunk_text

logger = logging.getLogger(__name__)

TEXT_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".txt",
        ".md",
        ".markdown",
        ".json",
        ".yaml",
        ".yml",
        ".xml",
        ".html",
        ".htm",
        ".css",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".py",
        ".sql",
        ".log",
        ".ini",
        ".toml",
        ".sh",
        ".ps1",
        ".bat",
        ".env",
    }
)
IMAGE_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp"})


def _extract_pdf(path: Path) -> str:
    import pymupdf

    parts: list[str] = []
    with pymupdf.open(path) as doc:
        for idx, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()
            if text:
                parts.append(f"[หน้า {idx}]\n{text}")
        joined = "\n\n".join(parts).strip()
        if len(joined) < 30 and len(doc) > 0:
            # Scanned PDF fallback: try Vision LLM on first 2 pages if configured
            gateway = get_ai_gateway()
            ocr_parts: list[str] = []
            for idx in range(min(2, len(doc))):
                pix = doc[idx].get_pixmap(dpi=150)
                desc = gateway.describe_image(pix.tobytes("png"), mime_type="image/png")
                if desc:
                    ocr_parts.append(f"[หน้า {idx + 1}]\n{desc}")
            if ocr_parts:
                return "\n\n".join(ocr_parts).strip()
        return joined


def _extract_docx(path: Path) -> str:
    from docx import Document

    doc = Document(str(path))
    parts: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())
    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            if any(cells):
                rows.append("| " + " | ".join(cells) + " |")
        if rows:
            parts.append("\n".join(rows))
    return "\n\n".join(parts).strip()


def _extract_xlsx(path: Path) -> str:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    parts: list[str] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            raw_rows: list[list[str]] = []
            for row in ws.iter_rows(values_only=True, max_row=500):
                vals = ["" if v is None else str(v).strip() for v in row]
                if any(vals):
                    raw_rows.append(vals)
            if not raw_rows:
                continue
            max_cols = max(len(r) for r in raw_rows)
            non_empty_cols = [
                col_idx
                for col_idx in range(max_cols)
                if any(col_idx < len(r) and r[col_idx] for r in raw_rows)
            ]
            if not non_empty_cols:
                continue
            md_rows = [
                "| " + " | ".join(r[c] if c < len(r) else "" for c in non_empty_cols) + " |"
                for r in raw_rows
            ]
            parts.append(f"### Sheet: {sheet_name}\n" + "\n".join(md_rows))
    finally:
        wb.close()
    return "\n\n".join(parts).strip()


def _extract_csv(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    reader = csv.reader(io.StringIO(raw))
    rows = []
    for idx, row in enumerate(reader):
        if idx >= 500:
            break
        if any(cell.strip() for cell in row):
            rows.append("| " + " | ".join(cell.strip() for cell in row) + " |")
    return "\n".join(rows).strip()


def extract_text_from_file(path: Path, mime_type: str, original_name: str) -> tuple[str | None, str]:
    """Extract text from supported files.

    Returns (extracted_text_or_None, status_hint) where status_hint is 'indexed' or 'skipped'.
    """
    ext = Path(original_name or path.name).suffix.lower()
    mime = (mime_type or "").lower()

    if ext == ".pdf" or mime == "application/pdf":
        text = _extract_pdf(path)
        return (text, "indexed") if text else (None, "skipped")

    if ext == ".docx" or "wordprocessingml" in mime:
        text = _extract_docx(path)
        return (text, "indexed") if text else (None, "skipped")

    if ext == ".xlsx" or "spreadsheetml" in mime:
        text = _extract_xlsx(path)
        return (text, "indexed") if text else (None, "skipped")

    if ext == ".csv" or mime == "text/csv":
        text = _extract_csv(path)
        return (text, "indexed") if text else (None, "skipped")

    if ext in TEXT_EXTENSIONS or mime.startswith("text/"):
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        return (text, "indexed") if text else (None, "skipped")

    if ext in IMAGE_EXTENSIONS or mime.startswith("image/"):
        gateway = get_ai_gateway()
        desc = gateway.describe_image(path.read_bytes(), mime_type=mime or "image/png")
        return (desc, "indexed") if desc else (None, "skipped")

    # Binary / archive / CAD / video / unknown file type: keep downloadable without error
    return None, "skipped"


def index_file_asset(file_asset: FileAsset) -> int:
    """Extract & index a FileAsset into KnowledgeChunk.

    For binary/non-text file types, marks status='skipped' and indexes a searchable metadata chunk
    so team members can still discover and download the file via Ask AI.
    """
    gateway = get_ai_gateway()
    try:
        full_path = resolve_stored_path(file_asset.stored_path)
        text, status_hint = extract_text_from_file(
            full_path,
            file_asset.mime_type,
            file_asset.original_name,
        )

        # Clear old chunks for idempotent re-indexing
        KnowledgeChunk.objects.filter(
            source_type=KnowledgeChunk.SourceType.FILE,
            ref_id=file_asset.id,
        ).delete()

        if text:
            pieces = chunk_text(text)
            final_status = FileAsset.ExtractedStatus.INDEXED
        else:
            channel_label = f"#{file_asset.channel.slug}" if file_asset.channel else file_asset.source
            pieces = [
                f"ไฟล์แนบ: {file_asset.original_name} | ประเภท: {file_asset.mime_type} | "
                f"ขนาด: {file_asset.size_bytes} bytes | อัปโหลดโดย: {file_asset.uploaded_by_name} | "
                f"ช่องทาง: {channel_label}"
            ]
            final_status = FileAsset.ExtractedStatus.SKIPPED

        vectors = gateway.embed_texts(pieces)
        chunks = [
            KnowledgeChunk(
                source_type=KnowledgeChunk.SourceType.FILE,
                ref_id=file_asset.id,
                title=file_asset.original_name,
                content=piece,
                source_url=file_asset.download_url,
                embedding_model=gateway.embedding_model,
                embedding_json=vec,
            )
            for piece, vec in zip(pieces, vectors, strict=True)
        ]
        KnowledgeChunk.objects.bulk_create(chunks)

        file_asset.extracted_status = final_status
        file_asset.error_message = ""
        file_asset.save(update_fields=["extracted_status", "error_message"])
        return len(chunks)
    except Exception as exc:
        logger.exception("Failed extracting FileAsset %s: %s", file_asset.id, exc)
        file_asset.extracted_status = FileAsset.ExtractedStatus.FAILED
        file_asset.error_message = str(exc)[:1000]
        file_asset.save(update_fields=["extracted_status", "error_message"])
        return 0
