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
import random
import re
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video", "gta6_5_secrets.mp4")
FDIR = "/usr/share/fonts/opentype/inter/"
F_BLACK = FDIR + "InterDisplay-Black.otf"
F_BLACK_IT = FDIR + "InterDisplay-BlackItalic.otf"

INTRO, TIP, OUTRO = 1.6, 3.3, 1.9  # 20 s au total

YELLOW, PINK, CYAN = (255, 222, 40), (255, 46, 136), (40, 225, 255)
RED, BLUE, WHITE, BLACK = (255, 30, 60), (30, 90, 255), (255, 255, 255), (0, 0, 0)

SAFE_LEFT, SAFE_RIGHT = 70, W - 160
SAFE_CX = (SAFE_LEFT + SAFE_RIGHT) // 2
SAFE_W = SAFE_RIGHT - SAFE_LEFT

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
random.seed(7)

_fonts = {}


def font(size, italic=False):
    key = (int(size), italic)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(F_BLACK_IT if italic else F_BLACK, int(size))
    return _fonts[key]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def phase(t, start, dur):
    return clamp((t - start) / dur)


def ease_out_cubic(t):
    return 1 - (1 - clamp(t)) ** 3


def ease_out_back(t, s=2.2):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def lerp(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


# ================================================================ décor
def skyline(width, height, rng, base_col, win_cols, min_h, max_h, bw=(60, 160), lit=0.35):
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = -20
    while x < width:
        w = rng.randint(*bw)
        h = rng.randint(min_h, max_h)
        top = height - h
        d.rectangle([x, top, x + w, height], fill=base_col)
        if rng.random() < 0.3:  # antenne
            d.line([x + w // 2, top, x + w // 2, top - rng.randint(40, 120)], fill=base_col, width=4)
        if rng.random() < 0.35:  # bandeau néon
            c = rng.choice([PINK, CYAN])
            y = top + rng.randint(20, 80)
            d.rectangle([x + 6, y, x + w - 6, y + 7], fill=c + (255,))
        for wy in range(top + 18, height - 10, 26):
            for wx in range(x + 10, x + w - 12, 20):
                if rng.random() < lit:
                    d.rectangle([wx, wy, wx + 9, wy + 13], fill=rng.choice(win_cols) + (255,))
        x += w + rng.randint(0, 12)
    return layer


def build_static():
    rng = random.Random(3)
    sky = Image.new("RGB", (1, 256))
    stops = [(0.0, (4, 2, 18)), (0.5, (32, 8, 70)), (0.78, (120, 20, 110)), (1.0, (255, 70, 120))]
    for y in range(256):
        k = y / 255
        for (k0, c0), (k1, c1) in zip(stops, stops[1:]):
            if k0 <= k <= k1:
                sky.putpixel((0, y), lerp(c0, c1, (k - k0) / (k1 - k0)))
    sky = sky.resize((W, H), Image.BILINEAR)
    sd = ImageDraw.Draw(sky)
    for _ in range(160):  # étoiles du ciel
        x, y = rng.randint(0, W), rng.randint(0, 900)
        v = rng.randint(90, 220)
        sd.point((x, y), fill=(v, v, v))

    far = skyline(2400, 900, rng, (45, 18, 80, 255), [(150, 90, 200), (110, 70, 170)], 250, 620,
                  lit=0.18)
    far = far.filter(ImageFilter.GaussianBlur(2))
    near = skyline(2600, 760, rng, (8, 3, 20, 255),
                   [(255, 210, 120), (255, 120, 190), (120, 230, 255)], 220, 700, bw=(90, 220), lit=0.2)
    haze = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(haze).ellipse([-300, 1350, W + 300, 2300], fill=PINK + (90,))
    haze = haze.filter(ImageFilter.GaussianBlur(120))

    def glow(color, cx, cy):
        g = Image.new("RGB", (W // 4, H // 4), BLACK)
        ImageDraw.Draw(g).ellipse([cx // 4 - 140, cy // 4 - 200, cx // 4 + 140, cy // 4 + 200],
                                  fill=color)
        g = g.filter(ImageFilter.GaussianBlur(60)).resize((W, H), Image.BILINEAR)
        return [g.point(lambda v, k=k: int(v * k / 8)) for k in range(9)]

    red = glow(RED, -60, 380)
    blue = glow(BLUE, W + 60, 380)

    vig = Image.new("L", (W // 8, H // 8), 0)
    ImageDraw.Draw(vig).ellipse([-W // 16, -H // 32, W // 8 + W // 16, H // 8 + H // 32], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BILINEAR)
    vig = vig.point(lambda v: int((255 - v) * 0.85))
    vignette = Image.new("RGBA", (W, H), BLACK + (0,))
    vignette.putalpha(vig)

    veil = Image.new("L", (1, 64), 0)
    for y in range(64):
        k = y / 63
        veil.putpixel((0, y), int(150 * math.exp(-((k - 0.42) / 0.26) ** 2)))
    veil = veil.resize((W, H), Image.BILINEAR)
    veil_img = Image.new("RGBA", (W, H), (6, 0, 18, 0))
    veil_img.putalpha(veil)

    grain = [Image.effect_noise((W // 2, H // 2), 40).resize((W, H)).convert("RGB")
             for _ in range(4)]
    return dict(veil=veil_img, sky=sky, far=far, near=near, haze=haze, red=red, blue=blue, vignette=vignette,
                grain=grain)


S = None
PARTICLES = [(random.random() * W, random.random() * H, random.uniform(2, 6),
              random.uniform(20, 70), random.choice([PINK, CYAN, YELLOW])) for _ in range(40)]


def background(t):
    img = S["sky"].copy()
    img.paste(S["far"], (-int(80 + t * 14), H - 900 - 120), S["far"])
    img.paste(S["near"], (-int(200 + t * 34), H - 760), S["near"])
    img.paste(S["haze"], (0, 0), S["haze"])
    s = math.sin(t * 2 * math.pi * 2.2)  # gyrophares
    img = ImageChops.add(img, S["red"][int(8 * max(0, s))])
    img = ImageChops.add(img, S["blue"][int(8 * max(0, -s))])
    img = img.convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for n, (x, y, r, sp, c) in enumerate(PARTICLES):  # particules néon + billets « $ »
        yy = (y - t * sp) % H
        xx = x + 20 * math.sin(t + y)
        if n % 4 == 0:
            g = text_img("$", int(26 + r * 9), (90, 255, 140), 0)
            paste_c(img, g, xx, H - yy, 1.0, 0.55, angle=20 * math.sin(t * 2 + n))
        else:
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=c + (110,))
    img.alpha_composite(S["veil"])  # voile doux pour la lisibilité
    return img


def finish(img, t):
    img = img.convert("RGB")
    img.paste(S["vignette"], (0, 0), S["vignette"])
    return Image.blend(img, S["grain"][int(t * FPS) % 4], 0.05)


# ============================================================ typographie
_cache = {}


def text_img(text, size, fill, stroke=0, stroke_fill=BLACK, italic=False):
    key = (text, int(size), fill, stroke, stroke_fill, italic)
    if key in _cache:
        return _cache[key]
    f = font(size, italic)
    bb = f.getbbox(text, stroke_width=stroke)
    asc, desc = f.getmetrics()  # hauteur fixe => même ligne de base pour tous les mots
    w, h = bb[2] - bb[0] + 20, asc + desc + 2 * stroke + 20
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - bb[0], 10 + stroke), text, font=f, fill=fill,
                            stroke_width=stroke, stroke_fill=stroke_fill)
    _cache[key] = im
    return im


def paste_c(img, layer, cx, cy, scale=1.0, alpha=1.0, angle=0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if scale != 1.0:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))),
                             Image.BICUBIC)
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 1.0:
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))


def chroma_title(text, size, cy, img, t0, t, max_w=SAFE_W, offset=10):
    """Gros titre italique avec décalage chromatique rose/cyan + pop."""
    base = text_img(text, size, WHITE, 10, BLACK, italic=True)
    fit = min(1.0, max_w / base.width)
    p = ease_out_back(phase(t, t0, 0.35))
    sc = fit * (0.3 + 0.7 * p)
    a = phase(t, t0, 0.12)
    jit = 4 * math.sin(t * 40) * (1 - phase(t, t0, 0.5))
    paste_c(img, text_img(text, size, CYAN, 10, CYAN, True), SAFE_CX - offset + jit, cy, sc, a * 0.9)
    paste_c(img, text_img(text, size, PINK, 10, PINK, True), SAFE_CX + offset - jit, cy, sc, a * 0.9)
    paste_c(img, base, SAFE_CX, cy, sc, a)


def caption(img, spec, size, cy, t0, t, line_h=None, stagger=0.045, alpha=1.0):
    """Sous-titre mot par mot ; *mot* = surligné jaune ; | = nouvelle ligne."""
    line_h = line_h or int(size * 1.32)
    lines = [l.split() for l in spec.split("|")]
    space = size * 0.28
    f = font(size)
    y = cy - (len(lines) - 1) * line_h / 2
    k = 0
    for words in lines:
        items = []
        for w in words:
            m = re.match(r"^\*(.+)\*([.,:;!?]*)$", w)
            hl = bool(m)
            if m:
                w = m.group(1) + m.group(2)
            w = w.replace("_", " ")  # « _ » = espace insécable (groupe surligné)
            items.append((w, hl, f.getlength(w) + (34 if hl else 0)))
        total = sum(i[2] for i in items) + space * (len(items) - 1)
        fit = min(1.0, SAFE_W / total)
        x = SAFE_CX - total * fit / 2
        for w, hl, wl in items:
            p = phase(t, t0 + k * stagger, 0.18)
            k += 1
            cx = x + wl * fit / 2
            x += (wl + space) * fit
            if p <= 0:
                continue
            sc = fit * (1.35 - 0.35 * ease_out_cubic(p))
            if hl:
                im = text_img(w, size, BLACK)
                box = Image.new("RGBA", (im.width + 18, im.height + 6), (0, 0, 0, 0))
                ImageDraw.Draw(box).rounded_rectangle([0, 0, box.width - 1, box.height - 1],
                                                      radius=16, fill=YELLOW + (255,))
                box.alpha_composite(im, (9, 3))
                paste_c(img, box, cx, y, sc, alpha * min(1, p * 2), angle=-2)
            else:
                paste_c(img, text_img(w, size, WHITE, 7, BLACK), cx, y, sc, alpha * min(1, p * 2))
        y += line_h


# ================================================================ icônes
def medallion(kind, color):
    sz = 360
    c, r = sz / 2, 130
    ring = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([c - r, c - r, c + r, c + r], outline=color + (255,), width=12)
    glow = ring.filter(ImageFilter.GaussianBlur(16))
    out = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(glow)
    d = ImageDraw.Draw(out)
    d.ellipse([c - r, c - r, c + r, c + r], fill=(15, 5, 35, 235))
    out.alpha_composite(ring)
    d = ImageDraw.Draw(out)
    lw, col = 11, WHITE
    if kind == "shirt":
        pts = [(c - 70, c - 55), (c - 30, c - 75), (c - 12, c - 58), (c + 12, c - 58), (c + 30, c - 75),
               (c + 70, c - 55), (c + 55, c - 18), (c + 38, c - 26), (c + 38, c + 70), (c - 38, c + 70),
               (c - 38, c - 26), (c - 55, c - 18)]
        d.polygon(pts, outline=col, width=lw)
        d.line([c + 40, c + 20, c + 80, c + 20], fill=YELLOW, width=8)
        d.polygon([(c + 80, c + 6), (c + 98, c + 20), (c + 80, c + 34)], fill=YELLOW)
    elif kind == "cam":
        d.rounded_rectangle([c - 70, c - 40, c + 40, c + 15], radius=12, outline=col, width=lw)
        d.polygon([(c + 40, c - 25), (c + 75, c - 45), (c + 75, c + 30), (c + 40, c + 10)],
                  outline=col, width=lw)
        d.line([c - 20, c + 15, c - 20, c + 60, c - 60, c + 60], fill=col, width=lw)
        d.ellipse([c - 55, c - 25, c - 35, c - 5], fill=RED)
        d.line([c - 85, c - 85, c + 85, c + 85], fill=RED, width=14)
    elif kind == "duo":
        for dx in (-42, 42):
            d.ellipse([c + dx - 24, c - 70, c + dx + 24, c - 22], outline=col, width=lw)
            d.arc([c + dx - 46, c - 10, c + dx + 46, c + 90], 180, 360, fill=col, width=lw)
        d.line([c, c - 85, c, c + 60], fill=YELLOW, width=8)
    elif kind == "badge":
        star = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = 82 if i % 2 == 0 else 38
            star.append((c + rr * math.cos(a), c + 6 + rr * math.sin(a)))
        d.polygon(star, outline=col, width=lw)
        d.line([c - 22, c + 6, c - 4, c + 26, c + 28, c - 14], fill=YELLOW, width=12)
    elif kind == "talk":
        d.rounded_rectangle([c - 80, c - 70, c + 80, c + 30], radius=30, outline=col, width=lw)
        d.polygon([(c - 40, c + 26), (c - 60, c + 75), (c - 5, c + 28)], fill=col)
        f = font(80)
        d.text((c, c - 22), "?", font=f, fill=YELLOW, anchor="mm")
    elif kind == "mail":
        d.rectangle([c - 85, c - 55, c + 85, c + 55], outline=col, width=lw)
        d.line([c - 85, c - 55, c, c + 10, c + 85, c - 55], fill=col, width=lw)
        d.rectangle([c + 40, c - 45, c + 72, c - 15], fill=YELLOW)
    elif kind == "crab":
        d.ellipse([c - 55, c - 25, c + 55, c + 45], outline=col, width=lw)
        for sx in (-1, 1):
            d.arc([c + sx * 70 - 30, c - 85, c + sx * 70 + 30, c - 25], 0, 360, fill=YELLOW, width=9)
            d.line([c + sx * 45, c - 10, c + sx * 70, c - 30], fill=col, width=9)
            for k in range(3):
                d.line([c + sx * 50, c + 10 + k * 14, c + sx * 90, c + 30 + k * 18], fill=col, width=7)
        d.ellipse([c - 22, c - 45, c - 8, c - 31], fill=WHITE)
        d.ellipse([c + 8, c - 45, c + 22, c - 31], fill=WHITE)
    elif kind == "safe":
        d.rounded_rectangle([c - 80, c - 75, c + 80, c + 75], radius=14, outline=col, width=lw)
        d.ellipse([c - 40, c - 40, c + 40, c + 40], outline=YELLOW, width=9)
        for a in range(0, 360, 45):
            r1 = math.radians(a)
            d.line([c + 24 * math.cos(r1), c + 24 * math.sin(r1), c + 34 * math.cos(r1),
                    c + 34 * math.sin(r1)], fill=YELLOW, width=5)
        d.line([c + 55, c - 20, c + 55, c + 20], fill=col, width=9)
    elif kind == "cars":
        for dy, cc in ((-38, col), (38, YELLOW)):
            d.rounded_rectangle([c - 85, c + dy - 14, c + 85, c + dy + 16], radius=10, outline=cc, width=8)
            d.polygon([(c - 45, c + dy - 14), (c - 25, c + dy - 36), (c + 30, c + dy - 36),
                       (c + 50, c + dy - 14)], outline=cc, width=7)
            d.ellipse([c - 60, c + dy + 6, c - 36, c + dy + 30], fill=cc)
            d.ellipse([c + 36, c + dy + 6, c + 60, c + dy + 30], fill=cc)
    elif kind == "eye":
        d.arc([c - 85, c - 55, c + 85, c + 55], 200, 340, fill=col, width=lw)
        d.arc([c - 85, c - 55, c + 85, c + 55], 20, 160, fill=col, width=lw)
        d.ellipse([c - 32, c - 32, c + 32, c + 32], fill=YELLOW)
        d.ellipse([c - 13, c - 13, c + 13, c + 13], fill=BLACK)
    return out


MEDALS = {}


def star_shape(r):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    return pts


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


# ============================================================ transitions
STARTS = [0.0] + [INTRO + i * TIP for i in range(len(TIPS))] + [INTRO + TIP * len(TIPS)]


def punch_and_glitch(img, dt):
    if dt < 0.28:  # zoom punch
        z = 1 + 0.10 * (1 - ease_out_cubic(dt / 0.28))
        cw, ch = int(W / z), int(H / z)
        img = img.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)).resize(
            (W, H), Image.BILINEAR)
    if dt < 0.16:  # glitch RGB + tranches décalées
        k = 1 - dt / 0.16
        r, g, b = img.split()
        off = int(26 * k)
        img = Image.merge("RGB", (ImageChops.offset(r, off, 0), g, ImageChops.offset(b, -off, 0)))
        rng = random.Random(int(dt * 1000))
        for _ in range(int(8 * k)):
            y = rng.randint(0, H - 80)
            band = img.crop((0, y, W, y + rng.randint(20, 90)))
            img.paste(band, (rng.randint(-80, 80), y))
    if dt < 0.07:  # flash
        img = Image.blend(img, Image.new("RGB", (W, H), WHITE), 0.55 * (1 - dt / 0.07))
    return img


def render(frame):
    t = frame / FPS
    img = background(t)
    if t < INTRO:
        scene_intro(img, t)
    elif t < INTRO + TIP * len(TIPS):
        lt = t - INTRO
        i = min(int(lt // TIP), len(TIPS) - 1)
        scene_tip(img, i, lt - i * TIP)
    else:
        scene_outro(img, t - INTRO - TIP * len(TIPS))
    img = finish(img, t)
    start = max(s for s in STARTS if s <= t + 1e-9)
    return punch_and_glitch(img, t - start)


def main():
    global S
    S = build_static()
    for i, (num, icon, _, _) in enumerate(TIPS):
        MEDALS[i] = medallion(icon, YELLOW if num == 1 else (PINK if i % 2 == 0 else CYAN))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
           "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N_FRAMES):
        proc.stdin.write(render(i).tobytes())
        if i % FPS == 0:
            print(f"\r{i // FPS:>2}/{int(TOTAL)} s", end="", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"\nOK -> {OUT}")


if __name__ == "__main__":
    main()
