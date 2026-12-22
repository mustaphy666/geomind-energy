"""Bound application storage for a single API worker, after multipart parsing."""
import os
from pathlib import Path
from threading import Lock

from fastapi import HTTPException, UploadFile

FILE_LIMIT = int(os.getenv("GEOMIND_MAX_FILE_BYTES", 20 * 1024**2))
STORE_LIMIT = int(os.getenv("GEOMIND_MAX_STORE_BYTES", 500 * 1024**2))
_lock = Lock()


def validate_upload(file: UploadFile, suffix: str) -> None:
    if not (file.filename or "").lower().endswith(suffix):
        raise HTTPException(400, f"Expected a {suffix} file.")
    if file.size is not None and file.size > FILE_LIMIT:
        raise HTTPException(413, "File exceeds the configured upload limit.")
    header = file.file.read(4096)
    file.file.seek(0)
    if not header.strip():
        raise HTTPException(422, "Empty upload.")
    if suffix == ".pdf" and not header.startswith(b"%PDF-"):
        raise HTTPException(422, "Invalid PDF header.")
    if suffix == ".las" and b"\x00" in header:
        raise HTTPException(422, "Expected a text LAS log.")


def save_upload(file: UploadFile, filename: str) -> None:
    path = Path(filename)
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        used = 0
        for item in path.parent.iterdir():
            try:
                if item.is_file():
                    used += item.stat().st_size
            except FileNotFoundError:
                continue  # A rejected upload was removed during the scan.
        written = 0
        created = False
        try:
            with path.open("xb") as output:
                created = True
                while chunk := file.file.read(65536):
                    written += len(chunk)
                    if written > FILE_LIMIT:
                        raise HTTPException(413, "File exceeds the configured upload limit.")
                    if used + written > STORE_LIMIT:
                        raise HTTPException(507, "Upload storage full. Contact the administrator.")
                    output.write(chunk)
        except Exception:
            if created:
                path.unlink(missing_ok=True)
            raise
