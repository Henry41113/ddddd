#!/usr/bin/env python3
"""Formats TikTok « musique seule » pour l'actu gaming : aucune voix off nécessaire.

Inspirés des vidéos d'actu gaming qui surperforment (analyse vidIQ, nov.-déc. 2026) :
- flash_record, flash_pc, flash_witcher : fiche « flash info » de 7 s qui boucle
  (titre lisible en moins de 2 s, résumé en 5 s, comme les fiches à 1,4 M de vues) ;
- vrai_faux   : 3 infos, compte à rebours, tampon VRAI / FAUX (fait commenter) ;
- face_a_face : duel GTA V contre GTA VI en 6 manches, score façon jeu de combat ;
- classement  : course de barres des plus gros 1ers jours de l'histoire du jeu vidéo ;
- pronostic   : « Qui sera le jeu de l'année ? », vote en commentaire ;
- evolution_prix : courbe du prix de chaque GTA en dollars d'aujourd'hui (GTA VI le moins cher) ;
- chiffres_fous  : 5 chiffres fous sur GTA 6, compteurs qui défilent.

Les apparitions tombent sur une grille de tempo (BPM) : choisis un son proche de ce tempo
et cale son départ dans TikTok. Chiffres et sources : voir README.md.

Usage : python3 make_formats.py               (tous les formats)
        python3 make_formats.py vrai_faux     (un ou plusieurs formats, par nom)
"""
import json
import math
import os
import re
import sys

from PIL import Image, ImageChops, ImageDraw

from tiktok_kit import (BLACK, CYAN, FPS, GOLD, GREEN, GREY, H, ORANGE, PINK, PURPLE, RED, SAFE_CX,
                        SAFE_LEFT, SAFE_RIGHT, SAFE_W, W, WHITE, YELLOW, NewsRoom, SplitArena, caption,
                        check_mark, chroma_title, cross_mark, ease_in_out, ease_out_back,
                        ease_out_cubic, encode, font, fr_num, medallion, paragraph, paste_c, phase,
                        pill_img, rounded, text_img, transitions)

BRAND = "FLASH GAMING"   # ← remplace par le nom de ton compte TikTok
BPM = 120                # tempo de référence : 1 temps = 0,5 s
BEAT = 60 / BPM
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video", "formats")

# Couleur d'accent -> couleur lisible sur fond blanc (pour les mots surlignés des cartes).
INK = {GREEN: (0, 145, 70), RED: (210, 20, 45), PURPLE: (105, 45, 215), GOLD: (175, 120, 0)}


# ================================================================== briques communes
_static = {}


def once(key, make):
    """Calque statique construit une seule fois (les paragraphes coûtent cher à rendre)."""
    if key not in _static:
        _static[key] = make()
    return _static[key]


def shadow_text(text, size, color=WHITE, shadow=RED, italic=True, depth=10):
    """Texte blanc cerné de noir avec ombre portée pleine de couleur (effet autocollant)."""
    def make():
        main = text_img(text, size, color, 10, BLACK, italic=italic)
        sh = text_img(text, size, shadow, 10, shadow, italic=italic)
        im = Image.new("RGBA", (main.width + depth, main.height + depth), (0, 0, 0, 0))
        im.alpha_composite(sh, (depth, depth))
        im.alpha_composite(main, (0, 0))
        return im
    return once(("shadow", text, size, color, shadow, italic, depth), make)


def fit(im, max_w=SAFE_W):
    return min(1.0, max_w / im.width)


def paste_left(img, layer, x, cy, alpha=1.0):
    paste_c(img, layer, x + layer.width / 2, cy, 1.0, alpha)


def flash_overlay(img, color, a):
    if a > 0.01:
        img.alpha_composite(Image.new("RGBA", (W, H), color + (int(255 * min(1.0, a)),)))


def top_label(img, t, text, color, y=200):
    """Pastille du haut avec point qui clignote sur le tempo."""
    dot = WHITE if int(t / BEAT) % 2 == 0 else color
    paste_c(img, pill_img(text, 40, color, WHITE, dot=dot), SAFE_CX, y)


def pop(t, t0, dur=0.3):
    """Échelle d'apparition « pop » (0 avant t0, rebond jusqu'à 1)."""
    return ease_out_back(phase(t, t0, dur))


class Fmt:
    """Un format = fond animé + fonction de dessin + instants de transition (+ secousse optionnelle)."""

    def __init__(self, name, duration, bg, draw, starts=(0.0,), shake=None):
        self.name, self.duration, self.bg, self.draw = name, duration, bg, draw
        self.starts, self.shake = list(starts), shake

    def render(self):
        os.makedirs(OUT_DIR, exist_ok=True)
        out = os.path.join(OUT_DIR, f"{self.name}.mp4")
        bg = self.bg()

        def frame(i):
            t = i / FPS
            img = bg.frame(t)
            self.draw(img, t)
            img = bg.finish(img, t)
            if self.shake:
                dx, dy = self.shake(t)
                if dx or dy:
                    img = ImageChops.offset(img, int(dx), int(dy))
            return transitions(img, t, self.starts)

        encode(frame, int(round(self.duration * FPS)), out, self.name, crf=22)
        return out


def shake_at(t, times, dur=0.25, amp=14):
    for t0 in times:
        if 0 <= t - t0 < dur:
            k = 1 - (t - t0) / dur
            return amp * k * math.sin((t - t0) * 90), amp * 0.6 * k * math.cos((t - t0) * 70)
    return 0, 0


# ================================================================== 1. FLASH INFO (7 s, boucle)
FLASHES = {
    "flash_record": dict(
        accent=GREEN, date="20 NOV. 2026",
        headline=[("3,79", 250), ("MILLIARDS $", 120)],
        badge="EN 1 SEUL JOUR",
        body="GTA 6 devient le *plus_gros_lancement* de l'histoire du divertissement. "
             "GTA V : *800_M$* en 2013.",
        source="Source : Take-Two, 20/11/2026 (estimation de l'éditeur)",
        graphic="bars"),
    "flash_pc": dict(
        accent=RED, date="2 DÉC. 2026",
        headline=[("GTA 6", 220), ("SUR PC ?", 150)],
        badge="PAS ENCORE",
        body="Au 2 décembre, Rockstar n'a annoncé *aucune_version_PC*. "
             "Les «_versions_PC_» qui circulent ne sont *pas_officielles*.",
        source="Sources : IGN (02/12/2026), site officiel de Rockstar",
        graphic="platforms"),
    "flash_witcher": dict(
        accent=PURPLE, date="3 DÉC. 2026",
        headline=[("THE WITCHER 4", 150), ("AUX GAME AWARDS ?", 110)],
        badge="TEASÉ LE 3 DÉCEMBRE",
        body="Geoff Keighley prévient les fans de The Witcher, CD Projekt Red répond "
             "avec *Ciri*, l'héroïne de The Witcher 4.",
        source="Sources : IGN, Polygon, GameSpot (03/12/2026)",
        graphic="calendar"),
}


