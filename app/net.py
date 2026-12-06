"""Client HTTP partagé (httpx) avec réessais légers."""
from __future__ import annotations

import asyncio
from typing import Any

import httpx

from . import config

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(config.HTTP_TIMEOUT, connect=8.0),
            headers={"User-Agent": config.USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=10),
        )
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


class SourceError(Exception):
    """Erreur lisible renvoyée à l'interface."""


async def get_json(
    url: str,
    params: dict[str, Any] | None = None,
    *,
    retries: int = 2,
    timeout: float | None = None,
    ok_404: bool = False,
) -> Any:
    """GET JSON avec réessai sur erreurs réseau, 429 et 5xx."""
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            r = await client().get(url, params=params, timeout=timeout or config.HTTP_TIMEOUT)
            if r.status_code == 404 and ok_404:
                return None
            if r.status_code == 429 or r.status_code >= 500:
                last = SourceError(f"HTTP {r.status_code}")
            else:
                r.raise_for_status()
                return r.json()
        except httpx.HTTPStatusError as e:
            raise SourceError(f"HTTP {e.response.status_code}") from e
        except (httpx.TransportError, ValueError) as e:
            last = e
        if attempt < retries:
            await asyncio.sleep(0.6 * (attempt + 1))
    if isinstance(last, SourceError):
        raise last
    raise SourceError(f"{type(last).__name__}: {last}" if last else "échec réseau")
