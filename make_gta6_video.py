#!/usr/bin/env python3
"""Vidéo TikTok verticale (20 s) : « 5 secrets GTA 6 pour devenir riche ».

Angle argent + secret (les accroches qui surperforment sur TikTok GTA 6, d'après vidIQ).
Astuces de niche recoupées par 2+ sources (coffres cachés, énigme, double livraison).
Visuel : ville néon de nuit en parallaxe, gyrophares rouge/bleu, sous-titres
mot par mot façon CapCut, transitions glitch + zoom punch, HUD 5 étoiles qui
s'éteignent au fil du compte à rebours. Tout est dessiné ici : aucun logo ni
image du jeu.

Usage : python3 make_gta6_video.py  ->  video/gta6_5_secrets.mp4
"""
import math
import os

from PIL import Image, ImageDraw

from tiktok_kit import (BLACK, CYAN, FPS, PINK, SAFE_CX, WHITE, YELLOW, NeonCity, caption,
                        chroma_title, clamp, ease_out_back, encode, medallion, paste_c, phase,
                        star_shape, text_img, transitions)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video", "gta6_5_secrets.mp4")

INTRO, TIP, OUTRO = 1.6, 3.3, 1.9  # 20 s au total

# (numéro, icône, titre, sous-titre ; *mot* = surligné ; _ = espace dans un surlignage ; | = ligne)
TIPS = [
    (5, "talk", "MENACE LE CAISSIER",
     "Vise le caissier et insiste :|l'option *code_du_coffre*|finit par apparaître."),
    (4, "mail", "COFFRE CACHÉ : 44017",
     "Caravane de *Cottonmouth_Lake* :|le code est sur les cartes|postales. Cash + carte rare."),
    (3, "crab", "L'ÉNIGME DES CRABES",
     "Labo de Pelican Valley :|PC = *CLEAVES*, coffre = *0072*|(le double du test réussi)."),
    (2, "safe", "BOWLING : 0300",
     "Kingpin Bowling : tape *0300*|direct, pas besoin|de chercher l'indice."),
    (1, "cars", "2 VOITURES, 1 TRAJET",
     "Liste de Randy : ton partenaire|conduit la 2e voiture et te *suit*|= *2_paiements* d'un coup."),
]

TOTAL = INTRO + TIP * len(TIPS) + OUTRO
N_FRAMES = int(round(TOTAL * FPS))

BG = None  # fond NeonCity, construit dans main()
MEDALS = {}


def hud_stars(img, lit, blink_idx=None, blink_t=0.0):
    """5 étoiles de recherche ; celle de blink_idx clignote puis s'éteint."""
    d = ImageDraw.Draw(img)
    gap, r, y = 92, 34, 210
    x0 = SAFE_CX - gap * 2
    for i in range(5):
        cx = x0 + i * gap
        on = i < lit
        if blink_idx == i:
            on = blink_t < 0.5 and int(blink_t * 14) % 2 == 0
        pts = [(cx + px, y + py) for px, py in star_shape(r)]
        d.polygon([(px + 4, py + 5) for px, py in pts], fill=(0, 0, 0, 160))
        if on:
            d.polygon(pts, fill=WHITE, outline=BLACK, width=4)
        else:
            d.polygon(pts, fill=(60, 50, 80, 200), outline=(20, 15, 30), width=4)


def progress(img, t, color):
    d = ImageDraw.Draw(img)
    bw, by = 620, 1400
    bx = SAFE_CX - bw / 2
    d.rounded_rectangle([bx, by, bx + bw, by + 14], radius=7, fill=(255, 255, 255, 60))
    d.rounded_rectangle([bx, by, bx + bw * clamp(t / TIP), by + 14], radius=7, fill=color + (255,))


# ================================================================ scènes
def scene_intro(img, t):
    hud_stars(img, 5 if int(t * 8) % 2 == 0 else 0)
    caption(img, "PERSONNE NE PARLE DE ÇA...", 54, 470, 0.0, t, stagger=0.04)
    chroma_title("5 SECRETS GTA 6", 150, 720, img, 0.15, t, offset=12)
    caption(img, "pour devenir|*RICHE_$$$*", 104, 1000, 0.5, t, stagger=0.08)


def scene_tip(img, i, t):
    num, _, title, desc = TIPS[i]
    color = YELLOW if num == 1 else (PINK if i % 2 == 0 else CYAN)
    hud_stars(img, 5 - i, blink_idx=4 - i, blink_t=t)
    chroma_title(f"#{num}", 210, 400, img, 0.0, t, offset=9)
    p = ease_out_back(phase(t, 0.08, 0.4))
    paste_c(img, MEDALS[i], SAFE_CX, 680 + 6 * math.sin(t * 3), 1.0 * p, phase(t, 0.08, 0.1),
            angle=6 * math.sin(t * 5))
    chroma_title(title, 96, 925, img, 0.2, t, offset=5)
    caption(img, desc, 60, 1165, 0.42, t, line_h=84, stagger=0.05)
    progress(img, t, color)


def scene_outro(img, t):
    hud_stars(img, 0)
    chroma_title("TU EN CONNAISSAIS", 92, 640, img, 0.0, t, offset=6)
    chroma_title("COMBIEN ?", 170, 790, img, 0.12, t, offset=10)
    caption(img, "Commente ton *score* */5*", 66, 1010, 0.4, t, stagger=0.06)
    if t > 0.8:
        pill = text_img("PARTIE 2 ? ABONNE-TOI", 50, BLACK)
        box = Image.new("RGBA", (pill.width + 60, pill.height + 30), (0, 0, 0, 0))
        ImageDraw.Draw(box).rounded_rectangle([0, 0, box.width - 1, box.height - 1], radius=40,
                                              fill=PINK + (255,))
        box.alpha_composite(pill, (30, 15))
        pulse = 1 + 0.06 * math.sin(t * 12)
        paste_c(img, box, SAFE_CX, 1200, pulse * ease_out_back(phase(t, 0.8, 0.3)))


# ============================================================ rendu
STARTS = [0.0] + [INTRO + i * TIP for i in range(len(TIPS))] + [INTRO + TIP * len(TIPS)]


def render(frame):
    t = frame / FPS
    img = BG.frame(t)
    if t < INTRO:
        scene_intro(img, t)
    elif t < INTRO + TIP * len(TIPS):
        lt = t - INTRO
        i = min(int(lt // TIP), len(TIPS) - 1)
        scene_tip(img, i, lt - i * TIP)
    else:
        scene_outro(img, t - INTRO - TIP * len(TIPS))
    img = BG.finish(img, t)
    return transitions(img, t, STARTS)


def main():
    global BG
    BG = NeonCity(dollars=True)
    for i, (num, icon, _, _) in enumerate(TIPS):
        MEDALS[i] = medallion(icon, YELLOW if num == 1 else (PINK if i % 2 == 0 else CYAN))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    encode(render, N_FRAMES, OUT, "gta6_5_secrets")


if __name__ == "__main__":
    main()
