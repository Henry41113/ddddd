"""Moteur : données -> signal -> risque -> ordre -> suivi des positions -> journal."""
from __future__ import annotations

import asyncio
import json
import time

import pandas as pd

from .broker import Broker, make_broker
from .config import Settings
from .data import MarketData, drop_unclosed
from .indicators import add_all
from .news import NewsFeed
from .risk import RiskManager, position_size
from .store import Store, stats
from .strategy import evaluate


def trade_pnl(side: str, entry: float, exit_: float, qty: float, fees: float) -> float:
    gross = (exit_ - entry) * qty if side == "long" else (entry - exit_) * qty
    return gross - fees


def manage_position(t: dict, price: float, now: float, s: Settings) -> tuple[dict, str | None]:
    """Fait évoluer une position (break-even, trailing) et retourne (mises à jour, raison de sortie)."""
    long_ = t["side"] == "long"
    upd: dict = {}
    best = max(t["best"] or t["entry"], price) if long_ else min(t["best"] or t["entry"], price)
    if best != t["best"]:
        upd["best"] = best
    sl, be = t["sl"], bool(t["be"])
    risk = (abs(t["tp"] - t["entry"]) / s.tp_r) or 1e-9  # risque initial = distance TP / multiple R
    r_now = ((price - t["entry"]) if long_ else (t["entry"] - price)) / risk
    if not be and r_now >= s.breakeven_r - 1e-9:
        buf = t["entry"] * s.fee_rate * 2
        sl = t["entry"] + buf if long_ else t["entry"] - buf
        be = True
        upd["be"] = 1
    if be:  # trailing basé sur l'ATR à l'ouverture
        trail = best - s.trail_atr * t["atr"] if long_ else best + s.trail_atr * t["atr"]
        sl = max(sl, trail) if long_ else min(sl, trail)
    if sl != t["sl"]:
        upd["sl"] = sl
    hit_sl = price <= sl if long_ else price >= sl
    hit_tp = price >= t["tp"] if long_ else price <= t["tp"]
    if hit_tp:
        return upd, "TP"
    if hit_sl:
        return upd, "BE/trailing" if be else "SL"
    if now - t["open_ts"] > s.max_hold_min * 60:
        return upd, "temps"
    return upd, None


