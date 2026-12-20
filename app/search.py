"""Orchestrateur : lance en parallèle les modules adaptés au type de cible."""
from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Callable

from . import net
from .detect import TYPES, detect
from .events import Emit, card, log
from .sources import address, company, domain, dorks, email, phone, username


async def _company(q: str, opts: dict, emit: Emit) -> None:
    # Les dorks d'abord : ils ne dépendent d'aucun réseau et restent utiles si l'API tombe
    await emit(dorks.for_company(q, opts.get("dep")))
    await company.search_company(q, opts, emit)


async def _company_light(q: str, opts: dict, emit: Emit) -> None:
    await company.search_company(q, opts, emit, limit=3)


async def _person(q: str, opts: dict, emit: Emit) -> None:
    await emit(dorks.for_person(q, opts.get("dep")))
    await company.search_person(q, opts, emit)
    await company.bodacc_fulltext(q, emit, module="person")


async def _siren(q: str, opts: dict, emit: Emit) -> None:
    await emit(dorks.for_siren(q))
    await company.lookup_siren(q, opts, emit)


Runner = Callable[[str, dict, Emit], Awaitable[None]]

RUNNERS: dict[str, Runner] = {
    "email": email.run,
    "phone": phone.run,
    "siren": _siren,
    "company": _company,
    "person": _person,
    "address": address.run,
    "domain": domain.run,
    "ip": domain.run_ip,
    "username": username.run,
}

SECONDARY: dict[str, Runner] = {"company": _company_light}


async def _guarded(name: str, runner: Runner, value: str, opts: dict, emit: Emit) -> None:
    try:
        await runner(value, opts, emit)
    except asyncio.CancelledError:
        raise
    except net.SourceError as e:
        await emit(log(name, f"source indisponible : {e}", "err"))
        await emit(card(name, "Erreur", f"Module {TYPES.get(name, name)} : source indisponible", text=str(e), level="err"))
    except Exception as e:  # noqa: BLE001
        await emit(log(name, f"{type(e).__name__}: {e}", "err"))
        await emit(card(name, "Erreur", f"Module {TYPES.get(name, name)} en échec", text=f"{type(e).__name__}: {e}", level="err"))


async def run_search(query: str, forced_type: str | None, opts: dict, emit: Emit) -> None:
    t0 = time.monotonic()
    det = detect(query)
    kind = forced_type if forced_type in RUNNERS else det["type"]
    value = det["value"] if kind == det["type"] else query.strip()
    if kind == "phone":
        value = "".join(ch for ch in value if ch.isdigit() or ch == "+")
    if kind == "siren":
        value = "".join(ch for ch in value if ch.isdigit())
    secondary = [s for s in det["also"] if s in SECONDARY] if kind == det["type"] else []

    await emit(
        {
            "type": "start",
            "query": query,
            "kind": kind,
            "kind_label": TYPES.get(kind, kind),
            "detected": det["type"],
            "secondary": secondary,
        }
    )
    await emit(log("core", f"cible : {value} · type : {TYPES.get(kind, kind)}" + (f" (+ {', '.join(TYPES[s] for s in secondary)})" if secondary else "")))

    tasks = [_guarded(kind, RUNNERS[kind], value, opts, emit)]
    tasks += [_guarded(s, SECONDARY[s], value, opts, emit) for s in secondary]
    await asyncio.gather(*tasks)
    await emit({"type": "done", "elapsed": round(time.monotonic() - t0, 1)})
