#!/usr/bin/env python3
"""Génère une vidéo TikTok verticale « 5 astuces de productivité ».

Chaque image est dessinée avec Pillow puis envoyée à ffmpeg via un pipe.
Usage : python3 make_video.py  ->  video/5_astuces.mp4
"""
import colorsys
import math
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------- paramètres
W, H = 1080, 1920
FPS = 30
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video", "5_astuces.mp4")

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

INTRO = 3.0          # secondes
TIP = 5.0            # secondes par astuce
OUTRO = 2.0          # secondes

HOOK_TOP = "5 ASTUCES"
HOOK_BOTTOM = "pour être plus\nproductif"

TIPS = [
    ("La règle des\n2 minutes", "Si ça prend moins de 2 minutes,\nfais-le tout de suite."),
    ("La technique\nPomodoro", "25 min de focus,\n5 min de pause. Répète."),
    ("Une seule tâche\nà la fois", "Le multitâche divise ton\nattention et ta qualité."),
    ("Téléphone\nhors de vue", "Loin des yeux,\nloin des distractions."),
    ("Planifie demain\nce soir", "Note tes 3 priorités avant\nde dormir."),
]

OUTRO_TEXT = "Abonne-toi\npour plus\nd'astuces !"

# Zone sûre TikTok : éviter le bas (légende / boutons) et la colonne droite.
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


