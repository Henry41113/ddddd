#!/usr/bin/env python3
"""Photo de profil TikTok « Astuces&ActusFR » (1080 x 1080, lisible en tout petit, recadrage rond).

Même identité que les vidéos : fond nuit néon, monogramme en italique noir avec décalage
chromatique cyan / rose, pastille rouge « FR » façon notification. Aucun logo de jeu ou de marque.

    python3 make_avatar.py   ->  images/profil.png, images/profil_variante.png (+ aperçus ronds)
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

from tiktok_kit import BLACK, CYAN, PINK, RED, WHITE, YELLOW, text_img

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "images")
S = 1080
C = S // 2


def background(top, bottom, glow):
    """Dégradé vertical + halo central + quadrillage léger (rappel du décor « newsroom »)."""
    img = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(img)
    for y in range(S):
        k = y / (S - 1)
        d.line([0, y, S, y], fill=tuple(int(top[i] + (bottom[i] - top[i]) * k) for i in range(3)) + (255,))
    halo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse([C - 380, C - 380, C + 380, C + 380], fill=glow + (120,))
    img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(140)))
    grid = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(grid)
    for x in range(-S, S, 54):  # rayures diagonales discrètes
        g.line([x, S, x + S, 0], fill=(255, 255, 255, 14), width=3)
    img.alpha_composite(grid)
    return img


def chroma(text, size, colors=(CYAN, PINK), offset=14):
    """Texte blanc cerné de noir avec deux ombres décalées (cyan / rose), comme les titres des vidéos."""
    base = text_img(text, size, WHITE, 16, BLACK, italic=True)
    a = text_img(text, size, colors[0], 16, colors[0], italic=True)
    b = text_img(text, size, colors[1], 16, colors[1], italic=True)
    im = Image.new("RGBA", (base.width + 2 * offset, base.height + 2 * offset), (0, 0, 0, 0))
    im.alpha_composite(a, (0, 0))
    im.alpha_composite(b, (2 * offset, 2 * offset))
    im.alpha_composite(base, (offset, offset))
    return im


def paste_center(img, layer, cx, cy, max_w=None):
    if max_w and layer.width > max_w:
        k = max_w / layer.width
        layer = layer.resize((int(layer.width * k), int(layer.height * k)), Image.LANCZOS)
    img.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))


def ring(img, color, r, width):
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([C - r, C - r, C + r, C + r], outline=color + (255,), width=width * 3)
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(18)))
    ImageDraw.Draw(img).ellipse([C - r, C - r, C + r, C + r], outline=color + (255,), width=width)


def badge(img, cx, cy, r, text):
    """Pastille rouge façon notification : attire l'œil dans la liste des abonnements."""
    d = ImageDraw.Draw(img)
    d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=(12, 12, 20, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED + (255,))
    paste_center(img, text_img(text, int(r * 0.95), WHITE), cx, cy + 4)


def tricolor(img, cy, w=300, h=14):
    x0 = C - w // 2
    d = ImageDraw.Draw(img)
    for i, col in enumerate([(0, 85, 164), WHITE, (239, 65, 53)]):
        d.rounded_rectangle([x0 + i * w // 3, cy, x0 + (i + 1) * w // 3, cy + h], radius=4, fill=col + (255,))


def make(name, top, bottom, glow, ring_col, colors):
    img = background(top, bottom, glow)
    ring(img, ring_col, 486, 12)
    paste_center(img, chroma("A&A", 330, colors), C, C - 40, max_w=760)
    tag = text_img("ACTUS • ASTUCES", 64, YELLOW, 8, BLACK)
    paste_center(img, tag, C, C + 200, max_w=640)
    tricolor(img, C + 262)
    badge(img, int(C + 330 * math.cos(math.radians(-45))), int(C + 330 * math.sin(math.radians(-45))), 74, "FR")
    os.makedirs(OUT, exist_ok=True)
    img.convert("RGB").save(os.path.join(OUT, f"{name}.png"))
    # aperçu tel que TikTok l'affiche (rond), en grand et en petit
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, S - 1, S - 1], fill=255)
    round_im = Image.new("RGBA", (S, S), (255, 255, 255, 255))
    round_im.paste(img, (0, 0), mask)
    prev = Image.new("RGB", (S + 260, S), (255, 255, 255))
    prev.paste(round_im.convert("RGB"), (0, 0))
    small = round_im.resize((110, 110), Image.LANCZOS)
    prev.paste(small.convert("RGB"), (S + 75, C - 55))
    prev.save(os.path.join(OUT, f"{name}_apercu.png"))


if __name__ == "__main__":
    make("profil", (14, 18, 40), (58, 18, 82), (90, 40, 200), CYAN, (CYAN, PINK))
    make("profil_variante", (40, 8, 20), (12, 10, 30), (220, 30, 70), PINK, (YELLOW, PINK))
    print("OK ->", OUT)
