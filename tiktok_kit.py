#!/usr/bin/env python3
"""tiktok_kit : moteur commun des vidéos TikTok verticales (1080x1920, 30 i/s).

Briques réutilisables par tous les scripts du dépôt :
- polices Inter, easing, mise en forme des nombres en français ;
- texte : titres « chroma », sous-titres mot par mot façon CapCut, paragraphes, pastilles ;
- icônes néon dessinées (médaillons) ;
- fonds animés : ville néon (NeonCity), plateau d'info (NewsRoom), arène de duel (SplitArena) ;
- transitions (zoom punch + glitch + flash), vignette + grain, encodage ffmpeg.

Tout est dessiné ici : aucune image, capture ni logo de jeu.
"""
import math
import random
import re
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30

FDIR = "/usr/share/fonts/opentype/inter/"
FONTS = {
    "black": "InterDisplay-Black.otf",
    "black_it": "InterDisplay-BlackItalic.otf",
    "bold": "Inter-Bold.otf",
    "semibold": "Inter-SemiBold.otf",
}

YELLOW, PINK, CYAN = (255, 222, 40), (255, 46, 136), (40, 225, 255)
RED, BLUE, WHITE, BLACK = (255, 30, 60), (30, 90, 255), (255, 255, 255), (0, 0, 0)
GREEN, ORANGE, PURPLE, GOLD = (30, 215, 110), (255, 140, 30), (150, 80, 255), (255, 196, 40)
GREY = (125, 125, 140)

# Zone sûre TikTok : rien d'important sous ~1450 px (légende, boutons) ni dans la colonne droite.
SAFE_LEFT, SAFE_RIGHT = 70, W - 160
SAFE_CX = (SAFE_LEFT + SAFE_RIGHT) // 2
SAFE_W = SAFE_RIGHT - SAFE_LEFT


# ================================================================== utilitaires
_fonts = {}


def font(size, italic=False, weight=None):
    """Inter Display Black par défaut ; weight = clé de FONTS (ex. "bold" pour du texte courant)."""
    name = weight or ("black_it" if italic else "black")
    key = (int(size), name)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FDIR + FONTS[name], int(size))
    return _fonts[key]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def phase(t, start, dur):
    return clamp((t - start) / dur)


def ease_out_cubic(t):
    return 1 - (1 - clamp(t)) ** 3


def ease_in_out(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out_back(t, s=2.2):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def lerp(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def fr_num(x, decimals=0):
    """Nombre au format français : 3.79 -> « 3,79 », 1234 -> « 1 234 »."""
    s = f"{x:,.{decimals}f}".replace(",", " ").replace(".", ",")
    return s


# ================================================================== texte
_cache = {}


def text_img(text, size, fill, stroke=0, stroke_fill=BLACK, italic=False, weight=None):
    """Texte sur calque transparent, hauteur fixe (même ligne de base pour tous les mots). Mis en cache."""
    key = (text, int(size), fill, stroke, stroke_fill, italic, weight)
    if key in _cache:
        return _cache[key]
    f = font(size, italic, weight)
    bb = f.getbbox(text, stroke_width=stroke)
    asc, desc = f.getmetrics()
    w, h = bb[2] - bb[0] + 20, asc + desc + 2 * stroke + 20
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - bb[0], 10 + stroke), text, font=f, fill=fill,
                            stroke_width=stroke, stroke_fill=stroke_fill)
    _cache[key] = im
    return im


def paste_c(img, layer, cx, cy, scale=1.0, alpha=1.0, angle=0):
    """Colle un calque centré en (cx, cy) avec échelle, opacité et rotation."""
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


def chroma_title(text, size, cy, img, t0, t, max_w=SAFE_W, offset=10, cx=SAFE_CX,
                 colors=(CYAN, PINK)):
    """Gros titre italique avec décalage chromatique (cyan/rose par défaut) et apparition en pop."""
    base = text_img(text, size, WHITE, 10, BLACK, italic=True)
    fit = min(1.0, max_w / base.width)
    p = ease_out_back(phase(t, t0, 0.35))
    sc = fit * (0.3 + 0.7 * p)
    a = phase(t, t0, 0.12)
    jit = 4 * math.sin(t * 40) * (1 - phase(t, t0, 0.5))
    c1, c2 = colors
    paste_c(img, text_img(text, size, c1, 10, c1, True), cx - offset + jit, cy, sc, a * 0.9)
    paste_c(img, text_img(text, size, c2, 10, c2, True), cx + offset - jit, cy, sc, a * 0.9)
    paste_c(img, base, cx, cy, sc, a)


