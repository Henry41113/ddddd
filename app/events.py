"""Format commun des événements envoyés à l'interface (SSE).

Chaque module émet :
  - des lignes de journal  : {"type": "log", ...}
  - des cartes de résultat : {"type": "card", ...}
  - de la progression      : {"type": "progress", ...}
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Iterable

Emit = Callable[[dict], Awaitable[None]]


def log(module: str, msg: str, level: str = "info") -> dict:
    return {"type": "log", "module": module, "level": level, "msg": msg}


def link(label: str, url: str) -> dict:
    return {"label": label, "url": url}


def pivot(kind: str, value: str, label: str | None = None) -> dict:
    """Valeur cliquable qui relance une recherche d'un autre type."""
    return {"type": kind, "value": value, "label": label or value}


def card(
    module: str,
    source: str,
    title: str,
    *,
    subtitle: str | None = None,
    fields: Iterable[tuple[str, Any]] | None = None,
    links: list[dict] | None = None,
    pivots: list[dict] | None = None,
    tags: list[str] | None = None,
    geo: dict | None = None,
    items: list[dict] | None = None,
    level: str = "info",
    text: str | None = None,
) -> dict:
    clean_fields = []
    for k, v in fields or []:
        if v is None or v == "" or v == []:
            continue
        if isinstance(v, (list, tuple)):
            v = ", ".join(str(x) for x in v if x not in (None, ""))
        clean_fields.append([k, str(v)])
    out: dict[str, Any] = {
        "type": "card",
        "module": module,
        "source": source,
        "title": title,
        "level": level,
        "fields": clean_fields,
    }
    if subtitle:
        out["subtitle"] = subtitle
    if links:
        out["links"] = links
    if pivots:
        # dédoublonnage en gardant l'ordre
        seen, uniq = set(), []
        for p in pivots:
            key = (p["type"], p["value"].lower())
            if key not in seen and p["value"]:
                seen.add(key)
                uniq.append(p)
        out["pivots"] = uniq
    if tags:
        out["tags"] = tags
    if geo:
        out["geo"] = geo
    if items:
        out["items"] = items
    if text:
        out["text"] = text
    return out


def progress(module: str, done: int, total: int, found: int = 0, current: str = "") -> dict:
    return {
        "type": "progress",
        "module": module,
        "done": done,
        "total": total,
        "found": found,
        "current": current,
    }
