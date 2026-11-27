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