def _parse_words(words, f, hl_pad):
    items = []
    for w in words:
        m = re.match(r"^\*(.+)\*([.,:;!?)»]*)$", w)
        hl = bool(m)
        if m:
            w = m.group(1) + m.group(2)
        w = w.replace("_", " ")  # « _ » = espace insécable (groupe surligné)
        items.append((w, hl, f.getlength(w) + (hl_pad if hl else 0)))
    return items


def caption(img, spec, size, cy, t0, t, line_h=None, stagger=0.045, alpha=1.0, cx=SAFE_CX,
            max_w=SAFE_W, hl=YELLOW, color=WHITE):
    """Sous-titre mot par mot ; *mot* = surligné ; _ = espace dans un surlignage ; | = nouvelle ligne."""
    line_h = line_h or int(size * 1.32)
    lines = [l.split() for l in spec.split("|")]
    space = size * 0.28
    f = font(size)
    y = cy - (len(lines) - 1) * line_h / 2
    k = 0
    for words in lines:
        items = _parse_words(words, f, 34)
        total = sum(i[2] for i in items) + space * (len(items) - 1)
        fit = min(1.0, max_w / total)
        x = cx - total * fit / 2
        for w, is_hl, wl in items:
            p = phase(t, t0 + k * stagger, 0.18)
            k += 1
            wcx = x + wl * fit / 2
            x += (wl + space) * fit
            if p <= 0:
                continue
            sc = fit * (1.35 - 0.35 * ease_out_cubic(p))
            if is_hl:
                im = text_img(w, size, BLACK)
                box = Image.new("RGBA", (im.width + 18, im.height + 6), (0, 0, 0, 0))
                ImageDraw.Draw(box).rounded_rectangle([0, 0, box.width - 1, box.height - 1],
                                                      radius=16, fill=hl + (255,))
                box.alpha_composite(im, (9, 3))
                paste_c(img, box, wcx, y, sc, alpha * min(1, p * 2), angle=-2)
            else:
                paste_c(img, text_img(w, size, color, 7, BLACK), wcx, y, sc, alpha * min(1, p * 2))
        y += line_h


def paragraph(text, size, max_w, fill=BLACK, hl=RED, weight="bold", line_h=1.32, align="left"):
    """Paragraphe à retour à la ligne automatique (pour les cartes). *mot* = mot en couleur hl."""
    f = font(size, weight=weight)
    space = f.getlength(" ")
    items = _parse_words(text.split(), f, 0)
    lines, cur, cur_w = [], [], 0
    for it in items:
        add = it[2] + (space if cur else 0)
        if cur and cur_w + add > max_w:
            lines.append((cur, cur_w))
            cur, cur_w = [it], it[2]
        else:
            cur.append(it)
            cur_w += add
    if cur:
        lines.append((cur, cur_w))
    lh = int(size * line_h)
    asc, desc = f.getmetrics()
    im = Image.new("RGBA", (int(max_w) + 4, lh * (len(lines) - 1) + asc + desc + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for n, (words, lw) in enumerate(lines):
        x = 2 if align == "left" else 2 + (max_w - lw) / 2
        for w, is_hl, wl in words:
            d.text((x, 2 + n * lh), w, font=f, fill=(hl if is_hl else fill))
            x += wl + space
    return im


def rounded(w, h, r, fill):
    im = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, int(w) - 1, int(h) - 1], radius=r, fill=fill)
    return im


