#!/usr/bin/env python3
"""Vidéo TikTok verticale « 5 secrets de GTA 6 que 99 % des joueurs ratent ».

Format inspiré des TikToks GTA 6 qui ont percé : accroche dans la 1re seconde,
compte à rebours 5 -> 1 (le meilleur à la fin), rythme rapide, appel aux
commentaires. Visuel néon « coucher de soleil tropical » 100 % dessiné ici
(aucun logo ni image du jeu).

Durée : 20 s. Usage : python3 make_gta6_video.py  ->  video/gta6_5_secrets.mp4
"""
import math
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video", "gta6_5_secrets.mp4")
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

INTRO, TIP, OUTRO = 1.5, 3.3, 2.0  # 20 s au total

# (numéro du compte à rebours, titre, explication)
TIPS = [
    (5, "Pousse les\nvoitures", "Voiture retournée ?\nMarche contre elle : « Pousser »."),
    (4, "Ta portière\nest une arme", "Ouvre-la en roulant :\nle motard tombe."),
    (3, "Le Mode Focus", "Clique les 2 joysticks :\nles rencontres cachées apparaissent."),
    (2, "Ne farme pas\nle Chapitre 1", "Cet argent est perdu\nà la fin du chapitre."),
    (1, "Le nid secret", "Grimpe la plus haute antenne\nde Vice City : cinématique cachée."),
]

PINK, CYAN, YELLOW, WHITE = (255, 70, 170), (60, 230, 255), (255, 214, 90), (255, 255, 255)
SAFE_LEFT, SAFE_RIGHT = 80, W - 170
SAFE_CX = (SAFE_LEFT + SAFE_RIGHT) // 2
TOTAL = INTRO + TIP * len(TIPS) + OUTRO
N_FRAMES = int(round(TOTAL * FPS))

_fonts = {}


def font(size, bold=True):
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)
    return _fonts[key]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out_cubic(t):
    return 1 - (1 - clamp(t)) ** 3


def ease_out_back(t, s=1.9):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def phase(t, start, dur):
    return clamp((t - start) / dur)


