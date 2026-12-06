"""Configuration lue depuis les variables d'environnement."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("OSINT_DATA_DIR", BASE_DIR.parent / "data"))
STATIC_DIR = BASE_DIR / "static"

HOST = os.getenv("OSINT_HOST", "0.0.0.0")
PORT = int(os.getenv("OSINT_PORT") or os.getenv("PORT") or "8000")  # PORT : Render, Railway, Koyeb…

# URL publique affichée dans le QR code (utile en Docker ou derrière un tunnel),
# ex : http://192.168.1.20:8000 ou https://osint.mon-tailnet.ts.net
PUBLIC_URL = (os.getenv("OSINT_PUBLIC_URL") or "").rstrip("/")

# Délai réseau par défaut pour les API (secondes)
HTTP_TIMEOUT = float(os.getenv("OSINT_HTTP_TIMEOUT", "15"))

# Proxy optionnel pour maigret (ex : socks5://127.0.0.1:9050 pour Tor)
MAIGRET_PROXY = os.getenv("OSINT_MAIGRET_PROXY") or None
MAIGRET_MAX_CONNECTIONS = int(os.getenv("OSINT_MAIGRET_CONNECTIONS", "60"))
# Hébergement à 512 Mo (offres gratuites) : désactive le périmètre « tous les sites »
LOW_MEMORY = os.getenv("OSINT_LOW_MEMORY", "").lower() in ("1", "true", "yes", "oui")

# Agent HTTP envoyé aux API publiques
USER_AGENT = os.getenv(
    "OSINT_USER_AGENT",
    "osint-fr-console/1.0 (+https://github.com/soxoj/maigret)",
)


def load_token() -> str:
    """Jeton d'accès à l'interface.

    - OSINT_TOKEN défini : il est utilisé tel quel ("off" désactive l'authentification,
      à réserver à un usage strictement local).
    - Sinon : un jeton aléatoire est généré une fois et conservé dans data/token.txt.
    """
    env = os.getenv("OSINT_TOKEN")
    if env:
        return env.strip()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / "token.txt"
    if path.exists():
        tok = path.read_text().strip()
        if tok:
            return tok
    tok = secrets.token_urlsafe(18)
    path.write_text(tok + "\n")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return tok


TOKEN = load_token()
AUTH_ENABLED = TOKEN.lower() != "off"
