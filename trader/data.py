"""Données de marché OHLCV (ccxt, endpoints publics : aucune clé requise)."""
from __future__ import annotations

import pandas as pd

from .config import Settings

_TF_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000}


def to_df(ohlcv: list[list[float]]) -> pd.DataFrame:
    df = pd.DataFrame(ohlcv, columns=["ts", "open", "high", "low", "close", "volume"])
    df.index = pd.to_datetime(df["ts"], unit="ms", utc=True)
    return df.drop(columns="ts").astype(float)


def drop_unclosed(df: pd.DataFrame, tf: str, now_ms: float) -> pd.DataFrame:
    """Retire la bougie en cours (non clôturée) : la stratégie ne signale que sur bougie close."""
    if df.empty:
        return df
    last_open = df.index[-1].value // 1_000_000
    return df.iloc[:-1] if last_open + _TF_MS[tf] > now_ms else df


class MarketData:
    def __init__(self, s: Settings, ex=None):
        if ex is None:
            import ccxt.async_support as ccxt
            ex = getattr(ccxt, s.exchange)({"enableRateLimit": True, "options": {"defaultType": "swap"}})
        self.ex = ex

    async def candles(self, symbol: str, tf: str, limit: int = 300) -> pd.DataFrame:
        return to_df(await self.ex.fetch_ohlcv(symbol, tf, limit=limit))

    async def last_price(self, symbol: str) -> float:
        t = await self.ex.fetch_ticker(symbol)
        return float(t["last"])

    async def history(self, symbol: str, tf: str, days: int) -> pd.DataFrame:
        """Historique paginé pour le backtest."""
        ms = _TF_MS[tf]
        import time
        since = int(time.time() * 1000) - days * 86_400_000
        rows: list[list[float]] = []
        while True:
            chunk = await self.ex.fetch_ohlcv(symbol, tf, since=since, limit=100)
            if not chunk:
                break
            rows += chunk
            nxt = chunk[-1][0] + ms
            if nxt <= since or len(chunk) < 2:
                break
            since = nxt
        df = to_df(rows)
        return df[~df.index.duplicated()].sort_index()

    async def aclose(self):
        await self.ex.close()