def news_card(name, spec):
    """Carte d'info : bandeau marque + date, paragraphe, source."""
    def make():
        accent, w = spec["accent"], SAFE_W
        body = paragraph(spec["body"], 41, w - 60, fill=(18, 18, 26), hl=INK.get(accent, BLACK))
        src = paragraph(spec["source"], 24, w - 60, fill=GREY, weight="semibold")
        bar_h = 74
        h = bar_h + 22 + body.height + 12 + src.height + 22
        card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=28, fill=accent + (255,))
        d.rounded_rectangle([0, bar_h, w - 1, h - 1], radius=28, fill=(255, 255, 255, 255))
        d.rectangle([0, bar_h, w - 1, bar_h + 30], fill=(255, 255, 255, 255))
        brand = text_img(BRAND, 38, WHITE)
        card.alpha_composite(brand, (18, (bar_h - brand.height) // 2))
        date = text_img(spec["date"], 28, WHITE, weight="semibold")
        card.alpha_composite(date, (w - date.width - 18, (bar_h - date.height) // 2))
        card.alpha_composite(body, (30, bar_h + 22))
        card.alpha_composite(src, (30, bar_h + 22 + body.height + 12))
        return card
    return once(("card", name), make)


def g_bars(img, t, top, accent):
    """Deux barres GTA V / GTA VI qui poussent avec compteur."""
    rows = [("GTA V · 2013", 0.80, CYAN), ("GTA VI · 2026", 3.79, accent)]
    bx, bmax = SAFE_LEFT + 10, SAFE_W - 20
    for i, (label, v, col) in enumerate(rows):
        y = top + i * 108
        t0 = BEAT * (1 + i)
        a = phase(t, t0, 0.15)
        if a <= 0:
            continue
        paste_left(img, text_img(label, 34, WHITE, 6, BLACK), bx - 10, y + 18, a)
        g = ease_out_cubic(phase(t, t0 + 0.1, 1.1))
        length = max(14, bmax * v / 3.79 * g)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([bx, y + 44, bx + length, y + 92], radius=14, fill=col + (255,))
        cur = v * g
        val = f"{fr_num(cur * 1000)} M$" if cur < 1 else f"{fr_num(cur, 2)} Md$"
        vim = text_img(val, 40, BLACK if length > 330 else WHITE, 0 if length > 330 else 6, BLACK)
        if length > 330:
            paste_left(img, vim, bx + length - vim.width - 6, y + 68, a)
        else:
            paste_left(img, vim, bx + length + 4, y + 68, a)
    note = once("bars_note", lambda: text_img("Recettes du 1er jour (estimations de l'éditeur)", 26,
                                              (190, 190, 205), weight="semibold"))
    paste_c(img, note, SAFE_CX, top + 238, 1.0, phase(t, BEAT * 3, 0.3))


def g_platforms(img, t, top, accent):
    """Pastilles PS5 ✓ / Xbox ✓ / PC ✗."""
    rows = [("PS5", True), ("XBOX SERIES X|S", True), ("PC", False)]
    for i, (label, ok) in enumerate(rows):
        def make(label=label, ok=ok):
            chip = rounded(600, 78, 39, (16, 16, 34, 240))
            d = ImageDraw.Draw(chip)
            d.rounded_rectangle([0, 0, 599, 77], radius=39, outline=(GREEN if ok else RED) + (255,),
                                width=4)
            tim = text_img(label, 42, WHITE)
            chip.alpha_composite(tim, (30, (78 - tim.height) // 2))
            cx, cy = 600 - 44, 39
            d.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], fill=(GREEN if ok else RED) + (255,))
            (check_mark if ok else cross_mark)(d, cx, cy, 13, WHITE, width=8)
            return chip
        chip = once(("chip", label), make)
        t0 = BEAT * (1 + i)
        p = pop(t, t0)
        if p <= 0:
            continue
        dx = 0 if ok else 16 * math.sin((t - t0) * 60) * (1 - phase(t, t0, 0.45))
        paste_c(img, chip, SAFE_CX + dx, top + 42 + i * 90, p)


def g_calendar(img, t, top, accent):
    """Page de calendrier « 10 DÉC. » + horaire en France."""
    def make():
        page = rounded(210, 226, 26, (255, 255, 255, 255))
        d = ImageDraw.Draw(page)
        d.rounded_rectangle([0, 0, 209, 70], radius=26, fill=accent + (255,))
        d.rectangle([0, 44, 209, 70], fill=accent + (255,))
        d.text((105, 37), "DÉC.", font=font(38), fill=WHITE, anchor="mm")
        d.text((105, 146), "10", font=font(120), fill=BLACK, anchor="mm")
        return page
    page = once(("calendar", accent), make)
    sy = ease_out_back(phase(t, BEAT, 0.4))
    if sy > 0.02:
        im = page.resize((page.width, max(1, int(page.height * sy))), Image.BICUBIC)
        paste_c(img, im, SAFE_LEFT + 120, top + 118)
    lines = [("THE GAME AWARDS", 40, GOLD, None), ("Nuit du 10 au 11 déc.", 38, WHITE, "bold"),
             ("1h30, heure de Paris", 38, WHITE, "bold")]
    for i, (txt, size, col, weight) in enumerate(lines):
        t0 = BEAT * (2 + i * 0.5)
        a = phase(t, t0, 0.2)
        if a <= 0:
            continue
        im = text_img(txt, size, col, 6 if weight is None else 0, BLACK, weight=weight)
        x = SAFE_LEFT + 260 + 60 * (1 - ease_out_cubic(a))
        paste_left(img, im, x, top + 50 + i * 64, a)


GRAPHICS = {"bars": g_bars, "platforms": g_platforms, "calendar": g_calendar}
GRAPHIC_H = {"bars": 262, "platforms": 262, "calendar": 236}
FLASH_TOP, FLASH_BOTTOM = 262, 1445


def make_flash(name):
    spec = FLASHES[name]
    accent = spec["accent"]
    layout = {}

    def setup():
        g_top = FLASH_BOTTOM - GRAPHIC_H[spec["graphic"]]
        card = news_card(name, spec)
        card_top = g_top - 34 - card.height
        badge = pill_img(spec["badge"], 46, accent, WHITE)
        badge_y = card_top - 30 - badge.height / 2
        # titres : largeur ajustée, puis hauteur réduite si besoin pour tenir au-dessus de la pastille
        items = []
        for text, size in spec["headline"]:
            im = shadow_text(text, size, WHITE, accent)
            items.append((im, fit(im), size))
        natural = sum(im.height * sc - size * 0.22 * sc for im, sc, size in items)
        avail = badge_y - badge.height / 2 - 14 - FLASH_TOP
        k = min(1.0, avail / natural)
        y = FLASH_TOP + (avail - natural * k) / 2
        lines = []
        for im, sc, size in items:
            h = im.height * sc * k
            lines.append((im, sc * k, y + h / 2))
            y += h - size * 0.22 * sc * k
        layout.update(lines=lines, badge=badge, badge_y=badge_y, card=card, card_top=card_top,
                      g_top=g_top)

    def draw(img, t):
        if not layout:
            setup()
        top_label(img, t, "FLASH INFO", accent)
        for n, (im, sc, cy) in enumerate(layout["lines"]):
            s = sc * (1.18 - 0.18 * ease_out_cubic(phase(t, n * 0.06, 0.3)))
            paste_c(img, im, SAFE_CX, cy, s)
        paste_c(img, layout["badge"], SAFE_CX, layout["badge_y"], pop(t, 0.12), angle=-3)
        card = layout["card"]
        a = phase(t, 0.2, 0.3)
        paste_c(img, card, SAFE_CX, layout["card_top"] + card.height / 2 + 70 * (1 - ease_out_cubic(a)),
                1.0, a)
        GRAPHICS[spec["graphic"]](img, t, layout["g_top"], accent)

    return Fmt(name, 7.0, lambda: NewsRoom(accent=accent, accent2=CYAN if accent != CYAN else PINK),
               draw, starts=[0.0])


# ================================================================== 2. VRAI OU FAUX (15 s)
VF = [
    ("GTA 6 Online est déjà disponible.", False,
     "Rockstar n'a annoncé *aucun* mode online.|Attendu « probablement en 2027 » (rumeur).",
     "Sources : Rockstar Games ; Jason Schreier (Bloomberg), 27/11/2026"),
    ("Il n'y a pas de fléchettes dans GTA 6.", True,
     "Rockstar : « même nous, on n'a pas|un *temps_illimité* ». Pas de bowling non plus.",
     "Source : Rob Nelson (Rockstar North) à VGC, 19/11/2026"),
    ("En 1 jour, GTA 6 a rapporté plus que le plus gros film de 2026 sur toute sa sortie au cinéma.",
     True, "*3,79_Md$* en 24 h contre *2,5_Md$*|pour Spider-Man: Brand New Day.",
     "Sources : Take-Two ; BBC, 20/11/2026"),
]
VF_HOOK, VF_Q, VF_REVEAL, VF_OUTRO = 1.5, 4.0, 2.0, 1.5
VF_STARTS = [0.0] + [VF_HOOK + i * VF_Q for i in range(len(VF))] + [VF_HOOK + VF_Q * len(VF)]


def vf_button(label, color, filled):
    def make():
        b = rounded(360, 116, 58, (color if filled else (14, 14, 30)) + (255 if filled else 235,))
        d = ImageDraw.Draw(b)
        if not filled:
            d.rounded_rectangle([0, 0, 359, 115], radius=58, outline=color + (255,), width=6)
        tim = text_img(label, 60, WHITE if filled else color, 5 if filled else 0, BLACK)
        b.alpha_composite(tim, ((360 - tim.width) // 2, (116 - tim.height) // 2))
        return b
    return once(("vfbtn", label, filled), make)


def vf_stamp(ok):
    def make():
        label, color = ("VRAI", GREEN) if ok else ("FAUX", RED)
        tim = text_img(label, 120, color, 0, italic=True)
        st = Image.new("RGBA", (tim.width + 70, tim.height + 30), (0, 0, 0, 0))
        d = ImageDraw.Draw(st)
        d.rounded_rectangle([4, 4, st.width - 5, st.height - 5], radius=30, fill=(255, 255, 255, 235),
                            outline=color + (255,), width=12)
        st.alpha_composite(tim, (35, 15))
        return st
    return once(("stamp", ok), make)


def vf_card(i):
    def make():
        text = paragraph(VF[i][0], 56, SAFE_W - 90, fill=BLACK, weight="bold", align="center")
        card = rounded(SAFE_W, text.height + 96, 34, (255, 255, 255, 255))
        card.alpha_composite(text, (45, 48))
        return card
    return once(("vfcard", i), make)


def vf_draw(img, t):
    end_q = VF_HOOK + VF_Q * len(VF)
    if t < VF_HOOK:
        for txt, col, y, rot, t0 in (("VRAI", GREEN, 520, -6, 0.0), ("FAUX", RED, 880, 5, 0.3)):
            paste_c(img, shadow_text(txt, 220, WHITE, col), SAFE_CX, y, pop(t, t0) * 0.95, angle=rot)
        paste_c(img, text_img("ou", 96, WHITE, 8, BLACK, italic=True), SAFE_CX, 700, pop(t, 0.15))
        caption(img, "3 infos sur GTA 6 :|réponds *avant* la révélation", 56, 1110, 0.55, t)
        return
    if t >= end_q:
        lt = t - end_q
        chroma_title("TON SCORE ?", 150, 640, img, 0.0, lt)
        caption(img, "Écris-le en *commentaire* :|*_/3_*", 62, 860, 0.3, lt)
        if lt > 0.6:
            box = pill_img("PARTIE 2 ? ABONNE-TOI", 46, PINK, WHITE)
            paste_c(img, box, SAFE_CX, 1040, pop(lt, 0.6) * (1 + 0.05 * math.sin(lt * 12)))
        return
    i = int((t - VF_HOOK) // VF_Q)
    lt = t - VF_HOOK - i * VF_Q
    text, ok, expl, src = VF[i]
    paste_c(img, pill_img(f"INFO {i + 1}/{len(VF)}", 40, PURPLE, WHITE), SAFE_CX, 240, pop(lt, 0.0))
    card = vf_card(i)
    card_cy = 310 + card.height / 2
    paste_c(img, card, SAFE_CX, card_cy, 0.9 + 0.1 * pop(lt, 0.0), phase(lt, 0.0, 0.12))
    btn_y = card_cy + card.height / 2 + 110
    revealed = lt >= VF_REVEAL
    for label, color, x, is_true in (("VRAI", GREEN, SAFE_CX - 210, True),
                                     ("FAUX", RED, SAFE_CX + 210, False)):
        correct = is_true == ok
        b = vf_button(label, color, revealed and correct)
        s = pop(lt, 0.25)
        a = 1.0
        if revealed:
            s *= 1 + 0.12 * ease_out_back(phase(lt, VF_REVEAL, 0.25)) if correct else 1
            a = 1.0 if correct else 0.3
        paste_c(img, b, x, btn_y, s, a)
    step = (VF_REVEAL - BEAT) / 3  # compte à rebours 3-2-1 jusqu'à la révélation
    if not revealed and lt >= BEAT:
        n = 3 - int((lt - BEAT) / step)
        frac = ((lt - BEAT) % step) / step
        cy = btn_y + 165
        d = ImageDraw.Draw(img)
        d.ellipse([SAFE_CX - 62, cy - 62, SAFE_CX + 62, cy + 62], fill=(10, 10, 25, 220),
                  outline=(80, 80, 110), width=8)
        d.arc([SAFE_CX - 62, cy - 62, SAFE_CX + 62, cy + 62], -90, -90 + 360 * (1 - frac),
              fill=WHITE, width=8)
        paste_c(img, text_img(str(max(1, n)), 80, WHITE), SAFE_CX, cy - 4, 1.25 - 0.25 * ease_out_cubic(frac * 3))
    if revealed:
        rt = lt - VF_REVEAL
        s = 2.2 - 1.2 * ease_out_cubic(phase(rt, 0, 0.18))
        paste_c(img, vf_stamp(ok), SAFE_CX, btn_y + 168, s, phase(rt, 0, 0.06), angle=-8)
        caption(img, expl, 48, btn_y + 342, VF_REVEAL + 0.2, lt, line_h=66, stagger=0.04)
        srcim = once(("vfsrc", i), lambda: paragraph(src, 26, SAFE_W, fill=(190, 190, 205),
                                                       weight="semibold", align="center"))
        paste_c(img, srcim, SAFE_CX, btn_y + 445, 1.0, phase(rt, 0.6, 0.3))
        flash_overlay(img, GREEN if ok else RED, 0.35 * (1 - phase(rt, 0, 0.35)))


def vf_shake(t):
    return shake_at(t, [VF_HOOK + i * VF_Q + VF_REVEAL for i in range(len(VF))])


# ================================================================== 3. FACE-À-FACE (15 s)
VS_ROWS = [
    # (manche, GTA V, GTA VI, gagnant, sous-texte gauche, sous-texte droite, rebondissement)
    ("1er JOUR (VENTES)", "800 M$", "3,79 Md$", "R", "", "", False),
    ("PRIX AU LANCEMENT", "59,99 $", "79,99 $", "L", "", "", False),
    ("NOTE METACRITIC", "97", "99", "R", "", "", False),
    ("ATTENTE APRÈS L'ÉPISODE PRÉCÉDENT", "5 ans", "13 ans", "L", "", "", False),
    ("COPIES VENDUES", "≈ 235 M", "32,5 M", "L", "depuis 2013", "en précommande", False),
    ("MAIS… EN $ DE 2026", "≈ 86 $", "79,99 $", "R", "inflation comprise", "", True),
]
VS_HOOK, VS_ROW, VS_WIN, VS_OUTRO = 1.5, 2.0, 1.0, 1.5  # VS_WIN : gagnant révélé après x s
VS_END = VS_HOOK + VS_ROW * len(VS_ROWS)
LX, RX = SAFE_LEFT + 185, SAFE_RIGHT - 185


def vs_scores(t):
    left = right = 0
    last = {"L": -9.0, "R": -9.0}
    for i, row in enumerate(VS_ROWS):
        tw = VS_HOOK + i * VS_ROW + VS_WIN
        if t >= tw:
            if row[3] == "L":
                left += 1
            else:
                right += 1
            last[row[3]] = tw
    return left, right, last


def vs_draw(img, t):
    # en-tête : noms, années, badge VS
    xl = LX - 600 * (1 - ease_out_cubic(phase(t, 0.0, 0.35)))
    xr = RX + 600 * (1 - ease_out_cubic(phase(t, 0.1, 0.35)))
    for name, x, col in (("GTA V", xl, CYAN), ("GTA VI", xr, PINK)):
        im = shadow_text(name, 120, WHITE, col)
        paste_c(img, im, x, 296, fit(im, 300))
    paste_c(img, text_img("2013", 40, WHITE, weight="semibold"), xl, 408)
    paste_c(img, text_img("2026", 40, WHITE, weight="semibold"), xr, 408)
    vs = once("vsbadge", lambda: medallion_vs())
    s = 3.0 - 2.0 * ease_out_cubic(phase(t, 0.45, 0.2)) if t >= 0.45 else 0
    paste_c(img, vs, SAFE_CX, 300, s * 0.72)
    if t < VS_HOOK:
        flash_overlay(img, WHITE, 0.5 * (1 - phase(t, 0.45, 0.3)) if t >= 0.45 else 0)
        a = 1 - phase(t, VS_HOOK - 0.2, 0.2)
        chroma_title("LE FACE-À-FACE", 130, 880, img, 0.6, t)
        caption(img, "6 manches, *1* vainqueur", 56, 1010, 0.85, t, alpha=a)
        return
    left, right, last = vs_scores(t)
    for score, x, col, side in ((left, LX, CYAN, "L"), (right, RX, PINK, "R")):
        s = 1 + 0.5 * (1 - ease_out_cubic(phase(t, last[side], 0.3)))
        paste_c(img, text_img(str(score), 110, col, 8, BLACK, italic=True), x, 520, s)
    n_rows = min(len(VS_ROWS), int((t - VS_HOOK) // VS_ROW) + 1)
    for i in range(n_rows):
        label, lv, rv, win, lsub, rsub, twist = VS_ROWS[i]
        lt = t - VS_HOOK - i * VS_ROW
        y = 655 + i * 134
        pill = pill_img(label, 28, GOLD if twist else (12, 12, 28), BLACK if twist else WHITE,
                        pad_x=24, pad_y=10)
        paste_c(img, pill, SAFE_CX, y - 48, pop(lt, 0.0) * fit(pill, SAFE_W))
        won = lt >= VS_WIN
        for x, val, sub, side, col, t0 in ((LX, lv, lsub, "L", CYAN, 0.25), (RX, rv, rsub, "R", PINK, 0.5)):
            p = pop(lt, t0)
            if p <= 0:
                continue
            is_win = won and win == side
            if is_win:
                box = rounded(330, 86, 24, col + (215,))
                paste_c(img, box, x, y + 16, ease_out_back(phase(lt, VS_WIN, 0.25)))
            a = 0.45 if (won and not is_win) else 1.0
            paste_c(img, text_img(val, 60, WHITE, 6, BLACK), x, y + 14, p, a)
            if sub:
                paste_c(img, text_img(sub, 23, (215, 215, 230), weight="semibold"), x, y + 52, p, a)
    if t >= VS_END:
        lt = t - VS_END
        flash_overlay(img, (5, 3, 15), 0.72 * phase(lt, 0, 0.2))
        chroma_title(f"{left} – {right}", 190, 760, img, 0.0, lt, colors=(CYAN, PINK))
        paste_c(img, shadow_text("ÉGALITÉ !", 130, WHITE, GOLD), SAFE_CX, 940,
                (2.0 - 1.0 * ease_out_cubic(phase(lt, 0.15, 0.2))) if lt >= 0.15 else 0, angle=-6)
        caption(img, "Team *GTA_V* ou team *GTA_VI* ?|Dis-le en commentaire", 58, 1130, 0.45, lt)


def medallion_vs():
    sz = 200
    im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([10, 10, sz - 10, sz - 10], fill=GOLD + (255,), outline=BLACK + (255,), width=8)
    tim = text_img("VS", 86, BLACK, italic=True)
    im.alpha_composite(tim, ((sz - tim.width) // 2, (sz - tim.height) // 2))
    return im


def vs_shake(t):
    return shake_at(t, [0.45, VS_END + 0.15], amp=16)


# ================================================================== 4. CLASSEMENT (12 s)
RANK = [
    # (rang, jeu, année, recette 1er jour en Md$ de 2026, libellé, couleur)
    (1, "GTA VI", 2026, 3.8, "3,8 Md$", GOLD),
    (2, "GTA V", 2013, 1.2, "1,2 Md$", CYAN),
    (3, "CoD Black Ops II", 2012, 0.733, "733 M$", (150, 160, 185)),
    (4, "CoD Modern Warfare 3", 2011, 0.597, "597 M$", (150, 160, 185)),
    (5, "CoD Black Ops", 2010, 0.555, "555 M$", (150, 160, 185)),
]
RK_HOOK, RK_STEP = 1.5, 1.5
BAR_X, BAR_MAX = SAFE_LEFT + 125, SAFE_RIGHT - (SAFE_LEFT + 125)


def rk_time(rank):
    return RK_HOOK + (5 - rank) * RK_STEP


def rk_scale(t):
    """Échelle des barres : s'élargit quand un nouveau record arrive (effet « course de barres »)."""
    order = sorted(RANK, key=lambda r: -r[0])  # du 5e au 1er
    m = order[0][3]
    for rank, _, _, v, _, _ in order[1:]:
        if v > m:
            m += (v - m) * ease_in_out(phase(t, rk_time(rank) + 0.5, 0.8))
    return m


def rk_draw(img, t):
    chroma_title("PLUS GROS 1er JOUR", 104, 300, img, 0.0, t)
    chroma_title("DE L'HISTOIRE DU JEU VIDÉO", 74, 405, img, 0.1, t, colors=(GOLD, PINK))
    sub = once("rk_sub", lambda: paragraph("Recettes du jour de sortie, en dollars 2026 (source : NYT)",
                                           28, SAFE_W, fill=(200, 200, 215), weight="semibold",
                                           align="center"))
    paste_c(img, sub, SAFE_CX, 482, 1.0, phase(t, 0.3, 0.3))
    scale = rk_scale(t)
    d = ImageDraw.Draw(img)
    for rank, game, year, v, label, col in RANK:
        t0 = rk_time(rank)
        if t < t0:
            continue
        lt = t - t0
        y = 640 + (rank - 1) * 150
        p = pop(lt, 0.0)
        circ = once(("rk_circle", rank, col), lambda rank=rank, col=col: rank_circle(rank, col))
        paste_c(img, circ, SAFE_LEFT + 48, y, p)
        name = text_img(f"{game} · {year}", 38, WHITE, 6, BLACK)
        val = text_img(label, 40, col, 6, BLACK)
        nfit = min(1.0, (SAFE_W - 130 - val.width - 20) / name.width)
        a = phase(lt, 0.0, 0.2)
        paste_c(img, name, BAR_X - 6 + name.width * nfit / 2, y - 28, nfit, a)
        paste_c(img, val, SAFE_RIGHT - val.width / 2 + 6, y - 28, 1.0, a)
        g = ease_out_cubic(phase(lt, 0.1, 0.5))
        length = max(10, BAR_MAX * v / scale * g)
        if rank == 1:
            glow = 0.5 + 0.5 * math.sin(t * 8)
            d.rounded_rectangle([BAR_X - 4, y + 4, BAR_X + length + 4, y + 56], radius=16,
                                fill=GOLD + (int(70 + 60 * glow),))
        d.rounded_rectangle([BAR_X, y + 8, BAR_X + length, y + 52], radius=14, fill=col + (255,))
    t1 = rk_time(1)
    if t >= t1 + 1.6:
        lt = t - t1 - 1.6
        box = pill_img("×3 PAR RAPPORT À GTA V", 48, GOLD, BLACK)
        paste_c(img, box, SAFE_CX, 1385, pop(lt, 0.0) * (1 + 0.04 * math.sin(lt * 10)), angle=-2)
    if t1 <= t < t1 + 0.35:
        flash_overlay(img, GOLD, 0.4 * (1 - phase(t, t1, 0.35)))


def rank_circle(rank, col):
    im = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([3, 3, 86, 86], fill=col + (255,), outline=BLACK + (255,), width=5)
    tim = text_img(str(rank), 50, BLACK)
    im.alpha_composite(tim, ((90 - tim.width) // 2, (90 - tim.height) // 2))
    return im


def rk_shake(t):
    return shake_at(t, [rk_time(1) + 0.1], amp=18, dur=0.3)


# ================================================================== 5. PRONOSTIC (10 s)
GOTY = [
    ("007 First Light", "IO Interactive"),
    ("Control Resonant", "Remedy · Annapurna"),
    ("Grand Theft Auto VI", "Rockstar Games"),
    ("Phantom Blade Zero", "S-GAME"),
    ("Resident Evil Requiem", "Capcom"),
    ("The Legend of Zelda: Ocarina of Time", "Nintendo"),
]
PR_CARD_T0, PR_CYCLE_T0 = 0.75, 4.0


def pr_card(i, lit):
    def make():
        name, dev = GOTY[i]
        w, h = SAFE_W, 96
        card = rounded(w, h, 28, ((40, 30, 70) if lit else (16, 14, 34)) + (240,))
        d = ImageDraw.Draw(card)
        if lit:
            d.rounded_rectangle([0, 0, w - 1, h - 1], radius=28, outline=GOLD + (255,), width=5)
        d.ellipse([18, 14, 86, 82], fill=GOLD + (255,))
        num = text_img(str(i + 1), 44, BLACK)
        card.alpha_composite(num, (52 - num.width // 2, 48 - num.height // 2))
        nim = text_img(name, 38, WHITE)
        sc = min(1.0, (w - 140) / nim.width)
        if sc < 1:
            nim = nim.resize((int(nim.width * sc), int(nim.height * sc)), Image.BICUBIC)
        card.alpha_composite(nim, (104, 4))
        dim = text_img(dev, 24, (175, 175, 195), weight="semibold")
        card.alpha_composite(dim, (106, 54))
        return card
    return once(("prcard", i, lit), make)


def pr_draw(img, t):
    troph = once("pr_trophy", lambda: medallion("trophy", GOLD))
    paste_c(img, troph, SAFE_CX, 275, 0.62 * pop(t, 0.0), angle=6 * math.sin(t * 3))
    chroma_title("QUI SERA LE", 86, 430, img, 0.05, t)
    chroma_title("JEU DE L'ANNÉE ?", 120, 540, img, 0.15, t, colors=(GOLD, PINK))
    paste_c(img, text_img("THE GAME AWARDS 2026", 34, GOLD), SAFE_CX, 628, 1.0, phase(t, 0.3, 0.2))
    verdict = once("pr_verdict", lambda: text_img("Verdict : nuit du 10 au 11 déc., 1h30 (heure de Paris)",
                                                  27, WHITE, weight="semibold"))
    paste_c(img, verdict, SAFE_CX, 672, fit(verdict), phase(t, 0.4, 0.2))
    lit_i = int((t - PR_CYCLE_T0) / BEAT) % len(GOTY) if t >= PR_CYCLE_T0 else -1
    for i in range(len(GOTY)):
        t0 = PR_CARD_T0 + i * BEAT
        a = phase(t, t0, 0.25)
        if a <= 0:
            continue
        x = SAFE_CX + 140 * (1 - ease_out_cubic(a))
        paste_c(img, pr_card(i, i == lit_i), x, 752 + i * 106, 1.0, a)
    if t >= 3.8:
        box = pill_img("COMMENTE TON NUMÉRO", 46, GOLD, BLACK)
        paste_c(img, box, SAFE_CX, 1395, pop(t, 3.8) * (1 + 0.05 * math.sin(t * 12)))



# ================================================================== 6. ÉVOLUTION DU PRIX (13 s)
EVO = [
    # (jeu, année, prix de lancement US, même prix en dollars d'octobre 2026)
    ("GTA III", "2001", 49.99, 94.95),
    ("VICE CITY", "2002", 49.99, 93.06),
    ("SAN ANDREAS", "2004", 49.99, 88.38),
    ("GTA IV", "2008", 59.99, 94.25),
    ("GTA V", "2013", 59.99, 86.47),
    ("GTA VI", "2026", 79.99, 79.99),
]
EV_HOOK, EV_STEP = 1.5, 1.4
EV_FINAL = EV_HOOK + EV_STEP * len(EVO) + 0.2
EV_X0, EV_X1, EV_TOP, EV_BOT = SAFE_LEFT + 95, SAFE_RIGHT - 45, 640, 1160


def ev_x(i):
    return EV_X0 + i * (EV_X1 - EV_X0) / (len(EVO) - 1)


def ev_y(price):
    return EV_BOT - (price - 40) / 60 * (EV_BOT - EV_TOP)


def ev_time(i):
    return EV_HOOK + i * EV_STEP


def ev_draw(img, t):
    chroma_title("LE PRIX DE CHAQUE GTA", 96, 255, img, 0.0, t)
    chroma_title("EN DOLLARS D'AUJOURD'HUI", 72, 350, img, 0.12, t, colors=(GOLD, PINK))
    d = ImageDraw.Draw(img)
    for price in (40, 60, 80, 100):  # grille
        y = ev_y(price)
        d.line([EV_X0 - 40, y, EV_X1 + 30, y], fill=(255, 255, 255, 40), width=2)
        paste_c(img, text_img(f"{price} $", 24, (170, 170, 190), weight="semibold"), SAFE_LEFT + 18, y)
    for i, (name, year, _, _) in enumerate(EVO):  # libellés sous le graphique
        a = phase(t, 0.2 + i * 0.05, 0.3)
        for k, part in enumerate(name.split(" ")):
            paste_c(img, text_img(part, 24, GOLD if i == len(EVO) - 1 else WHITE, 4, BLACK),
                    ev_x(i), 1200 + k * 28, 1.0, a)
        paste_c(img, text_img(year, 22, (170, 170, 190), weight="semibold"), ev_x(i), 1262, 1.0, a)
    shown = [i for i in range(len(EVO)) if t >= ev_time(i)]
    for i in shown:  # courbes : prix affiché (gris) et prix d'aujourd'hui (or), tracées progressivement
        if i == 0:
            continue
        g = ease_out_cubic(phase(t, ev_time(i), 0.4))
        for key, col, width in ((2, (150, 150, 170), 5), (3, GOLD, 9)):
            x0, y0 = ev_x(i - 1), ev_y(EVO[i - 1][key])
            x1, y1 = ev_x(i), ev_y(EVO[i][key])
            d.line([x0, y0, x0 + (x1 - x0) * g, y0 + (y1 - y0) * g], fill=col + (255,), width=width)
    for i in shown:
        name, year, nominal, real = EVO[i]
        lt = t - ev_time(i)
        p = pop(lt, 0.15 if i else 0.0)
        if p <= 0:
            continue
        x = ev_x(i)
        last = i == len(EVO) - 1
        r = 15 * p * (1 + (0.25 * math.sin(t * 9) if last and t >= EV_FINAL else 0))
        d.ellipse([x - r, ev_y(real) - r, x + r, ev_y(real) + r], fill=GOLD + (255,),
                  outline=BLACK + (255,), width=4)
        if not last:
            d.ellipse([x - 9 * p, ev_y(nominal) - 9 * p, x + 9 * p, ev_y(nominal) + 9 * p],
                      fill=(150, 150, 170, 255))
            paste_c(img, text_img(fr_num(nominal, 2) + " $", 22, (175, 175, 195), weight="semibold"),
                    x, ev_y(nominal) + 30, p)
        paste_c(img, text_img(fr_num(real, 2) + " $", 30, GOLD, 5, BLACK), x, ev_y(real) - 38, p)
    if shown and t < EV_FINAL:  # encadré : le jeu qui vient d'apparaître
        i = shown[-1]
        name, year, nominal, real = EVO[i]
        a = phase(t, ev_time(i), 0.15)
        line1 = text_img(f"{name} · {year}", 40, WHITE, 6, BLACK)
        line2 = text_img(f"{fr_num(nominal, 2)} $  →  {fr_num(real, 2)} $ aujourd'hui", 36, GOLD, 5, BLACK)
        panel = rounded(SAFE_W, 118, 30, (14, 12, 30, 225))
        paste_c(img, panel, SAFE_CX, 478, 1.0, a)
        paste_c(img, line1, SAFE_CX, 452, 1.0, a)
        paste_c(img, line2, SAFE_CX, 504, fit(line2, SAFE_W - 30), a)
    elif t >= EV_FINAL:
        lt = t - EV_FINAL
        st = shadow_text("LE MOINS CHER DE TOUS !", 86, WHITE, GOLD)
        s = (2.0 - 1.0 * ease_out_cubic(phase(lt, 0, 0.2))) * fit(st)
        paste_c(img, st, SAFE_CX, 470, s, phase(lt, 0, 0.06), angle=-3)
        sub = text_img("…mais le plus cher sur l'étiquette", 34, WHITE, 5, BLACK)
        paste_c(img, sub, SAFE_CX, 552, 1.0, phase(lt, 0.5, 0.3))
        flash_overlay(img, GOLD, 0.35 * (1 - phase(lt, 0, 0.35)))
    legend = once("ev_legend", lambda: ev_legend())
    paste_c(img, legend, SAFE_CX, 1325, 1.0, phase(t, 0.5, 0.3))
    src = once("ev_src", lambda: paragraph("Prix de lancement aux États-Unis, convertis en dollars d'octobre 2026 "
                                            "(indice des prix BLS). Sources : FactsFigs, Bolder Apps.", 22, SAFE_W,
                                            fill=(165, 165, 185), weight="semibold", align="center"))
    paste_c(img, src, SAFE_CX, 1390, 1.0, phase(t, 0.6, 0.3))


def ev_legend():
    a = text_img("prix en $ d'aujourd'hui", 26, WHITE, weight="semibold")
    b = text_img("prix sur l'étiquette", 26, WHITE, weight="semibold")
    im = Image.new("RGBA", (a.width + b.width + 140, max(a.height, b.height)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cy = im.height // 2
    d.ellipse([4, cy - 12, 28, cy + 12], fill=GOLD + (255,))
    im.alpha_composite(a, (34, (im.height - a.height) // 2))
    x = 34 + a.width + 40
    d.ellipse([x, cy - 10, x + 20, cy + 10], fill=(150, 150, 170, 255))
    im.alpha_composite(b, (x + 26, (im.height - b.height) // 2))
    return im


# ================================================================== 7. CHIFFRES FOUS (15 s)
CHIFFRES = [
    # (rang, valeur finale, format du compteur, unité, explication, source, couleur)
    (5, 15000, lambda v: fr_num(v), "RÉPLIQUES",
     "enregistrées par l'acteur de *Brian*|pour couvrir tous tes choix", "Stephen Root sur NBC (TODAY), 04/12/2026", GREEN),
    (4, 165000, lambda v: fr_num(v), "ALBUMS EN 1 SEMAINE",
     "la BO de GTA 6 est la *1re_de_jeu_vidéo*|n°1 du Billboard 200", "Billboard, 29/11/2026", CYAN),
    (3, 32.5, lambda v: fr_num(v, 1) + " M", "COPIES VENDUES",
     "*avant* même la sortie|du jeu", "Take-Two, 20/11/2026", PINK),
    (2, 17.4, lambda v: fr_num(v, 1) + " h", "PAR JOUEUR",
     "de jeu en moyenne sur PS5…|en *4_jours*", "PlayStation Blog, 23/11/2026", PURPLE),
    (1, 683, lambda v: fr_num(v) + " M", "HEURES JOUÉES",
     "sur PS5 en 4 jours,|soit *≈_78_000_ans* de jeu", "PlayStation Blog, 23/11/2026", GOLD),
]
CF_HOOK, CF_ITEM = 1.5, 2.4
CF_END = CF_HOOK + CF_ITEM * len(CHIFFRES)
CF_STARTS = [0.0] + [CF_HOOK + i * CF_ITEM for i in range(len(CHIFFRES))] + [CF_END]


def cf_draw(img, t):
    if t < CF_HOOK:
        chroma_title("5 CHIFFRES FOUS", 140, 640, img, 0.0, t)
        chroma_title("SUR GTA 6", 130, 790, img, 0.12, t, colors=(GOLD, PINK))
        caption(img, "le n°1 est *absurde*", 60, 960, 0.5, t)
        return
    if t >= CF_END:
        lt = t - CF_END
        chroma_title("LEQUEL T'A", 110, 640, img, 0.0, lt)
        chroma_title("LE PLUS CHOQUÉ ?", 110, 770, img, 0.1, lt, colors=(GOLD, PINK))
        caption(img, "Réponds en *commentaire*", 60, 930, 0.35, lt)
        if lt > 0.6:
            paste_c(img, pill_img("ABONNE-TOI POUR LA SUITE", 44, PINK, WHITE), SAFE_CX, 1080,
                    pop(lt, 0.6) * (1 + 0.05 * math.sin(lt * 12)))
        return
    i = int((t - CF_HOOK) // CF_ITEM)
    lt = t - CF_HOOK - i * CF_ITEM
    rank, value, fmt, unit, expl, src, col = CHIFFRES[i]
    d = ImageDraw.Draw(img)
    for k in range(len(CHIFFRES)):  # points de progression
        x = SAFE_CX + (k - 2) * 46
        on = k <= i
        d.ellipse([x - 11, 200 - 11, x + 11, 200 + 11], fill=(col if k == i else WHITE) + (255 if on else 60,))
    chroma_title(f"#{rank}", 170, 360, img, 0.0, lt, colors=(col, PINK if col != PINK else CYAN))
    g = ease_out_cubic(phase(lt, 0.1, 1.0))
    num = text_img(fmt(value * g), 230, WHITE, 12, BLACK, italic=True)
    sc = fit(num) * (1 + 0.12 * (1 - ease_out_cubic(phase(lt, 1.1, 0.25))) if g >= 1 else fit(num))
    shadow = text_img(fmt(value * g), 230, col, 12, col, italic=True)
    paste_c(img, shadow, SAFE_CX + 10 * sc, 615 + 12 * sc, sc)
    paste_c(img, num, SAFE_CX, 615, sc)
    paste_c(img, pill_img(unit, 50, col, BLACK if col in (GOLD, GREEN, CYAN) else WHITE), SAFE_CX, 790,
            pop(lt, 0.35), angle=-2)
    caption(img, expl, 54, 950, 0.75, lt, line_h=72, stagger=0.045)
    srcim = once(("cfsrc", i), lambda: text_img("Source : " + src, 26, (185, 185, 205), weight="semibold"))
    paste_c(img, srcim, SAFE_CX, 1080, fit(srcim), phase(lt, 1.2, 0.3))
    bw = 620
    d.rounded_rectangle([SAFE_CX - bw / 2, 1395, SAFE_CX + bw / 2, 1407], radius=6, fill=(255, 255, 255, 60))
    d.rounded_rectangle([SAFE_CX - bw / 2, 1395, SAFE_CX - bw / 2 + bw * min(1, lt / CF_ITEM), 1407],
                        radius=6, fill=col + (255,))
    if 1.1 <= lt < 1.4:
        flash_overlay(img, col, 0.25 * (1 - phase(lt, 1.1, 0.3)))

def make_vrai_faux(name, hook=1.5, q=4.0, reveal=2.0, outro=1.5):
    global VF_HOOK, VF_Q, VF_REVEAL, VF_OUTRO, VF_STARTS
    VF_HOOK, VF_Q, VF_REVEAL, VF_OUTRO = hook, q, reveal, outro
    VF_STARTS = [0.0] + [hook + i * q for i in range(len(VF))] + [hook + q * len(VF)]
    return Fmt(name, hook + q * len(VF) + outro, lambda: NewsRoom(accent=PURPLE, accent2=CYAN), vf_draw,
               starts=VF_STARTS, shake=vf_shake)


def make_face_a_face(name, hook=1.5, row=2.0, win=1.0, outro=1.5):
    global VS_HOOK, VS_ROW, VS_WIN, VS_OUTRO, VS_END
    VS_HOOK, VS_ROW, VS_WIN, VS_OUTRO = hook, row, win, outro
    VS_END = hook + row * len(VS_ROWS)
    return Fmt(name, VS_END + outro, lambda: SplitArena(CYAN, PINK), vs_draw,
               starts=[0.0, hook, VS_END], shake=vs_shake)



# ================================================================== 8. OPINIONS À CONTRE-COURANT (« hot takes »)
# Prise de position qui fait réagir, arguments vrais et sourcés, appel au débat.
# Scènes : accroche, transition, N arguments, chute, appel. Les durées suivent la voix off :
# audio/<dossier>/durations.json (écrit par audio_opinion.py durations <nom>).
HOT = {
    "opinion_goty": dict(
        audio_dir="opinion", accent=RED, accent2=ORANGE, icon="cross",
        stamp=("OPINION IMPOPULAIRE", RED, WHITE),
        hook=[("GTA 6", 230, None), ("NE MÉRITE PAS", 120, None), ("D'ÊTRE JEU", 135, "hot"),
              ("DE L'ANNÉE", 135, "hot")],
        hook_caption="(désolé les fans)",
        proof=("JE VAIS TE", "LE PROUVER."),
        header=("GTA 6 JEU DE L'ANNÉE ?", "NON."),
        args=[("30 FPS MAX", "même sur PS5 Pro, en 2026", "Sources : Numerama, Digital Foundry"),
              ("AUCUNE MISSION REJOUABLE", "GTA 5 le permettait dès 2013", "Source : GamesRadar+"),
              ("NI PC, NI ONLINE", "aucune annonce de Rockstar", "Source : IGN, 02/12/2026"),
              ("« PAS LE TEMPS »", "Rockstar sur les fléchettes… après 13 ans d'attente", "Source : VGC, 19/11/2026")],
        twist=dict(trophy=True, lines=[("MON JEU DE L'ANNÉE :", 84, None), ("RESIDENT EVIL", 120, "gold"),
                                       ("REQUIEM", 140, "gold")], caption="nommé aux Game Awards 2026"),
        cta=("PROUVE-MOI", "QUE J'AI TORT", ("D'ACCORD", GREEN), ("PAS D'ACCORD", RED)),
        default=[4.3, 1.6, 3.4, 4.1, 2.6, 4.2, 3.2, 3.4]),
    "opinion_sims": dict(
        audio_dir="opinion_sims", accent=GREEN, accent2=PINK, icon="check",
        stamp=("WTF ?!", GREEN, BLACK),
        hook=[("GTA 6", 240, None), ("C'EST", 130, None), ("LES SIMS.", 190, "hot")],
        hook_caption="(et je peux le prouver)",
        proof=("REGARDE", "BIEN."),
        header=("UN JEU DE GANGSTERS ?", "LES SIMS."),
        args=[("BRICOLER À LA MAISON", "dès le début du jeu", "Source : jeuxvideo.com"),
              ("ALLER À LA SALLE DE SPORT", "pour garder la forme", "Source : GGRecon"),
              ("MÉDITER", "oui, oui : méditer", "Source : GGRecon"),
              ("GÉRER TON COUPLE", "1 jour sans l'autre = la relation baisse", "Source : joueurs, r/GTA6"),
              ("RENTRER DORMIR", "le soir, retour à la maison", "Source : joueurs, r/GTA6")],
        twist=dict(trophy=False, lines=[("13 ANS D'ATTENTE…", 100, None), ("POUR LES SIMS", 140, "hot"),
                                        ("À MIAMI.", 160, "hot")], caption="(je plaisante… ou pas)"),
        cta=("DIS-MOI", "QUE J'AI TORT", ("TEAM SIMS", GREEN), ("TEAM GTA", RED)),
        default=[3.6, 1.2, 2.4, 3.0, 2.6, 3.2, 2.6, 3.2, 2.4]),
    "ia_gratuite": dict(
        audio_dir="ia_gratuite", accent=CYAN, accent2=PURPLE, icon="check",
        stamp=("ARGENT JETÉ ?", YELLOW, BLACK),
        hook=[("ARRÊTE", 210, None), ("DE PAYER", 150, None), ("CHATGPT.", 180, "hot")],
        hook_caption="(sauf si tu touches les limites)",
        proof=("LIMITES ATTEINTES", "40 % PLUS VITE"),
        proof_caption="Correction *OpenAI* sur GPT-6.2 (26/11/2026)|Source : TechRadar",
        header=("PAYER UNE IA ?", "PAS BESOIN."),
        args=[("CHATGPT GRATUIT", "messages texte illimités", "Source : OpenAI, page tarifs"),
              ("GEMINI GRATUIT", "recherche approfondie + images + vocal", "Source : Google, offres Gemini"),
              ("DEEPSEEK", "100 % gratuit… mais données hébergées en Chine", "Source : DeepSeek, confidentialité"),
              ("CLAUDE GRATUIT", "idéal pour écrire, recharge toutes les 5 h", "Source : Anthropic, page tarifs")],
        twist=dict(trophy=False, lines=[("LA MEILLEURE IA ?", 100, None), ("TOP 3 À MOINS", 130, "hot"),
                                        ("D'1 POINT", 160, "hot")],
                   caption="Claude 83,8 · Gemini 83,6 · GPT-6 82,9|Source : BenchLeader, 06/12/2026"),
        cta=("T'ES ABONNÉ", "À UNE IA ?", ("ABONNÉ", RED), ("100 % GRATUIT", GREEN)),
        default=[3.0, 5.5, 3.6, 4.4, 4.2, 4.2, 4.0, 3.4]),
    "gta6_pc": dict(
        audio_dir="gta6_pc", accent=RED, accent2=CYAN, icon="num", progress=True,
        stamp=("ALERTE PC", RED, WHITE),
        hook=[("GTA 6 SUR PC ?", 140, None), ("T'AS ÉTÉ", 160, None), ("PIÉGÉ.", 210, "hot")],
        hook_caption="(et Take-Two vient de lâcher un *indice*)",
        proof=("AUCUNE VERSION", "PC OFFICIELLE."),
        proof_caption="GTA 6 : PS5 et Xbox Series uniquement|Source : Rockstar Support",
        header=("LE « GTA 6 PC » ?", "UN PIÈGE."),
        args=[("UN VIRUS CACHÉ", "dans les faux « GTA 6 PC » sur GitHub", "Source : Flare, 04/12/2026"),
              ("124 FAUX PROJETS", "59 comptes derrière la même arnaque", "Source : Flare, 04/12/2026"),
              ("TON ANTIVIRUS COUPÉ", "Windows Defender neutralisé en douce", "Source : Flare, 04/12/2026"),
              ("TON PC PILOTÉ À DISTANCE", "outil d'accès à distance Cobalt Strike", "Source : Flare, 04/12/2026")],
        teaser="L'INDICE DE TAKE-TWO ARRIVE ↓",
        twist=dict(trophy=False, lines=[("MAIS TAKE-TWO", 100, None), ("A LÂCHÉ", 150, "hot"),
                                        ("UN INDICE.", 150, "hot")],
                   caption="« …avant la sortie commerciale de Take-Two »|Plaintes DMCA du 01/12 · Source : PCMag"),
        cta=("TU L'ATTENDS", "SUR PC ?", ("J'ATTENDS", CYAN), ("SUR CONSOLE", RED)),
        default=[3.0, 4.2, 3.2, 3.8, 2.8, 3.6, 6.0, 4.6]),
    "gta6_tue": dict(
        audio_dir="gta6_tue", accent=ORANGE, accent2=PINK, icon="num", progress=True,
        stamp=("RIP ?", RED, WHITE),
        hook=[("LE JEU VIDÉO", 140, None), ("EST MORT.", 170, None), ("MERCI GTA 6.", 150, "hot")],
        hook_caption="(et j'ai les *chiffres*)",
        proof=("EXAGÉRÉ ?", "REGARDE."),
        proof_caption="Joueurs par jour, 11 jours avant / après GTA 6|Source : Sensor Tower, 03/12/2026",
        header=("LES AUTRES JEUX PS5 :", "−38 %"),
        args=[("CALL OF DUTY : −56 %", "de joueurs par jour sur PlayStation", "Source : Sensor Tower"),
              ("BATTLEFIELD 6 : −57 %", "même chute sur PlayStation", "Source : Sensor Tower"),
              ("CYBERPUNK 2077 : −63 %", "le plus gros plongeon", "Source : Sensor Tower"),
              ("GTA 6 : 27,6 M PAR JOUR", "4 fois Fortnite sur PlayStation", "Source : Sensor Tower, 19-29/11")],
        teaser="MAIS UN JEU A RIPOSTÉ ↓",
        twist=dict(trophy=False, lines=[("SAUF QUE FORTNITE", 100, None), ("A RIPOSTÉ :", 140, "hot"),
                                        ("19,4 MILLIONS", 130, "hot")],
                   caption="de joueurs en même temps samedi : record absolu|Source : Epic Games, Fortnite.gg"),
        cta=("ALORS, MORT", "OU PAS ?", ("TEAM GTA", ORANGE), ("TEAM FORTNITE", PURPLE)),
        default=[3.0, 5.0, 3.0, 2.6, 2.6, 4.4, 5.4, 4.0]),
    "gta6_fini": dict(
        audio_dir="gta6_fini", accent=PURPLE, accent2=YELLOW, icon="num", progress=True,
        stamp=("STATS CHOC", YELLOW, BLACK),
        hook=[("PERSONNE", 190, None), ("N'A TERMINÉ", 150, None), ("GTA 6.", 230, "hot")],
        hook_caption="(même pas *toi*)",
        proof=("SEULEMENT", "3,5 %"),
        proof_caption="des joueurs PlayStation ont vu la fin (au 02/12)|Source : Forbes, trophées PlayStation",
        header=("ONT VU LA FIN :", "3,5 %"),
        args=[("44 % : CHAPITRE 1 PAS FINI", "chiffre PlayStation du 28/11", "Source : GGRecon, SynchPulse"),
              ("36 H EN 11 JOURS", "temps de jeu moyen par joueur sur PS5", "Source : Sensor Tower"),
              ("80 H DE PARTIE", "histoire + bonus, pour un des patrons de Rockstar", "Source : Rob Nelson, Rockstar North")],
        teaser="ET LE COACH DU PSG… ↓",
        twist=dict(trophy=False, lines=[("LUIS ENRIQUE,", 110, None), ("LUI, DIT", 140, "hot"),
                                        ("L'AVOIR FINI.", 140, "hot")],
                   caption="« J'ai déjà fini ce jeu » · conférence du PSG, 03/12|Source : RMC Sport"),
        cta=("ET TOI, T'ES", "À QUEL CHAPITRE ?", ("FINI", GREEN), ("PAS ENCORE", RED)),
        default=[2.8, 4.4, 4.6, 3.4, 4.4, 5.2, 3.6]),
    "durif": dict(
        audio_dir="durif", accent=PURPLE, accent2=CYAN, icon="num", progress=True,
        stamp=("PRÉSIDENTIELLE 2027", GOLD, BLACK),
        hook=[("IL VEUT", 170, None), ("INTERDIRE", 170, None), ("LE WI-FI.", 200, "hot")],
        hook_caption="(et il est *candidat* à l'Élysée)",
        proof=("SYLVAIN DURIF,", "« CHRIST COSMIQUE »"),
        proof_caption="candidat déclaré à la présidentielle 2027|Sources : franceinfo, Le Figaro",
        header=("SON PROGRAMME « ZÉRO DÉFAUT » :", "72 MESURES"),
        args=[("LE PÉTROLE REMPLACÉ PAR LE « VRIL »", "une énergie tirée d'un roman du XIXe siècle", "Source : CNEWS, 18/11/2026"),
              ("SE CHAUFFER AVEC SES CELLULES", "le « chauffage cellulaire » enseigné", "Source : CNEWS, 18/11/2026"),
              ("LES BOUCHONS ? L'UBIQUITÉ", "être partout à la fois", "Source : CNEWS, 18/11/2026"),
              ("LA JOUVENCE ÉTERNELLE", "et la télékinésie (« Zéro Vieillot »)", "Source : CNEWS, 18/11/2026")],
        teaser="ET SON SEUL VRAI SCORE… ↓",
        twist=dict(trophy=False, lines=[("MUNICIPALES 2014 :", 100, None), ("7 VOIX.", 230, "hot"),
                                        ("PAS 7 %. 7 VOIX.", 110, "hot")],
                   caption="Arques (Aude), 151 suffrages exprimés|Sources : ministère de l'Intérieur, franceinfo"),
        cta=("IL LUI FAUT", "500 SIGNATURES", ("JE SIGNE", GREEN), ("JAMAIS", RED)),
        default=[3.6, 3.3, 5.4, 2.8, 4.0, 3.4, 5.0, 4.6]),
    # Format court (< 20 s), rendu par ia_cadenas.py (scènes visuelles, pas de cartes de texte) :
    # ici seulement le dossier audio, les sous-titres (texte affiché de la voix) et les durées par défaut.
    "ia_cadenas": dict(
        audio_dir="ia_cadenas",
        subs=["OpenAI et Anthropic ont trouvé des failles dans une partie du chiffrement d'Internet.",
              "En testant leurs IA inédites.",
              "La NSA demande de changer de serrure.",
              "Le 15 mars, Chrome bannira une clé très utilisée.",
              "Pas de menace immédiate. La nouvelle serrure existe déjà.",
              "Ton navigateur l'utilise sûrement. Son nom : ML-KEM.",
              "Et les failles ? Ils gardent le secret."],
        default=[4.0, 1.4, 2.6, 3.1, 3.0, 3.1, 2.2]),
}
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))


def hot_durations(name):
    path = os.path.join(ROOT_DIR, "audio", HOT[name]["audio_dir"], "durations.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)["scenes"]
    return HOT[name]["default"]


def hot_starts(name):
    st, t = [], 0.0
    for d in hot_durations(name):
        st.append(t)
        t += d
    return st, t


def hot_voice_lines(name):
    """Durée réelle de chaque phrase de voix (durations.json), sinon estimation depuis les durées par défaut."""
    path = os.path.join(ROOT_DIR, "audio", HOT[name]["audio_dir"], "durations.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)["lines"]
    return [max(0.8, d - 0.4) for d in HOT[name]["default"]]


def sub_words(text):
    """Découpe une phrase en mots ; la ponctuation isolée (« ? », « % », « : ») reste collée au mot d'avant."""
    out = []
    for w in text.split(" "):
        if out and re.fullmatch(r"[?!:;%»]+", w):
            out[-1] += "\u00a0" + w
        else:
            out.append(w)
    return out


def sub_timing(words, dur):
    """Instant de début de chaque mot, au prorata du nombre de lettres (+ pause après la ponctuation)."""
    weights = [len(w) + 1 + (3 if re.search(r"[.,?!:;]$", w) else 0) for w in words]
    total, acc, starts = sum(weights), 0.0, []
    for wt in weights:
        starts.append(dur * acc / total)
        acc += wt
    return starts


def sub_chunks(words, size, max_w, max_words=4):
    chunks, cur, cur_w = [], [], 0
    space = font(size).getlength(" ")
    for i, w in enumerate(words):
        ww = font(size).getlength(w)
        if cur and (len(cur) >= max_words or cur_w + space + ww > max_w):
            chunks.append(cur)
            cur, cur_w = [], 0
        cur.append(i)
        cur_w += ww + (space if cur_w else 0)
    if cur:
        chunks.append(cur)
    return chunks


def draw_subs(img, name, t, cy=1330, size=62):
    """Sous-titres TikTok : 4 mots max à l'écran, mot prononcé en jaune avec un léger pop."""
    spec = HOT[name]
    starts, _ = hot_starts(name)
    k = max(i for i, s0 in enumerate(starts) if s0 <= t + 1e-9)
    if k >= len(spec["subs"]):
        return
    words = sub_words(spec["subs"][k])
    lt = t - starts[k] - 0.05  # la voix démarre 50 ms après la scène (voir audio_opinion.py)
    if lt < 0:
        return
    w_st = sub_timing(words, hot_voice_lines(name)[k])
    cur = max(i for i, s0 in enumerate(w_st) if s0 <= lt)
    chunk = next(c for c in sub_chunks(words, size, SAFE_W - 40) if cur in c)
    ims = [text_img(words[i].replace("\u00a0", " "), size, YELLOW if i == cur else WHITE, 9, BLACK)
           for i in chunk]
    gap = -6
    total_w = sum(im.width for im in ims) + gap * (len(ims) - 1)
    x = SAFE_CX - total_w / 2
    pop_k = ease_out_back(phase(lt, w_st[chunk[0]], 0.18)) * 0.15 + 0.85
    for i, im in zip(chunk, ims):
        sc = (1.0 + 0.10 * (1 - phase(lt, w_st[i], 0.15))) if i == cur else 1.0
        paste_c(img, im, x + im.width / 2, cy, sc * pop_k)
        x += im.width + gap


def op_starts():  # compatibilité (ancienne API de la vidéo « jeu de l'année »)
    return hot_starts("opinion_goty")


def hot_card(name, i, dim):
    def make():
        spec = HOT[name]
        title, sub, src = spec["args"][i]
        col = spec["accent"]
        w, h = SAFE_W, 150
        card = rounded(w, h, 30, ((14, 16, 20) if dim else (20, 26, 30)) + (235,))
        d = ImageDraw.Draw(card)
        edge = col if not dim else tuple(int(c * 0.45) for c in col)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=30, outline=edge + (255,), width=4)
        d.ellipse([22, 33, 106, 117], fill=col + (255,))
        ink = BLACK if spec.get("dark_ink", col == GREEN) else WHITE
        if spec["icon"] == "num":  # cartes numérotées : le spectateur voit où il en est
            n_im = text_img(str(i + 1), 64, ink)
            card.alpha_composite(n_im, (64 - n_im.width // 2, 75 - n_im.height // 2))
        else:
            mark = check_mark if spec["icon"] == "check" else cross_mark
            mark(d, 64, 75, 20, ink, width=11)
        t_im = text_img(title, 50, WHITE)
        sc = min(1.0, (w - 150) / t_im.width)
        if sc < 1:
            t_im = t_im.resize((int(t_im.width * sc), int(t_im.height * sc)), Image.BICUBIC)
        card.alpha_composite(t_im, (126, 8))
        s_im = text_img(sub, 30, (225, 225, 230), weight="semibold")
        sc = min(1.0, (w - 150) / s_im.width)
        if sc < 1:
            s_im = s_im.resize((int(s_im.width * sc), int(s_im.height * sc)), Image.BICUBIC)
        card.alpha_composite(s_im, (128, 70))
        card.alpha_composite(text_img(src, 21, (160, 160, 170), weight="semibold"), (128, 108))
        if dim:
            card.putalpha(card.getchannel("A").point(lambda v: int(v * 0.6)))
        return card
    return once(("hotcard", name, i, dim), make)


def op_button(label, color, lit):
    def make():
        tim = text_img(label, 48, WHITE if lit else color, 5 if lit else 0, BLACK)
        bw = max(380, tim.width + 60)
        b = rounded(bw, 112, 56, (color if lit else (16, 10, 20)) + (255 if lit else 235,))
        d = ImageDraw.Draw(b)
        d.rounded_rectangle([0, 0, bw - 1, 111], radius=56, outline=color + (255,), width=6)
        b.alpha_composite(tim, ((bw - tim.width) // 2, (112 - tim.height) // 2))
        return b
    return once(("opbtn", label, lit), make)


def progress_bar(img, t, total, color, y=200):
    """Fine barre en haut qui se remplit : le spectateur sent qu'il approche de la fin."""
    w = SAFE_W
    frac = max(0.0, min(1.0, t / max(total, 0.01)))
    bar = Image.new("RGBA", (w, 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(bar)
    d.rounded_rectangle([0, 0, w - 1, 11], radius=6, fill=(255, 255, 255, 55))
    if frac > 0.01:
        d.rounded_rectangle([0, 0, max(12, int(w * frac)) - 1, 11], radius=6, fill=color + (255,))
    img.alpha_composite(bar, (SAFE_LEFT, y))


def make_hot(name):
    spec = HOT[name]
    acc, acc2 = spec["accent"], spec["accent2"]
    n_args = len(spec["args"])
    palette = {None: (CYAN, PINK), "hot": (acc, acc2 if acc2 != acc else RED), "gold": (GOLD, RED)}

    def draw(img, t):
        draw_scene(img, t)
        if spec.get("progress"):
            progress_bar(img, t, hot_starts(name)[1], acc)

    def draw_scene(img, t):
        starts, total = hot_starts(name)
        k = max(i for i, s0 in enumerate(starts) if s0 <= t + 1e-9)
        lt = t - starts[k]
        if k == 0:  # accroche
            text, bg, fg = spec["stamp"]
            stamp = pill_img(text, 58, bg, fg)
            paste_c(img, stamp, SAFE_CX, 360, (2.2 - 1.2 * ease_out_cubic(phase(lt, 0, 0.18))) * fit(stamp),
                    phase(lt, 0, 0.05), angle=-4 + 2 * math.sin(t * 9))
            ys = [545, 715, 855, 990] if len(spec["hook"]) == 4 else [560, 760, 930]
            for j, (txt, size, pal) in enumerate(spec["hook"]):
                chroma_title(txt, size, ys[j], img, 0.15 + 0.2 * j, lt, colors=palette[pal])
            caption(img, spec["hook_caption"], 46, ys[-1] + 135, 1.5, lt)
            flash_overlay(img, acc, 0.35 * (1 - phase(lt, 0, 0.3)))
            return
        if k == 1:  # transition
            a, b = spec["proof"]
            chroma_title(a, 140, 700, img, 0.0, lt)
            chroma_title(b, 140, 860, img, 0.12, lt, colors=palette["hot"])
            if spec.get("proof_caption"):
                caption(img, spec["proof_caption"], 40, 1010, 0.5, lt)
            return
        if k <= 1 + n_args:  # arguments qui s'empilent
            q, verdict = spec["header"]
            st2 = t - starts[2]
            chroma_title(q, 84, 285, img, 0.0, st2, colors=(CYAN, acc))
            v_im = shadow_text(verdict, 120, WHITE, acc)
            paste_c(img, v_im, SAFE_CX, 420,
                    ((2.0 - 1.0 * ease_out_cubic(phase(st2, 0.1, 0.18))) if st2 >= 0.1 else 0) * fit(v_im),
                    angle=-6)
            n = k - 2
            gap = 175 if n_args <= 4 else 160
            for i in range(n + 1):
                a_t = t - starts[2 + i]
                x = SAFE_CX + 160 * (1 - ease_out_cubic(phase(a_t, 0.05, 0.3)))
                paste_c(img, hot_card(name, i, dim=i < n), x, 590 + i * gap,
                        ease_out_back(phase(a_t, 0.05, 0.3)) * 0.12 + 0.88, phase(a_t, 0.05, 0.12))
            if spec.get("teaser"):
                tz = once(("teaser", name), lambda: pill_img(spec["teaser"], 40, (18, 18, 24), acc2,
                                                             weight="bold"))
                paste_c(img, tz, SAFE_CX, 590 + (n_args - 1) * gap + 175,
                        (1 + 0.035 * math.sin(t * 7)) * fit(tz), phase(st2, 0.5, 0.25))
            flash_overlay(img, acc, 0.22 * (1 - phase(lt, 0, 0.25)))
            return
        if k == 2 + n_args:  # chute
            tw = spec["twist"]
            y0 = 730
            if tw["trophy"]:
                troph = once("op_trophy", lambda: medallion("trophy", GOLD))
                paste_c(img, troph, SAFE_CX, 470, 0.85 * pop(lt, 0.0), angle=5 * math.sin(t * 3))
            else:
                y0 = 620
            ys = [y0, y0 + 140, y0 + 280]
            for j, (txt, size, pal) in enumerate(tw["lines"]):
                chroma_title(txt, size, ys[j], img, 0.15 + 0.2 * j, lt, colors=palette[pal])
            caption(img, tw["caption"], 40, ys[-1] + 140, 0.9, lt)
            flash_overlay(img, GOLD if tw["trophy"] else acc, 0.3 * (1 - phase(lt, 0, 0.3)))
            return
        a, b, (l1, c1), (l2, c2) = spec["cta"]  # appel au débat
        chroma_title(a, 140, 560, img, 0.0, lt)
        chroma_title(b, 120, 700, img, 0.12, lt, colors=palette["hot"])
        blink = int(t / BEAT) % 2
        b1, b2 = op_button(l1, c1, blink == 0), op_button(l2, c2, blink == 1)
        half = (b1.width + b2.width) / 4 + 15
        paste_c(img, b1, SAFE_CX - half, 900, pop(lt, 0.3) * min(1.0, SAFE_W / (b1.width + b2.width + 30)))
        paste_c(img, b2, SAFE_CX + half, 900, pop(lt, 0.4) * min(1.0, SAFE_W / (b1.width + b2.width + 30)))
        caption(img, "Réponds en *commentaire* ↓", 54, 1080, 0.6, lt)

    def shake(t):
        starts, _ = hot_starts(name)
        return shake_at(t, [starts[0], starts[2] + 0.1, starts[2 + n_args]], amp=16)

    starts, total = hot_starts(name)
    return Fmt(name, total + 0.4, lambda: NewsRoom(accent=acc, accent2=acc2), draw, starts=starts, shake=shake)


def make_opinion():
    return make_hot("opinion_goty")

# ================================================================== registre & main
FORMATS = {name: (lambda n=name: make_flash(n)) for name in FLASHES}
FORMATS.update({
    "opinion_goty": make_opinion,
    "opinion_sims": lambda: make_hot("opinion_sims"),
    "ia_gratuite": lambda: make_hot("ia_gratuite"),
    "gta6_pc": lambda: make_hot("gta6_pc"),
    "gta6_tue": lambda: make_hot("gta6_tue"),
    "gta6_fini": lambda: make_hot("gta6_fini"),
    "durif": lambda: make_hot("durif"),
    "ia_cadenas": lambda: __import__("ia_cadenas").make(),
    "vrai_faux": lambda: make_vrai_faux("vrai_faux"),
    "face_a_face": lambda: make_face_a_face("face_a_face"),
    # versions plus lentes, calées sur la voix off (voir voix_off.py)
    "vrai_faux_long": lambda: make_vrai_faux("vrai_faux_long", hook=2.3, q=5.0, reveal=2.5, outro=2.0),
    "face_a_face_long": lambda: make_face_a_face("face_a_face_long", hook=2.2, row=3.0, win=1.4, outro=2.8),
    "classement": lambda: Fmt("classement", 12.0, lambda: NewsRoom(accent=GOLD, accent2=PINK), rk_draw,
                              starts=[0.0, rk_time(1)], shake=rk_shake),
    "pronostic": lambda: Fmt("pronostic", 10.0, lambda: NewsRoom(accent=GOLD, accent2=PURPLE), pr_draw,
                             starts=[0.0]),
    "evolution_prix": lambda: Fmt("evolution_prix", EV_FINAL + 2.6, lambda: NewsRoom(accent=GOLD, accent2=CYAN),
                                  ev_draw, starts=[0.0, EV_FINAL]),
    "chiffres_fous": lambda: Fmt("chiffres_fous", CF_END + 1.5, lambda: NewsRoom(accent=PINK, accent2=CYAN),
                                 cf_draw, starts=CF_STARTS),
})


def main(names):
    unknown = [n for n in names if n not in FORMATS]
    if unknown:
        sys.exit(f"Format inconnu : {', '.join(unknown)}. Disponibles : {', '.join(FORMATS)}")
    for n in names or list(FORMATS):
        FORMATS[n]().render()


if __name__ == "__main__":
    main(sys.argv[1:])
