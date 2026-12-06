"""Lancement : python -m app

Affiche les adresses à ouvrir sur l'iPhone et un QR code contenant le jeton.
"""
from __future__ import annotations

import socket

import uvicorn

from . import config

GREEN = "\033[92m"
CYAN = "\033[96m"
DIM = "\033[2m"
RESET = "\033[0m"


def lan_ips() -> list[str]:
    ips: set[str] = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def banner() -> None:
    port = config.PORT
    print(f"""{GREEN}
   ____  _____ _____ _   _ _______      __  ______ _____
  / __ \\/ ____|_   _| \\ | |__   __|    / / |  ____|  __ \\
 | |  | | (___   | | |  \\| |  | |     / /  | |__  | |__) |
 | |  | |\\___ \\  | | | . ` |  | |    / /   |  __| |  _  /
 | |__| |____) |_| |_| |\\  |  | |   / /    | |    | | \\ \\
  \\____/|_____/|_____|_| \\_|  |_|  /_/     |_|    |_|  \\_\\
{RESET}{DIM}  console OSINT multi-sources · zone France{RESET}
""")
    urls = [f"http://{ip}:{port}" for ip in lan_ips()] or [f"http://localhost:{port}"]
    if config.PUBLIC_URL:
        urls.insert(0, config.PUBLIC_URL)
    for u in urls:
        print(f"  {CYAN}▶ {u}{RESET}")
    if config.AUTH_ENABLED:
        print(f"\n  Jeton d'accès : {GREEN}{config.TOKEN}{RESET}")
        target = f"{urls[0]}/#t={config.TOKEN}"
        try:
            import qrcode

            qr = qrcode.QRCode(border=1)
            qr.add_data(target)
            qr.make(fit=True)
            print(f"\n  Scanne ce QR code avec l'appareil photo de l'iPhone (même Wi-Fi) :\n")
            qr.print_ascii(invert=True)
        except ImportError:
            pass
        print(f"  {DIM}{target}{RESET}\n")
    else:
        print(f"\n  {DIM}Authentification désactivée (OSINT_TOKEN=off){RESET}\n")


def main() -> None:
    banner()
    uvicorn.run(
        "app.main:app",
        host=config.HOST,
        port=config.PORT,
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_level="warning",
    )


if __name__ == "__main__":
    main()
