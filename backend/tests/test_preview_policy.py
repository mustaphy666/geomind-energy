import asyncio
import hashlib
import os
import uuid

import httpx

from app import main
from app.services import preview_policy as policy


def test_rolling_minute():
    limit = policy.Window(2)
    assert [limit.retry("a", t) for t in [0, 15, 59.1, 60, 61]] == [0, 0, 1, 0, 14]


def test_bounded_clients():
    limit = policy.Window(1, capacity=1)
    assert limit.retry("a", 0) == 0
    assert limit.retry("b", 1) > 0
    assert limit.retry("b", 60) == 0


def test_private_limits(monkeypatch):
    users = {hashlib.sha256(x.encode()).hexdigest(): x for x in ("a", "b")}
    monkeypatch.setattr(main, "USERS", users)
    monkeypatch.setattr(main, "failed", policy.Window(1))
    monkeypatch.setattr(main, "requests", policy.Window(1))

    async def run():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            assert (await client.get("/session")).status_code == 401
            assert (await client.get("/session")).status_code == 429
            client.headers["Authorization"] = "Bearer a"
            assert (await client.get("/session")).status_code == 200
            response = await client.post("/welllogs/upload")
            assert response.status_code == 429
            assert 1 <= int(response.headers["retry-after"]) <= 60
            client.headers["Authorization"] = "Bearer b"
            assert (await client.get("/session")).status_code == 200
    asyncio.run(run())


def test_cleanup_scope(tmp_path):
    root = tmp_path / "private_logs"
    folder = root / "a"
    folder.mkdir(parents=True)
    old = folder / f"{uuid.uuid4()}.las"
    fresh = folder / f"{uuid.uuid4()}.las"
    keep = [folder / "notes.las", folder / f"{uuid.uuid4()}.pdf", tmp_path / old.name]
    for file in [old, *keep]:
        file.write_text("old")
        os.utime(file, (100, 100))
    fresh.write_text("fresh")
    link = folder / f"{uuid.uuid4()}.las"
    link.symlink_to(keep[-1])
    (root / "alias").symlink_to(folder, target_is_directory=True)
    policy.active[folder] = 1
    try:
        asyncio.run(policy.sweep(root, 100))
        assert old.exists()
    finally:
        del policy.active[folder]
    asyncio.run(policy.sweep(root, 100))
    assert not old.exists()
    assert all(p.exists() for p in [fresh, link, *keep])