def pill_img(text, size, bg, fg=WHITE, pad_x=34, pad_y=14, weight=None, dot=None):
    """Pastille arrondie avec texte (et point coloré optionnel à gauche)."""
    t_im = text_img(text, size, fg, weight=weight)
    dot_w = int(size * 0.9) if dot else 0
    box = rounded(t_im.width + 2 * pad_x - 20 + dot_w, t_im.height + 2 * pad_y - 20,
                  (t_im.height + 2 * pad_y - 20) // 2, bg + (255,))
    if dot:
        r = size * 0.22
        cy = box.height / 2
        ImageDraw.Draw(box).ellipse([pad_x - 4, cy - r, pad_x - 4 + 2 * r, cy + r], fill=dot)
    box.alpha_composite(t_im, (pad_x - 10 + dot_w, pad_y - 10))
    return box


def check_mark(d, cx, cy, s, color, width=12):
    d.line([cx - s, cy, cx - s * 0.3, cy + s * 0.7, cx + s, cy - s * 0.7], fill=color, width=width,
           joint="curve")


def cross_mark(d, cx, cy, s, color, width=12):
    d.line([cx - s, cy - s, cx + s, cy + s], fill=color, width=width)
    d.line([cx - s, cy + s, cx + s, cy - s], fill=color, width=width)


# ================================================================== icônes néon
def star_shape(r, inner=0.45):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * inner
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    return pts


def medallion(kind, color):
    """Médaillon néon (360x360) avec une icône dessinée au trait."""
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
        d.text((c, c - 22), "?", font=font(80), fill=YELLOW, anchor="mm")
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
    elif kind == "trophy":
        d.polygon([(c - 62, c - 78), (c + 62, c - 78), (c + 48, c - 8), (c + 20, c + 22),
                   (c - 20, c + 22), (c - 48, c - 8)], outline=col, width=lw)
        d.arc([c - 100, c - 74, c - 38, c - 14], 90, 270, fill=col, width=9)
        d.arc([c + 38, c - 74, c + 100, c - 14], 270, 90, fill=col, width=9)
        d.line([c, c + 22, c, c + 50], fill=col, width=lw)
        d.rounded_rectangle([c - 48, c + 50, c + 48, c + 76], radius=6, fill=YELLOW)
        d.polygon([(c + px * 0.5, c - 42 + py * 0.5) for px, py in star_shape(44)], fill=YELLOW)
    return out


# ================================================================== fonds animés
class Post:
    """Post-traitement commun : vignette + grain de film."""

    def __init__(self, vignette=0.85, grain=0.05):
        vig = Image.new("L", (W // 8, H // 8), 0)
        ImageDraw.Draw(vig).ellipse([-W // 16, -H // 32, W // 8 + W // 16, H // 8 + H // 32], fill=255)
        vig = vig.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BILINEAR)
        vig = vig.point(lambda v: int((255 - v) * vignette))
        self.vignette = Image.new("RGBA", (W, H), BLACK + (0,))
        self.vignette.putalpha(vig)
        self.grain = [Image.effect_noise((W // 2, H // 2), 40).resize((W, H)).convert("RGB")
                      for _ in range(4)]
        self.grain_amt = grain

    def finish(self, img, t):
        img = img.convert("RGB")
        img.paste(self.vignette, (0, 0), self.vignette)
        return Image.blend(img, self.grain[int(t * FPS) % 4], self.grain_amt)


def _gradient(stops):
    col = Image.new("RGB", (1, 256))
    for y in range(256):
        k = y / 255
        for (k0, c0), (k1, c1) in zip(stops, stops[1:]):
            if k0 <= k <= k1:
                col.putpixel((0, y), lerp(c0, c1, (k - k0) / (k1 - k0)))
    return col.resize((W, H), Image.BILINEAR)


def _glow_levels(color, cx, cy, rx=140, ry=200, blur=60):
    """Halo coloré précalculé à 9 intensités (0..8) pour un clignotement bon marché."""
    g = Image.new("RGB", (W // 4, H // 4), BLACK)
    ImageDraw.Draw(g).ellipse([cx // 4 - rx, cy // 4 - ry, cx // 4 + rx, cy // 4 + ry], fill=color)
    g = g.filter(ImageFilter.GaussianBlur(blur)).resize((W, H), Image.BILINEAR)
    return [g.point(lambda v, k=k: int(v * k / 8)) for k in range(9)]


def _skyline(width, height, rng, base_col, win_cols, min_h, max_h, bw=(60, 160), lit=0.35):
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


class NeonCity:
    """Ville néon de nuit en parallaxe, gyrophares rouge/bleu, particules (et billets « $ » en option)."""

    def __init__(self, dollars=False, police=True):
        rng = random.Random(3)
        sky = _gradient([(0.0, (4, 2, 18)), (0.5, (32, 8, 70)), (0.78, (120, 20, 110)),
                         (1.0, (255, 70, 120))])
        sd = ImageDraw.Draw(sky)
        for _ in range(160):  # étoiles du ciel
            x, y = rng.randint(0, W), rng.randint(0, 900)
            v = rng.randint(90, 220)
            sd.point((x, y), fill=(v, v, v))
        self.sky = sky
        far = _skyline(2400, 900, rng, (45, 18, 80, 255), [(150, 90, 200), (110, 70, 170)], 250, 620,
                       lit=0.18)
        self.far = far.filter(ImageFilter.GaussianBlur(2))
        self.near = _skyline(2600, 760, rng, (8, 3, 20, 255),
                             [(255, 210, 120), (255, 120, 190), (120, 230, 255)], 220, 700,
                             bw=(90, 220), lit=0.2)
        haze = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(haze).ellipse([-300, 1350, W + 300, 2300], fill=PINK + (90,))
        self.haze = haze.filter(ImageFilter.GaussianBlur(120))
        self.red = _glow_levels(RED, -60, 380)
        self.blue = _glow_levels(BLUE, W + 60, 380)
        veil = Image.new("L", (1, 64), 0)
        for y in range(64):
            k = y / 63
            veil.putpixel((0, y), int(150 * math.exp(-((k - 0.42) / 0.26) ** 2)))
        self.veil = Image.new("RGBA", (W, H), (6, 0, 18, 0))
        self.veil.putalpha(veil.resize((W, H), Image.BILINEAR))
        self.post = Post()
        prng = random.Random(7)
        self.particles = [(prng.random() * W, prng.random() * H, prng.uniform(2, 6),
                           prng.uniform(20, 70), prng.choice([PINK, CYAN, YELLOW])) for _ in range(40)]
        self.dollars, self.police = dollars, police

    def frame(self, t):
        img = self.sky.copy()
        img.paste(self.far, (-int(80 + t * 14), H - 900 - 120), self.far)
        img.paste(self.near, (-int(200 + t * 34), H - 760), self.near)
        img.paste(self.haze, (0, 0), self.haze)
        if self.police:
            s = math.sin(t * 2 * math.pi * 2.2)
            img = ImageChops.add(img, self.red[int(8 * max(0, s))])
            img = ImageChops.add(img, self.blue[int(8 * max(0, -s))])
        img = img.convert("RGBA")
        d = ImageDraw.Draw(img, "RGBA")
        for n, (x, y, r, sp, c) in enumerate(self.particles):
            yy = (y - t * sp) % H
            xx = x + 20 * math.sin(t + y)
            if self.dollars and n % 4 == 0:
                g = text_img("$", int(26 + r * 9), (90, 255, 140), 0)
                paste_c(img, g, xx, H - yy, 1.0, 0.55, angle=20 * math.sin(t * 2 + n))
            else:
                d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=c + (110,))
        img.alpha_composite(self.veil)
        return img

    def finish(self, img, t):
        return self.post.finish(img, t)


class NewsRoom:
    """Plateau d'info : fond sombre, halo d'accent qui respire, trame de points, rayures qui défilent."""

    def __init__(self, accent=RED, accent2=BLUE, seed=11):
        rng = random.Random(seed)
        self.base = _gradient([(0.0, (4, 5, 14)), (0.55, (10, 9, 26)), (1.0, (20, 8, 34))])
        self.glow_a = _glow_levels(accent, W // 2, 470, rx=170, ry=130, blur=70)
        self.glow_b = _glow_levels(accent2, 80, 1500, rx=150, ry=170, blur=70)
        dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(dots)
        for y in range(20, H, 40):
            for x in range(20, W, 40):
                dd.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, 18))
        self.dots = dots
        stripes = Image.new("RGBA", (W + 320, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(stripes)
        for x in range(-H, W + 320, 160):
            sd.polygon([(x, H), (x + 60, H), (x + 60 + H, 0), (x + H, 0)], fill=(255, 255, 255, 7))
        self.stripes = stripes
        self.particles = [(rng.random() * W, rng.random() * H, rng.uniform(2, 5), rng.uniform(15, 45),
                           rng.choice([accent, WHITE, accent2])) for _ in range(28)]
        self.post = Post()

    def frame(self, t):
        img = self.base.copy()
        k = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 0.5)
        img = ImageChops.add(img, self.glow_a[2 + int(3 * k)])
        img = ImageChops.add(img, self.glow_b[1 + int(2 * (1 - k))])
        img = img.convert("RGBA")
        img.alpha_composite(self.dots)
        off = int(t * 40) % 160
        img.alpha_composite(self.stripes.crop((off, 0, off + W, H)))
        d = ImageDraw.Draw(img, "RGBA")
        for x, y, r, sp, c in self.particles:
            yy = (y - t * sp) % H
            xx = x + 14 * math.sin(t * 0.8 + y)
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=c + (80,))
        return img

    def finish(self, img, t):
        return self.post.finish(img, t)


class SplitArena:
    """Arène de duel : moitié gauche froide, moitié droite chaude, couture diagonale lumineuse."""

    def __init__(self, left=CYAN, right=PINK):
        lbg = _gradient([(0.0, (3, 8, 24)), (1.0, (5, 22, 48))])
        rbg = _gradient([(0.0, (24, 3, 18)), (1.0, (50, 6, 36))])
        mask = Image.new("L", (W, H), 0)
        top_x, bot_x = int(SAFE_CX + 70), int(SAFE_CX - 70)
        ImageDraw.Draw(mask).polygon([(0, 0), (top_x, 0), (bot_x, H), (0, H)], fill=255)
        self.base = Image.composite(lbg, rbg, mask)
        self.glow_l = _glow_levels(left, int(W * 0.22), 560, rx=150, ry=230, blur=70)
        self.glow_r = _glow_levels(right, int(W * 0.70), 560, rx=150, ry=230, blur=70)
        seam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(seam).line([(top_x, 0), (bot_x, H)], fill=(255, 255, 255, 255), width=6)
        self.seam_glow = seam.filter(ImageFilter.GaussianBlur(14))
        self.seam = seam
        rng = random.Random(5)
        self.particles = [(rng.random() * W, rng.random() * H, rng.uniform(2, 5), rng.uniform(20, 60))
                          for _ in range(30)]
        self.left, self.right = left, right
        self.post = Post()

    def frame(self, t):
        img = self.base.copy()
        s = math.sin(t * 2 * math.pi * 1.0)
        img = ImageChops.add(img, self.glow_l[2 + int(3 * max(0, s))])
        img = ImageChops.add(img, self.glow_r[2 + int(3 * max(0, -s))])
        img = img.convert("RGBA")
        img.alpha_composite(self.seam_glow)
        img.alpha_composite(self.seam)
        d = ImageDraw.Draw(img, "RGBA")
        for x, y, r, sp in self.particles:
            yy = (y - t * sp) % H
            c = self.left if x < SAFE_CX else self.right
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=c + (90,))
        return img

    def finish(self, img, t):
        return self.post.finish(img, t)


# ================================================================== transitions & encodage
def punch_and_glitch(img, dt):
    """Zoom punch (0,28 s), glitch RVB + tranches décalées (0,16 s), flash blanc (0,07 s)."""
    if dt < 0.28:
        z = 1 + 0.10 * (1 - ease_out_cubic(dt / 0.28))
        cw, ch = int(W / z), int(H / z)
        img = img.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)).resize(
            (W, H), Image.BILINEAR)
    if dt < 0.16:
        k = 1 - dt / 0.16
        r, g, b = img.split()
        off = int(26 * k)
        img = Image.merge("RGB", (ImageChops.offset(r, off, 0), g, ImageChops.offset(b, -off, 0)))
        rng = random.Random(int(dt * 1000))
        for _ in range(int(8 * k)):
            y = rng.randint(0, H - 80)
            band = img.crop((0, y, W, y + rng.randint(20, 90)))
            img.paste(band, (rng.randint(-80, 80), y))
    if dt < 0.07:
        img = Image.blend(img, Image.new("RGB", (W, H), WHITE), 0.55 * (1 - dt / 0.07))
    return img


def transitions(img, t, starts):
    """Applique punch + glitch au début de chaque scène (starts = instants de début, en s)."""
    start = max(s for s in starts if s <= t + 1e-9)
    return punch_and_glitch(img, t - start)


def encode(render, n_frames, out, label="", crf=19):
    """Envoie les images rendues par render(i) à ffmpeg (H.264, yuv420p, sans piste audio)."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
           "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = n_frames / FPS
    for i in range(n_frames):
        proc.stdin.write(render(i).tobytes())
        if i % FPS == 0:
            print(f"\r{label} {i // FPS:>2}/{int(round(total))} s", end="", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg a échoué pour {out}")
    print(f"\r{label} OK -> {out}")
