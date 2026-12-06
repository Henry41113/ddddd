"""Analyse du texte OCR du menu PAUSE > PROGRESSION > STATS de GTA VI.

Fonctions pures, sans dépendance (testées par vision/test_stats_parser.py).
"""
from __future__ import annotations

import re

# Valeur en fin de ligne : argent, pourcentage, fraction, durée ou nombre.
VALUE_RE = re.compile(
    r"""(
        -?\$\s?[\d.,]+[KMB]?          # $1,284,300 / $1.2M
      | \d+(?:[.,]\d+)?\s?%           # 23.6% / 23,6 %
      | \d[\d\s.,]*\s?/\s?\d[\d\s.,]*  # 47 / 281
      | (?:\d+\s?[jdhms]\s?)+         # 22h 41m / 3j 4h
      | \d+(?::\d{2}){1,2}            # 12:34 / 1:02:03
      | -?\d[\d\s.,]*(?:\s?(?:mi|km|ft|m|lb|kg))?  # 312 / 1 234 / 12.4 mi
    )\s*$""",
    re.VERBOSE | re.IGNORECASE,
)

NOISE = re.compile(r"^[\W_]+|[\W_]+$")
STATS_TITLES = ("STATS", "STATISTIQUES", "PARTNER PROGRESS", "PROGRESSION DU DUO", "PROGRESS")


def clean_label(text: str) -> str:
    text = re.sub(r"\.{2,}|…|_{2,}", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return NOISE.sub("", text).strip()


def parse_line(line: str) -> tuple[str, str] | None:
    """'TOTAL EARNED ........ $1,284,300' -> ('Total Earned', '$1,284,300')."""
    line = line.strip()
    if len(line) < 3:
        return None
    m = VALUE_RE.search(line)
    if not m:
        return None
    value = re.sub(r"\s+", " ", m.group(1)).strip()
    head = line[: m.start()].rstrip()
    # « $ » souvent lu « S » par l'OCR : « TOTAL EARNED S 1,284,300 »
    if re.search(r"(?:^|\s)[S$]$", head) and re.match(r"^\d", value):
        head, value = head[:-1], "$" + value
    # Chiffres confondus avec des lettres au milieu d'un mot : C0MPLETI0N -> COMPLETION
    head = re.sub(r"(?<=[A-Za-z])0|0(?=[A-Za-z])", "O", head)
    head = re.sub(r"(?<=[A-Za-z])1(?=[A-Za-z])", "I", head)
    label = clean_label(head)
    if len(label) < 3 or not re.search(r"[A-Za-zÀ-ÿ]{3}", label):
        return None
    if label.isupper():
        label = label.title()
    return label, value


def parse_lines(lines: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in lines:
        hit = parse_line(line)
        if hit:
            out[hit[0]] = hit[1]
    return out


def looks_like_stats_screen(text: str) -> bool:
    upper = text.upper()
    return any(t in upper for t in STATS_TITLES) and len(parse_lines(text.splitlines())) >= 3


def parse_cash(text: str) -> int | None:
    """'$184,835' / '$ 184 835' / '-$1,000' -> int."""
    t = text.replace("O", "0").replace("o", "0").replace("S", "$").replace(" ", "")
    m = re.search(r"(-)?\$?(\d[\d,.]*)", t)
    if not m:
        return None
    digits = re.sub(r"[^\d]", "", m.group(2))
    if not digits or len(digits) > 12:
        return None
    value = int(digits)
    return -value if m.group(1) else value
