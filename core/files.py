"""Kiểm tra an toàn tệp đính kèm 2 lớp (đuôi tệp + Magic Bytes) và lưu ngoài webroot (Đặc tả 9.1)."""

import io
import os
import uuid
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

ALLOWED_EXTENSIONS = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

OLE2_MAGIC = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
ZIP_MAGICS = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")

OOXML_REQUIRED_PREFIX = {
    ".docx": "word/",
    ".xlsx": "xl/",
    ".pptx": "ppt/",
}


def _verify_magic_bytes(ext: str, data: bytes) -> bool:
    if len(data) < 4:
        return False
    if ext in (".jpg", ".jpeg"):
        return data.startswith(b"\xFF\xD8\xFF")
    if ext == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == ".gif":
        return data.startswith(b"GIF87a") or data.startswith(b"GIF89a")
    if ext == ".webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext == ".pdf":
        return data.startswith(b"%PDF-")
    if ext in (".doc", ".xls"):
        return data.startswith(OLE2_MAGIC)
    if ext in OOXML_REQUIRED_PREFIX:
        if not data.startswith(ZIP_MAGICS):
            return False
        try:
            with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
                names = zf.namelist()
                if "[Content_Types].xml" not in names:
                    return False
                prefix = OOXML_REQUIRED_PREFIX[ext]
                return any(n.startswith(prefix) for n in names)
        except zipfile.BadZipFile:
            return False
    return False


def validate_and_store_upload(uploaded_file) -> dict:
    """
    Kiểm tra 2 lớp (phần mở rộng + Magic Bytes) và kích thước <= 25 MB.
    Lưu tệp vào thư mục ngoài webroot (data/uploads/<uuid>) rồi trả metadata.
    """
    original_name = os.path.basename((uploaded_file.name or "").strip())
    if not original_name:
        raise ValidationError("Tên tệp không hợp lệ.")

    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f"Định dạng tệp '{ext or '(không rõ)'}' không được hỗ trợ. "
            "Chỉ chấp nhận JPG, PNG, GIF, WEBP, PDF, Word, Excel, PowerPoint."
        )

    size = uploaded_file.size or 0
    if size <= 0:
        raise ValidationError("Không chấp nhận tệp rỗng (0 byte).")
    if size > settings.MAX_ATTACHMENT_BYTES:
        raise ValidationError("Dung lượng tệp vượt quá giới hạn tối đa 25 MB.")

    raw_bytes = uploaded_file.read()
    if len(raw_bytes) == 0:
        raise ValidationError("Không chấp nhận tệp rỗng (0 byte).")
    if len(raw_bytes) > settings.MAX_ATTACHMENT_BYTES:
        raise ValidationError("Dung lượng tệp vượt quá giới hạn tối đa 25 MB.")

    if not _verify_magic_bytes(ext, raw_bytes):
        raise ValidationError(
            f"Nội dung tệp '{original_name}' không khớp với định dạng {ext}. "
            "Hệ thống đã chặn tệp giả mạo hoặc bị hỏng."
        )

    storage_key = f"{uuid.uuid4().hex}{ext}"
    dest_path = Path(settings.UPLOADS_DIR) / storage_key
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(raw_bytes)

    return {
        "original_name": original_name[:255],
        "storage_key": storage_key,
        "mime_type": ALLOWED_EXTENSIONS[ext],
        "size_bytes": len(raw_bytes),
    }


def attachment_file_path(storage_key: str) -> Path:
    # Chặn path traversal bằng cách chỉ lấy basename
    safe_key = os.path.basename(storage_key)
    return Path(settings.UPLOADS_DIR) / safe_key


def remove_stored_file(storage_key: str) -> None:
    path = attachment_file_path(storage_key)
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Xem nhanh nội bộ 100% cho Excel (.xlsx) và Word (.docx) trên tab trình duyệt
# ---------------------------------------------------------------------------

MAX_XLSX_PREVIEW_ROWS = 500
MAX_XLSX_PREVIEW_COLS = 50


