import hashlib
import json
import re
from pathlib import Path
from fastapi import Request
from fastapi.responses import JSONResponse
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.documents import router as documents_router
from app.api.chat import router as chat_router
from app.api.welllogs import router as welllogs_router
from app.api.petrophysics import router as petrophysics_router
app = FastAPI(
    title="GeoMind AI",
    version="0.1.0"
)


def accounts():
    raw = os.getenv("GEOMIND_ACCESS_KEYS")
    if raw is None:
        if os.getenv("GEOMIND_REQUIRE_AUTH", "0") != "0":
            raise RuntimeError("Private mode requires GEOMIND_ACCESS_KEYS")
        return {}
    keys = json.loads(raw)
    if not isinstance(keys, dict) or not keys or not all(
        re.fullmatch("[a-z0-9_-]{1,48}", name)
        and isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest)
        for name, digest in keys.items()
    ) or len(set(keys.values())) != len(keys):
        raise RuntimeError("Invalid private account configuration")
    return {digest: name for name, digest in keys.items()}


USERS = accounts()


@app.middleware("http")
async def authorize(request: Request, call_next):
    request.state.log_dir = Path("well_logs")
    request.state.account = None
    if USERS and request.url.path != "/":
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        account = USERS.get(hashlib.sha256(token.encode()).hexdigest())
        if not token or scheme.lower() != "bearer" or not account:
            return JSONResponse({"detail": "Access key required"}, status_code=401,
                                headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"})
        request.state.account = account
        request.state.log_dir = Path("private_logs") / account
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/session")
async def session(request: Request):
    return {"account": request.state.account}


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip().rstrip("/") for origin in
        os.getenv("GEOMIND_FRONTEND_ORIGINS", "http://localhost:3000").split(",")
        if origin.strip() and "*" not in origin
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if not USERS:
    app.include_router(documents_router)
    app.include_router(chat_router)
app.include_router(welllogs_router)
app.include_router(
    petrophysics_router
)
@app.get("/")
def root():
    return {
        "message": "Welcome to GeoMind AI 🚀"
    }
