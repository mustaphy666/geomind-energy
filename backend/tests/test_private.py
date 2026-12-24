import asyncio
import hashlib
from pathlib import Path

import httpx
import pytest
from app import main


def test_required_keys(monkeypatch):
    monkeypatch.delenv("GEOMIND_ACCESS_KEYS", raising=False)
    monkeypatch.setenv("GEOMIND_REQUIRE_AUTH", "1")
    with pytest.raises(RuntimeError):
        main.accounts()


def test_guest_is_off_unless_enabled(monkeypatch):
    monkeypatch.setenv("GEOMIND_ACCESS_KEYS", '{"alice": "%s"}' % hashlib.sha256(b"alice").hexdigest())
    monkeypatch.delenv("GEOMIND_GUEST", raising=False)
    assert list(main.accounts().values()) == ["alice"]
    monkeypatch.setenv("GEOMIND_GUEST", "1")
    assert sorted(main.accounts().values()) == ["alice", "guest"]


def test_guest_cannot_reach_private_wells(tmp_path, monkeypatch):
    data = (Path(__file__).parent / "fixtures/Demo01_m.las").read_bytes()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(main, "USERS", {hashlib.sha256(x.encode()).hexdigest(): x for x in ["alice", "guest"]})

    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as c:
            assert (await c.get("/")).json()["guest"] is True
            c.headers["Authorization"] = "Bearer alice"
            well = (await c.post("/welllogs/upload", files={"file": ("demo.las", data)})).json()["well_id"]
            c.headers["Authorization"] = "Bearer guest"
            for step in ("analyze", "trust", "uncertainty"):
                assert (await c.post(f"/petrophysics/{step}/{well}", json={})).status_code == 404
    asyncio.run(check())


def test_private_well(tmp_path, monkeypatch):
    data = (Path(__file__).parent / "fixtures/Demo01_m.las").read_bytes()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(main, "USERS", {hashlib.sha256(x.encode()).hexdigest(): x for x in ["alice","bob"]})

    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as c:
            assert (await c.post("/welllogs/upload")).status_code == 401
            c.headers["Authorization"] = "Bearer alice"
            uploaded = await c.post("/welllogs/upload", files={"file": ("demo.las", data)})
            url = "/petrophysics/analyze/" + uploaded.json()["well_id"]
            assert (await c.post(url, json={})).status_code == 200
            assert (await c.post(url, json={"include_ai": True})).status_code == 403
            c.headers["Authorization"] = "Bearer bob"
            assert (await c.post(url, json={})).status_code == 404
    asyncio.run(check())