def _col_letter(idx: int) -> str:
    """Chuyển chỉ số cột 1-based sang chữ cái Excel (1->A, 27->AA)."""
    result = []
    n = idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result.append(chr(65 + rem))
    return "".join(reversed(result))


def _format_cell_value(val) -> str:
    from datetime import date, datetime

    if val is None:
        return ""
    if isinstance(val, datetime):
        if val.hour == 0 and val.minute == 0 and val.second == 0:
            return val.strftime("%d/%m/%Y")
        return val.strftime("%d/%m/%Y %H:%M")
    if isinstance(val, date):
        return val.strftime("%d/%m/%Y")
    if isinstance(val, float):
        if val.is_integer():
            return f"{int(val):,}".replace(",", ".")
        return f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return str(val)


def parse_xlsx_preview(path: Path, sheet_index: int = 0) -> dict:
    """Đọc file .xlsx bằng openpyxl (read_only, data_only) thành dữ liệu bảng an toàn."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet_names = list(wb.sheetnames)
        if not sheet_names:
            return {"sheet_names": [], "active_sheet": 0, "headers": [], "rows": [], "truncated": False}
        active_idx = sheet_index if 0 <= sheet_index < len(sheet_names) else 0
        ws = wb[sheet_names[active_idx]]

        raw_rows = []
        truncated = False
        max_col_used = 0
        for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
            if r_idx > MAX_XLSX_PREVIEW_ROWS:
                truncated = True
                break
            limited = list(row[:MAX_XLSX_PREVIEW_COLS])
            if len(row) > MAX_XLSX_PREVIEW_COLS:
                truncated = True
            # Tìm cột cuối cùng có dữ liệu trên dòng này
            last_non_empty = 0
            for c_i, cell in enumerate(limited, start=1):
                if cell is not None and str(cell).strip() != "":
                    last_non_empty = c_i
            if last_non_empty > max_col_used:
                max_col_used = last_non_empty
            raw_rows.append((r_idx, limited))

        # Cắt bỏ các dòng hoàn toàn trống ở cuối sheet
        while raw_rows and all(c is None or str(c).strip() == "" for c in raw_rows[-1][1]):
            raw_rows.pop()

        col_count = max(max_col_used, 1)
        headers = [_col_letter(i) for i in range(1, col_count + 1)]
        formatted_rows = [
            {
                "num": r_num,
                "cells": [_format_cell_value(cells[i] if i < len(cells) else None) for i in range(col_count)],
            }
            for r_num, cells in raw_rows
        ]
        return {
            "sheet_names": sheet_names,
            "active_sheet": active_idx,
            "headers": headers,
            "rows": formatted_rows,
            "truncated": truncated,
            "max_rows": MAX_XLSX_PREVIEW_ROWS,
        }
    finally:
        wb.close()


def parse_docx_preview(path: Path) -> list[dict]:
    """Đọc file .docx theo đúng thứ tự đoạn văn & bảng gốc (python-docx), trả về các khối an toàn cho template."""
    from docx import Document
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(path)
    blocks = []
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            p = Paragraph(child, doc)
            text = p.text.strip()
            if not text:
                continue
            style_name = (p.style.name or "").lower() if p.style else ""
            if "heading 1" in style_name or "title" in style_name:
                kind = "h1"
            elif "heading 2" in style_name:
                kind = "h2"
            elif "heading 3" in style_name:
                kind = "h3"
            else:
                kind = "p"
            runs = [
                {
                    "text": r.text,
                    "bold": bool(r.bold),
                    "italic": bool(r.italic),
                    "underline": bool(r.underline),
                }
                for r in p.runs
                if r.text
            ]
            blocks.append({"kind": kind, "text": text, "runs": runs})
        elif isinstance(child, CT_Tbl):
            tbl = Table(child, doc)
            table_rows = []
            for row in tbl.rows:
                table_rows.append([cell.text.strip() for cell in row.cells])
            if table_rows:
                blocks.append({"kind": "table", "rows": table_rows})
    return blocks