# ----------------------------------------------------------- décor statique
def lerp(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def palm(d, x, base_y, height, lean, color):
    """Silhouette de palmier : tronc courbé + palmes."""
    pts = []
    for i in range(21):
        k = i / 20
        pts.append((x + lean * k * k, base_y - height * k))
    for i in range(len(pts) - 1):
        w = 26 - 14 * i / 20
        d.line([pts[i], pts[i + 1]], fill=color, width=int(w))
    tx, ty = pts[-1]
    for ang in (-170, -140, -105, -70, -35, -10, 200, 160):
        a = math.radians(ang)
        leaf = []
        for j in range(12):
            k = j / 11
            r = 230 * k
            droop = 90 * k * k
            leaf.append((tx + math.cos(a) * r, ty + math.sin(a) * r * 0.55 + droop))
        for j in range(len(leaf) - 1):
            d.line([leaf[j], leaf[j + 1]], fill=color, width=int(22 * (1 - j / 12)) + 3)
    d.ellipse([tx - 22, ty - 18, tx + 22, ty + 18], fill=color)


def build_backdrop():
    sky = Image.new("RGB", (1, 256))
    top, mid, low = (18, 6, 48), (120, 20, 120), (255, 110, 90)
    for y in range(256):
        k = y / 255
        sky.putpixel((0, y), lerp(top, mid, k / 0.6) if k < 0.6 else lerp(mid, low, (k - 0.6) / 0.4))
    img = sky.resize((W, H), Image.BILINEAR)
    d = ImageDraw.Draw(img, "RGBA")

    # soleil rayé
    cx, cy, r = W // 2, 1420, 330
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    for y in range(cy - r, cy + r):
        k = (y - (cy - r)) / (2 * r)
        hw = math.sqrt(max(0, r * r - (y - cy) ** 2))
        sd.line([(cx - hw, y), (cx + hw, y)], fill=lerp((255, 230, 90), (255, 60, 150), k) + (255,))
    for i in range(7):
        y = cy + 30 + i * 42
        sd.rectangle([0, y, W, y + 6 + i * 3], fill=(0, 0, 0, 0))
    glow = sun.filter(ImageFilter.GaussianBlur(60))
    img.paste(glow, (0, 0), glow)
    img.paste(sun, (0, 0), sun)

    # mer + grille néon
    horizon = 1560
    d.rectangle([0, horizon, W, H], fill=(25, 5, 45, 255))
    for i in range(1, 14):
        y = horizon + (i ** 1.9) * 2.2
        d.line([(0, y), (W, y)], fill=PINK + (110,), width=2)
    for i in range(-12, 13):
        d.line([(W / 2 + i * 30, horizon), (W / 2 + i * 260, H)], fill=PINK + (90,), width=2)

    # palmiers
    sil = (12, 2, 28)
    palm(d, 60, horizon + 40, 1050, 140, sil)
    palm(d, 210, horizon + 60, 760, 80, sil)
    palm(d, W - 120, horizon + 40, 980, -170, sil)
    # assombrir le centre pour la lisibilité du texte
    veil = Image.new("RGBA", (W, H), (10, 0, 25, 70))
    img.paste(veil, (0, 0), veil)
    return img


BACKDROP = None


def background(t):
    img = BACKDROP.copy()
    # légère respiration lumineuse + scanline qui défile
    d = ImageDraw.Draw(img, "RGBA")
    y = int((t * 420) % (H + 200)) - 100
    d.rectangle([0, y, W, y + 90], fill=(255, 255, 255, 5))
    return img


# -------------------------------------------------------------------- texte
def text_layer(text, size, color, bold=True, spacing=16, glow=True, alpha=1.0):
    f = font(max(8, int(size)), bold)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    bb = probe.multiline_textbbox((0, 0), text, font=f, align="center", spacing=spacing)
    tw, th = math.ceil(bb[2] - bb[0]), math.ceil(bb[3] - bb[1])
    pad = 50
    layer = Image.new("RGBA", (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0))
    a = int(255 * clamp(alpha))
    pos = (pad - bb[0], pad - bb[1])
    if glow:
        g = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).multiline_text(pos, text, font=f, fill=color + (a,), align="center",
                                         spacing=spacing)
        g = g.filter(ImageFilter.GaussianBlur(14))
        layer.alpha_composite(g)
        layer.alpha_composite(g)
    ld = ImageDraw.Draw(layer)
    ld.multiline_text((pos[0] + 4, pos[1] + 6), text, font=f, fill=(0, 0, 0, int(a * 0.55)),
                      align="center", spacing=spacing)
    ld.multiline_text(pos, text, font=f, fill=(WHITE if glow else color) + (a,), align="center",
                      spacing=spacing, stroke_width=0)
    if glow:  # liseré couleur
        ld.multiline_text(pos, text, font=f, fill=WHITE + (a,), align="center", spacing=spacing,
                          stroke_width=3, stroke_fill=color + (a,))
    return layer


def put(img, layer, cy, dx=0, dy=0, scale=1.0):
    if scale != 1.0:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))),
                             Image.BILINEAR)
    img.paste(layer, (int(SAFE_CX - layer.width / 2 + dx), int(cy - layer.height / 2 + dy)), layer)


def draw(img, text, size, cy, color=WHITE, alpha=1.0, dx=0, dy=0, scale=1.0, bold=True,
         glow=True, spacing=16, card=False):
    if alpha <= 0.01:
        return
    layer = text_layer(text, size, color, bold, spacing, glow, alpha)
    if card:  # panneau sombre derrière le texte pour la lisibilité
        bg = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        ImageDraw.Draw(bg).rounded_rectangle([10, 14, layer.width - 10, layer.height - 14],
                                             radius=34, fill=(15, 0, 35, int(185 * alpha)))
        bg.alpha_composite(layer)
        layer = bg
    put(img, layer, cy, dx, dy, scale)


def pill(img, text, cy, color, alpha):
    if alpha <= 0.01:
        return
    f = font(44)
    probe = ImageDraw.Draw(img)
    bb = probe.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    layer = Image.new("RGBA", (tw + 70, th + 44), (0, 0, 0, 0))
    a = int(255 * alpha)
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([0, 0, layer.width - 1, layer.height - 1], radius=layer.height // 2,
                        fill=color + (a,))
    d.text((35 - bb[0], 22 - bb[1]), text, font=f, fill=(20, 0, 40, a))
    put(img, layer, cy)


