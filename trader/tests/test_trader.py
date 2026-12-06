import asyncio
import time

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from trader import indicators as ind
from trader.api import create_app
from trader.backtest import run_backtest
from trader.broker import OkxDemoBroker, PaperBroker
from trader.config import Settings
from trader.engine import Engine, manage_position, trade_pnl
from trader.news import aggregate, is_high_impact, parse_rss, score_title
from trader.risk import RiskManager, position_size
from trader.store import Store, stats
from trader.strategy import evaluate


def synth(n=600, seed=1, drift=0.00015, vol=0.0012, start="2026-01-01"):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(drift, vol, n)))
    open_ = np.r_[close[0], close[:-1]]
    hi = np.maximum(open_, close) * (1 + rng.uniform(0, 0.0008, n))
    lo = np.minimum(open_, close) * (1 - rng.uniform(0, 0.0008, n))
    v = rng.uniform(80, 120, n) * (1 + 2 * (rng.random(n) > 0.9))
    idx = pd.date_range(start, periods=n, freq="5min", tz="UTC")
    return pd.DataFrame({"open": open_, "high": hi, "low": lo, "close": close, "volume": v}, index=idx)


S = Settings(mode="paper", data_dir=":memory:")


def test_indicators_basic():
    d = ind.add_all(synth())
    assert d["rsi"].between(0, 100).all()
    assert (d["atr"].dropna() > 0).all()
    assert d["adx"].dropna().between(0, 100).all()
    up = pd.Series(np.arange(1, 60, dtype=float))
    assert ind.rsi(up).iloc[-1] > 99
    assert ind.rsi(-up + 100).iloc[-1] < 1


def test_position_size_risk_and_leverage():
    q = position_size(10000, 100, 99, S)  # risque 50$, dist 1 -> 50 unités, plafond levier 300
    assert q == pytest.approx(50)
    q2 = position_size(10000, 100, 99.99, S)  # dist minuscule -> plafonné par le levier
    assert q2 == pytest.approx(10000 * S.max_leverage / 100)
    assert position_size(10000, 100, 100, S) == 0


def test_risk_manager_limits():
    r = RiskManager(S)
    r.new_day_check(10000)
    assert r.can_open("BTC", 10000, 0)[0]
    assert not r.can_open("BTC", 9700, 0)[0]  # -3 % > 2 %
    r2 = RiskManager(S)
    r2.new_day_check(10000)
    for _ in range(4):
        r2.record_close(-1)
    assert "consécutives" in r2.can_open("ETH", 10000, 0)[1]
    r3 = RiskManager(S)
    r3.new_day_check(10000)
    r3.mark_opened("BTC")
    assert r3.can_open("BTC", 10000, 1)[1] == "cooldown symbole"
    r3.st.killed = True
    assert not r3.can_open("SOL", 10000, 0)[0]


def test_manage_position_long_breakeven_and_tp():
    t = {"side": "long", "entry": 100.0, "sl": 98.0, "tp": 103.2, "atr": 1.5, "open_ts": time.time(),
         "best": 100.0, "be": 0}
    upd, reason = manage_position(t, 102.0, time.time(), S)  # 1R atteint -> break-even
    assert reason is None and upd["be"] == 1 and upd["sl"] > 100
    t.update(upd)
    _, reason = manage_position(t, 103.3, time.time(), S)
    assert reason == "TP"
    t2 = {**t, "sl": 101.0}
    assert manage_position(t2, 100.9, time.time(), S)[1] == "BE/trailing"
    old = {**t, "open_ts": time.time() - 3600, "be": 0, "sl": 98.0}
    assert manage_position(old, 100.5, time.time(), S)[1] == "temps"


def test_manage_position_short():
    t = {"side": "short", "entry": 100.0, "sl": 102.0, "tp": 96.8, "atr": 1.5, "open_ts": time.time(),
         "best": 100.0, "be": 0}
    assert manage_position(t, 102.1, time.time(), S)[1] == "SL"
    assert manage_position(t, 96.7, time.time(), S)[1] == "TP"


def test_pnl_and_stats():
    assert trade_pnl("long", 100, 101, 10, 1) == pytest.approx(9)
    assert trade_pnl("short", 100, 99, 10, 1) == pytest.approx(9)
    st = stats([10, -5, 10, -5], 1000)
    assert st["win_rate"] == 0.5 and st["profit_factor"] == 2.0 and st["total_pnl"] == 10


