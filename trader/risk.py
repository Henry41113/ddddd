"""Gestion du risque : taille de position, limites journalières, kill-switch."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .config import Settings


def position_size(equity: float, entry: float, sl: float, s: Settings) -> float:
    """Quantité (en actif de base) risquant `risk_per_trade` du capital, plafonnée par le levier."""
    dist = abs(entry - sl)
    if dist <= 0 or entry <= 0 or equity <= 0:
        return 0.0
    qty = equity * s.risk_per_trade / dist
    max_qty = equity * s.max_leverage / entry
    return max(0.0, min(qty, max_qty))


@dataclass
class RiskState:
    day: str = ""
    day_start_equity: float = 0.0
    consec_losses: int = 0
    paused: bool = False
    killed: bool = False
    halted_reason: str = ""
    last_trade_ts: dict[str, float] = field(default_factory=dict)


class RiskManager:
    def __init__(self, s: Settings):
        self.s = s
        self.st = RiskState()

    def new_day_check(self, equity: float, now: float | None = None) -> None:
        today = time.strftime("%Y-%m-%d", time.gmtime(now or time.time()))
        if self.st.day != today:
            self.st.day = today
            self.st.day_start_equity = equity
            self.st.consec_losses = 0
            if self.st.halted_reason:  # arrêts automatiques levés au changement de jour
                self.st.halted_reason = ""

    def record_close(self, pnl: float) -> None:
        self.st.consec_losses = self.st.consec_losses + 1 if pnl < 0 else 0

    def can_open(self, symbol: str, equity: float, open_count: int,
                 now: float | None = None) -> tuple[bool, str]:
        now = now or time.time()
        if self.st.killed:
            return False, "kill-switch actif"
        if self.st.paused:
            return False, "en pause"
        if self.st.halted_reason:
            return False, self.st.halted_reason
        if open_count >= self.s.max_positions:
            return False, "max positions atteint"
        if self.st.day_start_equity > 0:
            dd = (self.st.day_start_equity - equity) / self.st.day_start_equity
            if dd >= self.s.daily_loss_limit:
                self.st.halted_reason = f"perte journalière {dd:.1%} ≥ limite"
                return False, self.st.halted_reason
        if self.st.consec_losses >= self.s.max_consec_losses:
            self.st.halted_reason = f"{self.st.consec_losses} pertes consécutives"
            return False, self.st.halted_reason
        last = self.st.last_trade_ts.get(symbol, 0)
        if now - last < self.s.cooldown_min * 60:
            return False, "cooldown symbole"
        return True, "ok"

    def mark_opened(self, symbol: str, now: float | None = None) -> None:
        self.st.last_trade_ts[symbol] = now or time.time()
