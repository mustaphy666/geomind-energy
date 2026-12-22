"""Single-worker private preview safeguards."""
import asyncio
from collections import Counter, deque
from contextlib import asynccontextmanager, suppress
import logging
import math
import os
from pathlib import Path
import re
import time

from fastapi.responses import JSONResponse


class Window:
    """Rolling minute. Calls run on the API event loop without yielding."""
    def __init__(self, limit, capacity=4096):
        if limit < 1:
            raise ValueError("Request limit must be positive")
        self.limit = limit
        self.capacity = capacity
        self.events = {}

    def retry(self, key, now):
        if key not in self.events and len(self.events) >= self.capacity:
            self.events = {k: q for k, q in self.events.items() if q[-1] > now - 60}
            if len(self.events) >= self.capacity:
                return 60
        q = self.events.setdefault(key, deque())
        while q and q[0] <= now - 60:
            q.popleft()
        if len(q) >= self.limit:
            return max(1, math.ceil(q[0] + 60 - now))
        q.append(now)
        return 0


def throttle(seconds):
    return JSONResponse({"detail": "Too many requests. Please retry later."},
                        status_code=429, headers={"Retry-After": str(seconds),
                                                  "Cache-Control": "no-store"})


def purge(folder, cutoff):
    if folder.is_symlink() or not folder.is_dir():
        return
    for path in folder.glob("*.las"):
        if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\.las", path.name):
            continue
        try:
            if not path.is_symlink() and path.is_file() and path.stat().st_mtime <= cutoff:
                path.unlink()
        except OSError:
            logging.exception("Private log cleanup failed")


active = Counter()
sweeping = {}
hours = int(os.getenv("GEOMIND_RETENTION_HOURS", "0"))
if hours < 0:
    raise ValueError("Retention must be nonnegative")


async def sweep(root, cutoff):
    if root.is_symlink() or not root.is_dir():
        return
    for folder in root.iterdir():
        if active[folder] or folder in sweeping:
            continue
        done = sweeping[folder] = asyncio.Event()
        try:
            await asyncio.to_thread(purge, folder, cutoff)
        except OSError:
            logging.exception("Cannot scan private uploads")
        finally:
            sweeping.pop(folder)
            done.set()


async def periodic():
    while True:
        try:
            await sweep(Path("private_logs"), time.time() - hours * 3600)
        except OSError:
            logging.exception("Cannot scan private log root")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app):
    if not hours or not app.state.private:
        yield
        return
    task = asyncio.create_task(periodic())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
