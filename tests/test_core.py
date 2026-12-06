"""Tests hors ligne : détection, téléphone, maigret sur un faux site local, API + authentification."""
from __future__ import annotations

import asyncio
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

os.environ.setdefault("OSINT_TOKEN", "test-token")

from app.detect import detect, luhn_ok  # noqa: E402
from app.sources import dorks, phone, username  # noqa: E402


@pytest.mark.parametrize(
    "query,kind",
    [
        ("jean.dupont@gmail.com", "email"),
        ("06 12 34 56 78", "phone"),
        ("+33 6 12 34 56 78", "phone"),
        ("06.12.34.56.78", "phone"),
        ("424761419", "siren"),
        ("424 761 419 00045", "siren"),
        ("ovh.fr", "domain"),
        ("https://www.service-public.fr/particuliers", "domain"),
        ("8.8.8.8", "ip"),
        ("2a01:e0a::1", "ip"),
        ("8 boulevard du Port 80000 Amiens", "address"),
        ("12 rue de la Paix Paris", "address"),
        ("Octave Klaba", "person"),
        ("Boulangerie Paul", "company"),
        ("soxoj", "username"),
        ("@dark_angel_59", "username"),
    ],
)
def test_detect(query, kind):
    assert detect(query)["type"] == kind


def test_luhn():
    assert luhn_ok("424761419")
    assert not luhn_ok("424761418")


def test_phone_variants():
    v = dorks.phone_variants("0612345678")
    assert "06 12 34 56 78" in v and "+33612345678" in v and "06.12.34.56.78" in v


def _collect(coro_fn, *args):
    events: list[dict] = []

    async def emit(ev):
        events.append(ev)

    asyncio.run(coro_fn(*args, emit))
    return events


def test_phone_demarchage():
    events = _collect(phone.run, "0162123456", {})
    c = next(e for e in events if e["type"] == "card" and e["module"] == "phone")
    assert "DÉMARCHAGE" in c["tags"]
    assert c["title"] == "+33 1 62 12 34 56"


def test_phone_mobile():
    events = _collect(phone.run, "0612345678", {})
    c = next(e for e in events if e["type"] == "card" and e["module"] == "phone")
    assert "MOBILE" in c["tags"]
    assert any(k == "Zone FR" and v == "Mobile" for k, v in c["fields"])


# --------------------------------------------------------------- maigret local


class _Profiles(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path in ("/users/alice", "/u/alice"):
            body = b"<html><title>alice profile</title>Profil de alice</html>"
            self.send_response(200)
        else:
            body = b"not found"
            self.send_response(404)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def fake_sites():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Profiles)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    from maigret.sites import MaigretDatabase

    base = f"http://127.0.0.1:{port}"
    db = MaigretDatabase().load_from_json(
        {
            "sites": {
                "ForumFR": {"tags": ["fr"], "checkType": "status_code", "alexaRank": 1, "urlMain": base, "url": base + "/users/{username}", "usernameClaimed": "alice", "usernameUnclaimed": "zzz"},
                "AutreSite": {"tags": ["fr"], "checkType": "status_code", "alexaRank": 2, "urlMain": base, "url": base + "/u/{username}", "usernameClaimed": "alice", "usernameUnclaimed": "zzz"},
                "Absent": {"tags": ["fr"], "checkType": "status_code", "alexaRank": 3, "urlMain": base, "url": base + "/none/{username}", "usernameClaimed": "alice", "usernameUnclaimed": "zzz"},
            },
            "engines": {},
            "tags": ["fr"],
        }
    )
    yield db
    srv.shutdown()


def test_maigret_stream(fake_sites, monkeypatch):
    async def fake_db():
        return fake_sites

    monkeypatch.setattr(username, "get_db", fake_db)
    events = _collect(username.run, "alice", {"scope": "fr", "timeout": 5})
    hits = [e for e in events if e["type"] == "hit"]
    assert sorted(h["site"] for h in hits) == ["AutreSite", "ForumFR"]
    summary = next(e for e in events if e["type"] == "card" and e["module"] == "username")
    assert "2 site(s)" in summary["title"]
    last_progress = [e for e in events if e["type"] == "progress"][-1]
    assert last_progress["done"] == last_progress["total"] == 3


# --------------------------------------------------------------------- API


def test_api_auth_and_stream():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        assert c.get("/").status_code == 200
        assert c.get("/api/status").json()["authorized"] is False
        assert c.get("/api/search", params={"q": "0612345678"}).status_code == 401
        assert c.post("/api/login", json={"token": "mauvais"}).status_code == 401
        assert c.post("/api/login", json={"token": "test-token"}).status_code == 200
        assert c.get("/api/detect", params={"q": "ovh.fr"}).json()["type"] == "domain"
        with c.stream("GET", "/api/search", params={"q": "06 12 34 56 78"}) as r:
            assert r.status_code == 200
            assert r.headers["content-type"].startswith("text/event-stream")
            evs = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data: ")]
        kinds = [e["type"] for e in evs]
        assert kinds[0] == "start" and kinds[-1] == "done"
        assert evs[0]["kind"] == "phone"
        assert any(e["type"] == "card" and e["module"] == "phone" for e in evs)
