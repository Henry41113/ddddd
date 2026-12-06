#!/usr/bin/env python3
"""Calibration des zones du HUD.

1. Fais une capture d'écran en jeu (bouton Créer) avec argent, étoiles et barres visibles,
   récupère-la (data/captures/ si l'envoi cloud est activé, ou clé USB).
2. python calibrate.py --image ma_capture.jpg
3. Pour chaque élément, trace un rectangle à la souris puis Entrée (Échap = ignorer).
   Pour les barres, la couleur au centre du rectangle sert de référence.
Résultat : vision/rois.local.json (prioritaire sur rois.json).
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ITEMS = [
    ("cash", "l'argent (ex. $184,835)"),
    ("wanted", "la rangée des 6 étoiles de recherche (avec au moins 1 étoile allumée si possible)"),
    ("health", "la barre de santé (entière, pleine de préférence)"),
    ("armor", "la barre d'armure"),
    ("stats_title", "le titre du menu Stats (optionnel : ouvre le menu Stats pour cette capture)"),
]


def hsv_range(img, roi, tol=(12, 70, 70)):
    x, y, w, h = roi
    patch = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV).reshape(-1, 3)
    bright = patch[patch[:, 1] > 60]  # pixels colorés : la barre, pas le fond
    ref = np.median(bright if len(bright) else patch, axis=0)
    lo = [max(0, int(ref[0] - tol[0])), max(0, int(ref[1] - tol[1])), max(0, int(ref[2] - tol[2]))]
    hi = [min(179, int(ref[0] + tol[0])), 255, 255]
    return lo, hi


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", default=str(HERE / "rois.local.json"))
    args = ap.parse_args()

    img = cv2.imread(args.image)
    if img is None:
        raise SystemExit(f"Image illisible : {args.image}")
    H, W = img.shape[:2]
    base = json.loads((HERE / "rois.json").read_text(encoding="utf-8"))
    rois = {k: v for k, v in base.items() if isinstance(v, dict)}

    scale = min(1.0, 1400 / W)
    view = cv2.resize(img, (int(W * scale), int(H * scale)))
    for key, desc in ITEMS:
        print(f"→ Sélectionne {desc}")
        x, y, w, h = cv2.selectROI(f"Calibration : {key}", view, showCrosshair=True)
        cv2.destroyAllWindows()
        if w == 0 or h == 0:
            print("  ignoré")
            continue
        x, y, w, h = (int(v / scale) for v in (x, y, w, h))
        roi = {"x": round(x / W, 4), "y": round(y / H, 4), "w": round(w / W, 4), "h": round(h / H, 4)}
        if key in ("health", "armor"):
            roi["hsv_lo"], roi["hsv_hi"] = hsv_range(img, (x, y, w, h))
        if key == "wanted":
            roi["hsv_lo"], roi["hsv_hi"] = base["wanted"]["hsv_lo"], base["wanted"]["hsv_hi"]
        rois[key] = roi

    rois["calibrated"] = True
    rois["_source"] = f"{Path(args.image).name} ({W}x{H})"
    Path(args.out).write_text(json.dumps(rois, indent=2), encoding="utf-8")
    print(f"Zones enregistrées dans {args.out}. Vérifie avec : python agent.py --source image --image {args.image} --dry-run")


if __name__ == "__main__":
    main()