# ------------------------------------------------------------------- scènes
def scene_intro(img, t):
    out = 1 - phase(t, INTRO - 0.25, 0.25)
    shake = 8 * math.sin(t * 60) * (1 - phase(t, 0, 0.4))
    pill(img, "ATTENTION", 420, YELLOW, min(phase(t, 0, 0.15), out))
    p = ease_out_back(phase(t, 0.0, 0.45))
    draw(img, "5 SECRETS\nDE GTA 6", 128, 700, PINK, alpha=out, scale=0.3 + 0.7 * p, dx=shake,
         spacing=10)
    p2 = ease_out_cubic(phase(t, 0.3, 0.35))
    draw(img, "que 99 % des joueurs\nratent", 70, 1000, CYAN, alpha=min(p2, out),
         dy=(1 - p2) * 100)
    p3 = phase(t, 0.7, 0.25)
    draw(img, "le n°1 est fou", 50, 1190, YELLOW, alpha=min(p3, out) * 0.95, glow=False,
         scale=1 + 0.05 * math.sin(t * 10))


def scene_tip(img, i, t):
    num, title, desc = TIPS[i]
    out = 1 - phase(t, TIP - 0.22, 0.22)
    exit_dy = -(1 - out) * 120

    # flash blanc à l'entrée
    if t < 0.12:
        flash = Image.new("RGBA", (W, H), (255, 255, 255, int(160 * (1 - t / 0.12))))
        img.paste(flash, (0, 0), flash)

    pill(img, "SECRET" if num != 1 else "LE MEILLEUR", 330, CYAN if num != 1 else YELLOW, out)

    pn = ease_out_back(phase(t, 0.0, 0.4))
    color = PINK if num != 1 else YELLOW
    draw(img, f"#{num}", 230, 560, color, alpha=out, scale=0.2 + 0.8 * pn, dy=exit_dy)

    pt = ease_out_cubic(phase(t, 0.15, 0.35))
    draw(img, title, 96, 840, WHITE if num != 1 else YELLOW, alpha=min(pt, out),
         dx=(1 - pt) * 260, dy=exit_dy, glow=False, spacing=12)

    pd = ease_out_cubic(phase(t, 0.4, 0.35))
    draw(img, desc, 52, 1110, WHITE, alpha=min(pd, out), dy=(1 - pd) * 70 + exit_dy, bold=False,
         glow=False, spacing=18, card=True)

    # barre de temps de lecture
    d = ImageDraw.Draw(img, "RGBA")
    bw = 640
    bx, by = SAFE_CX - bw / 2, 1360
    d.rounded_rectangle([bx, by, bx + bw, by + 10], radius=5, fill=(255, 255, 255, 60))
    d.rounded_rectangle([bx, by, bx + bw * clamp(t / TIP), by + 10], radius=5, fill=color + (255,))


def scene_outro(img, t):
    p = ease_out_back(phase(t, 0, 0.45))
    draw(img, "Tu en connaissais\ncombien ?", 104, 720, PINK, alpha=phase(t, 0, 0.2),
         scale=0.5 + 0.5 * p, spacing=12)
    p2 = ease_out_cubic(phase(t, 0.35, 0.4))
    draw(img, "Note-toi /5 en commentaire", 52, 960, CYAN, alpha=p2, dy=(1 - p2) * 60)
    p3 = phase(t, 0.8, 0.3)
    draw(img, "Partie 2 avec 5 nouveaux secrets ?\nAbonne-toi.", 44, 1140, YELLOW, alpha=p3,
         glow=False, bold=False, scale=1 + 0.04 * math.sin(t * 8), card=True)


def render(frame):
    t = frame / FPS
    img = background(t)
    if t < INTRO:
        scene_intro(img, t)
    elif t < INTRO + TIP * len(TIPS):
        lt = t - INTRO
        i = int(lt // TIP)
        scene_tip(img, i, lt - i * TIP)
    else:
        scene_outro(img, t - INTRO - TIP * len(TIPS))
    return img


def main():
    global BACKDROP
    BACKDROP = build_backdrop()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
           "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N_FRAMES):
        proc.stdin.write(render(i).convert("RGB").tobytes())
        if i % FPS == 0:
            print(f"\r{i // FPS:>2}/{int(TOTAL)} s", end="", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"\nOK -> {OUT}")


if __name__ == "__main__":
    main()