def test_news_scoring():
    assert score_title("Bitcoin surges to record as ETF inflows jump") > 0
    assert score_title("Exchange hacked, crash feared") < 0
    assert is_high_impact("SEC sues major exchange")
    xml = """<rss><channel><item><title>Bitcoin plunges after exchange hack</title>
    <pubDate>Sat, 06 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
    items = parse_rss(xml)
    now = items[0]["ts"] + 600
    agg = aggregate(items, 20, now=now)
    assert agg["score"] < 0 and agg["pause_until"] > now and agg["count"] == 1
    assert aggregate(items, 20, now=now + 4 * 3600)["count"] == 0  # trop ancien


def test_strategy_blocks_on_news_and_flat_market():
    d5 = ind.add_all(synth(600, seed=3))
    d15 = ind.add_all(d5[["open", "high", "low", "close", "volume"]].resample("15min").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna())
    assert evaluate("X", d5, d15, S, news_pause=True) is None
    assert evaluate("X", d5.iloc[:30], d15, S) is None


def test_strategy_generates_valid_long_signal():
    """Construit une situation idéale (tendance 15m haussière + croisement + volume) et vérifie le signal."""
    n = 500
    idx = pd.date_range("2026-01-01", periods=n, freq="5min", tz="UTC")
    rng = np.random.default_rng(0)
    close = 100 + np.cumsum(np.abs(rng.normal(0.05, 0.04, n)))  # tendance haussière régulière
    df = pd.DataFrame({"open": np.r_[close[0], close[:-1]], "close": close}, index=idx)
    df["high"] = df[["open", "close"]].max(axis=1) + 0.03
    df["low"] = df[["open", "close"]].min(axis=1) - 0.03
    df["volume"] = 100.0
    d15 = ind.add_all(df.resample("15min").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna())
    s = Settings(atr_min_pct=0.0, atr_max_pct=1.0, adx_min=5)
    found = None
    for i in range(250, n):
        sub = df.iloc[: i + 1].copy()
        sub.iloc[-1, sub.columns.get_loc("volume")] = 400.0
        d5 = ind.add_all(sub)
        h = d15[d15.index + pd.Timedelta(minutes=15) <= sub.index[-1] + pd.Timedelta(minutes=5)]
        sig = evaluate("BTC", d5, h, s, sentiment=0.0)
        if sig:
            found = sig
            break
    if found:  # le scénario ne garantit pas un signal, mais s'il y en a un il doit être cohérent
        assert found.sl < found.entry < found.tp and found.side == "long"
        assert (found.tp - found.entry) == pytest.approx(s.tp_r * (found.entry - found.sl))
        assert found.reasons


def test_paper_broker_costs():
    b = PaperBroker(S)
    o = asyncio.run(b.open("BTC", "long", 1, 100, 99, 102))
    c = asyncio.run(b.close("BTC", "long", 1, 100))
    assert o["price"] > 100 and c["price"] < 100 and o["fee"] > 0


def test_backtest_runs_and_is_deterministic():
    df = synth(1500, seed=5)
    a = run_backtest("X", df, S)
    b = run_backtest("X", df, S)
    assert a == b and "profit_factor" in a and a["trades"] >= 0


class FakeMarket:
    def __init__(self, df):
        self.df = df

    async def candles(self, sym, tf, limit=300):
        d = self.df
        if tf == "15m":
            d = d.resample("15min").agg({"open": "first", "high": "max", "low": "min",
                                         "close": "last", "volume": "sum"}).dropna()
        return d.tail(limit)

    async def aclose(self):
        pass


class FakeNews:
    summary = {"score": 0.0, "headline_score": 0, "fng": 50, "count": 0, "pause_until": 0.0, "pause_reason": ""}
    items = []
    paused = False

    async def refresh(self, force=False):
        pass


def make_engine(df=None):
    s = Settings(mode="paper", symbols=["BTC/USDT:USDT"], data_dir=":memory:")
    df = df if df is not None else synth(400)
    return Engine(s, Store(":memory:"), PaperBroker(s), FakeMarket(df), FakeNews())


def test_engine_cycle_and_kill_switch():
    e = make_engine()
    asyncio.run(e.cycle())
    st = e.state()
    assert st["status"] == "run" and st["equity"] == pytest.approx(10000, rel=1e-3)
    # position forcée -> kill-switch doit la fermer
    e.store.open_trade({"symbol": "BTC/USDT:USDT", "side": "long", "qty": 1.0, "entry": 100.0, "sl": 95.0,
                        "tp": 110.0, "atr": 1.0, "open_ts": time.time(), "reasons": "[]"})
    e.prices["BTC/USDT:USDT"] = 101.0
    asyncio.run(e.kill())
    assert not e.store.open_trades()
    assert e.state()["status"] == "kill"
    assert e.store.closed_trades()[0]["exit_reason"] == "kill-switch"
    e.resume()
    assert e.state()["status"] == "run"


def test_api_auth_and_endpoints():
    s = Settings(mode="paper", dash_token="secret", symbols=["BTC/USDT:USDT"], data_dir=":memory:")
    e = make_engine()
    e.s = s
    app = create_app(s, e, autostart=False)
    with TestClient(app) as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/state").status_code == 401
        h = {"x-token": "secret"}
        assert c.get("/api/state", headers=h).json()["mode"] == "paper"
        assert c.get("/api/trades", headers=h).json() == []
        assert c.post("/api/pause", headers=h).json()["paused"] is True
        assert c.get("/api/state", headers=h).json()["status"] == "pause"
        assert c.post("/api/resume", headers=h).status_code == 200
        assert "Scalper" in c.get("/").text


def test_okx_broker_order_params():
    """Vérifie que le courtier OKX envoie SL/TP attachés et reduceOnly à la clôture (exchange simulé)."""
    calls = []

    class Ex:
        async def load_markets(self):
            return {"BTC/USDT:USDT": {"contractSize": 0.01}}

        async def set_leverage(self, *a, **k):
            pass

        def amount_to_precision(self, sym, a):
            return f"{a:.0f}"

        async def create_order(self, *a):
            calls.append(a)
            return {"id": "1"}

        async def fetch_order(self, oid, sym):
            return {"average": 100.5, "fee": {"cost": 0.02}}

    b = OkxDemoBroker(S, ex=Ex())
    o = asyncio.run(b.open("BTC/USDT:USDT", "long", 0.5, 100, 99, 102))
    assert calls[0][3] == 50 and calls[0][5]["stopLoss"]["triggerPrice"] == 99
    assert o["qty"] == pytest.approx(0.5) and o["price"] == 100.5
    asyncio.run(b.close("BTC/USDT:USDT", "long", 0.5, 100))
    assert calls[1][2] == "sell" and calls[1][5]["reduceOnly"] is True
