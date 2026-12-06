"""Actualités crypto : flux RSS + Fear & Greed -> score de sentiment [-1, 1] et pause « high impact »."""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import httpx

FEEDS = [
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
    "https://decrypt.co/feed",
    "https://www.theblock.co/rss.xml",
]
FNG_URL = "https://api.alternative.me/fng/?limit=1"

POS = {"surge": 2, "rally": 2, "soars": 2, "jumps": 1, "gains": 1, "bullish": 2, "approval": 2,
       "approved": 2, "adoption": 1, "record": 1, "inflow": 1, "inflows": 1, "breakout": 1,
       "upgrade": 1, "partnership": 1, "buy": 1, "accumulate": 1, "recovers": 1, "etf": 1}
NEG = {"crash": 3, "plunge": 3, "plunges": 3, "slump": 2, "drops": 1, "falls": 1, "bearish": 2,
       "hack": 3, "hacked": 3, "exploit": 3, "lawsuit": 2, "sues": 2, "ban": 2, "bans": 2,
       "outflow": 1, "outflows": 1, "liquidation": 2, "liquidations": 2, "fraud": 3, "scam": 2,
       "bankruptcy": 3, "collapse": 3, "sell-off": 2, "selloff": 2, "fear": 1, "dump": 2,
       "delisting": 2, "investigation": 2}
HIGH_IMPACT = ["hack", "hacked", "exploit", "sec ", "fomc", "cpi ", "fed ", "rate decision", "etf approval",
               "etf rejection", "bankruptcy", "liquidations", "delisting", "lawsuit", "emergency",
               "halt", "outage", "ban"]


def score_title(title: str) -> float:
    words = re.findall(r"[a-z\-]+", title.lower())
    raw = sum(POS.get(w, 0) for w in words) - sum(NEG.get(w, 0) for w in words)
    return max(-1.0, min(1.0, raw / 3))


def is_high_impact(title: str) -> bool:
    t = " " + title.lower() + " "
    return any(k in t for k in HIGH_IMPACT)


def parse_rss(xml_text: str, now: float | None = None) -> list[dict]:
    now = now or time.time()
    out = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return out
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        if not title:
            continue
        ts = now
        try:
            ts = parsedate_to_datetime(it.findtext("pubDate") or "").timestamp()
        except Exception:
            pass
        out.append({"title": title, "ts": ts, "link": (it.findtext("link") or "").strip()})
    return out


def aggregate(items: list[dict], fng: int | None, now: float | None = None,
              window_s: int = 7200, pause_s: int = 1800) -> dict:
    """Score global = 70 % titres des 2 dernières heures (pondérés par la fraîcheur) + 30 % Fear&Greed."""
    now = now or time.time()
    recent = [i for i in items if 0 <= now - i["ts"] <= window_s]
    num = den = 0.0
    pause_until = 0.0
    pause_reason = ""
    for i in recent:
        w = 1 - (now - i["ts"]) / window_s * 0.7
        num += score_title(i["title"]) * w
        den += w
        if is_high_impact(i["title"]) and i["ts"] + pause_s > pause_until:
            pause_until = i["ts"] + pause_s
            pause_reason = i["title"][:90]
    head = num / den if den else 0.0
    fng_part = ((fng - 50) / 50) if fng is not None else 0.0
    score = round(0.7 * head + 0.3 * fng_part, 3)
    return {"score": score, "headline_score": round(head, 3), "fng": fng, "count": len(recent),
            "pause_until": pause_until if pause_until > now else 0.0, "pause_reason": pause_reason}


class NewsFeed:
    def __init__(self, refresh_s: int = 300):
        self.refresh_s = refresh_s
        self.items: list[dict] = []
        self.summary = {"score": 0.0, "headline_score": 0.0, "fng": None, "count": 0,
                        "pause_until": 0.0, "pause_reason": ""}
        self._last = 0.0

    async def refresh(self, force: bool = False) -> None:
        if not force and time.time() - self._last < self.refresh_s:
            return
        self._last = time.time()
        items: list[dict] = []
        fng = None
        async with httpx.AsyncClient(timeout=10, follow_redirects=True,
                                     headers={"User-Agent": "Mozilla/5.0"}) as cl:
            for url in FEEDS:
                try:
                    r = await cl.get(url)
                    if r.status_code == 200:
                        items += parse_rss(r.text)
                except Exception:
                    continue
            try:
                r = await cl.get(FNG_URL)
                fng = int(r.json()["data"][0]["value"])
            except Exception:
                pass
        if items:
            seen, uniq = set(), []
            for i in sorted(items, key=lambda x: -x["ts"]):
                if i["title"] not in seen:
                    seen.add(i["title"])
                    uniq.append(i)
            self.items = uniq[:60]
        self.summary = aggregate(self.items, fng)

    @property
    def paused(self) -> bool:
        return self.summary["pause_until"] > time.time()
