"""Configuration : tout vient des variables d'environnement (secrets jamais dans le dépôt)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _f(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _list(name: str, default: str) -> list[str]:
    return [s.strip() for s in os.getenv(name, default).split(",") if s.strip()]


@dataclass
class Settings:
    # --- exchange ---
    mode: str = os.getenv("TRADER_MODE", "paper")  # "paper" (simulation locale) | "okx_demo"
    exchange: str = os.getenv("TRADER_EXCHANGE", "okx")  # id ccxt (okx, bybit...)
    api_key: str = os.getenv("OKX_API_KEY", "")
    api_secret: str = os.getenv("OKX_API_SECRET", "")
    api_password: str = os.getenv("OKX_API_PASSPHRASE", "")
    symbols: list[str] = field(default_factory=lambda: _list(
        "TRADER_SYMBOLS", "BTC/USDT:USDT,ETH/USDT:USDT,SOL/USDT:USDT,XRP/USDT:USDT"))
    # --- capital paper ---
    start_equity: float = _f("TRADER_START_EQUITY", 10000.0)
    fee_rate: float = _f("TRADER_FEE", 0.0005)      # 0,05 % taker par côté
    slippage: float = _f("TRADER_SLIPPAGE", 0.0001)  # 0,01 %
    # --- risque ---
    risk_per_trade: float = _f("TRADER_RISK", 0.005)      # 0,5 % du capital
    max_leverage: float = _f("TRADER_MAX_LEVERAGE", 3.0)
    max_positions: int = int(_f("TRADER_MAX_POS", 3))
    daily_loss_limit: float = _f("TRADER_DAILY_LOSS", 0.02)  # 2 %
    max_consec_losses: int = int(_f("TRADER_MAX_CONSEC", 4))
    cooldown_min: int = int(_f("TRADER_COOLDOWN", 10))  # entre 2 trades sur le même symbole
    # --- stratégie ---
    tf_entry: str = "5m"
    tf_trend: str = "15m"
    sl_atr: float = _f("TRADER_SL_ATR", 1.2)
    tp_r: float = _f("TRADER_TP_R", 1.6)
    breakeven_r: float = _f("TRADER_BE_R", 1.0)
    trail_atr: float = _f("TRADER_TRAIL_ATR", 1.0)
    max_hold_min: int = int(_f("TRADER_MAX_HOLD", 20))
    vol_mult: float = _f("TRADER_VOL_MULT", 1.5)
    adx_min: float = _f("TRADER_ADX_MIN", 20.0)
    atr_min_pct: float = _f("TRADER_ATR_MIN", 0.0006)  # ATR/prix mini (sinon marché mort)
    atr_max_pct: float = _f("TRADER_ATR_MAX", 0.012)
    # --- boucle / web ---
    poll_seconds: int = int(_f("TRADER_POLL", 15))
    news_refresh_s: int = int(_f("TRADER_NEWS_REFRESH", 300))
    news_block: float = _f("TRADER_NEWS_BLOCK", 0.25)
    dash_token: str = os.getenv("DASH_TOKEN", "")
    data_dir: str = os.getenv("TRADER_DATA_DIR", "data")
    port: int = int(os.getenv("PORT") or os.getenv("TRADER_PORT") or 8000)


def get_settings() -> Settings:
    return Settings()
