"""API FastAPI + SSE + PWA pour surveiller le bot depuis l'iPhone."""
from __future__ import annotations

import asyncio
import hmac
import json
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings, get_settings
from .engine import Engine

STATIC = os.path.join(os.path.dirname(__file__), "static")


def create_app(s: Settings | None = None, engine: Engine | None = None, autostart: bool = True) -> FastAPI:
    s = s or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = engine or Engine(s)
        task = asyncio.create_task(app.state.engine.run()) if autostart else None
        yield
        if task:
            app.state.engine.running = False
            task.cancel()

    app = FastAPI(title="Scalper", lifespan=lifespan)

    def auth(request: Request) -> None:
        if not s.dash_token:
            return
        tok = request.headers.get("x-token") or request.query_params.get("token") or ""
        if not hmac.compare_digest(tok, s.dash_token):
            raise HTTPException(401, "jeton invalide")

    def eng(request: Request) -> Engine:
        return request.app.state.engine

    @app.get("/api/health")
    async def health(e: Engine = Depends(eng)):
        return {"ok": True, "last_cycle": e.last_cycle, "mode": s.mode}

    @app.get("/api/state", dependencies=[Depends(auth)])
    async def state(e: Engine = Depends(eng)):
        return e.state()

    @app.get("/api/trades", dependencies=[Depends(auth)])
    async def trades(limit: int = 50, e: Engine = Depends(eng)):
        rows = e.store.closed_trades(min(limit, 200))
        for r in rows:
            r["reasons"] = json.loads(r["reasons"] or "[]")
        return rows

    @app.get("/api/equity", dependencies=[Depends(auth)])
    async def equity(e: Engine = Depends(eng)):
        return e.store.equity_curve()

    @app.get("/api/signals", dependencies=[Depends(auth)])
    async def signals(e: Engine = Depends(eng)):
        return e.store.signals()

    @app.get("/api/logs", dependencies=[Depends(auth)])
    async def logs(e: Engine = Depends(eng)):
        return e.store.logs()

    @app.get("/api/stream", dependencies=[Depends(auth)])
    async def stream(request: Request, e: Engine = Depends(eng)):
        async def gen():
            while not await request.is_disconnected():
                yield f"data: {json.dumps(e.state(), default=str)}\n\n"
                await asyncio.sleep(3)
        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/kill", dependencies=[Depends(auth)])
    async def kill(e: Engine = Depends(eng)):
        await e.kill()
        return {"ok": True}

    @app.post("/api/pause", dependencies=[Depends(auth)])
    async def pause(e: Engine = Depends(eng)):
        e.risk.st.paused = not e.risk.st.paused
        return {"paused": e.risk.st.paused}

    @app.post("/api/resume", dependencies=[Depends(auth)])
    async def resume(e: Engine = Depends(eng)):
        e.resume()
        return {"ok": True}

    @app.get("/")
    async def index():
        return FileResponse(os.path.join(STATIC, "index.html"), headers={"Cache-Control": "no-cache"})

    app.mount("/", StaticFiles(directory=STATIC), name="static")
    return app
