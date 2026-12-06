"""Serveur FastAPI : API de recherche en flux (SSE) + interface PWA."""
from __future__ import annotations

import asyncio
import json
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, net
from .detect import TYPES, detect
from .search import RUNNERS, run_search
from .sources import email as email_src
from .sources import username as username_src

VERSION = "1.0.0"
COOKIE = "osint_token"
MAX_PARALLEL_SEARCHES = 4
_search_slots = asyncio.Semaphore(MAX_PARALLEL_SEARCHES)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Préchargement de la base maigret en tâche de fond (premier scan plus rapide)
    if username_src.maigret_available():
        asyncio.create_task(username_src.get_db())
    yield
    await net.close()


app = FastAPI(title="OSINT//FR", version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None)


def _authorized(request: Request) -> bool:
    if not config.AUTH_ENABLED:
        return True
    given = request.cookies.get(COOKIE) or request.headers.get("x-token") or ""
    return bool(given) and secrets.compare_digest(given, config.TOKEN)


def _require(request: Request) -> None:
    if not _authorized(request):
        raise HTTPException(status_code=401, detail="Jeton requis")


SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (
        b"content-security-policy",
        b"default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; "
        b"script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
    ),
]


class SecurityHeaders:
    """Middleware ASGI pur : n'altère pas le streaming SSE ni la détection de déconnexion."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                names = {k.lower() for k, _ in message.get("headers", [])}
                message["headers"] = list(message.get("headers", [])) + [h for h in SECURITY_HEADERS if h[0] not in names]
            await send(message)

        await self.app(scope, receive, send_wrapper)


app.add_middleware(SecurityHeaders)


class Login(BaseModel):
    token: str


@app.post("/api/login")
async def login(body: Login, request: Request):
    if config.AUTH_ENABLED and not secrets.compare_digest(body.token.strip(), config.TOKEN):
        await asyncio.sleep(1.0)  # freine le bruteforce
        raise HTTPException(status_code=401, detail="Jeton invalide")
    resp = JSONResponse({"ok": True})
    resp.set_cookie(
        COOKIE,
        config.TOKEN,
        max_age=60 * 60 * 24 * 90,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return resp


@app.post("/api/logout")
async def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE)
    return resp


@app.get("/api/status")
async def status(request: Request):
    return {
        "app": "OSINT//FR",
        "version": VERSION,
        "auth": config.AUTH_ENABLED,
        "authorized": _authorized(request),
        "zone": "FR",
        "modules": {k: TYPES[k] for k in RUNNERS},
        "maigret": username_src.maigret_available(),
        "holehe_sites": len(email_src._load_holehe()) if _authorized(request) else None,
        "scopes": username_src.SCOPES,
        "default_scope": username_src.DEFAULT_SCOPE,
    }


@app.get("/api/detect")
async def api_detect(q: str, request: Request):
    _require(request)
    d = detect(q)
    d["label"] = TYPES.get(d["type"], d["type"])
    return d


def _sse(ev: dict) -> bytes:
    return f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode()


@app.get("/api/search")
async def api_search(
    request: Request,
    q: str,
    kind: str = Query("auto", alias="type"),
    scope: str = username_src.DEFAULT_SCOPE,
    timeout: int = 8,
    dep: str = "",
):
    _require(request)
    q = q.strip()
    if not q or len(q) > 300:
        raise HTTPException(status_code=400, detail="Requête vide ou trop longue")
    opts = {"scope": scope, "timeout": timeout, "dep": dep[:3]}
    forced = kind if kind in RUNNERS else None

    queue: asyncio.Queue = asyncio.Queue()

    async def emit(ev: dict) -> None:
        await queue.put(ev)

    async def worker():
        try:
            async with _search_slots:
                await run_search(q, forced, opts, emit)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            await queue.put({"type": "log", "module": "core", "level": "err", "msg": f"{type(e).__name__}: {e}"})
            await queue.put({"type": "done", "elapsed": 0})

    task = asyncio.create_task(worker())

    async def stream():
        try:
            yield b": ok\n\n"
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    if await request.is_disconnected():
                        break
                    yield b": ping\n\n"  # garde la connexion ouverte (iOS / proxies)
                    continue
                yield _sse(ev)
                if ev.get("type") == "done":
                    break
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ------------------------------------------------------------------ interface

@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    return FileResponse(config.STATIC_DIR / "sw.js", media_type="application/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest", include_in_schema=False)
async def manifest():
    return FileResponse(config.STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(config.STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")
