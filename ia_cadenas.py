#!/usr/bin/env python3
"""Vidéo « Failles dans le chiffrement d'Internet » (19,9 s) : scènes visuelles, pas de cartes de texte.

Chaque scène montre un objet animé (cadenas, faisceau d'IA, gyrophare, calendrier, téléphone) ;
le texte se limite aux sous-titres de la voix et à une étiquette courte qui ajoute une info.
Les animations clés tombent sur le mot prononcé (« failles », « bannira », « nouvelle », « nom »).

  python3 audio_opinion.py piper ia_cadenas && python3 audio_opinion.py durations ia_cadenas
  python3 make_formats.py ia_cadenas && python3 audio_opinion.py mix ia_cadenas
"""
import math

from PIL import Image, ImageDraw, ImageFilter

import make_formats as mf
from tiktok_kit import (BLACK, CYAN, GREEN, RED, SAFE_CX, WHITE, YELLOW, NewsRoom, caption,
                        check_mark, cross_mark, ease_out_back, ease_out_cubic, paste_c, phase, pill_img,
                        rounded, text_img)

NAME = "ia_cadenas"
CX, CY = SAFE_CX, 790          # centre de la scène
GREY = (170, 170, 185)
SOURCES = [
    "Communiqué commun OpenAI × Anthropic, 05/12/2026",
    "Communiqué commun OpenAI × Anthropic, 05/12/2026",
    "NSA, communiqué du 02/12/2026",
    "Google, Chrome Root Program, 03-04/12/2026",
    "OpenAI × Anthropic (05/12) · NSA et CISA (02/12)",
    "Chrome 131+, Firefox 132+, Safari 26+ · Cloudflare, Mozilla, Apple",
    "Méthodes et algorithmes non publiés · OpenAI × Anthropic",
]
CRACK = [(300, 280), (268, 342), (322, 396), (258, 452), (304, 510), (232, 592)]


def word_time(k, prefix):
    """Instant (vidéo) où commence le premier mot de la phrase k qui commence par `prefix`."""
    starts, _ = mf.hot_starts(NAME)
    words = mf.sub_words(mf.HOT[NAME]["subs"][k])
    w_st = mf.sub_timing(words, mf.hot_voice_lines(NAME)[k])
    i = next(i for i, w in enumerate(words) if w.lower().startswith(prefix.lower()))
    return starts[k] + 0.05 + w_st[i]


