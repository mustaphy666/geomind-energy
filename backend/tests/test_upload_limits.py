from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile
import asyncio
import httpx

from app.main import app
from app.services import upload_limits as limits


@pytest.mark.parametrize("route,name,mime,data,status", [
    ("welllogs", "empty.las", "text/plain", b"", 422),
    ("welllogs", "binary.las", "text/plain", b"abc\x00", 422),
    ("documents", "bad.pdf", "application/pdf", b"hello", 422),
    ("documents", "large.pdf", "application/pdf", b"%PDF-12345", 413),
    ("welllogs", "large.LAS", "text/plain", b"123456789", 413),
])
def test_reject_before_processing(tmp_path, monkeypatch, route, name, mime, data, status):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(limits, "FILE_LIMIT", 8)
    async def upload():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post(f"/{route}/upload", files={"file": (name, data, mime)})

    response = asyncio.run(upload())
    assert response.status_code == status
    assert not list(tmp_path.iterdir())


def test_limit_preserves_existing_files(tmp_path, monkeypatch):
    monkeypatch.setattr(limits, "STORE_LIMIT", 4)
    saved = tmp_path / "saved.las"
    limits.save_upload(UploadFile(BytesIO(b"1234")), str(saved))
    with pytest.raises(HTTPException) as err:
        limits.save_upload(UploadFile(BytesIO(b"x")), str(tmp_path / "next.las"))
    assert err.value.status_code == 507
    assert list(tmp_path.iterdir()) == [saved]
    assert saved.read_bytes() == b"1234"


def test_partial_write_cleanup(tmp_path, monkeypatch):
    monkeypatch.setattr(limits, "FILE_LIMIT", 65536)
    with pytest.raises(HTTPException) as err:
        limits.save_upload(UploadFile(BytesIO(b"x"*65537)), str(tmp_path / "partial.las"))
    assert err.value.status_code == 413
    assert not list(tmp_path.iterdir())
