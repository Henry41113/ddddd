"""Persistance SQLite : trades, signaux, courbe d'equity, journal."""
from __future__ import annotations

import os
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS trades(
 id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, side TEXT, qty REAL, entry REAL, sl REAL, tp REAL,
 atr REAL, open_ts REAL, close_ts REAL, exit REAL, pnl REAL, fees REAL, status TEXT, reasons TEXT,
 exit_reason TEXT, be INTEGER DEFAULT 0, best REAL);
CREATE TABLE IF NOT EXISTS signals(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, symbol TEXT, side TEXT,
 taken INTEGER, note TEXT);
CREATE TABLE IF NOT EXISTS equity(ts REAL, equity REAL);
CREATE TABLE IF NOT EXISTS logs(ts REAL, level TEXT, msg TEXT);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
"""


class Store:
    def __init__(self, path: str = "data/trader.db"):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.db.executescript(SCHEMA)

    def _x(self, sql: str, args: tuple = ()):
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def open_trade(self, t: dict) -> int:
        cur = self._x("INSERT INTO trades(symbol,side,qty,entry,sl,tp,atr,open_ts,status,reasons,best,fees) "
                      "VALUES(?,?,?,?,?,?,?,?,'open',?,?,?)",
                      (t["symbol"], t["side"], t["qty"], t["entry"], t["sl"], t["tp"], t["atr"],
                       t["open_ts"], t["reasons"], t["entry"], t.get("fees", 0.0)))
        return int(cur.lastrowid)

    def update_trade(self, tid: int, **kw) -> None:
        cols = ",".join(f"{k}=?" for k in kw)
        self._x(f"UPDATE trades SET {cols} WHERE id=?", (*kw.values(), tid))

    def close_trade(self, tid: int, exit_price: float, pnl: float, fees: float, reason: str) -> None:
        self._x("UPDATE trades SET status='closed',close_ts=?,exit=?,pnl=?,fees=fees+?,exit_reason=? WHERE id=?",
                (time.time(), exit_price, pnl, fees, reason, tid))

    def open_trades(self) -> list[dict]:
        return self._q("SELECT * FROM trades WHERE status='open' ORDER BY id")

    def closed_trades(self, limit: int = 100) -> list[dict]:
        return self._q("SELECT * FROM trades WHERE status='closed' ORDER BY id DESC LIMIT ?", (limit,))

    def all_closed_pnl(self) -> list[float]:
        return [r["pnl"] for r in self._q("SELECT pnl FROM trades WHERE status='closed' ORDER BY id")]

    def add_signal(self, symbol: str, side: str, taken: bool, note: str) -> None:
        self._x("INSERT INTO signals(ts,symbol,side,taken,note) VALUES(?,?,?,?,?)",
                (time.time(), symbol, side, int(taken), note))

    def signals(self, limit: int = 40) -> list[dict]:
        return self._q("SELECT * FROM signals ORDER BY id DESC LIMIT ?", (limit,))

    def add_equity(self, eq: float) -> None:
        self._x("INSERT INTO equity VALUES(?,?)", (time.time(), eq))

    def equity_curve(self, limit: int = 600) -> list[dict]:
        rows = self._q("SELECT ts,equity FROM equity ORDER BY ts DESC LIMIT ?", (limit,))
        return rows[::-1]

    def log(self, level: str, msg: str) -> None:
        self._x("INSERT INTO logs VALUES(?,?,?)", (time.time(), level, msg))
        self._x("DELETE FROM logs WHERE ts < ?", (time.time() - 7 * 86400,))

    def logs(self, limit: int = 60) -> list[dict]:
        return self._q("SELECT * FROM logs ORDER BY ts DESC LIMIT ?", (limit,))

    def kv_get(self, k: str, default: str | None = None) -> str | None:
        r = self._q("SELECT v FROM kv WHERE k=?", (k,))
        return r[0]["v"] if r else default

    def kv_set(self, k: str, v: str) -> None:
        self._x("INSERT INTO kv VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))


def stats(pnls: list[float], start_equity: float) -> dict:
    n = len(pnls)
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gp, gl = sum(wins), -sum(losses)
    eq, peak, mdd = start_equity, start_equity, 0.0
    for p in pnls:
        eq += p
        peak = max(peak, eq)
        mdd = max(mdd, (peak - eq) / peak if peak else 0)
    return {"trades": n, "win_rate": round(len(wins) / n, 4) if n else 0.0,
            "profit_factor": round(gp / gl, 3) if gl else (999.0 if gp else 0.0),
            "expectancy": round(sum(pnls) / n, 4) if n else 0.0, "total_pnl": round(sum(pnls), 2),
            "max_drawdown": round(mdd, 4)}
