"""The only place that writes an uploaded file to disk."""
import os
import re
import uuid
import zipfile
from dataclasses import dataclass
from typing import Iterable

from fastapi import HTTPException, UploadFile
from werkzeug.utils import secure_filename

from app.core.config import settings

MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
OFFICE_MAIN_PART = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml"}
BINARY_SIGNATURES = (b"%PDF-", b"PK\x03\x04", b"\x89PNG", b"\xff\xd8\xff", b"MZ", b"\x7fELF")
MAX_UNPACKED_BYTES = 200 * 1024 * 1024

@dataclass
class StoredFile:
    filename: str  # the user's name for it, for display only
    path: str
    size_bytes: int
    mime_type: str

def save_upload(file: UploadFile, allowed_extensions: Iterable[str]) -> StoredFile:
    """Check an upload and store it under a new random name."""
    # Keep the last path component only, for both / and \ separators
    filename = re.split(r"[/\\]", file.filename or "")[-1].replace("\x00", "").strip()
    stem, ext = os.path.splitext(filename)
    ext = ext.lower()
    if ext not in allowed_extensions:
        allowed = ", ".join(sorted(e[1:].upper() for e in allowed_extensions))
        raise HTTPException(status_code=400, detail=f"Unsupported file format '{ext}'. Allowed: {allowed}")

    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    content = file.file.read(limit + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > limit:
        raise HTTPException(status_code=413, detail=f"The file is larger than the {settings.MAX_UPLOAD_MB} MB limit")
    _check_content(file, content, ext)

    # The random prefix makes every stored name unique; "x" mode refuses to overwrite regardless
    path = os.path.join(settings.STORAGE_PATH, f"{uuid.uuid4().hex}_{secure_filename(stem)[:80]}{ext}")
    with open(path, "xb") as f:
        f.write(content)
    return StoredFile(filename=stem[:240] + ext, path=path, size_bytes=len(content), mime_type=MIME_TYPES[ext])

def _check_content(file: UploadFile, content: bytes, ext: str) -> None:
    mismatch = HTTPException(status_code=415, detail=f"The file's content is not a valid {ext[1:].upper()} file")

    if ext == ".pdf":
        ok = b"%PDF-" in content[:1024]
    elif ext == ".png":
        ok = content.startswith(b"\x89PNG\r\n\x1a\n")
    elif ext in (".jpg", ".jpeg"):
        ok = content.startswith(b"\xff\xd8\xff")
    elif ext in OFFICE_MAIN_PART:
        file.file.seek(0)
        try:
            with zipfile.ZipFile(file.file) as archive:
                members = archive.infolist()
        except zipfile.BadZipFile:
            raise mismatch
        if sum(m.file_size for m in members) > MAX_UNPACKED_BYTES:
            raise HTTPException(status_code=413, detail="The file is too large when unpacked")
        ok = OFFICE_MAIN_PART[ext] in {m.filename for m in members}
    else:
        head = content[:8192]
        control = sum(1 for b in head if b < 32 and b not in b"\t\n\r\f\x1b")
        ok = not head.startswith(BINARY_SIGNATURES) and control <= len(head) * 0.3
    if not ok:
        raise mismatch
