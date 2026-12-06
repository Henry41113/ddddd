#!/usr/bin/env python3
"""Agent vision : lit l'image de ta PS5 et envoie les valeurs du HUD au tableau de bord.

Sources d'image possibles :
  --source chiaki   flux Remote Play PS5 direct (pip install chiaki-py), sans carte d'acquisition
  --source capture  carte d'acquisition HDMI / OBS Virtual Camera (index --device)
  --source screen   capture d'une zone de l'écran du PC (appli PS Remote Play officielle, Chiaki, OBS…)
  --source folder   surveille data/captures/ (captures cloud PS5) et lit le menu Stats par OCR
  --source image    une seule image (test / calibration)

Exemples :
  python agent.py --source chiaki --registration registration.json
  python agent.py --source capture --device 0 --preview
  python agent.py --source folder
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
import urllib.request
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from hud import crop, ocr_lines, ocr_text, read_hud
from stats_parser import looks_like_stats_screen, parse_lines

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def load_rois(path: str | None) -> dict:
    candidates = [Path(path)] if path else [HERE / "rois.local.json", HERE / "rois.json"]
    for p in candidates:
        if p.exists():
            rois = json.loads(p.read_text(encoding="utf-8"))
            if not rois.get("calibrated"):
                print(f"⚠ {p.name} n'est pas calibré : lance calibrate.py pour des lectures fiables.", file=sys.stderr)
            return rois
    sys.exit("Aucun fichier de zones (rois.json).")


def read_token(cli: str | None) -> str:
    if cli:
        return cli
    if os.environ.get("INGEST_TOKEN"):
        return os.environ["INGEST_TOKEN"]
    f = ROOT / "data" / "ingest-token.txt"
    if f.exists():
        return f.read_text().strip()
    sys.exit("Jeton introuvable : passe --token (affiché au démarrage du serveur).")


class Server:
    def __init__(self, base: str, token: str):
        self.base = base.rstrip("/")
        self.token = token

    def post(self, path: str, payload: dict) -> bool:
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.token}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status == 200
        except Exception as e:  # serveur arrêté, réseau…
            print(f"envoi impossible ({path}) : {e}", file=sys.stderr)
            return False


# ─── Sources d'image ─────────────────────────────────────────────────────
def frames_capture(device: str, width: int, height: int):
    cap = cv2.VideoCapture(int(device) if device.isdigit() else device)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    if not cap.isOpened():
        sys.exit(f"Impossible d'ouvrir le périphérique vidéo {device}.")
    while True:
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.2)
            continue
        yield frame


def frames_screen(region: str | None):
    import mss  # pip install mss

    with mss.mss() as sct:
        if region:
            x, y, w, h = (int(v) for v in region.split(","))
            mon = {"left": x, "top": y, "width": w, "height": h}
        else:
            mon = sct.monitors[1]
        while True:
            img = np.array(sct.grab(mon))
            yield cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)


def frames_chiaki(registration: str, fps: float):
    try:
        from chiaki_py import HostRegistration, Serializer, Session
    except ImportError:
        sys.exit("chiaki-py n'est pas installé : pip install chiaki-py (voir README, section Remote Play).")
    reg = Serializer.load(HostRegistration, registration)
    with Session(reg) as session:
        for frame in session.frames(max_fps=max(1, int(fps * 2))):
            yield cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)  # chiaki-py fournit du RVB


# ─── Lissage : on ignore les lectures isolées (OCR qui « voit » mal une image) ──
class Smoother:
    def __init__(self, size: int = 5):
        self.hist: dict[str, deque] = {}
        self.size = size

    def push(self, values: dict) -> dict:
        out = {}
        for k, v in values.items():
            h = self.hist.setdefault(k, deque(maxlen=self.size))
            h.append(v)
            if k == "cash":
                # L'argent doit être confirmé par 2 lectures identiques d'affilée.
                if len(h) >= 2 and h[-1] == h[-2]:
                    out[k] = v
            else:
                out[k] = statistics.median_low(h) if k == "wanted" else round(statistics.median(h), 1)
        return out


def run_live(frames, args, rois, server: Server):
    smoother = Smoother()
    period = 1.0 / args.fps
    last_sent: dict = {}
    last_send_t = 0.0
    last_stats_t = 0.0
    reads = deque(maxlen=20)
    next_t = time.monotonic()
    for frame in frames:
        now = time.monotonic()
        if now < next_t:
            continue  # on jette les images en trop pour suivre le rythme demandé
        next_t = now + period
        reads.append(now)
        try:
            values = smoother.push(read_hud(frame, rois))
        except RuntimeError as e:
            sys.exit(str(e))
        fps = round((len(reads) - 1) / (reads[-1] - reads[0]), 1) if len(reads) > 1 and reads[-1] > reads[0] else None
        if values and (values != last_sent or now - last_send_t > 5):
            server.post("/api/ingest/hud", {**values, "fps": fps, "source": args.source})
            last_sent, last_send_t = values, now

        # Toutes les 3 s : le joueur est-il sur le menu Stats ? Si oui, OCR complet.
        if "stats_title" in rois and now - last_stats_t > 3:
            last_stats_t = now
            title = ocr_text(crop(frame, rois["stats_title"]), line=False).upper()
            if "STAT" in title or "PROGRESS" in title:
                fields = parse_lines(ocr_lines(frame))
                if len(fields) >= 3:
                    server.post("/api/ingest/stats", {"fields": fields})
                    print(f"menu Stats lu : {len(fields)} valeurs")

        if args.preview:
            show_preview(frame, rois, values)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break


def show_preview(frame, rois, values):
    view = frame.copy()
    h, w = view.shape[:2]
    for name, r in rois.items():
        if not isinstance(r, dict):
            continue
        p0 = (int(r["x"] * w), int(r["y"] * h))
        p1 = (int((r["x"] + r["w"]) * w), int((r["y"] + r["h"]) * h))
        cv2.rectangle(view, p0, p1, (180, 80, 230), 2)
        label = f"{name}: {values.get(name, '?')}"
        cv2.putText(view, label, (p0[0], max(14, p0[1] - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.imshow("GTA VI - agent vision (q pour quitter)", cv2.resize(view, (min(w, 1280), int(h * min(w, 1280) / w))))


def process_image(path: Path, server: Server, rois: dict, dry: bool = False) -> dict:
    frame = cv2.imread(str(path))
    if frame is None:
        return {}
    lines = ocr_lines(frame)
    text = "\n".join(lines)
    if looks_like_stats_screen(text):
        fields = parse_lines(lines)
        if not dry:
            server.post("/api/ingest/stats", {"fields": fields, "captureId": path.stem})
        return {"stats": fields}
    hud = read_hud(frame, rois)
    if hud and not dry:
        server.post("/api/ingest/hud", {**hud, "source": "capture cloud"})
    return {"hud": hud}


def run_folder(folder: Path, server: Server, rois: dict):
    done_file = folder / ".ocr-done"
    done = set(done_file.read_text().split()) if done_file.exists() else set()
    print(f"Surveillance de {folder} (Ctrl+C pour arrêter)")
    while True:
        for img in sorted(folder.glob("*.jpg"), key=lambda p: p.stat().st_mtime):
            if img.name in done:
                continue
            result = process_image(img, server, rois)
            print(f"{img.name} : {json.dumps(result, ensure_ascii=False)[:200]}")
            done.add(img.name)
            done_file.write_text("\n".join(sorted(done)))
        time.sleep(5)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", choices=["chiaki", "capture", "screen", "folder", "image"], required=True)
    ap.add_argument("--server", default="http://127.0.0.1:8686")
    ap.add_argument("--token")
    ap.add_argument("--rois")
    ap.add_argument("--fps", type=float, default=3.0, help="lectures du HUD par seconde")
    ap.add_argument("--device", default="0", help="index ou chemin de la carte d'acquisition")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--region", help="zone d'écran x,y,largeur,hauteur (source screen)")
    ap.add_argument("--registration", default=str(HERE / "registration.json"), help="appairage Remote Play (chiaki)")
    ap.add_argument("--folder", default=str(ROOT / "data" / "captures"))
    ap.add_argument("--image", help="chemin de l'image (source image)")
    ap.add_argument("--dry-run", action="store_true", help="n'envoie rien, affiche seulement")
    ap.add_argument("--preview", action="store_true", help="fenêtre de contrôle avec les zones lues")
    args = ap.parse_args()

    rois = load_rois(args.rois)
    server = Server(args.server, "" if args.dry_run else read_token(args.token))
    if args.dry_run:
        server.post = lambda path, payload: print(path, json.dumps(payload, ensure_ascii=False)) or True

    if args.source == "image":
        print(json.dumps(process_image(Path(args.image), server, rois, dry=args.dry_run), ensure_ascii=False, indent=2))
        return
    if args.source == "folder":
        run_folder(Path(args.folder), server, rois)
        return
    w, h = (int(v) for v in args.size.split("x"))
    frames = {
        "capture": lambda: frames_capture(args.device, w, h),
        "screen": lambda: frames_screen(args.region),
        "chiaki": lambda: frames_chiaki(args.registration, args.fps),
    }[args.source]()
    run_live(frames, args, rois, server)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
