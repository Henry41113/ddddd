"""Pseudo : moteur maigret (soxoj/maigret, plus de 3 000 sites, dont 340 sites français).

Les résultats sont diffusés en direct pendant le scan.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from typing import Any

from .. import config
from ..events import Emit, card, link, log, pivot, progress
from . import dorks

SCOPES = {
    "fr": "France uniquement (≈340 sites)",
    "fr+top": "France + top 500 mondial",
    "top3000": "France + top 3 000 mondial",
    "all": "Tous (15 000+ sites, long)",
}
DEFAULT_SCOPE = "fr+top"
if config.LOW_MEMORY:
    SCOPES.pop("all", None)

_db = None
_db_lock = asyncio.Lock()


def maigret_available() -> bool:
    try:
        import maigret  # noqa: F401

        return True
    except ImportError:
        return False


def _load_db():
    import maigret
    from maigret.sites import MaigretDatabase

    path = os.path.join(os.path.dirname(maigret.__file__), "resources", "data.json")
    # maigret journalise des avertissements de chargement sans intérêt ici
    logging.getLogger("maigret").setLevel(logging.ERROR)
    return MaigretDatabase().load_from_path(path)


async def get_db():
    global _db
    async with _db_lock:
        if _db is None:
            _db = await asyncio.to_thread(_load_db)
    return _db


def build_sites(db, scope: str) -> dict:
    fr = db.ranked_sites_dict(tags=["fr"], disabled=False, top=sys.maxsize)
    if scope == "fr":
        return fr
    if scope == "all":
        return db.ranked_sites_dict(disabled=False, top=sys.maxsize)
    top = 3000 if scope == "top3000" else 500
    sites = dict(fr)
    sites.update(db.ranked_sites_dict(disabled=False, top=top))
    return sites


class _Notify:
    """Adaptateur query_notify de maigret -> file d'événements."""

    def __init__(self, queue: asyncio.Queue, total: int):
        self.q = queue
        self.total = total
        self.done = 0
        self.found: list[dict] = []

    def update(self, result, is_similar=False):
        from maigret.result import MaigretCheckStatus

        self.done += 1
        if result.status == MaigretCheckStatus.CLAIMED and not is_similar:
            ids = {
                k: v
                for k, v in (result.ids_data or {}).items()
                if not k.startswith("_") and isinstance(v, (str, int, float)) and str(v).strip()
            }
            hit = {
                "site": result.site_name,
                "url": result.site_url_user,
                "tags": list(getattr(result, "tags", None) or []),
                "ids": ids,
            }
            self.found.append(hit)
            self.q.put_nowait({"type": "hit", "module": "username", **hit})
        if self.done % 10 == 0 or self.done == self.total:
            self.q.put_nowait(progress("username", self.done, self.total, len(self.found), result.site_name))

    def start(self, *a, **k):
        pass

    def finish(self, *a, **k):
        pass

    def warning(self, msg=None, *a, **k):
        if msg:
            self.q.put_nowait(log("username", str(msg), "warn"))

    def info(self, *a, **k):
        pass

    def success(self, *a, **k):
        pass

    def enrich(self, *a, **k):
        pass


def _summary_card(username: str, found: list[dict], total: int, scope: str) -> dict:
    items = []
    pivots = []
    fields: list[tuple[str, Any]] = []
    seen_ids: dict[str, set] = {}
    for h in sorted(found, key=lambda x: x["site"].lower()):
        ids = h.get("ids") or {}
        desc = " · ".join(f"{k}: {v}" for k, v in list(ids.items())[:4])
        items.append({"label": h["site"], "value": desc, "links": [link("Profil", h["url"])], "tags": h.get("tags")})
        for k, v in ids.items():
            seen_ids.setdefault(k, set()).add(str(v))
            sv = str(v)
            if k.endswith("username") and sv.lower() != username.lower() and len(sv) < 40:
                pivots.append(pivot("username", sv, f"👤 {sv}"))
            elif k in ("fullname", "name") and 3 < len(sv) < 60:
                pivots.append(pivot("person", sv, f"🪪 {sv}"))
            elif k == "email" and "@" in sv:
                pivots.append(pivot("email", sv))
    for key, label in (("fullname", "Nom(s) extrait(s)"), ("location", "Localisation(s)"), ("bio", "Bio"), ("created_at", "Créé le")):
        if key in seen_ids:
            fields.append((label, sorted(seen_ids[key])[:5]))
    return card(
        "username",
        "maigret (soxoj/maigret)",
        f"« {username} » trouvé sur {len(found)} site(s)",
        subtitle=f"{total} sites vérifiés · périmètre : {SCOPES.get(scope, scope)}",
        fields=fields,
        items=items or None,
        pivots=pivots[:20],
        level="ok" if found else "dim",
        text=None if found else "Aucun compte détecté sur ce périmètre. Élargis le périmètre dans Réglages.",
    )


async def run(username: str, opts: dict, emit: Emit) -> None:
    username = username.strip().lstrip("@")
    if not maigret_available():
        await emit(card("username", "maigret", "maigret n'est pas installé", text="pip install ./vendor/maigret", level="err"))
        await emit(dorks.for_username(username))
        return
    import maigret

    scope = opts.get("scope") or DEFAULT_SCOPE
    if scope not in SCOPES:
        scope = DEFAULT_SCOPE
    try:
        timeout = max(3, min(int(opts.get("timeout") or 8), 30))
    except ValueError:
        timeout = 8

    await emit(log("username", "maigret : chargement de la base de sites…"))
    db = await get_db()
    sites = build_sites(db, scope)
    total = len(sites)
    await emit(log("username", f"maigret ← « {username} » sur {total} sites ({SCOPES[scope]})"))
    await emit(progress("username", 0, total, 0))

    q: asyncio.Queue = asyncio.Queue()
    notify = _Notify(q, total)
    logger = logging.getLogger("maigret")
    logger.setLevel(logging.ERROR)

    async def forward():
        while True:
            ev = await q.get()
            if ev is None:
                return
            await emit(ev)

    fwd = asyncio.create_task(forward())
    try:
        await maigret.search(
            username=username,
            site_dict=sites,
            logger=logger,
            query_notify=notify,
            timeout=timeout,
            is_parsing_enabled=True,
            no_progressbar=True,
            max_connections=config.MAIGRET_MAX_CONNECTIONS,
            proxy=config.MAIGRET_PROXY,
            retries=0,
        )
    finally:
        q.put_nowait(None)
        await fwd
    await emit(progress("username", total, total, len(notify.found)))
    await emit(log("username", f"maigret → {len(notify.found)} compte(s) trouvé(s)", "ok" if notify.found else "warn"))
    await emit(_summary_card(username, notify.found, total, scope))
    await emit(dorks.for_username(username))
