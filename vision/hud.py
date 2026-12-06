"""Lecture du HUD de GTA VI sur une image (numpy BGR) : argent, étoiles, santé, armure.

Les zones (ROI) sont en coordonnées relatives (0..1) dans rois.json, à calibrer avec calibrate.py :
la position exacte des éléments dépend de la marge d'affichage (zone sûre) réglée dans le jeu.
"""
from __future__ import annotations

import shutil

import cv2
import numpy as np

from stats_parser import parse_cash

try:
    import pytesseract
    HAVE_TESSERACT = shutil.which("tesseract") is not None
except ImportError:  # pragma: no cover
    pytesseract = None
    HAVE_TESSERACT = False

try:
    from rapidocr_onnxruntime import RapidOCR
    _rapid = RapidOCR()
except Exception:  # pragma: no cover
    _rapid = None


def crop(frame: np.ndarray, roi: dict) -> np.ndarray:
    h, w = frame.shape[:2]
    x0, y0 = int(roi["x"] * w), int(roi["y"] * h)
    x1, y1 = int((roi["x"] + roi["w"]) * w), int((roi["y"] + roi["h"]) * h)
    return frame[max(0, y0):max(0, y1), max(0, x0):max(0, x1)]


def ocr_text(img: np.ndarray, *, line: bool = True, whitelist: str | None = None) -> str:
    """OCR d'une petite zone (image couleur brute). RapidOCR si installé, sinon Tesseract.
    Chaque moteur a son prétraitement : RapidOCR préfère la couleur agrandie avec une marge,
    Tesseract du noir sur blanc binarisé."""
    if img.size == 0:
        return ""
    if _rapid is not None:
        big = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        big = cv2.copyMakeBorder(big, 20, 20, 20, 20, cv2.BORDER_REPLICATE)
        result, _ = _rapid(big)
        boxes = sorted(result or [], key=lambda r: r[0][0][0])
        return " ".join(r[1] for r in boxes)
    if not HAVE_TESSERACT:
        raise RuntimeError("Aucun moteur OCR : installe Tesseract ou `pip install rapidocr-onnxruntime`.")
    cfg = f"--psm {7 if line else 6}"
    if whitelist:
        cfg += f" -c tessedit_char_whitelist={whitelist}"
    return pytesseract.image_to_string(prep_text(img), config=cfg)


def prep_text(img: np.ndarray, scale: int = 3) -> np.ndarray:
    """Texte clair sur fond variable -> texte noir sur blanc, agrandi."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.mean(bw) < 127:
        bw = 255 - bw
    return cv2.copyMakeBorder(bw, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)


def read_cash(frame: np.ndarray, roi: dict) -> int | None:
    img = crop(frame, roi)
    if img.size == 0:
        return None
    text = ocr_text(img, whitelist="$0123456789,.-")
    return parse_cash(text)


def count_stars(frame: np.ndarray, roi: dict, max_stars: int = 6) -> int | None:
    """Compte les étoiles « allumées » (blanches/jaunes, lumineuses) dans la zone."""
    img = crop(frame, roi)
    if img.size == 0:
        return None
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    lo = np.array(roi.get("hsv_lo", [0, 0, 200]), np.uint8)
    hi = np.array(roi.get("hsv_hi", [179, 140, 255]), np.uint8)
    mask = cv2.inRange(hsv, lo, hi)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h = img.shape[0]
    min_area = (h * 0.35) ** 2 * 0.3  # une étoile occupe à peu près la hauteur de la zone
    stars = [c for c in contours if cv2.contourArea(c) >= min_area]
    return min(len(stars), max_stars)


def bar_fill(frame: np.ndarray, roi: dict) -> float | None:
    """Remplissage d'une barre horizontale en % : colonnes dont la couleur correspond à la barre."""
    img = crop(frame, roi)
    if img.size == 0:
        return None
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    lo = np.array(roi.get("hsv_lo", [35, 120, 120]), np.uint8)
    hi = np.array(roi.get("hsv_hi", [90, 255, 255]), np.uint8)
    mask = cv2.inRange(hsv, lo, hi)
    cols = (mask > 0).mean(axis=0) > 0.4
    if not cols.any():
        return 0.0
    filled = np.nonzero(cols)[0]
    return round(float((filled[-1] + 1) / len(cols) * 100), 1)


def read_hud(frame: np.ndarray, rois: dict) -> dict:
    out: dict = {}
    if "cash" in rois:
        out["cash"] = read_cash(frame, rois["cash"])
    if "wanted" in rois:
        out["wanted"] = count_stars(frame, rois["wanted"])
    for key in ("health", "armor"):
        if key in rois:
            out[key] = bar_fill(frame, rois[key])
    return {k: v for k, v in out.items() if v is not None}


def ocr_lines(frame: np.ndarray) -> list[str]:
    """OCR plein écran, ligne par ligne (pour le menu Stats)."""
    if _rapid is not None:
        result, _ = _rapid(frame)
        boxes = sorted(result or [], key=lambda r: (round(r[0][0][1] / 12), r[0][0][0]))
        lines, current, last_y = [], [], None
        for box, text, _score in boxes:
            y = box[0][1]
            if last_y is not None and abs(y - last_y) > 12:
                lines.append(" ".join(current))
                current = []
            current.append(text)
            last_y = y
        if current:
            lines.append(" ".join(current))
        return lines
    if not HAVE_TESSERACT:
        raise RuntimeError("Aucun moteur OCR disponible.")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    if gray.shape[1] < 2000:
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    gray = 255 - gray if np.mean(gray) < 127 else gray
    return [l for l in pytesseract.image_to_string(gray, config="--psm 4").splitlines() if l.strip()]