# ------------------------------------------------------------------ easings
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out_cubic(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_out_back(t, s=1.70158):
    t = clamp(t)
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def phase(t, start, dur):
    return clamp((t - start) / dur)


# -------------------------------------------------------------- arrière-plan
def hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def background(t):
    """Dégradé diagonal animé + bulles floues."""
    base = 0.72 + 0.04 * math.sin(t * 0.4) + t * 0.006
    c1 = hsv(base, 0.85, 0.55)
    c2 = hsv(base + 0.12, 0.80, 0.85)
    c3 = hsv(base - 0.08, 0.90, 0.35)
    small = Image.new("RGB", (2, 3))
    small.putdata([c3, c1, c1, c2, c2, c2])
    img = small.resize((W, H), Image.BILINEAR)

    # bulles lumineuses qui flottent
    overlay = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for i in range(7):
        ph = i * 1.7
        x = (W // 4) * (0.5 + 0.45 * math.sin(t * 0.35 + ph))
        y = (H // 4) * ((0.15 * i + t * 0.02 * (1 + i % 3)) % 1.2 - 0.1)
        r = 25 + 12 * (i % 3)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 40))
    overlay = overlay.filter(ImageFilter.GaussianBlur(8)).resize((W, H), Image.BILINEAR)
    img.paste(overlay, (0, 0), overlay)
    return img


# ------------------------------------------------------------------- texte
def draw_text(img, text, size, cy, alpha=1.0, dx=0, dy=0, scale=1.0,
              bold=True, color=(255, 255, 255), spacing=18):
    """Texte centré (multi-lignes) avec ombre, opacité et échelle."""
    if alpha <= 0:
        return
    f = font(max(8, int(size * scale)), bold)
    tmp = ImageDraw.Draw(img)
    bbox = tmp.multiline_textbbox((0, 0), text, font=f, align="center", spacing=spacing)
    tw, th = math.ceil(bbox[2] - bbox[0]), math.ceil(bbox[3] - bbox[1])
    pad = 40
    layer = Image.new("RGBA", (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    a = int(255 * clamp(alpha))
    ld.multiline_text((pad - bbox[0] + 6, pad - bbox[1] + 8), text, font=f,
                      fill=(0, 0, 0, int(a * 0.45)), align="center", spacing=spacing)
    ld.multiline_text((pad - bbox[0], pad - bbox[1]), text, font=f,
                      fill=color + (a,), align="center", spacing=spacing)
    x = int(SAFE_CX - layer.width / 2 + dx)
    y = int(cy - layer.height / 2 + dy)
    img.paste(layer, (x, y), layer)


def draw_badge(img, number, cx, cy, radius, alpha):
    if alpha <= 0 or radius <= 1:
        return
    size = int(radius * 2 + 40)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(255 * clamp(alpha))
    c = size / 2
    d.ellipse([c - radius + 8, c - radius + 12, c + radius + 8, c + radius + 12], fill=(0, 0, 0, a // 3))
    d.ellipse([c - radius, c - radius, c + radius, c + radius], fill=(255, 255, 255, a))
    f = font(int(radius * 1.15))
    d.text((c, c), str(number), font=f, fill=(90, 30, 160, a), anchor="mm")
    img.paste(layer, (int(cx - c), int(cy - c)), layer)


def draw_progress(img, idx, local_t):
    """Points 1..5 en haut + barre de progression de l'astuce."""
    d = ImageDraw.Draw(img, "RGBA")
    n = len(TIPS)
    gap, r = 70, 14
    x0 = SAFE_CX - gap * (n - 1) / 2
    y = 230
    for i in range(n):
        x = x0 + i * gap
        if i < idx:
            fill = (255, 255, 255, 230)
        elif i == idx:
            fill = (255, 220, 80, 255)
        else:
            fill = (255, 255, 255, 80)
        rr = r * (1.3 if i == idx else 1.0)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=fill)
    bw = SAFE_RIGHT - SAFE_LEFT - 120
    bx = SAFE_CX - bw / 2
    by = 1500
    d.rounded_rectangle([bx, by, bx + bw, by + 12], radius=6, fill=(255, 255, 255, 70))
    d.rounded_rectangle([bx, by, bx + bw * clamp(local_t / TIP), by + 12], radius=6,
                        fill=(255, 220, 80, 255))


# ------------------------------------------------------------------ scènes
def scene_intro(img, t):
    out = 1 - phase(t, INTRO - 0.35, 0.35)
    p1 = ease_out_back(phase(t, 0.1, 0.6))
    draw_text(img, HOOK_TOP, 124, 760, alpha=min(phase(t, 0.1, 0.3), out),
              scale=0.4 + 0.6 * p1, color=(255, 225, 90))
    p2 = ease_out_cubic(phase(t, 0.6, 0.6))
    draw_text(img, HOOK_BOTTOM, 96, 1000, alpha=min(p2, out), dy=(1 - p2) * 120)
    p3 = ease_out_cubic(phase(t, 1.4, 0.5))
    pulse = 1 + 0.06 * math.sin(t * 9)
    draw_text(img, "↓ regarde jusqu'au bout", 46, 1270, alpha=min(p3, out) * 0.9,
              scale=pulse, bold=False)


def scene_tip(img, idx, t):
    title, desc = TIPS[idx]
    out = 1 - phase(t, TIP - 0.3, 0.3)
    exit_dx = -(1 - out) * 200

    draw_progress(img, idx, t)
    draw_text(img, f"ASTUCE {idx + 1}/{len(TIPS)}", 52, 330, alpha=out * 0.85, bold=False)

    pb = ease_out_back(phase(t, 0.0, 0.55))
    draw_badge(img, idx + 1, SAFE_CX + exit_dx, 600, 150 * pb, out)

    pt = ease_out_cubic(phase(t, 0.35, 0.5))
    draw_text(img, title, 104, 930, alpha=min(pt, out), dx=(1 - pt) * 300 + exit_dx,
              color=(255, 230, 100))

    pd = ease_out_cubic(phase(t, 0.8, 0.5))
    draw_text(img, desc, 58, 1220, alpha=min(pd, out), dy=(1 - pd) * 80, dx=exit_dx,
              bold=False, spacing=22)


def scene_outro(img, t):
    p = ease_out_back(phase(t, 0.0, 0.6))
    pulse = 1 + 0.04 * math.sin(t * 7)
    draw_text(img, OUTRO_TEXT, 120, 880, alpha=phase(t, 0, 0.25), scale=(0.5 + 0.5 * p) * pulse,
              spacing=26)
    pf = ease_out_cubic(phase(t, 0.5, 0.5))
    draw_text(img, "+ partage à un ami qui procrastine", 46, 1260, alpha=pf * 0.9,
              dy=(1 - pf) * 60, bold=False)


def render(frame):
    t = frame / FPS
    img = background(t)
    if t < INTRO:
        scene_intro(img, t)
    elif t < INTRO + TIP * len(TIPS):
        lt = t - INTRO
        idx = int(lt // TIP)
        scene_tip(img, idx, lt - idx * TIP)
    else:
        scene_outro(img, t - INTRO - TIP * len(TIPS))
    return img


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
        OUT,
    ]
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
