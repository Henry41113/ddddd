"""Indicateurs techniques (pandas/numpy purs, lissage de Wilder là où c'est la norme)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def _wilder(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1 / n, adjust=False).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = _wilder(d.clip(lower=0), n)
    dn = _wilder(-d.clip(upper=0), n)
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.fillna(100.0).where(dn != 0, 100.0).where(~((up == 0) & (dn == 0)), 50.0)


def true_range(df: pd.DataFrame) -> pd.Series:
    pc = df["close"].shift()
    return pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()],
                     axis=1).max(axis=1)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    return _wilder(true_range(df), n)


def adx(df: pd.DataFrame, n: int = 14) -> pd.Series:
    up = df["high"].diff()
    dn = -df["low"].diff()
    plus = np.where((up > dn) & (up > 0), up, 0.0)
    minus = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = _wilder(true_range(df), n)
    pdi = 100 * _wilder(pd.Series(plus, index=df.index), n) / tr
    mdi = 100 * _wilder(pd.Series(minus, index=df.index), n) / tr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return _wilder(dx.fillna(0), n)


def macd_hist(close: pd.Series, fast=12, slow=26, sig=9) -> pd.Series:
    line = ema(close, fast) - ema(close, slow)
    return line - ema(line, sig)


def vwap(df: pd.DataFrame) -> pd.Series:
    """VWAP réinitialisé chaque jour UTC (index = DatetimeIndex UTC)."""
    tp = (df["high"] + df["low"] + df["close"]) / 3
    pv = tp * df["volume"]
    day = df.index.normalize()
    return pv.groupby(day).cumsum() / df["volume"].groupby(day).cumsum().replace(0, np.nan)


def obv(df: pd.DataFrame) -> pd.Series:
    return (np.sign(df["close"].diff()).fillna(0) * df["volume"]).cumsum()


def add_all(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute toutes les colonnes d'indicateurs utilisées par la stratégie."""
    d = df.copy()
    d["ema9"], d["ema21"] = ema(d["close"], 9), ema(d["close"], 21)
    d["ema50"], d["ema200"] = ema(d["close"], 50), ema(d["close"], 200)
    d["rsi"] = rsi(d["close"])
    d["atr"] = atr(d)
    d["adx"] = adx(d)
    d["macd_h"] = macd_hist(d["close"])
    d["vwap"] = vwap(d)
    d["vol_ma"] = d["volume"].rolling(20).mean()
    d["obv"] = obv(d)
    d["obv_ema"] = ema(d["obv"], 20)
    return d
