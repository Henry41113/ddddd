"""Génère app/static/sites.json : liens de profils pour le mode autonome (sans serveur).

Source : base de sites de maigret (vendor/maigret). Sites français d'abord, puis les plus
fréquentés au monde ; contenus adultes et rencontres exclus.
Usage : python scripts/gen_sites.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "vendor" / "maigret" / "maigret" / "resources" / "data.json"
OUT = ROOT / "app" / "static" / "sites.json"
EXCLUDED_TAGS = {"porn", "dating", "gambling", "erotic"}
N_FR, N_WORLD = 80, 90


def url_for(site: dict) -> str | None:
    url = site.get("url") or ""
    if "{username}" not in url:
        return None
    url = url.replace("{urlMain}", (site.get("urlMain") or "").rstrip("/"))
    url = url.replace("{urlSubpath}", site.get("urlSubpath") or "")
    if "{" in url.replace("{username}", "") or not url.startswith("http"):
        return None
    return url


def main() -> None:
    data = json.loads(SRC.read_text())
    rows = []
    for name, s in data["sites"].items():
        if s.get("disabled") or s.get("type") not in (None, "username"):
            continue
        tags = set(s.get("tags") or [])
        if tags & EXCLUDED_TAGS:
            continue
        url = url_for(s)
        if not url:
            continue
        rank = s.get("alexaRank") or 10**9
        rows.append({"n": name, "u": url, "fr": "fr" in tags, "r": rank})
    fr = sorted((r for r in rows if r["fr"]), key=lambda r: r["r"])[:N_FR]
    world = sorted((r for r in rows if not r["fr"]), key=lambda r: r["r"])[:N_WORLD]
    out = [{"n": r["n"], "u": r["u"], "fr": r["fr"]} for r in fr + world]
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"{len(out)} sites -> {OUT} ({OUT.stat().st_size} octets)")


if __name__ == "__main__":
    main()
