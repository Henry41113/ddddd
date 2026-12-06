"""Stratégie de scalping : tendance 15m + déclencheur EMA/VWAP 5m + RSI/MACD + volume + volatilité + news.

Fonction pure `evaluate` : utilisée à l'identique par le moteur live et par le backtest.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .config import Settings
from .indicators import add_all


@dataclass
class Signal:
    symbol: str
    side: str  # "long" | "short"
    entry: float
    sl: float
    tp: float
    atr: float
    reasons: list[str]


def trend_of(df15: pd.DataFrame, s: Settings) -> int:
    """+1 haussier, -1 baissier, 0 neutre, d'après la dernière bougie 15m clôturée."""
    r = df15.iloc[-1]
    if r["adx"] < s.adx_min:
        return 0
    if r["ema50"] > r["ema200"] and r["close"] > r["ema50"]:
        return 1
    if r["ema50"] < r["ema200"] and r["close"] < r["ema50"]:
        return -1
    return 0


def evaluate(symbol: str, d5: pd.DataFrame, d15: pd.DataFrame, s: Settings,
             sentiment: float = 0.0, news_pause: bool = False) -> Signal | None:
    """d5/d15 : sorties de `add_all`, DERNIÈRE LIGNE = dernière bougie clôturée."""
    if len(d5) < 60 or len(d15) < 60 or news_pause:
        return None
    c, p = d5.iloc[-1], d5.iloc[-2]
    if pd.isna(c[["ema21", "rsi", "atr", "vol_ma", "vwap", "macd_h"]]).any():
        return None
    tr = trend_of(d15, s)
    if tr == 0:
        return None

    atr_pct = c["atr"] / c["close"]
    if not (s.atr_min_pct <= atr_pct <= s.atr_max_pct):
        return None
    if c["volume"] < s.vol_mult * c["vol_ma"]:
        return None
    rng = c["high"] - c["low"]
    body_hi, body_lo = max(c["open"], c["close"]), min(c["open"], c["close"])
    long_ = tr == 1
    # mèche adverse excessive = rejet de prix
    wick = (c["high"] - body_hi) if long_ else (body_lo - c["low"])
    if rng > 0 and wick > 2 * c["atr"]:
        return None

    reasons = [f"tendance 15m {'↑' if long_ else '↓'} (ADX {d15.iloc[-1]['adx']:.0f})"]
    cross = (p["ema9"] <= p["ema21"] and c["ema9"] > c["ema21"]) if long_ else \
            (p["ema9"] >= p["ema21"] and c["ema9"] < c["ema21"])
    pullback = False
    if not cross:
        # repli sur VWAP puis reprise dans le sens de la tendance
        if long_:
            pullback = p["low"] <= p["vwap"] and c["close"] > c["vwap"] and c["close"] > c["open"] \
                and c["ema9"] > c["ema21"]
        else:
            pullback = p["high"] >= p["vwap"] and c["close"] < c["vwap"] and c["close"] < c["open"] \
                and c["ema9"] < c["ema21"]
    if not (cross or pullback):
        return None
    reasons.append("croisement EMA9/21" if cross else "rebond sur VWAP")

    if long_:
        if not (50 <= c["rsi"] <= 70 and c["macd_h"] > p["macd_h"] and c["obv"] > c["obv_ema"]):
            return None
        if sentiment < -s.news_block:
            return None
    else:
        if not (30 <= c["rsi"] <= 50 and c["macd_h"] < p["macd_h"] and c["obv"] < c["obv_ema"]):
            return None
        if sentiment > s.news_block:
            return None
    reasons += [f"RSI {c['rsi']:.0f}", "MACD ✓", f"vol ×{c['volume'] / c['vol_ma']:.1f}",
                f"sentiment {sentiment:+.2f}"]

    entry = float(c["close"])
    dist = s.sl_atr * float(c["atr"])
    sign = 1 if long_ else -1
    return Signal(symbol, "long" if long_ else "short", entry, entry - sign * dist,
                  entry + sign * dist * s.tp_r, float(c["atr"]), reasons)


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    return add_all(df)
