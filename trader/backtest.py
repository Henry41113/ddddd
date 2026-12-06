"""Backtest : rejoue `strategy.evaluate` + la gestion de position du moteur sur l'historique.

Usage : python -m trader.backtest --symbol BTC/USDT:USDT --days 30
Hypothèses prudentes : entrée à l'ouverture de la bougie suivante, frais + slippage, SL prioritaire
sur TP dans une même bougie.
"""
from __future__ import annotations

import argparse
import asyncio

import pandas as pd

from .config import Settings, get_settings
from .engine import manage_position, trade_pnl
from .indicators import add_all
from .risk import position_size
from .store import stats
from .strategy import evaluate


def run_backtest(sym: str, df5: pd.DataFrame, s: Settings, sentiment: float = 0.0) -> dict:
    d5 = add_all(df5)
    d15 = add_all(df5.resample("15min").agg({"open": "first", "high": "max", "low": "min",
                                              "close": "last", "volume": "sum"}).dropna())
    equity, pnls, trades = s.start_equity, [], []
    pos = None
    cooldown_until = -1
    for i in range(210, len(d5) - 1):
        bar = d5.iloc[i]
        nxt = d5.iloc[i + 1]
        now = bar.name.timestamp()
        if pos:
            # on teste la bougie i+? : ici bougie courante comme « prix » par ordre pire cas
            long_ = pos["side"] == "long"
            worst = bar["low"] if long_ else bar["high"]
            best = bar["high"] if long_ else bar["low"]
            for px in (worst, best, bar["close"]):  # pire cas d'abord
                upd, reason = manage_position(pos, px, now, s)
                pos.update(upd)
                if reason:
                    slip = 1 - s.slippage if long_ else 1 + s.slippage
                    fill = (pos["sl"] if reason in ("SL", "BE/trailing") else px if reason == "temps" else pos["tp"]) * slip
                    fees = pos["fees"] + fill * pos["qty"] * s.fee_rate
                    pnl = trade_pnl(pos["side"], pos["entry"], fill, pos["qty"], fees)
                    equity += pnl
                    pnls.append(pnl)
                    trades.append({**pos, "exit": fill, "pnl": pnl, "reason": reason})
                    pos = None
                    cooldown_until = i + max(1, s.cooldown_min // 5)
                    break
            continue
        if i < cooldown_until:
            continue
        h = d15[d15.index + pd.Timedelta(minutes=15) <= bar.name + pd.Timedelta(minutes=5)]
        sig = evaluate(sym, d5.iloc[: i + 1], h, s, sentiment)
        if not sig:
            continue
        entry = float(nxt["open"]) * (1 + s.slippage if sig.side == "long" else 1 - s.slippage)
        shift = entry - sig.entry
        qty = position_size(equity, entry, sig.sl + shift, s)
        if qty <= 0:
            continue
        pos = {"side": sig.side, "entry": entry, "sl": sig.sl + shift, "tp": sig.tp + shift, "atr": sig.atr,
               "qty": qty, "open_ts": nxt.name.timestamp(), "best": entry, "be": 0,
               "fees": entry * qty * s.fee_rate}
    out = stats(pnls, s.start_equity)
    out["final_equity"] = round(equity, 2)
    out["ok_for_demo"] = out["trades"] >= 20 and out["expectancy"] > 0 and out["profit_factor"] > 1.2 \
        and out["max_drawdown"] < 0.10
    return out


async def _main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="BTC/USDT:USDT")
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    from .data import MarketData
    s = get_settings()
    md = MarketData(s)
    try:
        df = await md.history(a.symbol, "5m", a.days)
    finally:
        await md.aclose()
    print(a.symbol, len(df), "bougies")
    print(run_backtest(a.symbol, df, s))


if __name__ == "__main__":
    asyncio.run(_main())
