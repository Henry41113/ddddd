"""Courtiers : PaperBroker (simulation locale) et OkxDemoBroker (ccxt, compte démo OKX)."""
from __future__ import annotations

from abc import ABC, abstractmethod

from .config import Settings


class Broker(ABC):
    name = "base"

    @abstractmethod
    async def equity(self) -> float | None:
        """Capital réel (None = inconnu, le moteur calcule alors balance + latent)."""

    @abstractmethod
    async def open(self, symbol: str, side: str, qty: float, price: float, sl: float, tp: float) -> dict:
        """Ouvre au marché. Retourne {price, qty, fee}."""

    @abstractmethod
    async def close(self, symbol: str, side: str, qty: float, price: float) -> dict:
        """Ferme au marché (reduce-only). Retourne {price, fee}."""

    async def cancel_protection(self, symbol: str) -> None:  # pragma: no cover - optionnel
        return None


class PaperBroker(Broker):
    """Exécution simulée au prix du marché réel + frais + slippage."""
    name = "paper"

    def __init__(self, s: Settings):
        self.s = s

    async def equity(self) -> float | None:
        return None

    def _fill(self, price: float, buying: bool) -> float:
        return price * (1 + self.s.slippage if buying else 1 - self.s.slippage)

    async def open(self, symbol, side, qty, price, sl, tp):
        px = self._fill(price, side == "long")
        return {"price": px, "qty": qty, "fee": px * qty * self.s.fee_rate}

    async def close(self, symbol, side, qty, price):
        px = self._fill(price, side == "short")  # fermer un short = acheter
        return {"price": px, "fee": px * qty * self.s.fee_rate}


class OkxDemoBroker(Broker):
    """Ordres réels sur le compte DÉMO OKX (en-tête x-simulated-trading, via ccxt sandbox).

    SL/TP attachés côté exchange = filet de sécurité si le bot est arrêté ; la gestion fine
    (break-even, trailing, sortie temporelle) reste côté bot.
    """
    name = "okx_demo"

    def __init__(self, s: Settings, ex=None):
        self.s = s
        if ex is None:
            import ccxt.async_support as ccxt
            ex = getattr(ccxt, s.exchange)({
                "apiKey": s.api_key, "secret": s.api_secret, "password": s.api_password,
                "enableRateLimit": True, "options": {"defaultType": "swap"}})
            ex.set_sandbox_mode(True)  # = compte démo
        self.ex = ex
        self._ready = False
        self.markets: dict = {}

    async def _init(self):
        if not self._ready:
            self.markets = await self.ex.load_markets()
            for sym in self.s.symbols:
                try:
                    await self.ex.set_leverage(int(self.s.max_leverage), sym, {"mgnMode": "cross"})
                except Exception:
                    pass
            self._ready = True

    def _contracts(self, symbol: str, qty_base: float) -> float:
        cs = float(self.markets[symbol].get("contractSize") or 1)
        return float(self.ex.amount_to_precision(symbol, qty_base / cs))

    async def equity(self) -> float | None:
        await self._init()
        bal = await self.ex.fetch_balance()
        return float(bal["total"].get("USDT", 0)) or None

    async def open(self, symbol, side, qty, price, sl, tp):
        await self._init()
        n = self._contracts(symbol, qty)
        if n <= 0:
            raise ValueError("taille inférieure au minimum du contrat")
        params = {"tdMode": "cross", "stopLoss": {"triggerPrice": sl, "type": "market"},
                  "takeProfit": {"triggerPrice": tp, "type": "market"}}
        o = await self.ex.create_order(symbol, "market", "buy" if side == "long" else "sell", n, None, params)
        try:
            o = await self.ex.fetch_order(o["id"], symbol)
        except Exception:
            pass
        cs = float(self.markets[symbol].get("contractSize") or 1)
        fee = abs(float((o.get("fee") or {}).get("cost") or 0))
        return {"price": float(o.get("average") or price), "qty": n * cs, "fee": fee or price * qty * self.s.fee_rate}

    async def close(self, symbol, side, qty, price):
        await self._init()
        n = self._contracts(symbol, qty)
        o = await self.ex.create_order(symbol, "market", "sell" if side == "long" else "buy", n, None,
                                       {"tdMode": "cross", "reduceOnly": True})
        try:
            o = await self.ex.fetch_order(o["id"], symbol)
        except Exception:
            pass
        fee = abs(float((o.get("fee") or {}).get("cost") or 0))
        return {"price": float(o.get("average") or price), "fee": fee or price * qty * self.s.fee_rate}

    async def cancel_protection(self, symbol: str) -> None:
        try:  # supprime les SL/TP restants après une sortie gérée par le bot
            orders = await self.ex.fetch_open_orders(symbol, params={"ordType": "conditional", "trigger": True})
            for o in orders:
                await self.ex.cancel_order(o["id"], symbol, {"trigger": True})
        except Exception:
            pass

    async def aclose(self):
        await self.ex.close()


def make_broker(s: Settings) -> Broker:
    if s.mode == "okx_demo":
        if not (s.api_key and s.api_secret and s.api_password):
            raise RuntimeError("OKX_API_KEY / OKX_API_SECRET / OKX_API_PASSPHRASE requis en mode okx_demo")
        return OkxDemoBroker(s)
    return PaperBroker(s)