# ------------------------------------------------------------------ objets dessinés
def lock_img(color, crack=0.0, label=None):
    """Cadenas 520x640 : anse, corps, serrure ; fissure rouge tracée jusqu'à `crack` (0..1)."""
    steps = round(crack * 12)

    def make():
        sz = (520, 640)
        line = Image.new("RGBA", sz, (0, 0, 0, 0))
        d = ImageDraw.Draw(line)
        d.arc([140, 110, 380, 350], 180, 360, fill=color + (255,), width=40)
        d.line([160, 228, 160, 300], fill=color + (255,), width=40)
        d.line([360, 228, 360, 300], fill=color + (255,), width=40)
        d.rounded_rectangle([70, 280, 450, 592], radius=44, outline=color + (255,), width=16)
        glow = line.filter(ImageFilter.GaussianBlur(22))
        out = Image.new("RGBA", sz, (0, 0, 0, 0))
        out.alpha_composite(glow)
        od = ImageDraw.Draw(out)
        od.rounded_rectangle([70, 280, 450, 592], radius=44, fill=(16, 18, 30, 245))
        out.alpha_composite(line)
        od = ImageDraw.Draw(out)
        ky = 395 if label else 420
        od.ellipse([226, ky - 36, 294, ky + 32], fill=color + (255,))
        od.polygon([(244, ky + 18), (276, ky + 18), (290, ky + 96), (230, ky + 96)], fill=color + (255,))
        if label:
            t_im = text_img(label, 58, color)
            out.alpha_composite(t_im, (260 - t_im.width // 2, 548 - t_im.height // 2))
        if steps:
            seg = [math.dist(CRACK[i], CRACK[i + 1]) for i in range(len(CRACK) - 1)]
            todo, pts = sum(seg) * steps / 12, [CRACK[0]]
            for (a, b), L in zip(zip(CRACK, CRACK[1:]), seg):
                if todo <= 0:
                    break
                k = min(1.0, todo / L)
                pts.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
                todo -= L
            od.line(pts, fill=RED + (255,), width=14, joint="curve")
            od.line(pts, fill=(255, 235, 235, 255), width=4, joint="curve")
        return out
    return mf.once(("lock", color, steps, label), make)


def beam_img():
    def make():
        im = Image.new("RGBA", (620, 90), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for y in range(90):
            a = int(150 * max(0.0, 1 - abs(y - 45) / 45) ** 2)
            d.line([0, y, 619, y], fill=CYAN + (a,))
        d.line([0, 45, 619, 45], fill=(220, 255, 255, 255), width=5)
        return im.filter(ImageFilter.GaussianBlur(2))
    return mf.once("beam", make)


def siren_img(angle):
    """Gyrophare 560x560 avec deux faisceaux qui tournent (angle en degrés)."""
    rays = Image.new("RGBA", (560, 560), (0, 0, 0, 0))
    d = ImageDraw.Draw(rays)
    for base in (angle, angle + 180):
        d.pieslice([0, 0, 560, 560], base - 16, base + 16, fill=RED + (70,))
    rays = rays.filter(ImageFilter.GaussianBlur(10))

    def body():
        im = Image.new("RGBA", (560, 560), (0, 0, 0, 0))
        g = Image.new("RGBA", (560, 560), (0, 0, 0, 0))
        ImageDraw.Draw(g).pieslice([170, 170, 390, 390], 180, 360, fill=RED + (255,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(26)))
        dd = ImageDraw.Draw(im)
        dd.pieslice([170, 170, 390, 390], 180, 360, fill=RED + (255,))
        dd.ellipse([225, 205, 265, 245], fill=(255, 190, 200, 255))
        dd.rounded_rectangle([150, 282, 410, 336], radius=14, fill=(40, 42, 58, 255), outline=WHITE + (255,),
                             width=6)
        return im
    rays.alpha_composite(mf.once("siren_body", body))
    return rays


def calendar_img():
    def make():
        im = rounded(330, 380, 34, (250, 250, 252, 255))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, 329, 110], radius=34, fill=RED + (255,))
        d.rectangle([0, 70, 329, 110], fill=RED + (255,))
        m = text_img("MARS 2027", 46, WHITE)
        im.alpha_composite(m, (165 - m.width // 2, 55 - m.height // 2))
        n = text_img("15", 190, (20, 20, 28))
        im.alpha_composite(n, (165 - n.width // 2, 248 - n.height // 2))
        for x in (90, 240):
            d.ellipse([x - 12, -14, x + 12, 10], fill=(60, 60, 70, 255))
        return im
    return mf.once("calendar", make)


def key_img():
    def make():
        im = Image.new("RGBA", (300, 420), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse([70, 20, 230, 180], outline=YELLOW + (255,), width=26)
        d.line([150, 178, 150, 380], fill=YELLOW + (255,), width=30)
        for y in (300, 350):
            d.line([150, y, 210, y], fill=YELLOW + (255,), width=26)
        t = text_img("P-256", 52, WHITE, 6, BLACK)
        im.alpha_composite(t, (150 - t.width // 2, 100 - t.height // 2))
        return im
    return mf.once("key", make)


def phone_img(hl):
    """Téléphone 470x780 montrant un résultat de test de connexion (illustration)."""
    hl_q = round(hl * 8) / 8

    def make():
        im = rounded(470, 780, 64, (12, 12, 18, 255))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, 469, 779], radius=64, outline=(90, 90, 110, 255), width=6)
        d.rounded_rectangle([22, 22, 447, 757], radius=46, fill=(244, 245, 250, 255))
        d.rounded_rectangle([180, 38, 290, 66], radius=14, fill=(12, 12, 18, 255))
        y = 120
        for txt, size, col, w in (("Test de connexion", 40, (20, 20, 30), None),
                                  ("Protocole", 28, (110, 110, 125), "semibold"),
                                  ("TLS 1.3", 36, (20, 20, 30), "bold"),
                                  ("Échange de clés", 28, (110, 110, 125), "semibold")):
            t = text_img(txt, size, col, weight=w)
            im.alpha_composite(t, (60, y))
            y += t.height + (26 if size == 40 else 4)
        box_col = tuple(int(255 + (c - 255) * hl_q) for c in GREEN)
        d.rounded_rectangle([46, y + 6, 424, y + 120], radius=24, fill=box_col + (255,),
                            outline=GREEN + (255,), width=5)
        k = text_img("X25519MLKEM768", 38, BLACK)
        im.alpha_composite(k, (235 - k.width // 2, y + 63 - k.height // 2))
        cy = y + 210
        d.ellipse([175, cy - 60, 295, cy + 60], fill=GREEN + (255,))
        check_mark(d, 235, cy, 26, BLACK, width=14)
        p = text_img("post-quantique", 34, (0, 120, 60), weight="bold")
        im.alpha_composite(p, (235 - p.width // 2, cy + 74))
        tag = pill_img("ILLUSTRATION", 22, (90, 90, 105), WHITE, pad_x=24, pad_y=12, weight="bold")
        im.alpha_composite(tag, (470 - tag.width - 40, 78))
        return im
    return mf.once(("phone", hl_q), make)


def label(img, text, lt, bg, fg, y=330, t0=0.0, size=46):
    pl = mf.once(("label", text), lambda: pill_img(text, size, bg, fg, weight="bold"))
    paste_c(img, pl, CX, y, ease_out_back(phase(lt, t0, 0.3)) * min(1.0, 860 / pl.width), phase(lt, t0, 0.1))


def footer(img, k):
    src = mf.once(("src", k), lambda: text_img(SOURCES[k], 24, GREY, weight="semibold"))
    paste_c(img, src, CX, 1445, min(1.0, 860 / src.width))


# ------------------------------------------------------------------ scènes
def make():
    starts, total = mf.hot_starts(NAME)
    t_crack = word_time(0, "failles")
    t_ban = word_time(3, "bannira")
    t_new = word_time(4, "nouvelle")
    t_name = word_time(5, "ML-KEM")

    def draw(img, t):
        k = max(i for i, s0 in enumerate(starts) if s0 <= t + 1e-9)
        lt = t - starts[k]
        if k == 0:  # accroche : le cadenas se fissure sur « failles »
            crack = ease_out_cubic(phase(t, t_crack, 0.45))
            sc = (0.55 + 0.45 * ease_out_back(phase(lt, 0, 0.3))) * 0.95
            paste_c(img, lock_img(WHITE, crack), CX, CY, sc, angle=2.5 * math.sin(t * 5) * (t > t_crack))
            for j, (txt, sub, x) in enumerate((("OPENAI", "(ChatGPT)", CX - 205), ("ANTHROPIC", "(Claude)", CX + 190))):
                pl = mf.once(("lab0", txt), lambda txt=txt: pill_img(txt, 46, WHITE, BLACK, weight="bold"))
                paste_c(img, pl, x, 330, ease_out_back(phase(lt, 0.05 + 0.3 * j, 0.3)), phase(lt, 0.05 + 0.3 * j, 0.1))
                s_im = mf.once(("lab0s", sub), lambda sub=sub: text_img(sub, 30, GREY, weight="semibold"))
                paste_c(img, s_im, x, 395, 1.0, phase(lt, 0.25 + 0.3 * j, 0.2))
            if t >= t_crack:
                mf.flash_overlay(img, RED, 0.35 * (1 - phase(t, t_crack, 0.3)))
        elif k == 1:  # « en testant leurs IA inédites » : faisceau qui scanne le cadenas
            paste_c(img, lock_img(WHITE, 1.0), CX, CY, 0.95)
            y = CY - 290 + 580 * (0.5 - 0.5 * math.cos(lt * 2 * math.pi / 0.95))
            paste_c(img, beam_img(), CX, y, 1.0, 0.9)
            label(img, "IA INÉDITES", lt, CYAN, BLACK)
        elif k == 2:  # la NSA : gyrophare + ce que veut dire « changer de serrure »
            paste_c(img, siren_img((lt * 400) % 360), CX, CY - 40, ease_out_back(phase(lt, 0, 0.3)))
            label(img, "NSA", lt, WHITE, BLACK, size=56)
            label(img, "→ CRYPTO POST-QUANTIQUE", lt, (18, 18, 26), CYAN, y=1110, t0=0.45, size=42)
        elif k == 3:  # Chrome : le 15 mars, la clé P-256 est barrée sur « bannira »
            paste_c(img, calendar_img(), CX - 190, CY, ease_out_back(phase(lt, 0, 0.3)), angle=-6)
            paste_c(img, key_img(), CX + 200, CY, ease_out_back(phase(lt, 0.15, 0.3)), phase(lt, 0.15, 0.1),
                    angle=8)
            if t >= t_ban:
                xm = mf.once("xmark", lambda: _xmark())
                paste_c(img, xm, CX + 200, CY, 2.2 - 1.2 * ease_out_cubic(phase(t, t_ban, 0.18)))
            label(img, "CHROME", lt, WHITE, BLACK, size=56)
            label(img, "≈ 1 certificat HTTPS sur 4", lt, (18, 18, 26), YELLOW, y=1110, t0=0.6, size=40)
        elif k == 4:  # pas de menace immédiate : l'ancien cadenas sort, le nouveau tombe
            x_old = CX - 700 * ease_out_cubic(phase(t, t_new - 0.35, 0.4))
            paste_c(img, lock_img(WHITE, 1.0), x_old, CY, 0.95, 1 - phase(t, t_new - 0.1, 0.3))
            if t >= t_new - 0.15:
                p = phase(t, t_new - 0.15, 0.4)
                paste_c(img, lock_img(GREEN, 0.0, "ML-KEM"), CX, CY - 500 * (1 - ease_out_back(p)), 0.95, min(1, p * 3))
            label(img, "« PAS DE MENACE IMMÉDIATE »", lt, GREEN, BLACK, size=42)
        elif k == 5:  # démonstration : le test de connexion, ML-KEM s'allume sur le mot
            hl = phase(t, t_name, 0.25)
            y = CY + 10 + 900 * (1 - ease_out_cubic(phase(lt, 0, 0.35)))
            paste_c(img, phone_img(hl), CX, y, 1.0 + 0.03 * hl * math.sin(t * 12))
            label(img, "TESTE TON NAVIGATEUR", lt, YELLOW, BLACK, size=44)
        else:  # boucle : quelles failles ? secret
            paste_c(img, lock_img(WHITE, 1.0), CX, CY, 0.95)
            q = mf.once("qmark", lambda: text_img("?", 300, YELLOW, 14, BLACK))
            paste_c(img, q, CX + 150, CY - 170, ease_out_back(phase(lt, 0.1, 0.3)) * (1 + 0.06 * math.sin(t * 9)),
                    angle=12)
            label(img, "MÉTHODES NON PUBLIÉES", lt, (18, 18, 26), YELLOW, size=42)
            caption(img, "Ta théorie en *commentaire* ↓", 46, 1165, 0.4, lt)
        footer(img, k)
        mf.progress_bar(img, t, total, RED)
        mf.draw_subs(img, NAME, t, cy=1300)

    def shake(t):
        return mf.shake_at(t, [t_crack, t_ban, t_new], amp=16)

    return mf.Fmt(NAME, total + 0.05, lambda: NewsRoom(accent=RED, accent2=CYAN), draw, starts=starts,
                  shake=shake)


def _xmark():
    im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cross_mark(d, 150, 150, 110, BLACK, width=58)
    cross_mark(d, 150, 150, 110, RED, width=40)
    return im


if __name__ == "__main__":
    make().render()
