"""Validação de upload por assinatura binária (não confia em extensão nem Content-Type)."""

import io
import zipfile
from dataclasses import dataclass
from pathlib import PurePath

from app.core.errors import PayloadTooLargeError, ValidationFailedError

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TXT_MIME = "text/plain"
ALLOWED_EXTENSIONS = {".pdf": PDF_MIME, ".docx": DOCX_MIME, ".txt": TXT_MIME}


@dataclass(frozen=True, slots=True)
class ValidatedFile:
    filename: str
    mime_type: str
    size: int


def safe_filename(name: str) -> str:
    """Remove diretórios e caracteres de controle; evita path traversal no nome exibido."""
    base = PurePath(name.replace("\\", "/")).name
    cleaned = "".join(c for c in base if c.isprintable() and c not in '<>:"/\\|?*').strip()
    return cleaned[:200] or "document"


def _is_docx(data: bytes) -> bool:
    if not data.startswith(b"PK\x03\x04"):
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
            # Proteção contra zip bomb: soma dos tamanhos descompactados.
            if sum(i.file_size for i in zf.infolist()) > 500 * 1024 * 1024:
                return False
            return "[Content_Types].xml" in names and "word/document.xml" in names
    except zipfile.BadZipFile:
        return False


def _is_text(data: bytes) -> bool:
    sample = data[:8192]
    if b"\x00" in sample:
        return False
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError:
        # Aceita encodings de 8 bits comuns se a maior parte for imprimível.
        printable = sum(32 <= b < 127 or b in (9, 10, 13) or b >= 160 for b in sample)
        return printable / max(len(sample), 1) > 0.95


def validate_upload(filename: str, data: bytes, max_bytes: int) -> ValidatedFile:
    name = safe_filename(filename)
    ext = PurePath(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationFailedError("Unsupported file type. Allowed: PDF, DOCX, TXT")
    if len(data) == 0:
        raise ValidationFailedError("File is empty")
    if len(data) > max_bytes:
        raise PayloadTooLargeError(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit")
    mime = ALLOWED_EXTENSIONS[ext]
    ok = {
        PDF_MIME: data[:1024].lstrip().startswith(b"%PDF-"),
        DOCX_MIME: _is_docx(data),
        TXT_MIME: _is_text(data),
    }[mime]
    if not ok:
        raise ValidationFailedError("File content does not match its extension")
    return ValidatedFile(filename=name, mime_type=mime, size=len(data))