class Engine:
    def __init__(self, s: Settings, store: Store | None = None, broker: Broker | None = None,
                 market: MarketData | None = None, news: NewsFeed | None = None):
        self.s = s
        self.store = store or Store(f"{s.data_dir}/trader.db")
        self.broker = broker or make_broker(s)
        self.market = market or MarketData(s)
        self.news = news or NewsFeed(s.news_refresh_s)
        self.risk = RiskManager(s)
        self.balance = float(self.store.kv_get("paper_balance", s.start_equity))
        self.prices: dict[str, float] = {}
        self.last_candle: dict[str, int] = {}
        self._c15: dict[str, tuple[float, pd.DataFrame]] = {}
        self.equity = self.balance
        self.started = time.time()
        self.last_cycle = 0.0
        self.last_error = ""
        self.running = False
        self.store.log("info", f"Démarrage mode={s.mode} symboles={','.join(s.symbols)}")

    # ---------- helpers ----------
    def unrealized(self) -> float:
        tot = 0.0
        for t in self.store.open_trades():
            px = self.prices.get(t["symbol"], t["entry"])
            tot += trade_pnl(t["side"], t["entry"], px, t["qty"], 0.0)
        return tot

    async def refresh_equity(self) -> float:
        eq = None
        try:
            eq = await self.broker.equity()
        except Exception as e:  # pragma: no cover
            self.store.log("warn", f"equity broker: {e}")
        self.equity = eq if eq else self.balance + self.unrealized()
        return self.equity

    async def _trend_frame(self, sym: str) -> pd.DataFrame:
        ts, df = self._c15.get(sym, (0.0, None))
        if df is None or time.time() - ts > 60:
            raw = await self.market.candles(sym, self.s.tf_trend, 300)
            df = add_all(drop_unclosed(raw, self.s.tf_trend, time.time() * 1000))
            self._c15[sym] = (time.time(), df)
        return df

    # ---------- gestion des positions ----------
    async def close_trade(self, t: dict, price: float, reason: str) -> None:
        res = await self.broker.close(t["symbol"], t["side"], t["qty"], price)
        await self.broker.cancel_protection(t["symbol"])
        fees = res["fee"]
        pnl = trade_pnl(t["side"], t["entry"], res["price"], t["qty"], fees + (t.get("fees") or 0.0))
        self.store.close_trade(t["id"], res["price"], pnl, fees, reason)
        self.balance += pnl
        self.store.kv_set("paper_balance", str(self.balance))
        self.risk.record_close(pnl)
        self.store.log("info", f"Clôture {t['symbol']} {t['side']} {reason} PnL {pnl:+.2f}")

    async def manage_all(self, now: float) -> None:
        for t in self.store.open_trades():
            px = self.prices.get(t["symbol"])
            if px is None:
                continue
            upd, reason = manage_position(t, px, now, self.s)
            if upd:
                self.store.update_trade(t["id"], **upd)
                t.update(upd)
            if reason:
                try:
                    await self.close_trade(t, px, reason)
                except Exception as e:
                    self.store.log("error", f"échec clôture {t['symbol']}: {e}")

    # ---------- entrées ----------
    async def try_enter(self, sym: str, d5: pd.DataFrame, d15: pd.DataFrame) -> None:
        sig = evaluate(sym, d5, d15, self.s, self.news.summary["score"], self.news.paused)
        if not sig:
            return
        open_tr = self.store.open_trades()
        if any(t["symbol"] == sym for t in open_tr):
            return
        ok, why = self.risk.can_open(sym, self.equity, len(open_tr))
        if not ok:
            self.store.add_signal(sym, sig.side, False, why)
            return
        qty = position_size(self.equity, sig.entry, sig.sl, self.s)
        if qty <= 0:
            return
        try:
            fill = await self.broker.open(sym, sig.side, qty, sig.entry, sig.sl, sig.tp)
        except Exception as e:
            self.store.log("error", f"échec ouverture {sym}: {e}")
            self.store.add_signal(sym, sig.side, False, f"erreur: {e}")
            return
        # SL/TP recalés autour du prix de fill réel (même distances)
        shift = fill["price"] - sig.entry
        tid = self.store.open_trade({
            "symbol": sym, "side": sig.side, "qty": fill["qty"], "entry": fill["price"],
            "sl": sig.sl + shift, "tp": sig.tp + shift, "atr": sig.atr, "open_ts": time.time(),
            "reasons": json.dumps(sig.reasons, ensure_ascii=False), "fees": fill["fee"]})
        self.risk.mark_opened(sym)
        self.store.add_signal(sym, sig.side, True, " · ".join(sig.reasons))
        self.store.log("info", f"Ouverture #{tid} {sym} {sig.side} qty={fill['qty']:.6f} @ {fill['price']:.4f}")

    # ---------- boucle ----------
    async def cycle(self) -> None:
        now = time.time()
        await self.news.refresh()
        await self.refresh_equity()
        self.risk.new_day_check(self.equity, now)
        evals = []
        for sym in self.s.symbols:
            try:
                raw5 = await self.market.candles(sym, self.s.tf_entry, 300)
                self.prices[sym] = float(raw5["close"].iloc[-1])
                closed = drop_unclosed(raw5, self.s.tf_entry, now * 1000)
                last_ts = int(closed.index[-1].value // 1_000_000)
                if self.last_candle.get(sym) != last_ts:
                    self.last_candle[sym] = last_ts
                    evals.append((sym, add_all(closed)))
            except Exception as e:
                self.last_error = f"{sym}: {e}"
                self.store.log("warn", f"données {sym}: {e}")
        await self.manage_all(now)
        for sym, d5 in evals:
            try:
                await self.try_enter(sym, d5, await self._trend_frame(sym))
            except Exception as e:
                self.store.log("error", f"stratégie {sym}: {e}")
        await self.refresh_equity()
        self.store.add_equity(self.equity)
        self.last_cycle = time.time()

    async def run(self) -> None:
        self.running = True
        backoff = 1
        while self.running:
            try:
                await self.cycle()
                backoff = 1
                await asyncio.sleep(self.s.poll_seconds)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.last_error = str(e)
                self.store.log("error", f"cycle: {e}")
                await asyncio.sleep(min(60, backoff))
                backoff *= 2

    # ---------- contrôle ----------
    async def kill(self) -> None:
        """Kill-switch : coupe les entrées et ferme toutes les positions."""
        self.risk.st.killed = True
        for t in self.store.open_trades():
            try:
                await self.close_trade(t, self.prices.get(t["symbol"], t["entry"]), "kill-switch")
            except Exception as e:
                self.store.log("error", f"kill {t['symbol']}: {e}")
        self.store.log("warn", "KILL-SWITCH activé")

    def resume(self) -> None:
        self.risk.st.killed = False
        self.risk.st.paused = False
        self.risk.st.halted_reason = ""
        self.store.log("info", "Reprise manuelle")

    def state(self) -> dict:
        ot = []
        for t in self.store.open_trades():
            px = self.prices.get(t["symbol"], t["entry"])
            ot.append({**t, "price": px, "upnl": round(trade_pnl(t["side"], t["entry"], px, t["qty"], 0), 2),
                       "reasons": json.loads(t["reasons"] or "[]")})
        st = self.risk.st
        status = "kill" if st.killed else "pause" if st.paused else "halt" if st.halted_reason else \
            "news" if self.news.paused else "run"
        day = st.day_start_equity or self.equity
        return {
            "ts": time.time(), "mode": self.s.mode, "status": status, "halted": st.halted_reason,
            "equity": round(self.equity, 2), "start_equity": self.s.start_equity,
            "day_pnl": round(self.equity - day, 2), "unrealized": round(self.unrealized(), 2),
            "open": ot, "prices": self.prices,
            "stats": stats(self.store.all_closed_pnl(), self.s.start_equity),
            "news": {**self.news.summary, "items": self.news.items[:12]},
            "last_cycle": self.last_cycle, "last_error": self.last_error,
            "consec_losses": st.consec_losses, "uptime": round(time.time() - self.started),
        }
